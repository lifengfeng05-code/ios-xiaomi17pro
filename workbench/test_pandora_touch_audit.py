#!/usr/bin/env python3
"""Unit tests for the offline Pandora touch audit."""
import unittest
from pandora_touch_audit import audit

OVERLAY = """
touch_avdd_vreg { gpio = <&tlmm 117 0>; };
""" + "\n".join(
    f'pin{lane} {{ pins = "gpio{48 + lane}"; function = "qup4_se0_l{lane}"; }};'
    for lane in range(4)
) + """
synaptics_tcm@0 {
    interrupts = <158 0x2008>;
    synaptics,reset-gpio = <&tlmm 66 0>;
    synaptics,max-x = <1220>;
    synaptics,max-y = <2656>;
    spi-max-frequency = <15000000>;
    iovdd-supply = <&L4I>;
};
"""
DRIVER = """
#define PIN_INT 158
#define PIN_RESET 66
#define PIN_AVDD 117
#define PIN_MISO 48
#define PIN_MOSI 49
#define PIN_CLK 50
#define PIN_CS 51
"""


class AuditTests(unittest.TestCase):
    def test_matching_wiring(self):
        result = audit(OVERLAY, DRIVER)
        self.assertTrue(all(pin["match"] for pin in result["pin_comparisons"].values()))
        self.assertEqual(result["overlay_coordinate_limits"], [1220, 2656])

    def test_mismatch_is_reported(self):
        result = audit(OVERLAY, DRIVER.replace("PIN_RESET 66", "PIN_RESET 67"))
        self.assertFalse(result["pin_comparisons"]["PIN_RESET"]["match"])

    def test_missing_property_fails(self):
        with self.assertRaises(ValueError):
            audit(OVERLAY.replace("synaptics,max-x", "other,max-x"), DRIVER)

    def test_comments_do_not_supply_properties(self):
        with self.assertRaises(ValueError):
            audit(OVERLAY.replace("synaptics,max-x = <1220>;", "/* synaptics,max-x = <1220>; */"), DRIVER)


if __name__ == "__main__":
    unittest.main()
