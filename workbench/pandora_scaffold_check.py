#!/usr/bin/env python3
"""Check the Pandora scaffold without a phone or local firmware."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
board = root / "arch/arm64/boot/dts/pandora/board.dts"
soc = board.with_name("soc.dtsi")
subprocess.run([sys.executable, "-B", root/"tools/boards.py", "check"],
               cwd=root, check=True)
text = board.read_text(encoding="utf-8-sig")
if not board.is_file() or not soc.is_file():
    raise SystemExit("Missing scaffold")
if "loader {" in text or 'features = <>;' not in text:
    raise SystemExit("Scaffold unexpectedly enables hardware")
with tempfile.TemporaryDirectory() as td:
    subprocess.run([sys.executable, "-B", root/"tools/boards.py", "gen", "--out", td],
                   cwd=root, check=True)
    tables = Path(td)
    if "platform_pandora" in (tables/"platforms.h").read_text():
        raise SystemExit("Unexpected Pandora loader profile")
    if '"pandora"' not in (tables/"board_table.h").read_text():
        raise SystemExit("Pandora kernel board missing")
print(json.dumps({"board": "pandora", "source_checks": "passed",
                  "loader_enabled": False, "device_access": False,
                  "ready_for_boot": False}, indent=2))
