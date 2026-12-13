"""Run the real OC caller paths with an injected backing-map failure (MSVC host)."""

from pathlib import Path
import subprocess
import tempfile
import unittest


VCVARS = Path('C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Auxiliary/Build/vcvars64.bat')


class CommitFailureChecks(unittest.TestCase):
    @unittest.skipUnless(VCVARS.exists(), 'MSVC host compiler is not installed')
    def test_failed_commit_is_not_success_and_is_not_zeroed(self):
        source = (Path(__file__).resolve().parents[1] / 'source/libc_shim.c').read_text()
        mmap = source[source.index('void *mmap_fake('):source.index('int mprotect_fake(')]
        branch = mmap[mmap.index('    if (oc_contains(addr)) {'):mmap.index('    if (g_mmap_arena_base &&')]
        protect_start = source.index('int mprotect_fake(')
        protect = source[protect_start:source.index('// madvise(MADV_DONTNEED):', protect_start)]
        harness = r'''
typedef unsigned __int64 size_t;
typedef unsigned __int64 uintptr_t;
typedef __int64 ssize_t;
typedef unsigned char uint8_t;
#define NULL ((void *)0)
#define ENOMEM 12
static int errno;
#define BIONIC_PROT_NONE 0
#define BIONIC_PROT_WRITE 2
#define TRACE_MPROT 0
static int backing, zeros, commits, held, bad_lock, released, fixed_n, g_mmap_lock, g_overcommit;
static void *g_mmap_arena_base;
static size_t g_mmap_arena_size;
static void mutexLock(int *p) { (void)p; held = 1; }
static void mutexUnlock(int *p) { (void)p; held = 0; }
static int oc_contains(void *p) { (void)p; return 1; }
static int oc_commit_locked(void *p, size_t n) { (void)p; (void)n; commits++; return backing; }
static void oc_decommit_locked(void *p, size_t n) { (void)p; (void)n; released++; }
static void oc_report_fail_unlocked(void) { if (held) bad_lock = 1; }
static void arena_decommit_range(void *p, size_t n) { (void)p; (void)n; }
static void arena_commit_range(void *p, size_t n) { (void)p; (void)n; }
static void debugPrintf(const char *s, ...) { (void)s; }
static void *record_zero(void *p, int v, size_t n) { (void)v; (void)n; zeros++; return p; }
#define memset record_zero
''' + '\nstatic void *test_map(void *addr, size_t length, int prot) {\n' + branch + r'''
return (void *)-1;
}
''' + protect + r'''
int main(void) {
    void *address = (void *)(uintptr_t)0x10000;
    backing = 0; errno = 0;
    if (test_map(address, 4096, 2) != (void *)-1 || errno != ENOMEM || zeros || held) return 10;
    if (mprotect_fake(address, 4096, 2) != -1 || errno != ENOMEM || held) return 11;
    backing = 1;
    if (test_map(address, 4096, 2) != address || zeros != 1) return 12;
    if (mprotect_fake(address, 4096, 2) != 0) return 13;
    backing = 0; commits = 0;
    if (test_map(address, 4096, 0) != address || zeros != 1 || commits) return 14;
    if (mprotect_fake(address, 4096, 0) != 0 || commits || released != 2 || bad_lock) return 15;
    return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='phigros-oc-check-') as directory:
            root = Path(directory)
            script = root / 'compile.cmd'
            script.write_text(f'@echo off\ncall "{VCVARS}" >nul\n'
                              'if errorlevel 1 exit /b 1\n'
                              'cl /nologo /W3 /TC /GS- /Zl check.c /Fe:check.exe '
                              '/link /nodefaultlib /entry:main /subsystem:console >compile.log 2>&1\n'
                              'exit /b %errorlevel%\n')
            cases = [
                ('fixed callers', harness, 0),
                ('old mmap behavior', harness.replace('if (!oc_ok) { errno = ENOMEM; return (void *)-1; }', '(void)oc_ok;'), 10),
                ('old mprotect behavior', harness.replace('if (!oc_ok) { errno = ENOMEM; return -1; }', '(void)oc_ok;'), 11),
            ]
            for label, code, expected in cases:
                with self.subTest(label=label):
                    (root / 'check.c').write_text(code)
                    result = subprocess.run(['cmd.exe', '/d', '/c', str(script)], cwd=root, capture_output=True)
                    self.assertEqual(result.returncode, 0, (root / 'compile.log').read_text() if (root / 'compile.log').exists() else result.stderr)
                    result = subprocess.run([str(root / 'check.exe')], cwd=root)
                    self.assertEqual(result.returncode, expected, 'OC commit contract regression check failed')


if __name__ == '__main__':
    unittest.main()
