"""Exercise the real bounded media reader without Switch or FFmpeg dependencies."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_oc_commit_failure import VCVARS


class MediaIOChecks(unittest.TestCase):
    @unittest.skipUnless(VCVARS.exists(), 'MSVC host compiler is not installed')
    def test_resource_bounds_seeking_and_failed_reads(self):
        header = Path(__file__).resolve().parents[1] / 'source/media_io.h'
        harness = r'''
typedef __int64 int64_t;
typedef unsigned __int64 size_t;
typedef unsigned char uint8_t;
#define NULL ((void *)0)
''' + header.read_text().replace('#include <stdint.h>', '').replace('#include <stddef.h>', '') + r'''
static int calls, fail, oversize;
static int64_t last;
static int read_at(void *opaque, int64_t pos, uint8_t *dst, int n) {
    (void)opaque; calls++; last = pos;
    if (fail) return -1;
    if (oversize) return n + 1;
    for (int i=0;i<n;i++) dst[i]=(uint8_t)(pos+i);
    return n;
}
int main(void) {
    NxMediaReader r = {0, 5, 0, read_at}; uint8_t out[16];
    if (nx_media_read(&r,out,3)!=3 || r.pos!=3 || last!=0 || out[2]!=2) return 1;
    if (nx_media_read(&r,out,16)!=2 || r.pos!=5 || last!=3) return 2;
    if (nx_media_read(&r,out,1)!=0 || calls!=2) return 3;
    if (nx_media_seek(&r,-2,2)!=3 || nx_media_read(&r,out,1)!=1 || out[0]!=3) return 4;
    if (nx_media_seek(&r,-5,1)!=-1 || r.pos!=4) return 5;
    if (nx_media_seek(&r,6,0)!=-1 || r.pos!=4) return 6;
    if (nx_media_seek(&r,0x7fffffffffffffffLL,1)!=-1 || r.pos!=4) return 7;
    if (nx_media_seek(&r,(-0x7fffffffffffffffLL-1),1)!=-1 || r.pos!=4) return 8;
    fail=1; if (nx_media_read(&r,out,1)!=-1 || r.pos!=4) return 9;
    fail=0; oversize=1; if (nx_media_read(&r,out,1)!=-1 || r.pos!=4) return 10;
    if (nx_media_read(&r,out,-1)!=-1 || nx_media_seek(&r,0,7)!=-1) return 11;
    if (nx_media_seek(&r,0,0)!=0 || nx_media_seek(&r,0,2)!=5) return 12;
    r.size=0; r.pos=0; if (nx_media_read(&r,out,1)!=0) return 13;
    return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='phigros-media-io-') as directory:
            root = Path(directory)
            (root / 'check.c').write_text(harness)
            script = root / 'compile.cmd'
            script.write_text(f'@echo off\ncall "{VCVARS}" >nul\n'
                              'if errorlevel 1 exit /b 1\n'
                              'cl /nologo /TC /GS- /Zl check.c /Fe:check.exe '
                              '/link /nodefaultlib /entry:main /subsystem:console >compile.log 2>&1\n'
                              'exit /b %errorlevel%\n')
            compiled = subprocess.run(['cmd.exe', '/d', '/c', str(script)], cwd=root, capture_output=True)
            self.assertEqual(compiled.returncode, 0, (root / 'compile.log').read_text())
            result = subprocess.run([str(root / 'check.exe')], cwd=root)
            self.assertEqual(result.returncode, 0, 'Media reader bounds/seek contract failed')
