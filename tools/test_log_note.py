"""Important log messages must not change the routine-logging switch."""

from pathlib import Path
import subprocess
import tempfile
import unittest

from test_oc_commit_failure import VCVARS


class NoteChecks(unittest.TestCase):
    @unittest.skipUnless(VCVARS.exists(), 'MSVC host compiler is not installed')
    def test_note_writes_without_temporarily_enabling_routine_logging(self):
        source = (Path(__file__).resolve().parents[1] / 'source/util.c').read_text()
        note = source[source.index('int debugLogNote('):source.index('int debugPrintf(')]
        harness = r'''
typedef unsigned __int64 size_t;
typedef void *va_list;
#define va_start(ap, last) ((ap) = 0)
#define va_end(ap) ((void)(ap))
#define O_WRONLY 1
#define O_CREAT 2
#define O_APPEND 4
#define LOG_NAME "unused"
static int g_log_on, expected, flag_changed, held, lock_error;
static int g_log_lock, g_log_fd = -1, g_log_used, written, verbose;
static int format_result = 8;
static char g_log_buf[8192];
static void mutexLock(int *p) { (void)p; held = 1; }
static void mutexUnlock(int *p) { (void)p; held = 0; }
static int open(const char *s, int f, ...) { (void)s; (void)f; return 7; }
static void log_flush_locked(void) {
    if (!held) lock_error = 1;
    written += g_log_used; g_log_used = 0;
}
static void *copy_bytes(void *d, const void *s, size_t n) {
    for (size_t i = 0; i < n; i++) ((char *)d)[i] = ((const char *)s)[i];
    return d;
}
#define memcpy copy_bytes
static int vsnprintf(char *s, size_t n, const char *f, va_list ap) {
    (void)f; (void)ap;
    if (g_log_on != expected) flag_changed = 1;
    for (size_t i = 0; i + 1 < n; i++) s[i] = 'x';
    s[n-1] = 0;
    return format_result;
}
static int debugPrintf(char *s, ...) { (void)s; verbose++; return 0; }
static void debugLogFlush(void) { mutexLock(&g_log_lock); log_flush_locked(); mutexUnlock(&g_log_lock); }
''' + note + r'''
int main(void) {
    if (debugLogNote("note") != 8 || flag_changed || g_log_on || verbose || written != 8) return 10;
    expected = g_log_on = 1; written = 0;
    if (debugLogNote("forced") != 8 || flag_changed || g_log_on != 1 || written != 8) return 11;
    format_result = 1000; written = 0;
    if (debugLogNote("long") != 1000 || written != 511) return 12;
    format_result = -1; written = 0;
    if (debugLogNote("bad") != -1 || written || lock_error || held) return 13;
    return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='phigros-note-check-') as directory:
            root = Path(directory)
            (root / 'check.c').write_text(harness)
            script = root / 'compile.cmd'
            script.write_text(f'@echo off\ncall "{VCVARS}" >nul\n'
                              'if errorlevel 1 exit /b 1\n'
                              'cl /nologo /TC /GS- /Zl check.c /Fe:check.exe '
                              '/link /nodefaultlib /entry:main /subsystem:console >compile.log 2>&1\n'
                              'exit /b %errorlevel%\n')
            result = subprocess.run(['cmd.exe', '/d', '/c', str(script)], cwd=root, capture_output=True)
            self.assertEqual(result.returncode, 0, (root / 'compile.log').read_text() if (root / 'compile.log').exists() else result.stderr)
            result = subprocess.run([str(root / 'check.exe')], cwd=root)
            self.assertEqual(result.returncode, 0, 'Important-note logging contract failed')


if __name__ == '__main__':
    unittest.main()
