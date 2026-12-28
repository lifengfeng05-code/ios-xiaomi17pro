#!/usr/bin/env python3
"""Check a pinned iOS 27 iPhone 11 input without extracting an IPSW."""
import argparse
import plistlib
import sys
import zipfile
from pathlib import Path

BUILD = "24A437"
PRODUCT = "iPhone12,1"
BUILDS = {"popsicle": BUILD, "pandora": "24C69"}
MAX_MANIFEST = 32 * 1024 * 1024


def validate(manifest, board="popsicle"):
    if board not in BUILDS:
        raise ValueError(f"Unknown board {board}")
    expected = BUILDS[board]
    if not isinstance(manifest, dict):
        raise ValueError("BuildManifest.plist is not a dictionary")
    build = manifest.get("ProductBuildVersion")
    products = manifest.get("SupportedProductTypes")
    if build != expected or not isinstance(products, list) or PRODUCT not in products:
        raise ValueError(f"Expected {expected} for {PRODUCT}; found build {build}, products {products}")


def read_manifest(path):
    if path.is_dir():
        path = path / "BuildManifest.plist"
    if path.suffix.lower() == ".ipsw":
        with zipfile.ZipFile(path) as archive:
            matches = [entry for entry in archive.infolist() if entry.filename == "BuildManifest.plist"]
            if len(matches) != 1 or matches[0].file_size > MAX_MANIFEST:
                raise ValueError("Missing, duplicate or oversized BuildManifest.plist")
            return plistlib.loads(archive.read(matches[0]))
    if path.stat().st_size > MAX_MANIFEST:
        raise ValueError("Oversized BuildManifest.plist")
    return plistlib.loads(path.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="IPSW, unpacked directory or BuildManifest.plist")
    parser.add_argument("--board", choices=BUILDS, default="popsicle", help="Pinned target profile")
    args = parser.parse_args()
    try:
        validate(read_manifest(args.input), args.board)
    except (OSError, ValueError, TypeError, zipfile.BadZipFile, plistlib.InvalidFileException) as error:
        print(f"iOS input check failed: {error}", file=sys.stderr)
        return 1
    print(f"iOS input matches {BUILDS[args.board]} / {PRODUCT}; build compatibility beyond the manifest is unverified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
