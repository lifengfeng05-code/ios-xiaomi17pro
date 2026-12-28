#!/usr/bin/env python3
"""Check local UEFI descriptors and referenced files against the template."""
import argparse
import json
import re
import struct
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent / "popsiclePkg"


def references():
    paths = [*TEMPLATE.joinpath("Include").glob("*.inc"), TEMPLATE / "popsicle.fdf"]
    return sorted({ref for path in paths for ref in
                   re.findall(r"Binaries/popsicle/([^\s#]+\.inf)", path.read_text(encoding="utf-8"))})


def is_arm64_pe(path):
    with path.open("rb") as f:
        header = f.read(64)
        if len(header) < 64 or header[:2] != b"MZ":
            return False
        offset = struct.unpack_from("<I", header, 0x3C)[0]
        if offset > path.stat().st_size - 6:
            return False
        f.seek(offset)
        return f.read(6) == b"PE\0\0\x64\xaa"


def check(root, refs=None):
    result = {"missing_descriptors": [], "missing_files": [], "invalid_pe": [], "invalid_descriptors": []}
    refs = references() if refs is None else refs
    for ref in refs:
        relative = Path(ref)
        if relative.is_absolute() or ".." in relative.parts:
            result["invalid_descriptors"].append(ref)
            continue
        descriptor = root / relative
        if not descriptor.is_file():
            result["missing_descriptors"].append(ref)
            continue
        text = descriptor.read_text(encoding="utf-8")
        entries = re.findall(r"(?mi)^\s*(PE32|DXE_DEPEX)\|([^|\r\n]+)\|", text)
        if not any(kind.upper() == "PE32" for kind, _ in entries):
            result["invalid_descriptors"].append(ref)
        for kind, name in entries:
            if Path(name).name != name or "\\" in name or name in (".", ".."):
                result["invalid_descriptors"].append(ref)
                continue
            file = descriptor.parent / name
            if not file.is_file():
                result["missing_files"].append(str(file.relative_to(root)))
            elif kind.upper() == "PE32" and not is_arm64_pe(file):
                result["invalid_pe"].append(str(file.relative_to(root)))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("drivers", type=Path, help="Local extracted driver tree")
    args = parser.parse_args()
    try:
        result = check(args.drivers)
    except (OSError, UnicodeError) as error:
        parser.exit(2, f"Cannot inspect driver tree: {error}\n")
    print(json.dumps({"template_descriptors": len(references()), **result}, indent=2))
    return int(any(result.values()))


if __name__ == "__main__":
    raise SystemExit(main())
