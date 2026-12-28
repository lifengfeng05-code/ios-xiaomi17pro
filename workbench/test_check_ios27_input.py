#!/usr/bin/env python3
"""Tests for the pinned iOS 27 input check."""
import plistlib
import tempfile
import unittest
import zipfile
from pathlib import Path

from check_ios27_input import read_manifest, validate

GOOD = {"ProductBuildVersion": "24A437", "SupportedProductTypes": ["iPhone12,1"]}


class InputTests(unittest.TestCase):
    def test_pinned_manifest(self):
        validate(GOOD)

    def test_reject_other_build_or_product(self):
        for manifest in ({**GOOD, "ProductBuildVersion": "24C69"},
                         {**GOOD, "SupportedProductTypes": ["iPhone18,3"]}, {}):
            with self.subTest(manifest=manifest), self.assertRaises(ValueError):
                validate(manifest)

    def test_pandora_pins_24c69_without_changing_upstream_default(self):
        pandora = {**GOOD, "ProductBuildVersion": "24C69"}
        validate(pandora, "pandora")
        with self.assertRaises(ValueError):
            validate(pandora)
        with self.assertRaises(ValueError):
            validate(GOOD, "pandora")
        with self.assertRaises(ValueError):
            validate({**pandora, "SupportedProductTypes": ["iPhone18,3"]}, "pandora")

    def test_directory_and_ipsw(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = plistlib.dumps(GOOD)
            (root / "BuildManifest.plist").write_bytes(data)
            archive = root / "test.ipsw"
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr("BuildManifest.plist", data)
            self.assertEqual(read_manifest(root), GOOD)
            self.assertEqual(read_manifest(archive), GOOD)

    def test_missing_archive_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "test.ipsw"
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr("other", b"")
            with self.assertRaises(ValueError):
                read_manifest(archive)


if __name__ == "__main__":
    unittest.main()
