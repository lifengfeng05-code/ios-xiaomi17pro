"""Static checks for UEFI staging. Runtime memory placement remains unverified."""
import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from pandora_memory_preflight import overlaps, ranges_from_dtb
from pandora_iomem_compare import covered_bytes, parse_iomem


def inspect_memory(profile, dtb, iomem=None):
    memory, reserved, unresolved = ranges_from_dtb(dtb)
    linux = parse_iomem(iomem.decode('utf-8')) if iomem is not None else None
    ram = [(a, n) for _, a, n in memory]
    linux_ram = [(a, n) for _, label, a, n in linux or [] if label == 'System RAM']
    issues, ranges = [], {}
    for name in ('fd', 'stack', 'payload', 'loader'):
        base, size = profile[name + '_base'], profile[name + '_size']
        if covered_bytes(base, size, ram) != size:
            issues.append(name + ': outside declared DTB memory')
        for label, a, n in reserved:
            if overlaps(base, size, a, n):
                issues.append(name + ': overlaps ' + label)
        if linux is not None:
            if covered_bytes(base, size, linux_ram) != size:
                issues.append(name + ': outside snapshot System RAM')
            for _, label, a, n in linux:
                if label != 'System RAM' and overlaps(base, size, a, n):
                    issues.append(name + ': overlaps Linux ' + label)
        ranges[name] = {'base': hex(base), 'size': hex(size)}
    return {'ranges': ranges, 'conflicts': sorted(set(issues)),
            'unresolved_dtb_reservations': unresolved,
            'dtb_sha256': hashlib.sha256(dtb).hexdigest(),
            'iomem_sha256': hashlib.sha256(iomem).hexdigest() if iomem is not None else None,
            'runtime_placement_verified': False, 'ready_for_boot': False}
