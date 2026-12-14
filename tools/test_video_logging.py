"""Unity video failures remain visible with routine logging disabled."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_oc_commit_failure import VCVARS


class VideoLoggingChecks(unittest.TestCase):
    @unittest.skipUnless(VCVARS.exists(), 'MSVC host compiler is not installed')
    def test_all_android_log_entrypoints_keep_video_errors(self):
        source = (Path(__file__).resolve().parents[1] / 'source/imports.c').read_text()
        functions = source[source.index('static void nx_flag_notable('):source.index('void __assert2(')]
        harness = r'''
typedef unsigned __int64 size_t;
typedef void *va_list;
#define NULL ((void *)0)
#define va_start(ap,last) ((ap) = 0)
#define va_end(ap) ((void)(ap))
static const char *strstr(const char *s, const char *part) {
    for (; *s; s++) {
        size_t i = 0; while (part[i] && s[i] == part[i]) i++;
        if (!part[i]) return s;
    }
    return NULL;
}
static int vsnprintf(char *out, size_t n, const char *fmt, va_list ap) {
    size_t i = 0; (void)ap;
    while (fmt[i] && i + 1 < n) { out[i] = fmt[i]; i++; }
    out[i] = 0; return (int)i;
}
#define DEBUG_LOG 1
static int notes;
static int debugPrintf(char *fmt, ...) { return 0; }
static int debugLogNote(char *fmt, ...) {
    (void)fmt;
    notes++; return 0;
}
''' + functions + r'''
static void via_va(const char *fmt, ...) {
    va_list ap; va_start(ap,fmt); __android_log_vprint(6,"Unity",fmt,ap); va_end(ap);
}
int main(void) {
    __android_log_print(6,"Unity","AndroidVideoMedia: Error opening extractor");
    if (notes != 1) return 1;
    __android_log_write(6,"Unity","VideoPlayer cannot play clip");
    if (notes != 2) return 2;
    via_va("video_YUV420_convert missing pass");
    if (notes != 3) return 3;
    __android_log_print(4,"Unity","ordinary engine message");
    __android_log_write(4,"Unity","ordinary engine message");
    via_va("ordinary engine message");
    nx_flag_notable(NULL);
    return notes == 3 ? 0 : 4;
}
'''
        with tempfile.TemporaryDirectory(prefix='phigros-video-log-') as directory:
            root = Path(directory)
            (root / 'check.c').write_text(harness)
            script = root / 'compile.cmd'
            script.write_text(f'@echo off\ncall "{VCVARS}" >nul\n'
                              'if errorlevel 1 exit /b 1\n'
                              'cl /nologo /TC /GS- /Gs9999999 /Zl check.c /Fe:check.exe '
                              '/link /nodefaultlib /entry:main /subsystem:console >compile.log 2>&1\n'
                              'exit /b %errorlevel%\n')
            result = subprocess.run(['cmd.exe', '/d', '/c', str(script)], cwd=root, capture_output=True)
            self.assertEqual(result.returncode, 0, (root / 'compile.log').read_text())
            self.assertEqual(subprocess.run([str(root / 'check.exe')], cwd=root).returncode, 0)


if __name__ == '__main__':
    unittest.main()
