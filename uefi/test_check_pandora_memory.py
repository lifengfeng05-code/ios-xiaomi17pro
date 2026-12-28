#!/usr/bin/env python3
"""Synthetic tests for the offline memory range checker."""
import struct
import unittest

from check_pandora_memory import check, covered, iomem_ranges, overlaps, reserved_ranges


def fixture():
    names, block, offsets = bytearray(), bytearray(), {}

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
    prop("#address-cells", struct.pack(">I", 2))
    prop("#size-cells", struct.pack(">I", 2))
    node("memory")
    prop("device_type", b"memory\0")
    prop("reg", struct.pack(">QQ", 0x10000, 0x50000))
    word(2)
    node("chosen")
    prop("bootargs", b"msm_drm.dsi_display0=test_panel:\0")
    word(2)
    node("soc")
    node("test_panel")
    prop("qcom,mdss-dsi-panel-type", b"dsi_cmd_mode\0")
    prop("qcom,mdss-dsi-bl-pmic-control-type", b"bl_ctrl_dcs\0")
    node("timing")
    prop("qcom,mdss-dsi-panel-width", struct.pack(">I", 1220))
    prop("qcom,mdss-dsi-panel-height", struct.pack(">I", 2656))
    word(2)
    word(2)
    word(2)
    node("reserved-memory")
    prop("#address-cells", struct.pack(">I", 2))
    prop("#size-cells", struct.pack(">I", 2))
    prop("ranges", b"")
    node("region")
    prop("reg", struct.pack(">QQ", 0x3000, 0x1000))
    word(2)
    node("splash_region")
    prop("reg", struct.pack(">QQ", 0x70000, 0x2b00000))
    word(2)
    node("dynamic")
    word(2)
    word(2)
    word(2)
    word(9)
    reserve = struct.pack(">QQQQ", 0x5000, 0x100, 0, 0)
    start = 40 + len(reserve)
    header = struct.pack(">10I", 0xD00DFEED, start + len(block) + len(names),
                         start, start + len(block), 40, 17, 16, 0, len(names), len(block))
    return header + reserve + block + names


class MemoryTests(unittest.TestCase):
    def test_reservations(self):
        ranges, dynamic = reserved_ranges(fixture())
        self.assertIn(("/reserved-memory/region", 0x3000, 0x1000), ranges)
        self.assertIn(("FDT memreserve", 0x5000, 0x100), ranges)
        self.assertEqual(dynamic, ["/reserved-memory/dynamic"])

    def test_invalid_reservation_offset(self):
        data = bytearray(fixture())
        struct.pack_into(">I", data, 16, 0)
        with self.assertRaises(ValueError):
            reserved_ranges(data)

    def test_interval_boundaries(self):
        self.assertFalse(overlaps(0x1000, 0x1000, 0x2000, 1))
        self.assertTrue(overlaps(0x1000, 0x1001, 0x2000, 1))
        ranges = iomem_ranges("1000-1fff : System RAM\n2000-2fff : System RAM")
        self.assertTrue(covered(0x1800, 0x1000, ranges))
        self.assertFalse(covered(0x1800, 0x2000, ranges))

    def test_conflicts_and_missing_ram(self):
        profile = {"fd_base": 0x1000, "fd_size": 0x1000,
                   "stack_base": 0x2000, "stack_size": 0x1000,
                   "payload_base": 0x3000, "payload_size": 0x1000,
                   "loader_base": 0x4000, "loader_size": 0x1000}
        result = check(profile, fixture(), "1000-5fff : System RAM\n2800-28ff : reserved")
        self.assertFalse(result["ranges"]["fd"]["conflicts"])
        self.assertTrue(result["ranges"]["stack"]["conflicts"])
        self.assertTrue(result["ranges"]["payload"]["conflicts"])
        self.assertFalse(result["boot_safety_verified"])
        with self.assertRaises(ValueError):
            check(profile, fixture(), "1000-1fff : reserved")


if __name__ == "__main__":
    unittest.main()
