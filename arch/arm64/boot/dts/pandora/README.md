# Xiaomi 17 Pro (pandora) offline scaffold

This scaffold starts from the Xiaomi 17 Pro Max (popsicle) source tree
at 6e7b5896bfe7872d282bd0cfe81a6aaada495335.

The repository's board generator created the Pandora board file and
copied the SM8850 SoC description from Popsicle. The SoC description is
inherited reference data. Its applicability to Pandora has not been
verified. No previous local device configuration was used.

## Current state

- Board and SoC files exist under this directory.
- No Pandora loader profile or device features are enabled.
- The inherited SoC addresses and wiring must be checked before use.
- The Pro Max UEFI package, memory map and panel settings are not a
  verified Pandora UEFI port.
- No phone has been contacted and no boot image has been tested.

## Offline checks

Run python3 -B tools/boards.py check and
python3 -B workbench/pandora_scaffold_check.py from the repository root.
The checks validate the source structure only. They do not establish
hardware compatibility.

A real Pandora port needs verified target-specific board data and a
matching UEFI port before any hardware test. Do not use the Popsicle
boot image on Pandora.
