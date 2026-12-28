"""Inspect DTB display declarations without sending panel commands."""
import re
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from pandora_memory_preflight import nodes_from_dtb, ranges_from_dtb


def inspect_display(data, width, height):
    nodes = nodes_from_dtb(data)
    bootargs = nodes.get(('', 'chosen'), {}).get('bootargs', b'').decode('ascii', errors='replace')
    selected = re.findall(r'(?:^|\s)msm_drm\.dsi_display0=([^\s:\x00]+)', bootargs)
    if len(selected) != 1:
        raise ValueError('Expected one main-panel selection in DTB bootargs')
    panels = [path for path in nodes if path[-1] == selected[0]]
    if len(panels) != 1:
        raise ValueError('Selected main panel is missing or ambiguous')
    panel = panels[0]
    mode = nodes[panel].get('qcom,mdss-dsi-panel-type', b'').rstrip(b'\0').decode('ascii')
    if mode != 'dsi_cmd_mode':
        raise ValueError('Stage 1 requires a declared command-mode panel')
    geometries = set()
    for path, props in nodes.items():
        if path[:len(panel)] != panel:
            continue
        keys = ('qcom,mdss-dsi-panel-width', 'qcom,mdss-dsi-panel-height')
        if any(key in props for key in keys):
            if any(len(props.get(key, b'')) != 4 for key in keys):
                raise ValueError('Invalid panel geometry')
            geometries.add(tuple(int.from_bytes(props[key], 'big') for key in keys))
    if geometries != {(width, height)}:
        raise ValueError('Framebuffer dimensions differ from selected panel timings')
    _, reservations, _ = ranges_from_dtb(data)
    splash = [(a, n) for label, a, n in reservations if label.split('@')[0] == 'splash_region']
    if len(splash) != 1:
        raise ValueError('Expected one fixed splash region')
    base, size = splash[0]
    packed_bytes = width * height * 4
    if packed_bytes > size:
        raise ValueError('Packed 32-bit framebuffer exceeds splash region')
    props = nodes[panel]
    return {'selected_panel': selected[0], 'mode': mode, 'width': width, 'height': height,
            'splash_base': hex(base), 'splash_size': hex(size),
            'packed_32bpp_bytes': packed_bytes,
            'backlight_control': props.get('qcom,mdss-dsi-bl-pmic-control-type', b'').rstrip(b'\0').decode('ascii'),
            'inverted_dbv_declared': 'qcom,mdss-dsi-bl-inverted-dbv' in props,
            'stride_verified': False, 'serial_scratch_verified': False,
            'active_panel_verified': False, 'ready_for_boot': False}
