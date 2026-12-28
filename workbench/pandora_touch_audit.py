#!/usr/bin/env python3
"""Compare static Pandora touch wiring with the Pro Max driver. No device access."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def uncomment(text):
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)


def block(text, name):
    match = re.search(r"(?<![\w-])" + re.escape(name) + r"\s*\{", text)
    if not match:
        raise ValueError(f"Missing node {name}")
    start = match.end()
    depth = 1
    for index in range(start, len(text)):
        depth += (text[index] == "{") - (text[index] == "}")
        if depth == 0:
            return text[start:index]
    raise ValueError(f"Unclosed node {name}")


def property_match(text, pattern):
    match = re.search(pattern, text)
    if not match:
        raise ValueError(f"Missing property matching {pattern}")
    return match.group(1)


def audit(overlay, driver):
    tree = uncomment(overlay)
    source = uncomment(driver)
    touch = block(tree, "synaptics_tcm@0")
    avdd = block(tree, "touch_avdd_vreg")
    number = lambda text, pattern: int(property_match(text, pattern), 0)
    facts = {
        "PIN_INT": number(touch, r"interrupts\s*=\s*<(\d+)\s"),
        "PIN_RESET": number(touch, r"synaptics,reset-gpio\s*=\s*<&tlmm\s+(\d+)\s"),
        "PIN_AVDD": number(avdd, r"gpio\s*=\s*<&tlmm\s+(\d+)\s"),
    }
    for lane, pin in enumerate(("PIN_MISO", "PIN_MOSI", "PIN_CLK", "PIN_CS")):
        facts[pin] = number(tree, r'pins\s*=\s*"gpio(\d+)"\s*;\s*function\s*=\s*"qup4_se0_l' + str(lane) + r'"')
    comparisons = {}
    for pin, expected in facts.items():
        actual = number(source, r"#define\s+" + pin + r"\s+(\d+)")
        comparisons[pin] = {"overlay": expected, "driver": actual, "match": actual == expected}
    return {
        "pin_comparisons": comparisons,
        "overlay_coordinate_limits": [
            number(touch, r"synaptics,max-x\s*=\s*<(\d+)>"),
            number(touch, r"synaptics,max-y\s*=\s*<(\d+)>"),
        ],
        "overlay_spi_max_hz": number(touch, r"spi-max-frequency\s*=\s*<(\d+)>"),
        "overlay_io_supply": property_match(touch, r"iovdd-supply\s*=\s*<&([\w]+)>"),
        "limits": "Static pin comparison only. Clocks, power sequencing, runtime coordinates and hardware operation remain unverified.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("overlay", type=Path, help="MiCode pandora-sm8850-touch.dtsi")
    args = parser.parse_args()
    try:
        result = audit(args.overlay.read_text(encoding="utf-8"),
                       (ROOT / "drivers/board/synaptics.c").read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        parser.exit(2, f"Audit failed: {error}\n")
    print(json.dumps(result, indent=2))
    return 0 if all(item["match"] for item in result["pin_comparisons"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
