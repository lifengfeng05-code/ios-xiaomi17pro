"""Address consistency checks for a staged platform profile."""
import re


def check_shim_profile(profile):
    base = profile["payload_base"]
    # The upstream BootShim uses a single 16-bit MOVZ shifted by 16.
    if base % 0x10000 or base > 0xffff0000:
        raise ValueError("BootShim payload base must be 64 KiB aligned and below 4 GiB")
    if profile["payload_size"] % 4096 or profile["payload_size"] <= 4096:
        raise ValueError("Payload reservation must be page aligned and larger than one page")


def check_memory_map(text, profile):
    for label, key in (("UEFI_FD", "fd"), ("UEFI_Stack", "stack"), ("XNU Payload", "payload")):
        pattern = r'\{\s*"' + re.escape(label) + r'"\s*,\s*(0x[0-9a-fA-F]+)\s*,\s*(0x[0-9a-fA-F]+)\s*,'
        matches = re.findall(pattern, text)
        if len(matches) != 1:
            raise ValueError(f"Expected one literal {label} memory descriptor")
        base, size = (int(value, 16) for value in matches[0])
        if (base, size) != (profile[key + "_base"], profile[key + "_size"]):
            raise ValueError(f"{label} descriptor does not match profile")


def render_mu_patch(text, profile):
    for macro, value in (("XNU_PAYLOAD_BASE", profile["payload_base"]),
                         ("XNU_PAYLOAD_MAX_SIZE", profile["payload_size"])):
        pattern = r'(?m)^(\+#define\s+' + macro + r'\s+)0x[0-9a-fA-F]+ULL'
        text, count = re.subn(pattern, lambda m: m[1] + hex(value) + "ULL", text)
        if count != 1:
            raise ValueError(f"Expected one {macro} definition in Mu-Silicium patch")
    return text


def loader_environment(profile):
    return (f'export LOADER_BASE={profile["loader_base"]:#x}\n'
            f'export LOADER_CFLAGS="-DPAYLOAD_BASE={profile["payload_base"]:#x}ULL '
            f'-DPAYLOAD_MAX_SIZE={profile["payload_size"]:#x}ULL '
            f'-DPANDORA_READ_ONLY=1 -DLOADER_FIXED_PLATFORM=platform_pandora"\n')
