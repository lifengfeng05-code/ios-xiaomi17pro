#!/usr/bin/env python3
"""Check a built loader's PE preferred base and size against a staging profile."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from prepare_pandora import load_profile


def check_pe(data, base, capacity):
    def require(ok, message):
        if not ok:
            raise ValueError(message)

    require(len(data) >= 64 and data[:2] == b'MZ', 'Invalid DOS header')
    offset, = struct.unpack_from('<I', data, 0x3c)
    require(offset + 24 <= len(data) and data[offset:offset + 4] == b'PE\0\0', 'Invalid PE header')
    machine, _, _, _, _, optional_size, _ = struct.unpack_from('<HHIIIHH', data, offset + 4)
    opt = offset + 24
    require(machine == 0xaa64 and optional_size >= 70 and opt + optional_size <= len(data),
            'Expected AArch64 PE with a complete optional header')
    require(struct.unpack_from('<H', data, opt)[0] == 0x20b, 'Expected PE32+')
    image_base, = struct.unpack_from('<Q', data, opt + 24)
    image_size, = struct.unpack_from('<I', data, opt + 56)
    subsystem, = struct.unpack_from('<H', data, opt + 68)
    require(subsystem == 10, 'Expected EFI application')
    require(image_base == base and 0 < image_size <= capacity, 'PE base or image size differs from profile')
    return {'preferred_base': hex(image_base), 'image_size': hex(image_size),
            'sha256': hashlib.sha256(data).hexdigest(), 'runtime_placement_verified': False,
            'ready_for_boot': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', type=Path, required=True)
    parser.add_argument('--loader', type=Path, required=True)
    args = parser.parse_args()
    try:
        profile = load_profile(args.profile)
        result = check_pe(args.loader.read_bytes(), profile['loader_base'], profile['loader_size'])
    except (OSError, ValueError, struct.error) as error:
        parser.exit(1, f'Loader check failed: {error}\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
