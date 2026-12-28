#!/usr/bin/env python3
"""Check proposed UEFI ranges against local FDT and iomem evidence."""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workbench"))
from pandora_fdt_summary import numbers, parse
from prepare_pandora import load_profile


def reserved_ranges(data):
    nodes = parse(data)
    parent = nodes.get("/reserved-memory")
    if parent is None:
        raise ValueError("No reserved-memory node")
    address = numbers(parent.get("#address-cells", b""))
    size = numbers(parent.get("#size-cells", b""))
    if address not in ([1], [2]) or size not in ([1], [2]) or parent.get("ranges", b""):
        raise ValueError("Unsupported reserved-memory address translation")
    a, s = address[0], size[0]
    result, dynamic = [], []
    for path, props in nodes.items():
        if not path.startswith("/reserved-memory/") or path.count("/") != 2:
            continue
        if "reg" not in props:
            dynamic.append(path)
            continue
        cells = numbers(props["reg"])
        if len(cells) % (a + s):
            raise ValueError(f"Invalid reserved-memory reg at {path}")
        for i in range(0, len(cells), a + s):
            base = 0
            length = 0
            for cell in cells[i:i + a]:
                base = (base << 32) | cell
            for cell in cells[i + a:i + a + s]:
                length = (length << 32) | cell
            if length:
                result.append((path, base, length))
    offset = struct.unpack_from(">I", data, 16)[0]
    limit = struct.unpack_from(">I", data, 4)[0]
    if offset < 40 or offset % 8 or offset + 16 > limit:
        raise ValueError("Invalid FDT reservation map offset")
    while offset + 16 <= limit:
        base, length = struct.unpack_from(">QQ", data, offset)
        offset += 16
        if base == 0 and length == 0:
            break
        result.append(("FDT memreserve", base, length))
    else:
        raise ValueError("Unterminated FDT reservation map")
    return result, dynamic


def iomem_ranges(text):
    result = []
    for line in text.splitlines():
        match = re.fullmatch(r"\s*([0-9a-fA-F]+)-([0-9a-fA-F]+)\s*:\s*(.+)", line)
        if match:
            start, end = int(match[1], 16), int(match[2], 16)
            if end >= start and (start or end):
                result.append((match[3].strip(), start, end - start + 1))
    return result


def overlaps(start, size, other, length):
    return start < other + length and other < start + size


def covered(start, size, ranges):
    cursor = start
    for _, base, length in sorted(ranges, key=lambda r: r[1]):
        if base > cursor:
            break
        if base + length > cursor:
            cursor = base + length
        if cursor >= start + size:
            return True
    return False


def check(profile, dtb, iomem):
    reserved, dynamic = reserved_ranges(dtb)
    resources = iomem_ranges(iomem)
    ram = [r for r in resources if r[0] == "System RAM"]
    if not ram:
        raise ValueError("No readable System RAM ranges in iomem")
    result = {}
    for name in ("fd", "stack", "payload", "loader"):
        base, size = profile[name + "_base"], profile[name + "_size"]
        conflicts = [
            {"name": label, "base": hex(other), "size": hex(length)}
            for label, other, length in reserved + [r for r in resources if r[0] != "System RAM"]
            if overlaps(base, size, other, length)
        ]
        result[name] = {"base": hex(base), "size": hex(size),
                        "covered_by_system_ram": covered(base, size, ram), "conflicts": conflicts}
    return {"ranges": result, "unresolved_dynamic_reservations": len(dynamic),
            "boot_safety_verified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--dtb", type=Path, required=True)
    parser.add_argument("--iomem", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = check(load_profile(args.profile), args.dtb.read_bytes(), args.iomem.read_text())
    except (ValueError, OSError, struct.error) as error:
        parser.exit(2, f"Memory check failed: {error}\n")
    print(json.dumps(result, indent=2))
    return int(any(not r["covered_by_system_ram"] or r["conflicts"] for r in result["ranges"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
