# Xiaomi 17 Pro (pandora) offline scaffold

This scaffold starts from the Xiaomi 17 Pro Max (popsicle) source tree
at 6e7b5896bfe7872d282bd0cfe81a6aaada495335.

The repository's board generator created the Pandora board file and
copied the SM8850 SoC description from Popsicle. The SoC description is
inherited reference data. Its applicability to Pandora has not been
verified. No previous local device configuration was used.

## Current state

- Board and SoC files exist under this directory.
- The Pandora loader profile requires explicit selection at compile time.
  Its framebuffer base is an expected value from the live FDT splash region.
  The actual UEFI GOP base remains unverified.
- No device features are enabled.
- The inherited SoC addresses and wiring must be checked before use.
- The Pro Max UEFI package, memory map and panel settings are not a
  verified Pandora UEFI port.
- No boot image has been tested.

The Pro Max and Pandora share the expected framebuffer base. The loader
therefore excludes Pandora from automatic framebuffer matching. A build
with `LOADER_FIXED_PLATFORM=platform_pandora` selects it explicitly and
refuses to continue if the GOP is absent or reports a different base.
This does not verify that the device is a Pandora.

## Offline checks

Run python3 -B tools/boards.py check and
python3 -B workbench/pandora_scaffold_check.py from the repository root.
The checks validate the source structure only. They do not establish
hardware compatibility.

The memory preflight checks declared intervals against a local DTB. Copy
`memory-profile.example.json` and record independently established `base`
and `size` values for `fd`, `payload`, and `loader_preferred` in the copy.
Unknown values must remain null. Run the checker from the repository root.

```sh
python3 -B tools/pandora_memory_preflight.py --dtb /path/to/pandora.dtb --profile /path/to/profile.json
python3 -B tools/test_pandora_memory_preflight.py
python3 -B tools/test_pandora_payload_guard.py
```

Exit status 2 indicates missing or conflicting static declarations. DTB
reservations without fixed `reg` values remain unresolved. Even a static
pass cannot establish runtime allocations or authorize a boot. The PE
preferred address can differ from the address chosen by UEFI.

An existing Linux iomem snapshot can be compared with the same profile.
The optional snapshot DTB permits comparison of memory properties even when
the complete DTB hashes differ.

```sh
python3 -B tools/pandora_iomem_compare.py --dtb /path/to/pandora.dtb --iomem /path/to/iomem.txt --profile /path/to/profile.json --snapshot-dtb /path/to/snapshot.dtb
python3 -B tools/test_pandora_iomem_compare.py
```

Linux System RAM entries can contain nested reservations. A matching DTB
layout does not prove the snapshot came from that boot, and Linux's map
cannot establish UEFI runtime placement.

A real Pandora port needs verified target-specific board data and a
matching UEFI port before any hardware test. Do not use the Popsicle
boot image on Pandora.
