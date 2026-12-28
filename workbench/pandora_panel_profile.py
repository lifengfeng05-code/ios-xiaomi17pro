#!/usr/bin/env python3
"""Extract a candidate backlight profile from an explicitly selected DTS panel."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from devicetree import cells, parse_dts, strings


def candidate(text, name):
    matches = [node for node in parse_dts(text).walk() if node.name == name]
    if len(matches) != 1:
        raise ValueError("Select exactly one panel node by its full node name")
    props = matches[0].props

    def string(key):
        values = strings(props.get(key))
        if len(values) != 1:
            raise ValueError(f"Missing or ambiguous {key}")
        return values[0]

    def number(key):
        values = cells(props.get(key))
        if len(values) != 1:
            raise ValueError(f"Missing or ambiguous {key}")
        return values[0]

    if string("qcom,mdss-dsi-bl-pmic-control-type") != "bl_ctrl_dcs":
        raise ValueError("Panel does not declare DCS brightness control")
    mode = string("qcom,mdss-dsi-panel-type")
    modes = {"dsi_cmd_mode": "command", "dsi_video_mode": "video"}
    if mode not in modes:
        raise ValueError("Unknown panel mode")
    low = number("qcom,mdss-dsi-bl-min-level")
    high = number("qcom,mdss-dsi-bl-max-level")
    restore = number("qcom,mdss-brightness-init-level")
    if not 0 <= low < high <= 65535 or not low <= restore <= high:
        raise ValueError("Invalid brightness range or initial level")
    width = 1 if high <= 255 else 2
    profile = {"type": "dcs", "panel-mode": modes[mode], "min": low,
               "max": high, "restore": restore, "bytes": width}
    if width == 2:
        profile["byte-order"] = ("msb-first" if "qcom,mdss-dsi-bl-inverted-dbv" in props
                                 else "lsb-first")
    return profile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dts", type=Path, help="Merged or decompiled device tree")
    parser.add_argument("--panel", required=True, help="Exact panel node name")
    args = parser.parse_args()
    try:
        profile = candidate(args.dts.read_text(encoding="utf-8"), args.panel)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Cannot produce candidate: {error}\n")
    print(json.dumps({"panel": args.panel, "candidate": profile,
                      "hardware_verified": False,
                      "note": "Byte width and order follow the upstream DTS convention. Verify against the panel before use."},
                     indent=2))


if __name__ == "__main__":
    main()
