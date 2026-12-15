"""Exercise the setup deadline and quiet-mode snapshot output without Switch hardware."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_oc_commit_failure import VCVARS


class VideoSetupWatchdogChecks(unittest.TestCase):
    @unittest.skipUnless(VCVARS.exists(), 'MSVC host compiler is not installed')
    def test_deadline_cancellation_once_only_and_complete_snapshot(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / 'source/diag.c').read_text()
        functions = source[source.index('void diag_video_setup(int active) {'):
                           source.index('static void snapshot_thread(')]
        snapshot = source[source.index('static void snapshot_thread('):source.index('static void dump_threads(')]
        emission = snapshot[snapshot.index('  if (force_note) {'):snapshot.rindex('}')]
        harness = r'''
typedef unsigned __int64 uint64_t;
typedef unsigned __int64 size_t;
typedef struct { uint64_t video_setup_since; } DiagThread;
static DiagThread thread;
static uint64_t tick;
static int no_slot, raced;
static DiagThread *diag_self(void) { return no_slot ? (void *)0 : &thread; }
static uint64_t now_tick(void) { return tick; }
static uint64_t tick_to_ns(uint64_t value) { return value; }
#define DIAG_STALL_NS 6000000000ull
#define __ATOMIC_RELEASE 0
#define __ATOMIC_ACQUIRE 0
#define __ATOMIC_ACQ_REL 0
#define __atomic_load_n(p,o) (*(p))
#define __atomic_store_n(p,v,o) (*(p)=(v))
static int exchange(uint64_t *p, uint64_t *expected, uint64_t desired) {
    if (raced) { *p = 0; raced = 0; }
    if (*p != *expected) { *expected = *p; return 0; }
    *p = desired; return 1;
}
#define __atomic_compare_exchange_n(p,e,v,w,s,f) exchange(p,e,v)
''' + functions + r'''
static char g_dump_buf[16384];
static size_t g_dump_len, emitted;
static int calls, bad;
static void debugLogNote(const char *format, int count, const char *text) {
    size_t length = 0;
    (void)format;
    if (count > 400) bad = 1;
    while (length < (size_t)count && text[length]) {
        if (text[length] != (char)('A' + (emitted + length) % 26)) bad = 2;
        length++;
    }
    emitted += length; calls++;
}
static void debugPrintf(const char *format, const char *text) { (void)format; (void)text; bad = 3; }
static void emit_snapshot(int force_note) {
''' + emission + r'''
}
int main(void) {
    size_t i, n;
    tick = 100; diag_video_setup(1);
    if (video_setup_stalled(&thread, 99)) return 10;
    if (video_setup_stalled(&thread, tick + DIAG_STALL_NS - 1)) return 11;
    if (!video_setup_stalled(&thread, tick + DIAG_STALL_NS)) return 12;
    if (video_setup_stalled(&thread, tick + DIAG_STALL_NS + 1)) return 13;
    diag_video_setup(1); diag_video_setup(0);
    if (video_setup_stalled(&thread, tick + DIAG_STALL_NS)) return 14;
    diag_video_setup(1); raced = 1;
    if (video_setup_stalled(&thread, tick + DIAG_STALL_NS)) return 15;
    no_slot = 1; diag_video_setup(1);
    if (thread.video_setup_since) return 16;
    for (n = 0; n <= 16383; n += n < 402 ? 1 : 997) {
        for (i = 0; i < n; i++) g_dump_buf[i] = (char)('A' + i % 26);
        g_dump_buf[n] = 0; g_dump_len = n; emitted = 0; calls = 0;
        emit_snapshot(1);
        if (bad || emitted != n || calls != (int)((n + 399) / 400)) return 17;
    }
    return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='phigros-video-watchdog-') as directory:
            work = Path(directory)
            (work / 'check.c').write_text(harness)
            script = work / 'compile.cmd'
            script.write_text(f'@echo off\ncall "{VCVARS}" >nul\n'
                              'if errorlevel 1 exit /b 1\n'
                              'cl /nologo /TC /GS- /Zl check.c /Fe:check.exe '
                              '/link /nodefaultlib /entry:main /subsystem:console >compile.log 2>&1\n'
                              'exit /b %errorlevel%\n')
            result = subprocess.run(['cmd.exe', '/d', '/c', str(script)], cwd=work, capture_output=True)
            self.assertEqual(result.returncode, 0, (work / 'compile.log').read_text())
            self.assertEqual(subprocess.run([str(work / 'check.exe')], cwd=work).returncode, 0)
        # Snapshotting must still resume the guest before SD logging can take a lock.
        self.assertLess(snapshot.index('ThreadActivity_Runnable);\n  if (force_note)'),
                        snapshot.index('debugLogNote("%.*s"'))


if __name__ == '__main__':
    unittest.main()
