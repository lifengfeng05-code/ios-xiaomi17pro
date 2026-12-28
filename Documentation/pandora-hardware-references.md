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
