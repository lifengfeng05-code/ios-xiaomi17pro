#!/usr/bin/env python3
"""Tests for staging only. Fixtures are synthetic and cannot boot."""
import json
import re
import struct
import tempfile
import unittest
from pathlib import Path

from prepare_pandora import FIELDS, TEMPLATE, stage
from test_check_pandora_memory import fixture


class StageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.inputs = self.root / "inputs"
        self.inputs.mkdir()
        self.output = self.root / "output"
        values = dict.fromkeys(FIELDS, 4096)
        values.update(fd_base=0x10000, stack_base=0x20000, payload_base=0x30000, loader_base=0x40000,
                      framebuffer_width=1220, framebuffer_height=2656)
        (self.inputs / "profile.json").write_text(json.dumps(values))
        for name, marker in (("MemoryMapLib.c", "GetMemoryMap"),
                             ("ConfigurationMapLib.c", "GetConfigurationMap"),
                             ("SilentFrameBufferSerialPortLib.c", "SerialPortWrite"),
                             ("UFSDxe.efi", "synthetic"), ("UFSDxe.depex", "synthetic")):
            (self.inputs / name).write_text(marker)
        (self.inputs / "MemoryMapLib.c").write_text(
            'GetMemoryMap\n{"UEFI_FD", 0x10000, 0x1000,\n'
            '{"UEFI_Stack", 0x20000, 0x1000,\n'
            '{"XNU Payload", 0x30000, 0x2000,\n')
        values["payload_size"] = 0x2000
        (self.inputs / "profile.json").write_text(json.dumps(values))
        (self.inputs / "pandora.dtb").write_bytes(fixture())
        binary_root = self.inputs / "binaries"
        binary_root.mkdir()
        for path in (TEMPLATE / "Include").glob("*.inc"):
            for ref in re.findall(r"Binaries/popsicle/([^\s#]+\.inf)", path.read_text(encoding="utf-8")):
                dest = binary_root / ref
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text("synthetic")

    def test_staging_rewrites_template_and_uses_supplied_maps(self):
        stage(self.inputs, self.output)
        pkg = self.output / "Platforms/Xiaomi/pandoraPkg"
        self.assertEqual((pkg / "Library/MemoryMapLib/MemoryMapLib.c").read_text(),
                         (self.inputs / "MemoryMapLib.c").read_text())
        dsc = (pkg / "pandora.dsc").read_text()
        self.assertIn('"17 Pro"', dsc)
        self.assertIn("PcdFrameBufferWidth|1220", dsc)
        self.assertNotIn("popsiclePkg", dsc)
        self.assertTrue((self.output / "Resources/Configs/pandora.toml").is_file())
        self.assertTrue((self.output / "REVIEW_REQUIRED.txt").is_file())
        patch = (self.output / "mu-silicium.pandora.patch").read_bytes().decode()
        self.assertRegex(patch, r"#define XNU_PAYLOAD_BASE\s+0x30000ULL")
        self.assertRegex(patch, r"#define XNU_PAYLOAD_MAX_SIZE\s+0x2000ULL")
        self.assertIn("-DPAYLOAD_BASE=0x30000ULL", (self.output / "loader.env").read_text())
        self.assertIn("LOADER_BASE=0x40000", (self.output / "loader.env").read_text())
        report = json.loads((self.output / "memory-preflight.json").read_text())
        self.assertFalse(report["ready_for_boot"])
        self.assertTrue(report["unresolved_dtb_reservations"])
        display = json.loads((self.output / "display-preflight.json").read_text())
        self.assertEqual(display["mode"], "dsi_cmd_mode")
        self.assertFalse(display["stride_verified"])

    def test_display_geometry_mismatch_rejected(self):
        path = self.inputs / "profile.json"
        profile = json.loads(path.read_text())
        profile["framebuffer_width"] = 1200
        path.write_text(json.dumps(profile))
        with self.assertRaisesRegex(ValueError, "dimensions differ"):
            stage(self.inputs, self.output)
        self.assertFalse(self.output.exists())

    def test_dtb_reserved_region_rejected(self):
        data = bytearray(fixture())
        old = struct.pack(">QQ", 0x3000, 0x1000)
        index = data.index(old)
        data[index:index + 16] = struct.pack(">QQ", 0x30000, 0x1000)
        (self.inputs / "pandora.dtb").write_bytes(data)
        with self.assertRaisesRegex(ValueError, "Memory conflicts"):
            stage(self.inputs, self.output)
        self.assertFalse(self.output.exists())

    def test_iomem_conflict_rejected(self):
        iomem = self.root / "iomem.txt"
        iomem.write_text("10000-5ffff : System RAM\n  30000-30fff : reserved\n")
        with self.assertRaisesRegex(ValueError, "Linux reserved"):
            stage(self.inputs, self.output, iomem)
        self.assertFalse(self.output.exists())

    def test_missing_input_leaves_no_output(self):
        (self.inputs / "MemoryMapLib.c").unlink()
        with self.assertRaises(ValueError):
            stage(self.inputs, self.output)
        self.assertFalse(self.output.exists())

    def test_invalid_dtb_and_existing_output(self):
        (self.inputs / "pandora.dtb").write_bytes(b"invalid")
        with self.assertRaises(ValueError):
            stage(self.inputs, self.output)
        self.output.mkdir()
        with self.assertRaises(ValueError):
            stage(self.inputs, self.output)

    def test_overlapping_ranges_are_rejected(self):
        path = self.inputs / "profile.json"
        profile = json.loads(path.read_text())
        profile["payload_base"] = profile["fd_base"]
        path.write_text(json.dumps(profile))
        with self.assertRaises(ValueError):
            stage(self.inputs, self.output)
        self.assertFalse(self.output.exists())

    def test_output_inside_inputs_is_rejected(self):
        with self.assertRaises(ValueError):
            stage(self.inputs, self.inputs / "output")

    def test_inconsistent_memory_map_is_rejected(self):
        (self.inputs / "MemoryMapLib.c").write_text("GetMemoryMap")
        with self.assertRaises(ValueError):
            stage(self.inputs, self.output)
        self.assertFalse(self.output.exists())

    def test_unrepresentable_shim_address_is_rejected(self):
        path = self.inputs / "profile.json"
        profile = json.loads(path.read_text())
        profile["payload_base"] = 0x31000
        path.write_text(json.dumps(profile))
        with self.assertRaises(ValueError):
            stage(self.inputs, self.output)
        self.assertFalse(self.output.exists())

    def test_missing_descriptor_leaves_no_output(self):
        for path in (self.inputs / "binaries").rglob("*.inf"):
            path.unlink()
        with self.assertRaises(ValueError):
            stage(self.inputs, self.output)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
