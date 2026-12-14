"""Assemble the real trace thunks and check their stock return/stack restoration."""
import ast
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest

BIN = Path('C:/devkitPro/devkitA64/bin')


class PreparationTraceChecks(unittest.TestCase):
    @unittest.skipUnless((BIN / 'aarch64-none-elf-as.exe').exists(), 'devkitA64 is not installed')
    def test_complete_epilogues_and_return_values_are_preserved(self):
        source = (Path(__file__).resolve().parents[1] / 'source/main.c').read_text()
        block = source[source.index('void nx_video_probe_return(void);'):
                       source.index('static void nx_install_video_preparation_trace(')]
        assembly = ''.join(ast.literal_eval(s) for s in re.findall(r'"(?:[^"\\]|\\.)*"', block))
        with tempfile.TemporaryDirectory(prefix='phigros-preparation-trace-') as directory:
            root = Path(directory)
            (root / 'trace.s').write_text(assembly)
            subprocess.run([str(BIN / 'aarch64-none-elf-as.exe'), '-o', str(root / 'trace.o'),
                            str(root / 'trace.s')], check=True, capture_output=True)
            subprocess.run([str(BIN / 'aarch64-none-elf-objcopy.exe'), '-O', 'binary', '-j', '.text',
                            str(root / 'trace.o'), str(root / 'trace.bin')], check=True, capture_output=True)
            data = (root / 'trace.bin').read_bytes()
        words = struct.unpack('<' + 'I' * (len(data) // 4), data)
        probe = (0x2a1803e0, 0x910d43ff, 0xa9464ff4, 0xa94557f6, 0xa9445ff8,
                 0xa94367fa, 0xa9426ffc, 0xa9417bfd, 0x6cc723e9, 0xd65f03c0)
        playback = (0x12000300, 0x910943ff, 0xa9454ff4, 0xa94457f6, 0xa9435ff8,
                    0xa94267fa, 0xa9416ffc, 0xa8c67bfd, 0xd65f03c0)
        self.assertEqual(len(words), 22)
        self.assertEqual(words[0], probe[0])
        self.assertEqual(words[1] & 0xfc000000, 0x94000000)  # BL logger
        self.assertEqual(words[2:11], probe[1:])
        self.assertEqual(words[11:13], (playback[0], 0xaa1303e1))  # original result, player argument
        self.assertEqual(words[13] & 0xfc000000, 0x94000000)
        self.assertEqual(words[14:], playback[1:])


if __name__ == '__main__':
    unittest.main()
