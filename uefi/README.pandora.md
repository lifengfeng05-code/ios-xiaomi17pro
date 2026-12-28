# Pandora UEFI staging

The Pro Max package is a structural template only. This tool prepares a
separate local directory for review. It does not run Mu-Silicium, compile
firmware, access a phone or install anything.

Supply a directory containing the following local files.

- profile.json with numeric fields fd_base, fd_size, stack_base, stack_size,
  system_memory_base, framebuffer_width, framebuffer_height, payload_base and
  payload_size. Numbers may be JSON integers or hexadecimal strings.
- MemoryMapLib.c and ConfigurationMapLib.c for the target platform.
- SilentFrameBufferSerialPortLib.c reviewed for the target display layout.
- pandora.dtb, UFSDxe.efi and UFSDxe.depex for the intended target.
- binaries/ containing the target UEFI binary package tree, with the
  descriptors referenced by the template.

```sh
python3 -B uefi/prepare_pandora.py --inputs /path/to/inputs --output /path/to/new-stage
python3 -B uefi/test_prepare_pandora.py
```

The output directory must be new and outside the inputs. The tool checks
required files, a basic DTB header, selected address ranges and referenced
binary descriptors. It cannot establish that any input matches the phone.

Review the generated platform package, driver order, binary compatibility,
memory map, display settings and payload placement. The generated TOML and
profile are staging inputs. Mu-Silicium patches, its platform registration,
BootShim and loader addresses still require integration and review. The
existing full-build guard remains active for Pandora. No UEFI image has been
built or tested on hardware by this tool.
