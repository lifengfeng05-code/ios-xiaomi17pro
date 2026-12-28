#!/usr/bin/env python3
"""Tests for explicit panel profile extraction."""
import unittest
from pandora_panel_profile import candidate

PANEL = """
/dts-v1/;
/ {
    main_panel {
        qcom,mdss-dsi-bl-pmic-control-type = "bl_ctrl_dcs";
        qcom,mdss-dsi-panel-type = "dsi_cmd_mode";
        qcom,mdss-dsi-bl-min-level = <7>;
        qcom,mdss-dsi-bl-max-level = <5460>;
        qcom,mdss-brightness-init-level = <2048>;
        qcom,mdss-dsi-bl-inverted-dbv;
    };
};
"""


class PanelTests(unittest.TestCase):
    def test_command_profile(self):
        self.assertEqual(candidate(PANEL, "main_panel"), {
            "type": "dcs", "panel-mode": "command", "min": 7, "max": 5460,
            "restore": 2048, "bytes": 2, "byte-order": "msb-first",
        })

    def test_video_single_byte(self):
        text = PANEL.replace("dsi_cmd_mode", "dsi_video_mode").replace(
            "<5460>", "<255>").replace("<2048>", "<128>")
        profile = candidate(text, "main_panel")
        self.assertEqual(profile["panel-mode"], "video")
        self.assertEqual(profile["bytes"], 1)
        self.assertNotIn("byte-order", profile)

    def test_missing_values_are_not_guessed(self):
        for key in ("qcom,mdss-dsi-bl-min-level", "qcom,mdss-brightness-init-level"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                candidate(PANEL.replace(key, "other"), "main_panel")

    def test_rejects_wrong_control_and_range(self):
        for text in (PANEL.replace("bl_ctrl_dcs", "bl_ctrl_wled"),
                     PANEL.replace("<2048>", "<6000>"),
                     PANEL.replace("<5460>", "<70000>"),
                     PANEL.replace("dsi_cmd_mode", "unknown")):
            with self.subTest(text=text), self.assertRaises(ValueError):
                candidate(text, "main_panel")

    def test_explicit_unique_selection(self):
        with self.assertRaises(ValueError):
            candidate(PANEL, "missing")
        with self.assertRaises(ValueError):
            candidate(PANEL + "/ { main_panel {}; };", "main_panel")


if __name__ == "__main__":
    unittest.main()
