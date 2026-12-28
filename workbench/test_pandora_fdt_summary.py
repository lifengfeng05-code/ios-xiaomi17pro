#!/usr/bin/env python3
"""Synthetic FDT tests for the offline summary."""
import struct
import unittest

from pandora_fdt_summary import parse, summary


def fixture():
    names = bytearray()
    offsets = {}
    block = bytearray()

    def word(value):
        block.extend(struct.pack(">I", value))

    def padded(value):
        block.extend(value)
        block.extend(bytes((-len(block)) % 4))

    def node(name):
        word(1)
        padded(name.encode() + b"\0")

    def prop(name, value):
        if name not in offsets:
            offsets[name] = len(names)
            names.extend(name.encode() + b"\0")
        word(3)
        word(len(value))
        word(offsets[name])
        padded(value)

    node("")
    node("chosen")
    prop("bootargs", b"private-data\0")
    word(2)
    node("panel")
    prop("qcom,mdss-dsi-panel-type", b"dsi_cmd_mode\0")
    prop("qcom,mdss-dsi-bl-min-level", struct.pack(">I", 7))
    word(2)
    word(2)
    word(9)
    start = 56
    header = struct.pack(">10I", 0xD00DFEED, start + len(block) + len(names), start,
                         start + len(block), 40, 17, 16, 0, len(names), len(block))
    return header + bytes(16) + block + names


class FdtTests(unittest.TestCase):
    def test_summary_excludes_bootargs(self):
        result = summary(parse(fixture()), "panel")
        self.assertEqual(result["panel_properties"]["qcom,mdss-dsi-bl-min-level"], [7])
        self.assertNotIn("private-data", str(result))

    def test_bad_header(self):
        for data in (b"", bytes(40), fixture()[:-1]):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                parse(data)

    def test_missing_panel(self):
        with self.assertRaises(ValueError):
            summary(parse(fixture()), "other")


if __name__ == "__main__":
    unittest.main()
