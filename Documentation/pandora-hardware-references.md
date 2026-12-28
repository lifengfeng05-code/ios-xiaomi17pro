# Pandora hardware references

The port uses Xiaomi 17 Pro Max source as its implementation base.
The public Xiaomi device-tree overlay supplies static Pandora facts for
comparison. It does not establish the runtime state of a particular phone.

## Public references

- [MiCode Pandora overlay](https://github.com/MiCode/kernel_devicetree/blob/667482462e15458b602a2688a94efd47a5010141/qcom/pandora-sm8850-overlay.dtso)
- [MiCode Pandora touch](https://github.com/MiCode/kernel_devicetree/blob/667482462e15458b602a2688a94efd47a5010141/qcom/pandora-sm8850-touch.dtsi)
- [MiCode Popsicle touch](https://github.com/MiCode/kernel_devicetree/blob/667482462e15458b602a2688a94efd47a5010141/qcom/popsicle-sm8850-touch.dtsi)

The inspected overlay identifies board-id 8 and Xiaomi miboard-id 3
for Pandora. Popsicle has miboard-id 1. These values are not a UEFI
memory map or a boot compatibility test.

The Pandora touch overlay describes a Synaptics TCM SPI controller
on qupv3_se19_spi, chip select 0, with a 15 MHz maximum SPI frequency.
Its interrupt and reset GPIOs are 158 and 66. Its touch coordinate
limits are 1220 by 2656. Popsicle's corresponding limits are 1200 by
2608. These are touch coordinate limits, not proof of the active
display mode. The overlay names touch_avdd_vreg and L4I as supplies.

## What still needs confirmation

| Area | Offline sources | Per-device or runtime confirmation |
| --- | --- | --- |
| UFS | SoC tree and vendor source for controller description | Actual logical units, partition layout and boot-time access |
| Modem | Vendor tree and firmware package metadata | Installed firmware version and runtime state |
| Wi-Fi | Vendor tree and stock firmware package metadata | Board variant, calibration availability and driver initialization |
| Speakers | Vendor audio configuration and stock firmware package metadata | Amplifier wiring, available calibration and playback |
| Display | Vendor panel descriptions where available | Selected panel, actual GOP mode, refresh and display initialization |
| Touch | Public overlay above | Board wiring, power sequencing and driver operation on hardware |

A phone connection is unnecessary for initial source analysis. If
runtime confirmation becomes necessary, use read-only collection with
the owner's authorization. Avoid collecting device identifiers, keys
or personal data. No target hardware has been tested by this port.

## Offline touch comparison

With a local MiCode kernel_devicetree checkout, run

```sh
python3 -B workbench/pandora_touch_audit.py /path/to/qcom/pandora-sm8850-touch.dtsi
python3 -B workbench/test_pandora_touch_audit.py
```

The audit compares the seven GPIO numbers in the Pro Max Synaptics
driver with the primary Pandora overlay. It exits with status 1 for
a mismatch and 2 for missing or unreadable input. A match does not
establish clock setup, power sequencing, controller identity, or
working touch. The driver reads coordinate limits from the controller
and has a Pro Max fallback if that read is invalid. Pandora's fallback
has not been verified, so the Pandora touch feature remains disabled.

## Offline display profile candidates

The Pandora board currently uses software dimming. The copied SM8850
display addresses remain inherited assumptions. They do not identify the
active panel or establish the firmware's display state.

For a merged or decompiled tree that contains the selected panel, run

```sh
python3 -B workbench/pandora_panel_profile.py phone.dts --panel PANEL_NODE
python3 -B workbench/test_pandora_panel_profile.py
```

The extractor requires an explicit node name, DCS control, a recognized
mode, a brightness range and an initial level. It refuses missing values.
It follows the upstream byte-width and byte-order convention and prints
a candidate only. Confirm the selected panel, byte encoding, clocks and
brightness range before changing the board profile. A touch coordinate
limit alone cannot establish the display mode or brightness settings.
The active panel was subsequently identified from a read-only device capture.
Hardware operation of the DCS backend remains untested.

## Full build status

The upstream full build still targets Pro Max (Popsicle). Its UEFI,
firmware, boot arguments and iOS 27.0 build checks are specific to that
target. Setting TARGET_BOARD=pandora currently stops the full build
before it creates build directories. The Pandora kernel board row is
available for host-side testing, but no Pandora UEFI or boot image is
produced by this pipeline.

To test the generated kernel board row, generate headers with
`tools/gen_headers.py` and run the `pandora` scenario of
`workbench/board_test.c` using the host test flags in
`workbench/run.sh`. The test checks the selected board, disabled
features, software backlight and inherited TLMM address.

## iOS target

The Pandora offline target is build 24C69 for iPhone12,1. The upstream
Pro Max full pipeline remains pinned to 24A437 and must not be used for
Pandora. The Pandora manifest check is available independently and does not
establish that the full userland build or boot succeeds.

To check a local IPSW or unpacked directory without extracting or
connecting a phone, run

```sh
python3 -B workbench/check_ios27_input.py --board pandora /path/to/input.ipsw
python3 -B workbench/test_check_ios27_input.py
```

Pandora UEFI still needs its own verified memory map, firmware inputs
and platform configuration. The full-build guard remains in place.
See [Pandora status](pandora-status.md) for the remaining work.

An offline UEFI template staging tool is available in
[uefi/README.pandora.md](../uefi/README.pandora.md). It requires explicit
local inputs and produces a review directory only. It does not build
or validate a working UEFI.


## Read-only observations from a Pandora

A connected 25098PN5AC running HyperOS 4 reported the
primary panel `qcom,mdss_dsi_q200_42_02_0a_mp_prim_dsc_cmd` in
the kernel command line. Its live FDT declares command mode, DCS
brightness control, inverted DBV, minimum 7, maximum 16383 and
initial level 916. The board retains software dimming until the
hardware backend is tested. The selected panel can differ by unit.

The FDT reports DSI0 at 0x09ac0000, its interface at 0x0998f000,
UFS at 0x01d84000, splash at 0xfc800000 with size 0x02b00000,
eight CPU IDs as listed in soc.dtsi, PSCI SMC and GICv3 at
0x17000000/0x17080000 with 0x40000 redistributor stride. These
observations agree with the corresponding inherited SoC fields.
The FDT also names Synaptics TCM SPI, two CS35L43 amplifiers at
I2C addresses 0x40 and 0x42, BQ27Z561 at 0x55, and
qcom,cnss-peach / qcom,peach-bt.

The live FDT and iomem capture remain local. They are not a complete
UEFI memory map and do not establish a safe FD, stack or payload
placement. No boot image was tested or installed. Device firmware,
calibration and runtime operation remain unverified.

To summarize an already available local DTB without exposing boot
arguments in the output, select the active panel explicitly.

```sh
python3 -B workbench/pandora_fdt_summary.py /path/to/pandora.dtb \
  --panel qcom,mdss_dsi_q200_42_02_0a_mp_prim_dsc_cmd
python3 -B workbench/test_pandora_fdt_summary.py
```


## Wi-Fi board data

The connected Pandora's Peach firmware directory contains
`bd_q200.elf` as well as other board files. Presence alone does not
prove which file Android selects. The firmware arrangement script now
includes `bd_q200.elf` when present. The optional `peach_q200=1`
argument selects it for the nw firmware path, and `nw_pk_bd=2`
selects it for the pk path. Existing defaults remain unchanged.
The Pandora Wi-Fi feature is still disabled. Confirm the selected
board data and calibration requirements before attempting radio use.
The locally collected firmware is not in this repository.

## Local UEFI container inspection

The connected device provided a readable 5 MiB UEFI container. The
upstream extractor unpacked its drivers locally without applying patches.
Against the Pro Max template, all 58 referenced binary descriptor paths
were present, their referenced files existed and their PE machine types
were AArch64. This is a structural check only. Driver behavior, GUID
compatibility, memory maps and UEFI boot remain unverified.

To check a local extracted tree, run

```sh
python3 -B uefi/check_pandora_binaries.py /path/to/extracted-drivers
python3 -B uefi/test_check_pandora_binaries.py
```

The container and extracted binaries stay local. No firmware patches
were applied and no UEFI build or phone boot was performed.

## Memory range screening

The inherited Pro Max payload candidate at 0xe0600000 with size
0x04000000 overlaps a Linux iomem resource marked reserved at
0xe0000000–0xfbffffff on the observed Pandora. Do not use that
placement on the strength of the template. The inherited FD and stack
ranges are covered by runtime System RAM and had no overlapping static
resources in this capture. This does not establish pre-boot availability.
The FDT also contains dynamic reservations whose addresses are unresolved
by static inspection.

The local checker and its usage are in `uefi/README.pandora.md`.
No replacement addresses have been established.
