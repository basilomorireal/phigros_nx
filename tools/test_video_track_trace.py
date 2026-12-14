"""Check native audio-track forwarding and the assembled hook arguments/tails."""
import ast
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest

from test_oc_commit_failure import VCVARS
from test_video_preparation_trace import BIN

SOURCE = Path(__file__).resolve().parents[1] / 'source/main.c'


class TrackTraceChecks(unittest.TestCase):
    @unittest.skipUnless(VCVARS.exists(), 'MSVC host compiler is not installed')
    def test_original_arguments_order_and_vtable_reload(self):
        source = SOURCE.read_text()
        functions = source[source.index('static void nx_video_trace_track_count('):
                           source.index('uintptr_t nx_video_track_count_tail,')]
        functions = functions.replace('__attribute__((used, noinline))', '')
        harness = r'''
typedef unsigned __int64 uintptr_t;
typedef unsigned int uint32_t;
static void debugLogNote(const char *s, ...) { (void)s; }
''' + functions + r'''
static uintptr_t table[38], next_table[38];
static uintptr_t *object = table;
static uintptr_t info[13];
static int step, bad;
static void count(void *p, unsigned n) {
    if (p != &object || n != 1 || step++ != 0) bad = 1;
}
static void channels(void *p, unsigned track, unsigned n) {
    if (p != &object || track != 7 || n != 2 || step++ != 1) bad = 2;
    object = next_table;
}
static void rate(void *p, unsigned track, unsigned n) {
    if (p != &object || track != 7 || n != 44100 || step++ != 2) bad = 3;
}
static void layout(void *p, unsigned track, const void *value) {
    if (p != &object || track != 7 || value != (char *)info + 64 || step++ != 3) bad = 4;
}
int main(void) {
    table[248 / 8] = (uintptr_t)channels;
    next_table[264 / 8] = (uintptr_t)rate;
    next_table[296 / 8] = (uintptr_t)layout;
    *(uint32_t *)((char *)info + 56) = 2;
    *(uint32_t *)((char *)info + 60) = 44100;
    nx_video_trace_track_count(&object, 1, (uintptr_t)count);
    nx_video_trace_track_info(&object, 7, (char *)info);
    if (bad) return bad;
    return step == 4 && *(uint32_t *)((char *)info + 56) == 2 &&
           *(uint32_t *)((char *)info + 60) == 44100 ? 0 : 5;
}
'''
        with tempfile.TemporaryDirectory(prefix='phigros-track-trace-') as directory:
            root = Path(directory)
            (root / 'check.c').write_text(harness)
            script = root / 'compile.cmd'
            script.write_text(f'@echo off\ncall "{VCVARS}" >nul\n'
                              'if errorlevel 1 exit /b 1\n'
                              'cl /nologo /TC /GS- /Zl check.c /Fe:check.exe '
                              '/link /nodefaultlib /entry:main /subsystem:console >compile.log 2>&1\n'
                              'exit /b %errorlevel%\n')
            result = subprocess.run(['cmd.exe', '/d', '/c', str(script)], cwd=root, capture_output=True)
            self.assertEqual(result.returncode, 0, (root / 'compile.log').read_text())
            self.assertEqual(subprocess.run([str(root / 'check.exe')], cwd=root).returncode, 0)

    @unittest.skipUnless((BIN / 'aarch64-none-elf-as.exe').exists(), 'devkitA64 is not installed')
    def test_thunks_replay_native_state_and_forward_arguments(self):
        source = SOURCE.read_text()
        block = source[source.index('void nx_video_track_count(void);'):
                       source.index('static void nx_install_video_track_trace(')]
        assembly = ''.join(ast.literal_eval(s) for s in re.findall(r'"(?:[^"\\]|\\.)*"', block))
        with tempfile.TemporaryDirectory(prefix='phigros-track-asm-') as directory:
            root = Path(directory)
            (root / 'trace.s').write_text(assembly)
            subprocess.run([str(BIN / 'aarch64-none-elf-as.exe'), '-o', str(root / 'trace.o'),
                            str(root / 'trace.s')], check=True, capture_output=True)
            subprocess.run([str(BIN / 'aarch64-none-elf-objcopy.exe'), '-O', 'binary', '-j', '.text',
                            str(root / 'trace.o'), str(root / 'trace.bin')], check=True, capture_output=True)
            data = (root / 'trace.bin').read_bytes()
        words = struct.unpack('<' + 'I' * (len(data) // 4), data)
        self.assertEqual(len(words), 22)
        self.assertEqual(words[:7], (0xaa1303f7, 0xf8420ee8, 0xb9407bf8, 0xf9407508,
                                     0xaa1703e0, 0x2a1803e1, 0xaa0803e2))
        self.assertEqual(words[11:18], (0xf94037e8, 0xf94002e9, 0x92403f0a, 0xaa1703e0,
                                        0x9b1c215d, 0x2a1803e1, 0xaa1d03e2))
        for start in (0, 11):
            self.assertEqual(words[start + 7] & 0xfc000000, 0x94000000)
            self.assertEqual(words[start + 8] & 0x9f00001f, 0x90000011)
            self.assertEqual(words[start + 9] & 0xffc003ff, 0xf9400231)
            self.assertEqual(words[start + 10], 0xd61f0220)
        self.assertIn('PHI_VIDEO_TRACK_COUNT + 28', source)
        self.assertIn('PHI_VIDEO_TRACK_INFO + 84', source)


if __name__ == '__main__':
    unittest.main()
