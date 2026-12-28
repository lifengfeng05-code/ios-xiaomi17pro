#!/usr/bin/env python3
"""Preprocessor regression tests for Pandora payload bounds. No device access."""
import os
from pathlib import Path
import shlex
import subprocess
import unittest

HEADER = Path(__file__).resolve().parents[1] / 'arch/arm64/boot/src/conventions.h'


class PayloadGuardTests(unittest.TestCase):
    def preprocess(self, *defines):
        compiler = shlex.split(os.environ.get('CC', 'clang'))
        return subprocess.run([*compiler, '-E', '-x', 'c', '-', *('-D' + d for d in defines)],
                              input='#include "' + str(HEADER) + '"\n', text=True,
                              capture_output=True)

    def test_non_pandora_default(self):
        self.assertEqual(self.preprocess().returncode, 0)

    def test_pandora_requires_explicit_base(self):
        result = self.preprocess('PANDORA_READ_ONLY=1')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('explicit', result.stderr)

    def test_known_reserved_range_rejected(self):
        result = self.preprocess('PANDORA_READ_ONLY=1', 'PAYLOAD_BASE=0xF0000000ULL')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('trust_ui_vm_region', result.stderr)

    def test_overflow_and_empty_range_rejected(self):
        for extra in [('PAYLOAD_BASE=0xFFFFFFFFFFFFFFF0ULL',),
                      ('PAYLOAD_BASE=0x1000ULL', 'PAYLOAD_MAX_SIZE=0')]:
            result = self.preprocess('PANDORA_READ_ONLY=1', *extra)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Invalid Pandora payload extent', result.stderr)

    def test_boundary_is_exclusive(self):
        result = self.preprocess('PANDORA_READ_ONLY=1', 'PAYLOAD_BASE=0xEF800000ULL')
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
