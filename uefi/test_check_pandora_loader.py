#!/usr/bin/env python3
import struct
import unittest

from check_pandora_loader import check_pe


def fixture():
    data = bytearray(256)
    data[:2] = b'MZ'
    struct.pack_into('<I', data, 0x3c, 64)
    data[64:68] = b'PE\0\0'
    struct.pack_into('<HHIIIHH', data, 68, 0xaa64, 0, 0, 0, 0, 112, 0)
    struct.pack_into('<H', data, 88, 0x20b)
    struct.pack_into('<Q', data, 88 + 24, 0x10000)
    struct.pack_into('<I', data, 88 + 56, 0x2000)
    struct.pack_into('<H', data, 88 + 68, 10)
    return data


class LoaderTests(unittest.TestCase):
    def test_matching_image(self):
        result = check_pe(fixture(), 0x10000, 0x3000)
        self.assertEqual(result['image_size'], '0x2000')
        self.assertFalse(result['ready_for_boot'])

    def test_wrong_base_or_size(self):
        for base, size in ((0x20000, 0x3000), (0x10000, 0x1000)):
            with self.subTest(base=base, size=size), self.assertRaises(ValueError):
                check_pe(fixture(), base, size)

    def test_invalid_or_wrong_architecture(self):
        data = fixture()
        struct.pack_into('<H', data, 68, 0x8664)
        for sample in (b'', data, fixture()[:90]):
            with self.subTest(length=len(sample)), self.assertRaises(ValueError):
                check_pe(sample, 0x10000, 0x3000)


if __name__ == '__main__':
    unittest.main()
