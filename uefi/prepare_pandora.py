#!/usr/bin/env python3
"""Stage an experimental Pandora UEFI package from explicit local inputs."""
import argparse
import json
import re
import shutil
import struct
import tempfile
import uuid
from pathlib import Path
from pandora_addresses import check_memory_map, check_shim_profile, loader_environment, render_mu_patch
from staging_memory import inspect_memory
from display_preflight import inspect_display

TEMPLATE = Path(__file__).resolve().parent / "popsiclePkg"
TEXT_SUFFIXES = {".py", ".dec", ".dsc", ".fdf", ".inf", ".inc", ".c", ".h"}
GUID = str(uuid.uuid5(uuid.NAMESPACE_DNS, "ios-hyper.pandora.uefi")).upper()
FILES = {
    "MemoryMapLib.c": "Library/MemoryMapLib/MemoryMapLib.c",
    "ConfigurationMapLib.c": "Library/ConfigurationMapLib/ConfigurationMapLib.c",
    "SilentFrameBufferSerialPortLib.c":
        "Library/SilentFrameBufferSerialPortLib/SilentFrameBufferSerialPortLib.c",
}
FIELDS = ("fd_base", "fd_size", "stack_base", "stack_size", "system_memory_base",
          "framebuffer_width", "framebuffer_height", "payload_base", "payload_size",
          "loader_base", "loader_size")


def load_profile(path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    values = {}
    for key in FIELDS:
        value = raw.get(key)
        if isinstance(value, bool) or not isinstance(value, (str, int)):
            raise ValueError(f"Missing or invalid {key}")
        try:
            value = int(value, 0) if isinstance(value, str) else value
        except ValueError as error:
            raise ValueError(f"Invalid {key}") from error
        if value <= 0 or value >= 1 << 64:
            raise ValueError(f"Out-of-range {key}")
        values[key] = value
    if values["fd_size"] % 4096 or values["fd_base"] % 4096:
        raise ValueError("FD base and size must be page aligned")
    if any(values[name + suffix] % 4096 for name in ("stack", "loader") for suffix in ("_base", "_size")):
        raise ValueError("Stack and loader ranges must be page aligned")
    if values["loader_base"] % 0x10000:
        raise ValueError("Loader preferred base must be 64 KiB aligned")
    ranges = []
    for name in ("fd", "stack", "payload", "loader"):
        start = values[name + "_base"]
        end = start + values[name + "_size"]
        if end > 1 << 64:
            raise ValueError(f"{name} range overflows")
        for other, low, high in ranges:
            if start < high and low < end:
                raise ValueError(f"{name} overlaps {other}")
        ranges.append((name, start, end))
    if values["framebuffer_width"] > 16384 or values["framebuffer_height"] > 16384:
        raise ValueError("Unreasonable framebuffer dimensions")
    return values


def check_dtb(path):
    with path.open("rb") as source:
        header = source.read(40)
    if len(header) != 40:
        raise ValueError("Truncated DTB header")
    magic, total = struct.unpack(">II", header[:8])
    if magic != 0xD00DFEED or not 40 <= total <= path.stat().st_size:
        raise ValueError("Invalid DTB header or size")


def stage(inputs, output, iomem=None):
    if output.exists():
        raise ValueError("Output directory already exists")
    destination = output.resolve()
    if inputs.resolve() in destination.parents or TEMPLATE.resolve() in destination.parents:
        raise ValueError("Output must be outside the input and template directories")
    profile = load_profile(inputs / "profile.json")
    check_shim_profile(profile)
    for name in (*FILES, "UFSDxe.efi", "UFSDxe.depex", "pandora.dtb"):
        path = inputs / name
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing or empty input {name}")
    check_dtb(inputs / "pandora.dtb")
    memory_report = inspect_memory(profile, (inputs / "pandora.dtb").read_bytes(),
                                   iomem.read_bytes() if iomem is not None else None)
    if memory_report["conflicts"]:
        raise ValueError("Memory conflicts: " + "; ".join(memory_report["conflicts"]))
    display_report = inspect_display((inputs / "pandora.dtb").read_bytes(),
                                     profile["framebuffer_width"], profile["framebuffer_height"])
    if not (inputs / "binaries").is_dir():
        raise ValueError("Missing binaries directory")
    if any(path.is_symlink() for path in (inputs / "binaries").rglob("*")):
        raise ValueError("Binary inputs must not contain symbolic links")
    for name, marker in (("MemoryMapLib.c", "GetMemoryMap"),
                         ("ConfigurationMapLib.c", "GetConfigurationMap"),
                         ("SilentFrameBufferSerialPortLib.c", "SerialPortWrite")):
        if marker not in (inputs / name).read_text(encoding="utf-8"):
            raise ValueError(f"{name} does not contain {marker}")
    check_memory_map((inputs / "MemoryMapLib.c").read_text(encoding="utf-8"), profile)
    mu_patch = render_mu_patch(
        (TEMPLATE.parent / "patches/mu-silicium.patch").read_bytes().decode("utf-8"), profile)

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        root = Path(temp) / "stage"
        pkg = root / "Platforms/Xiaomi/pandoraPkg"
        shutil.copytree(TEMPLATE, pkg)
        for path in list(pkg.rglob("*")):
            if path.is_file() and path.suffix in TEXT_SUFFIXES:
                text = path.read_text(encoding="utf-8")
                text = text.replace("popsicle", "pandora").replace("POPSICLE", "PANDORA")
                path.write_text(text, encoding="utf-8", newline="\n")
        for old, new in (("popsicle.dec", "pandora.dec"), ("popsicle.dsc", "pandora.dsc"),
                         ("popsicle.fdf", "pandora.fdf")):
            (pkg / old).rename(pkg / new)

        dsc = pkg / "pandora.dsc"
        text = dsc.read_text(encoding="utf-8")
        text = text.replace("FA60399D-BE0B-4B8F-8C18-2F4B94B1EEC9", GUID)
        text = text.replace('"17 Pro Max"', '"17 Pro"').replace('"2509FPN0BC"', '"25098PN5AC"')
        replacements = {
            "PcdSystemMemoryBase": hex(profile["system_memory_base"]),
            "PcdCPUCoresStackBase": hex(profile["stack_base"]),
            "PcdCPUCorePrimaryStackSize": hex(profile["stack_size"]),
            "PcdFrameBufferWidth": str(profile["framebuffer_width"]),
            "PcdFrameBufferHeight": str(profile["framebuffer_height"]),
        }
        for key, value in replacements.items():
            text, count = re.subn(r"(?m)^(\s*[^#\n]*\." + key + r"\|)[^\s#]+",
                                  lambda match: match[1] + value, text)
            if count != 1:
                raise ValueError(f"Unexpected template field {key}")
        dsc.write_text(text, encoding="utf-8")
        for name, destination in FILES.items():
            shutil.copyfile(inputs / name, pkg / destination)
        for name in ("UFSDxe.efi", "UFSDxe.depex"):
            shutil.copyfile(inputs / name, pkg / "Binaries/UFSDxe" / name)
        inf = pkg / "Binaries/UFSDxe/UFSDxe.inf"
        inf.write_text("[Defines]" + inf.read_text(encoding="utf-8").split("[Defines]", 1)[1],
                       encoding="utf-8")
        shutil.copyfile(inputs / "pandora.dtb", pkg / "FdtBlob/pandora.dtb")
        (pkg / "FdtBlob/Source.txt").write_text("User-supplied Pandora DTB; provenance requires review.\n")
        shutil.copytree(inputs / "binaries", root / "Binaries/pandora")
        for path in [*(pkg / "Include").glob("*.inc"), pkg / "pandora.fdf"]:
            for ref in re.findall(r"Binaries/pandora/[^\s#]+\.inf", path.read_text(encoding="utf-8")):
                if not (root / ref).is_file():
                    raise ValueError(f"Missing referenced binary descriptor {ref}")
        config = root / "Resources/Configs/pandora.toml"
        config.parent.mkdir(parents=True)
        config.write_text(
            '[boot_shim]\nrequires_kernel_header = true\n\n'
            f'[uefi_fd]\nbase = {profile["fd_base"]:#x}\nsize = {profile["fd_size"]:#x}\n\n'
            '[boot_image_kernel]\nkernel_compression = "gzip"\nappend_dtb = true\n\n'
            '[boot_image]\nheader_version = 4\n', encoding="utf-8")
        (root / "profile.json").write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
        (root / "memory-preflight.json").write_text(json.dumps(memory_report, indent=2) + "\n", encoding="utf-8")
        (root / "display-preflight.json").write_text(json.dumps(display_report, indent=2) + "\n", encoding="utf-8")
        (root / "mu-silicium.pandora.patch").write_bytes(mu_patch.encode("utf-8"))
        (root / "loader.env").write_text(loader_environment(profile), encoding="utf-8", newline="\n")
        (root / "REVIEW_REQUIRED.txt").write_text(
            "Staged template only. Review all inherited settings, driver order, firmware compatibility, "
            "memory ranges and the payload placement before integration. Mu-Silicium patches and "
            "BootShim/loader settings still require separate integration. No build was run.\n",
            encoding="utf-8")
        root.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New directory, must not exist")
    parser.add_argument("--iomem", type=Path, help="Optional existing Linux iomem snapshot")
    args = parser.parse_args()
    try:
        stage(args.inputs, args.output, args.iomem)
    except (OSError, ValueError, TypeError, KeyError, struct.error, UnicodeError) as error:
        parser.exit(1, f"Pandora staging failed: {error}\n")
    print(f"Staged {args.output}. Review required before building.")


if __name__ == "__main__":
    main()
