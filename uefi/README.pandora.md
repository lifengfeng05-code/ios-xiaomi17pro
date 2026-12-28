# Pandora UEFI staging

The Pro Max package is a structural template only. This tool prepares a
separate local directory for review. It does not run Mu-Silicium, compile
firmware, access a phone or install anything.

Supply a directory containing the following local files.

- profile.json with numeric fields fd_base, fd_size, stack_base, stack_size,
  system_memory_base, framebuffer_width, framebuffer_height, payload_base and
  payload_size, loader_base and loader_size. Numbers may be JSON integers or
  hexadecimal strings. The loader size is a planned upper bound for the PE
  image and needs comparison with the built image.
- MemoryMapLib.c and ConfigurationMapLib.c for the target platform.
- SilentFrameBufferSerialPortLib.c reviewed for the target display layout.
- pandora.dtb, UFSDxe.efi and UFSDxe.depex for the intended target.
- binaries/ containing the target UEFI binary package tree, with the
  descriptors referenced by the template.

```sh
python3 -B uefi/prepare_pandora.py --inputs /path/to/inputs --output /path/to/new-stage --iomem /path/to/iomem.txt
python3 -B uefi/test_prepare_pandora.py
```

The output directory must be new and outside the inputs. The tool checks
required files, DTB memory ranges, static reservations and referenced
binary descriptors. The optional iomem snapshot adds Linux range checks.
Conflicts stop staging. Unresolved reservations are recorded in
`memory-preflight.json` and still require review. The tool cannot establish
that any input matches the phone or prove runtime placement.
It also checks the configured dimensions against the DTB's selected
command-mode panel timings and records `display-preflight.json`. The DTB
selection does not verify the active panel, framebuffer stride or serial
scratch space. No panel commands are sent.

Review the generated platform package, driver order, binary compatibility,
memory map, display settings and payload placement. The generated TOML and
profile are staging inputs. Mu-Silicium patches, its platform registration,
BootShim and loader addresses still require integration and review. The
existing full-build guard remains active for Pandora. No UEFI image has been
built or tested on hardware by this tool.

The staged directory also contains `mu-silicium.pandora.patch` with the
profile's XNU loader address and size, and `loader.env` with matching
compiler flags for the loader, including `PANDORA_READ_ONLY=1` and
`LOADER_FIXED_PLATFORM=platform_pandora`. It sets `LOADER_BASE` to the
explicit preferred PE base.
After building the loader, compare its PE header with the profile using
`python3 -B uefi/check_pandora_loader.py --profile /path/to/profile.json --loader /path/to/loader.efi`.
This checks the preferred base and image size only.
These files are not applied automatically.
The staged MemoryMapLib must contain literal `UEFI_FD`, `UEFI_Stack` and
`XNU Payload` descriptors matching the profile. The current BootShim
instruction encoding requires a 64 KiB aligned payload base below 4 GiB.

`tools/ios-hyper/mkbase.py` accepts `--profile /path/to/profile.json`
to pass the same FD and payload addresses to the shim build. Without it,
the script retains the Pro Max defaults. A profile passing these checks
does not establish that its addresses are safe. Do not use the defaults
for Pandora. Integration with the Mu-Silicium build and board registration
is still required.

## Read-only storage build

Add the `pandora-dsu` kernel configuration fragment after `bringup` in
`KCONFIG_FRAGMENTS`. It enables `QCOM_UFS_READ_ONLY`, which rejects kernel
write requests and disables native UFS write enablement. Other configurations
retain the upstream default.

The loader is built separately. Source the staged `loader.env` before its
build to enable the Block I/O write and flush guards. These guards cover
the loader's Block I/O calls. They do not establish that firmware or every
other component is read-only. Check the resulting configuration and run
`python3 -B uefi/test_pandora_readonly.py` with a host C compiler.

Pandora is excluded from automatic framebuffer-based board selection because
its expected framebuffer base matches Pro Max. The fixed-platform build
requires a matching GOP base and stops if it is missing or different.
This check cannot distinguish two devices with the same framebuffer.

## Checking candidate memory ranges

Use a local DTB and a readable Linux iomem capture to screen a candidate
profile before staging. The checker reports static FDT reservations,
overlapping non-System-RAM resources and System RAM coverage. It also
counts unresolved dynamic FDT reservations.

```sh
python3 -B uefi/check_pandora_memory.py --profile /path/to/profile.json \
  --dtb /path/to/pandora.dtb --iomem /path/to/iomem.txt
python3 -B uefi/test_check_pandora_memory.py
```

Exit status 1 indicates a conflict or incomplete System RAM coverage.
Status 2 indicates invalid or unreadable input. Status 0 only means the
screen found no such conflict. Linux iomem is a runtime view and cannot
establish a safe pre-boot UEFI memory map. The report always leaves
`boot_safety_verified` false.
