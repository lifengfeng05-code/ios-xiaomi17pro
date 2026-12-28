#!/usr/bin/env python3
import struct
import unittest

from display_preflight import inspect_display
from test_check_pandora_memory import fixture


class DisplayTests(unittest.TestCase):
    def test_geometry_and_unverified_properties(self):
        report = inspect_display(fixture(), 1220, 2656)
        self.assertEqual(report['packed_32bpp_bytes'], 1220 * 2656 * 4)
        self.assertFalse(report['stride_verified'])
        self.assertFalse(report['active_panel_verified'])
        self.assertFalse(report['ready_for_boot'])

    def test_non_command_mode_and_missing_selection(self):
        data = fixture()
        for old, new in ((b'dsi_cmd_mode', b'dsi_vid_mode'),
                         (b'msm_drm.dsi_display0', b'msm_drm.dsi_display1')):
            with self.subTest(old=old), self.assertRaises(ValueError):
                inspect_display(data.replace(old, new), 1220, 2656)

    def test_splash_too_small(self):
        data = fixture().replace(struct.pack('>QQ', 0x70000, 0x2b00000),
                                 struct.pack('>QQ', 0x70000, 0x1000))
        with self.assertRaisesRegex(ValueError, 'exceeds splash'):
            inspect_display(data, 1220, 2656)


if __name__ == '__main__':
    unittest.main()
