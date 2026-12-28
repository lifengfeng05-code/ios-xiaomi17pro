#!/usr/bin/env python3
"""Host tests for the loader's optional read-only Block I/O policy."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

BOOT = Path(__file__).resolve().parents[1] / "arch/arm64/boot"
CC = shutil.which("clang") or shutil.which("cc")

HARNESS = r'''
#include "efi.h"
#include <stddef.h>
static int writes, flushes;
#if !PANDORA_READ_ONLY
static efi_status write_test(efi_block_io *b, uint32_t id, uint64_t lba, uint64_t size, void *buf) {
    (void)b; (void)id; (void)lba; (void)size; (void)buf; writes++; return 0;
}
static efi_status flush_test(efi_block_io *b) { (void)b; flushes++; return 0; }
#endif
_Static_assert(sizeof(efi_block_io) == 48, "Block I/O ABI");
int main(void) {
    efi_block_media media = {0};
    efi_block_io bio = {0};
    bio.media = &media;
#if !PANDORA_READ_ONLY
    bio.write_blocks = write_test;
    bio.flush_blocks = flush_test;
#endif
    efi_status w = efi_block_write(&bio, 0, 0, NULL);
    efi_status f = efi_block_flush(&bio);
#if PANDORA_READ_ONLY
    return !(w == EFI_WRITE_PROTECTED && f == EFI_WRITE_PROTECTED &&
             !efi_block_flush_supported(&bio) && writes == 0 && flushes == 0);
#else
    return !(w == 0 && f == 0 && efi_block_flush_supported(&bio) && writes == 1 && flushes == 1);
#endif
}
'''


@unittest.skipUnless(CC, "A host C compiler is required")
class ReadOnlyTests(unittest.TestCase):
    def test_policy_and_direct_access(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "test.c"
            source.write_text(HARNESS)
            for mode in (0, 1):
                with self.subTest(mode=mode):
                    exe = root / ("test" + str(mode))
                    flags = [CC, "-std=c11", "-Werror", "-I", str(BOOT), f"-DPANDORA_READ_ONLY={mode}"]
                    subprocess.run([*flags, str(source), "-o", str(exe)], check=True)
                    subprocess.run([str(exe)], check=True)
            source.write_text('#include "efi.h"\nvoid f(efi_block_io *b) { b->write_blocks = 0; }\n')
            result = subprocess.run([CC, "-std=c11", "-I", str(BOOT), "-DPANDORA_READ_ONLY=1",
                                     "-fsyntax-only", str(source)], capture_output=True)
            self.assertNotEqual(result.returncode, 0)

    def test_no_direct_block_write_calls_in_loader_sources(self):
        for source in (BOOT / "src").glob("*.c"):
            with self.subTest(source=source.name):
                text = source.read_text()
                self.assertNotIn("->write_blocks", text)
                self.assertNotIn("->flush_blocks", text)


if __name__ == "__main__":
    unittest.main()
