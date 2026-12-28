#!/usr/bin/env python3
"""Compare a local Linux iomem snapshot, DTB constraints and declared intervals.

Linux's view is not the UEFI memory map. No result establishes boot safety.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from pandora_memory_preflight import nodes_from_dtb, overlaps, ranges_from_dtb


def parse_iomem(text):
    rows = []
    for line in text.splitlines():
        match = re.fullmatch(r'(\s*)([0-9a-fA-F]+)-([0-9a-fA-F]+)\s*:\s*(.+)', line)
        if not match:
            continue
        indent, first, last, label = match.groups()
        a, b = int(first, 16), int(last, 16)
        if b < a or b >= 1 << 64:
            raise ValueError('Invalid iomem interval')
        rows.append((len(indent), label.strip(), a, b - a + 1))
    if not rows or not any(label == 'System RAM' and size > 1 for _, label, _, size in rows):
        raise ValueError('Missing or redacted System RAM entries')
    return rows


def covered_bytes(base, size, intervals):
    end, cursor, count = base + size, base, 0
    for start, length in sorted(intervals):
        left, right = max(base, start), min(end, start + length)
        if right <= max(left, cursor):
            continue
        count += right - max(left, cursor)
        cursor = right
    return count


def dynamic_constraints(data):
    nodes = nodes_from_dtb(data)
    parent = nodes[('', 'reserved-memory')]
    ac = int.from_bytes(parent['#address-cells'], 'big')
    sc = int.from_bytes(parent['#size-cells'], 'big')
    if ac not in (1, 2) or sc not in (1, 2):
        raise ValueError('Unsupported reserved-memory cells')
    result = []
    for path, props in nodes.items():
        if len(path) != 3 or path[1] != 'reserved-memory' or 'reg' in props:
            continue
        entry = {'node': path[-1], 'size': None, 'alignment': None, 'alloc_ranges': [],
                 'resolved_address': False}
        for key in ('size', 'alignment'):
            if key in props:
                if len(props[key]) != sc * 4:
                    raise ValueError('Invalid dynamic reservation ' + key)
                entry[key] = hex(int.from_bytes(props[key], 'big'))
        raw = props.get('alloc-ranges', b'')
        stride = (ac + sc) * 4
        if len(raw) % stride:
            raise ValueError('Invalid alloc-ranges')
        for i in range(0, len(raw), stride):
            a = int.from_bytes(raw[i:i + ac * 4], 'big')
            n = int.from_bytes(raw[i + ac * 4:i + stride], 'big')
            if a + n > 1 << 64:
                raise ValueError('Invalid alloc-ranges extent')
            entry['alloc_ranges'].append({'base': hex(a), 'size': hex(n)})
        entry['kind'] = 'dynamic' if entry['size'] and int(entry['size'], 16) > 0 else 'unspecified'
        result.append(entry)
    return result


def memory_properties(data):
    nodes = nodes_from_dtb(data)
    fields = ('reg', 'size', 'alignment', 'alloc-ranges', 'ranges', '#address-cells',
              '#size-cells', 'status', 'no-map', 'reusable')
    result = {}
    for path, props in nodes.items():
        if (path in (('',), ('', 'reserved-memory')) or
            len(path) == 2 and (path[1].split('@')[0] == 'memory' or props.get('device_type') == b'memory\0') or
            len(path) == 3 and path[1] == 'reserved-memory'):
            result['/'.join(path) or '/'] = {key: props[key] for key in fields if key in props}
    return result


def compare(data, snapshot, profile, snapshot_dtb=None):
    sha = hashlib.sha256(data).hexdigest()
    if profile.get('board') != 'pandora' or profile.get('dtb_sha256') != sha:
        raise ValueError('Profile board or DTB digest mismatch')
    ranges_from_dtb(data)  # Validate the DTB reservation map as well.
    rows = parse_iomem(snapshot.decode('utf-8'))
    ram = [(a, n) for _, label, a, n in rows if label == 'System RAM']
    comparisons = {}
    for name in ('fd', 'payload', 'loader_preferred'):
        region = profile.get(name)
        if region is None:
            comparisons[name] = None
            continue
        a, n = (int(region[k], 0) if isinstance(region[k], str) else region[k] for k in ('base', 'size'))
        if type(a) is not int or type(n) is not int or a < 0 or n <= 0 or a + n > 1 << 64:
            raise ValueError('Invalid profile interval')
        blockers = [{'label': label, 'base': hex(b), 'size': hex(m)}
                    for _, label, b, m in rows if overlaps(a, n, b, m) and
                    (label == 'reserved' or label.startswith('Kernel '))]
        comparisons[name] = {'base': hex(a), 'size': hex(n),
            'system_ram_covered_bytes': covered_bytes(a, n, ram), 'linux_reserved_or_kernel_overlaps': blockers}
    provenance = {'snapshot_dtb_sha256': None, 'memory_layout_matches': None,
                  'snapshot_capture_link_verified': False}
    if snapshot_dtb is not None:
        a, b = memory_properties(data), memory_properties(snapshot_dtb)
        provenance.update(snapshot_dtb_sha256=hashlib.sha256(snapshot_dtb).hexdigest(),
                          memory_layout_matches=a == b,
                          differing_nodes=sorted(key for key in a.keys() | b.keys() if a.get(key) != b.get(key)))
    return {'profile_purpose': profile.get('purpose', 'unspecified'),
            'dtb_sha256': sha, 'iomem_sha256': hashlib.sha256(snapshot).hexdigest(),
            'snapshot_provenance': provenance,
            'comparisons': comparisons, 'dynamic_reservations': dynamic_constraints(data),
            'coverage_note': 'System RAM entries can include nested reserved regions.',
            'runtime_uefi_map_verified': False, 'ready_for_boot': False, 'device_access': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('dtb', 'iomem', 'profile'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--snapshot-dtb', type=Path, help='DTB saved alongside the iomem snapshot, if available')
    args = parser.parse_args()
    print(json.dumps(compare(args.dtb.read_bytes(), args.iomem.read_bytes(),
                             json.loads(args.profile.read_text()),
                             args.snapshot_dtb.read_bytes() if args.snapshot_dtb else None), indent=2))


if __name__ == '__main__':
    main()
