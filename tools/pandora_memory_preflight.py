#!/usr/bin/env python3
"""Check declared Pandora memory intervals against a local DTB. No device I/O.

Passing static checks never establishes runtime memory availability.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct


def require(ok, message):
    if not ok:
        raise ValueError(message)


def nodes_from_dtb(data):
    require(len(data) >= 40, 'Truncated DTB header')
    magic, total, start, strings, reserve_map, _, _, _, strings_size, size = struct.unpack_from('>10I', data)
    require(magic == 0xd00dfeed and total <= len(data) and start + size <= total and
            strings + strings_size <= total, 'Invalid DTB header')
    nodes, stack = {}, []
    pos, end, finished = start, start + size, False
    while pos < end:
        token, = struct.unpack_from('>I', data, pos)
        pos += 4
        if token == 1:
            stop = data.index(0, pos, end)
            stack.append(data[pos:stop].decode())
            require(tuple(stack) not in nodes, 'Duplicate DTB node')
            nodes[tuple(stack)] = {}
            pos = (stop + 4) & ~3
        elif token == 2:
            require(stack, 'Unbalanced DTB')
            stack.pop()
        elif token == 3:
            require(stack and pos + 8 <= end, 'Invalid DTB property')
            length, offset = struct.unpack_from('>II', data, pos)
            pos += 8
            require(pos + length <= end and offset < strings_size, 'Invalid DTB property bounds')
            stop = data.index(0, strings + offset, strings + strings_size)
            name = data[strings + offset:stop].decode()
            require(name not in nodes[tuple(stack)], 'Duplicate DTB property')
            nodes[tuple(stack)][name] = data[pos:pos + length]
            pos = (pos + length + 3) & ~3
        elif token == 9:
            require(not stack, 'Unbalanced DTB end')
            finished = True
            break
        elif token != 4:
            raise ValueError('Unknown DTB token')
    require(finished, 'Missing DTB end')
    return nodes


def ranges_from_dtb(data):
    nodes = nodes_from_dtb(data)
    total, start, strings, reserve_map = struct.unpack_from('>4I', data, 4)
    root, reserved = nodes[('',)], nodes[('', 'reserved-memory')]
    require(not reserved.get('ranges'), 'Address translation is unsupported')

    def cells(props, name):
        value, = struct.unpack('>I', props[name])
        require(value in (1, 2), 'Unsupported cell count')
        return value

    def decode(reg, parent):
        ac, sc = cells(parent, '#address-cells'), cells(parent, '#size-cells')
        stride = (ac + sc) * 4
        require(len(reg) % stride == 0, 'Invalid reg length')
        for i in range(0, len(reg), stride):
            base = int.from_bytes(reg[i:i + ac * 4], 'big')
            size = int.from_bytes(reg[i + ac * 4:i + stride], 'big')
            if size:
                yield base, size

    memory, reservations, unresolved = [], [], []
    require(reserve_map >= 40 and reserve_map % 8 == 0, 'Invalid DTB reservation map')
    pos = reserve_map
    limit = min(start, strings, total)
    while True:
        require(pos + 16 <= limit, 'Unterminated DTB reservation map')
        base, length = struct.unpack_from('>QQ', data, pos)
        pos += 16
        if base == 0 and length == 0:
            break
        require(base + length <= 1 << 64, 'Invalid DTB reservation extent')
        if length:
            reservations.append(('memreserve@' + hex(base), base, length))
    for path, props in nodes.items():
        if len(path) == 2 and (path[1].split('@')[0] == 'memory' or
                               props.get('device_type') == b'memory\0'):
            memory.extend((path[-1], a, n) for a, n in decode(props.get('reg', b''), root))
        if len(path) == 3 and path[1] == 'reserved-memory':
            if 'reg' not in props:
                unresolved.append(path[-1])
            reservations.extend((path[-1], a, n) for a, n in decode(props.get('reg', b''), reserved))
    require(memory and reservations, 'Missing memory or reserved-memory ranges')
    return memory, reservations, unresolved


def overlaps(a, n, b, m):
    return max(a, b) < min(a + n, b + m)


def audit(profile, memory, reservations, unresolved):
    issues, regions = [], {}
    for name in ('fd', 'payload', 'loader_preferred'):
        value = profile.get(name)
        if value is None:
            issues.append(name + ': missing')
            continue
        try:
            a, n = (int(value[k], 0) if isinstance(value[k], str) else value[k] for k in ('base', 'size'))
            require(type(a) is int and type(n) is int and a >= 0 and n > 0 and a + n <= 1 << 64,
                    'Invalid interval')
        except (KeyError, TypeError, ValueError):
            issues.append(name + ': invalid interval')
            continue
        regions[name] = (a, n)
        if not any(b <= a and a + n <= b + m for _, b, m in memory):
            issues.append(name + ': outside a single declared memory range')
        for label, b, m in reservations:
            if overlaps(a, n, b, m):
                issues.append(name + ': overlaps ' + label)
    names = list(regions)
    for i, name in enumerate(names):
        for other in names[i + 1:]:
            if overlaps(*regions[name], *regions[other]):
                issues.append(name + ': overlaps ' + other)
    if unresolved:
        issues.append('Unresolved dynamic reservations: ' + ', '.join(unresolved))
    return dict(static_issues=issues, static_checks_passed=not issues,
                runtime_placement_verified=False, ready_for_boot=False, device_access=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dtb', type=Path, required=True)
    parser.add_argument('--profile', type=Path, required=True)
    args = parser.parse_args()
    data = args.dtb.read_bytes()
    profile = json.loads(args.profile.read_text())
    sha = hashlib.sha256(data).hexdigest()
    require(profile.get('board') == 'pandora' and profile.get('dtb_sha256') == sha,
            'Profile board or DTB digest mismatch')
    result = audit(profile, *ranges_from_dtb(data))
    result['dtb_sha256'] = sha
    print(json.dumps(result, indent=2))
    return 0 if result['static_checks_passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
