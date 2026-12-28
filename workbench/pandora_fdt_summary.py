#!/usr/bin/env python3
"""Summarize selected hardware fields from a local DTB. Never outputs boot arguments."""
import argparse
import json
import struct
from pathlib import Path


def parse(data):
    if len(data) < 40:
        raise ValueError("Truncated FDT header")
    magic, total, off, strings_off, _, _, _, _, strings_size, size = struct.unpack_from(">10I", data)
    if magic != 0xD00DFEED or total > len(data) or off + size > total or strings_off + strings_size > total:
        raise ValueError("Invalid FDT bounds")
    block = data[off:off + size]
    strings = data[strings_off:strings_off + strings_size]
    nodes, stack, pos = {}, [], 0

    def word():
        nonlocal pos
        if pos + 4 > len(block):
            raise ValueError("Truncated FDT structure")
        value = struct.unpack_from(">I", block, pos)[0]
        pos += 4
        return value

    while pos < len(block):
        token = word()
        if token == 1:
            end = block.find(b"\0", pos)
            if end < 0:
                raise ValueError("Unterminated node name")
            name = block[pos:end].decode("ascii")
            pos = (end + 4) & ~3
            path = "/" + "/".join([*stack, name]).strip("/")
            if path in nodes:
                raise ValueError("Duplicate node")
            nodes[path] = {}
            stack.append(name)
        elif token == 2:
            if not stack:
                raise ValueError("Unbalanced FDT")
            stack.pop()
        elif token == 3:
            if not stack:
                raise ValueError("Property outside node")
            length, name_offset = word(), word()
            end = strings.find(b"\0", name_offset)
            if end < 0 or pos + length > len(block):
                raise ValueError("Invalid FDT property")
            name = strings[name_offset:end].decode("ascii")
            path = "/" + "/".join(stack).strip("/")
            nodes[path][name] = block[pos:pos + length]
            pos = (pos + length + 3) & ~3
        elif token == 4:
            continue
        elif token == 9:
            if stack:
                raise ValueError("Unclosed FDT nodes")
            return nodes
        else:
            raise ValueError(f"Unknown FDT token {token}")
    raise ValueError("Missing FDT end token")


def numbers(value):
    if len(value) % 4:
        raise ValueError("Invalid cell length")
    return list(struct.unpack(">" + "I" * (len(value) // 4), value))


def strings(value):
    return [part.decode("ascii", errors="replace") for part in value.rstrip(b"\0").split(b"\0") if part]


def summary(nodes, panel):
    selected = [props for path, props in nodes.items() if path.rsplit("/", 1)[-1] == panel]
    if len(selected) != 1:
        raise ValueError("Panel node must be unique")
    props = selected[0]
    result = {"panel": panel, "panel_properties": {}}
    for key in ("qcom,mdss-dsi-panel-type", "qcom,mdss-dsi-bl-pmic-control-type"):
        if key in props:
            result["panel_properties"][key] = strings(props[key])
    for key in ("qcom,mdss-dsi-bl-min-level", "qcom,mdss-dsi-bl-max-level",
                "qcom,mdss-brightness-init-level"):
        if key in props:
            result["panel_properties"][key] = numbers(props[key])
    result["panel_properties"]["inverted_dbv"] = "qcom,mdss-dsi-bl-inverted-dbv" in props
    result["cpu_reg_cells"] = [numbers(p["reg"]) for path, p in nodes.items()
                               if path.startswith("/cpus/cpu@") and "reg" in p]
    result["psci_method"] = [strings(p["method"]) for path, p in nodes.items()
                             if path.endswith("/psci") and "method" in p]
    result["controllers"] = {}
    result["peripherals"] = []
    allowed = {"cirrus,cs35l43", "ti,bq27z561_master", "qcom,cnss-peach",
               "qcom,peach-bt", "synaptics,tcm-spi"}
    for path, p in nodes.items():
        name = path.rsplit("/", 1)[-1]
        compatible = set(strings(p.get("compatible", b"")))
        for device in sorted(compatible & allowed):
            result["peripherals"].append({"compatible": device, "node": name,
                                           "reg_cells": numbers(p.get("reg", b""))})
        if "arm,gic-v3" in compatible:
            result["gic"] = {"reg_cells": numbers(p.get("reg", b"")),
                             "stride_cells": numbers(p.get("redistributor-stride", b""))}
        if name.startswith(("ufshc@", "qcom,mdss_dsi_ctrl0@")):
            result["controllers"][name] = {"reg_names": strings(p.get("reg-names", b"")),
                                             "reg_cells": numbers(p.get("reg", b""))}
        if name.startswith("splash_region") and "reg" in p:
            result["splash_reg_cells"] = numbers(p["reg"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dtb", type=Path)
    parser.add_argument("--panel", required=True, help="Exact active panel node name")
    args = parser.parse_args()
    try:
        result = summary(parse(args.dtb.read_bytes()), args.panel)
    except (OSError, ValueError, UnicodeError, struct.error) as error:
        parser.exit(1, f"FDT summary failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
