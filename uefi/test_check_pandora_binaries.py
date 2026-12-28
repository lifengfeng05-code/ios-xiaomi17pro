#!/usr/bin/env python3
"""Synthetic tests for UEFI descriptor checks."""
import struct
import tempfile
import unittest
from pathlib import Path

from check_pandora_binaries import check, is_arm64_pe


def pe(machine):
    data = bytearray(134)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, 128)
    data[128:134] = b"PE\0\0" + struct.pack("<H", machine)
    return data


class BinaryTests(unittest.TestCase):
    def test_descriptors_and_machine(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "A.inf").write_text("PE32|A.efi|*\nDXE_DEPEX|A.depex|*\n")
            (root / "A.efi").write_bytes(pe(0xAA64))
            (root / "A.depex").write_bytes(b"test")
            self.assertTrue(is_arm64_pe(root / "A.efi"))
            self.assertFalse(any(check(root, ["A.inf"]).values()))
            (root / "A.efi").write_bytes(pe(0x8664))
            self.assertEqual(check(root, ["A.inf"])["invalid_pe"], ["A.efi"])

    def test_missing_and_unsafe_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "A.inf").write_text("PE32|../bad.efi|*\n")
            result = check(root, ["A.inf", "missing.inf", "../outside.inf"])
            self.assertIn("A.inf", result["invalid_descriptors"])
            self.assertIn("missing.inf", result["missing_descriptors"])
            self.assertIn("../outside.inf", result["invalid_descriptors"])


if __name__ == "__main__":
    unittest.main()
