# Pandora 24C69 status

The offline target is Xiaomi 17 Pro (`pandora`, 25098PN5AC) with the
iPhone12,1 24C69 system. The source base remains the Pro Max port. No complete
Pandora boot image has been produced or tested.

## Stage 1 blockers

| Area | Current evidence | Remaining work |
| --- | --- | --- |
| UEFI and BootShim | Reference package and vendor descriptor paths inspected | Establish Pandora FD, stack, payload and loader placement. Integrate and build the target UEFI and check its memory map and firmware compatibility. |
| Kernel | Pandora board row and read-only UFS configuration compile offline | Validate early boot, CPU selection, interrupts, memory and display on the target. Compilation cannot prove these work. |
| Display | DTB declares 1220 × 2656, command mode and DCS backlight | Confirm actual GOP, stride, command-mode refresh and any serial scratch space. Software dimming remains selected. |
| DSU | Local 24C69 APFS and simulated read-only extent reads verified | Adapt installation to Pandora, validate device metadata and boot-time UFS service. The upstream installer rejects the current image. |
| Userland | Local baseline and a minimal RAM bootstrap exist | Validate root switching, cryptex availability and launchd jobs for 24C69. App cryptex and the external jobs are not included in the verified baseline. |
| Versioning | Independent 24C69 manifest check is available | The upstream full pipeline still pins 24A437 and contains build-specific patches. Keep it blocked for Pandora until audited. FIPS patching is skipped. |

The old loader used a default payload address overlapping a DTB reservation.
Its PE preferred base also overlaps reserved memory. Do not use that loader
for boot. Static DTB or Linux iomem checks cannot prove UEFI runtime placement.

## Later stages

After Stage 1 is established, validate touch, GPU, battery and backlight.
Wi-Fi, audio, modem and rear display require separate target-specific driver,
firmware and calibration work. Their operation has not been verified.

No partition writes or device access are performed by the offline checks.
The intended DSU route requires a separately reviewed userdata installation.
Do not use the upstream boot or installer artifacts on Pandora.
