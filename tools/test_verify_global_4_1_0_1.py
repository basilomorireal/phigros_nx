from pathlib import Path
import struct
import tempfile
import unittest

from verify_global_4_1_0_1 import Elf, verify_file, data_address


class BinaryChecks(unittest.TestCase):
    def elf(self):
        data = bytearray(0x120)
        data[:6] = b'\x7fELF\x02\x01'
        struct.pack_into('<H', data, 18, 183)
        struct.pack_into('<Q', data, 32, 64)
        struct.pack_into('<HH', data, 54, 56, 1)
        struct.pack_into('<IIQQQQQQ', data, 64, 1, 5, 0x100, 0x4000, 0, 0x20, 0x40, 0x1000)
        struct.pack_into('<I', data, 0x110, 0xd65f03c0)
        return data

    def test_virtual_address_is_not_a_file_offset(self):
        self.assertEqual(Elf(self.elf()).word(0x4010), 0xd65f03c0)

    def test_rejects_truncation_and_wrong_architecture(self):
        wrong = self.elf()
        struct.pack_into('<H', wrong, 18, 62)
        for data in (b'', self.elf()[:80], wrong):
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                Elf(data)

    def test_zero_fill_and_cross_boundary_reads_are_not_file_data(self):
        elf = Elf(self.elf())
        for address in (0x4020, 0x401e, 0x5000):
            with self.subTest(address=address), self.assertRaises(ValueError):
                elf.word(address)

    def test_digest_rejects_modified_or_mixed_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'library.so'
            path.write_bytes(b'abc')
            verify_file(path, 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')
            path.write_bytes(b'abd')
            with self.assertRaises(ValueError):
                verify_file(path, 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')

    def test_decodes_page_relative_global_stores(self):
        self.assertEqual(data_address(0x1b7ef9c, 0xb0014848, 0xf9043113), 0x4487860)
        self.assertEqual(data_address(0x1b7e358, 0xb0014848, 0xf903f100), 0x44877e0)
        self.assertEqual(data_address(0x1bfdef8, 0xd00154f6, 0x9132c2d6), 0x469bcb0)


if __name__ == '__main__':
    unittest.main()
