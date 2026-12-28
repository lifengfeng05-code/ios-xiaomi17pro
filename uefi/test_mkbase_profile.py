#!/usr/bin/env python3
"""Exercise profile propagation with a synthetic shim and mocked build tools."""
import json
import runpy
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from prepare_pandora import FIELDS

MKBASE = Path(__file__).resolve().parents[1] / "tools/ios-hyper/mkbase.py"


class MkbaseTests(unittest.TestCase):
    def test_profile_reaches_shim_build(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            mu = root / "mu"
            (mu / "BootShim").mkdir(parents=True)
            profile = dict.fromkeys(FIELDS, 4096)
            profile.update(fd_base=0x10000, stack_base=0x20000, payload_base=0x30000, loader_base=0x40000,
                           payload_size=0x2000)
            (root / "profile.json").write_text(json.dumps(profile))
            (root / "fd").write_bytes(b"F" * 4096)
            (root / "dtb").write_bytes(b"DTB")
            (root / "payload").write_bytes(b"XNUP" + bytes(12))
            calls = []
            kernels = []

            def build(command, **kwargs):
                calls.append(command)
                if command[0] == "make":
                    (mu / "BootShim/BootShim.bin").write_bytes(b"SHIM")
                else:
                    kernel = Path(command[command.index("--kernel") + 1]).read_bytes()
                    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
                    kernels.append((decoder.decompress(kernel), decoder.unused_data))
                    Path(command[command.index("-o") + 1]).write_bytes(b"synthetic")

            argv = [str(MKBASE), "--mu", str(mu), "--fd", str(root / "fd"),
                    "--dtb", str(root / "dtb"), "--payload", str(root / "payload"),
                    "--profile", str(root / "profile.json"), "-o", str(root / "out")]
            with patch.object(sys, "argv", argv), patch("subprocess.check_call", side_effect=build):
                runpy.run_path(str(MKBASE), run_name="__main__")
            self.assertIn("FD_BASE=0x10000", calls[0])
            self.assertIn("FD_SIZE=0x1000", calls[0])
            self.assertIn("CFLAGS=--target=aarch64-linux-gnu -DPAYLOAD_BASE=0x30000", calls[0])
            self.assertTrue(kernels[0][0].startswith(b"SHIM" + b"F" * 4096 + b"XNUP"))
            self.assertEqual(kernels[0][1], b"DTB")


if __name__ == "__main__":
    unittest.main()
