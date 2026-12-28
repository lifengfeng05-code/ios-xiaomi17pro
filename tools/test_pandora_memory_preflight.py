#!/usr/bin/env python3
import unittest
from pandora_memory_preflight import audit, overlaps, ranges_from_dtb


class MemoryPreflightTests(unittest.TestCase):
    def test_intervals_are_half_open(self):
        self.assertFalse(overlaps(0, 16, 16, 4))
        self.assertTrue(overlaps(0, 17, 16, 4))

    def test_missing_and_invalid_regions_block(self):
        result = audit({'fd': None, 'payload': {'base': -1, 'size': 4}}, [('ram', 0, 256)], [], [])
        self.assertFalse(result['static_checks_passed'])
        self.assertIn('fd: missing', result['static_issues'])
        self.assertIn('payload: invalid interval', result['static_issues'])

    def test_reserved_and_mutual_overlaps_block(self):
        profile = {'fd': {'base': 10, 'size': 20}, 'payload': {'base': 20, 'size': 20},
                   'loader_preferred': {'base': 60, 'size': 10}}
        result = audit(profile, [('ram', 0, 100)], [('reserved', 35, 10)], [])
        self.assertIn('payload: overlaps reserved', result['static_issues'])
        self.assertIn('fd: overlaps payload', result['static_issues'])

    def test_static_pass_never_authorizes_boot(self):
        profile = {name: {'base': pos, 'size': 4} for name, pos in
                   [('fd', 10), ('payload', 20), ('loader_preferred', 30)]}
        result = audit(profile, [('ram', 0, 100)], [], [])
        self.assertTrue(result['static_checks_passed'])
        self.assertFalse(result['ready_for_boot'])
        self.assertFalse(result['runtime_placement_verified'])

    def test_dynamic_reservations_and_bad_dtb_block(self):
        result = audit({}, [('ram', 0, 100)], [], ['dynamic'])
        self.assertTrue(any('dynamic' in issue for issue in result['static_issues']))
        with self.assertRaises(ValueError):
            ranges_from_dtb(b'')


if __name__ == '__main__':
    unittest.main()
