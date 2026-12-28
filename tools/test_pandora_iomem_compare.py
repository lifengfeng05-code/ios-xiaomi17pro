#!/usr/bin/env python3
import unittest
from pandora_iomem_compare import covered_bytes, parse_iomem


class IomemTests(unittest.TestCase):
    def test_inclusive_and_nested_ranges(self):
        rows = parse_iomem('1000-1fff : System RAM\n  1800-18ff : reserved\n')
        self.assertEqual(rows[0], (0, 'System RAM', 0x1000, 0x1000))
        self.assertEqual(rows[1], (2, 'reserved', 0x1800, 0x100))

    def test_coverage_does_not_double_count(self):
        self.assertEqual(covered_bytes(10, 20, [(0, 15), (12, 8), (25, 10)]), 15)
        self.assertEqual(covered_bytes(10, 20, [(0, 10), (30, 5)]), 0)

    def test_redacted_and_invalid_ranges_rejected(self):
        for sample in ('00000000-00000000 : System RAM', '2000-1000 : System RAM', ''):
            with self.subTest(sample=sample), self.assertRaises(ValueError):
                parse_iomem(sample)


if __name__ == '__main__':
    unittest.main()
