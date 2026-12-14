"""Exercise the real pack location fallback and retained Unity virtual dispatch."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_oc_commit_failure import VCVARS


class VideoFileLocationChecks(unittest.TestCase):
    @unittest.skipUnless(VCVARS.exists(), 'MSVC host compiler is not installed')
    def test_pack_ranges_and_original_lookup(self):
        repo = Path(__file__).resolve().parents[1]
        pack = (repo / 'source/asset_pack.c').read_text()
        main = (repo / 'source/main.c').read_text()
        valid = pack[pack.index('static int valid_relative('):pack.index('static int normalize_asset_path(')]
        lookup = pack[pack.index('static int find_relative('):pack.index('static int find_directory_relative(')]
        fallback = main[main.index('static void *(*nx_native_string_assign)'):main.index('static void nx_install_video_file_location(')]
        harness = r'''
typedef unsigned __int64 size_t;
typedef unsigned __int64 uintptr_t;
typedef unsigned __int64 uint64_t;
#define NULL ((void *)0)
static size_t strlen(const char *s) { size_t n=0; while(s[n]) n++; return n; }
static size_t strnlen(const char *s,size_t n) { size_t i=0; while(i<n && s[i]) i++; return i; }
static int strcmp(const char *a,const char *b) { while(*a && *a==*b) {a++;b++;} return *a-*b; }
static int strncmp(const char *a,const char *b,size_t n) {
    for(size_t i=0;i<n;i++) { if(a[i]!=b[i]) return a[i]-b[i]; if(!a[i]) return 0; } return 0;
}
static const char *strrchr(const char *s,int c) { const char *p=NULL; do {if(*s==c) p=s;} while(*s++); return p; }
static int snprintf(char *out,size_t n,const char *fmt,const char *name) {
    const char *prefix="bin/Data/"; size_t i=0,j=0; (void)fmt;
    while(prefix[i]) {if(i+1<n) out[i]=prefix[i]; i++;}
    while(name[j]) {if(i+1<n) out[i]=name[j]; i++;j++;}
    if(n) out[i<n ? i : n-1]=0; return (int)i;
}
static int debugLogNote(char *s,...) { (void)s; return 0; }
static int g_pack_fd=5;
static char g_pack_path[]="sdmc:/switch/test/assets.nxpack";
static struct { uint64_t offset,size; } entries[]={{0x100000080ULL,0x9000000ULL}};
static void *g_entries=entries;
static int entry_compare_path(const char *s,size_t *index) {
    *index=0; return !strcmp(s,"bin/Data/sharedassets15.resource");
}
'''.replace('static void *g_entries=entries;', '#define g_entries entries') + valid + lookup + fallback + r'''
static int assigns,translations,stock_result;
static void *assign(void *out,const char *path,size_t length) {
    assigns++; *(const char **)out=path;
    if(length!=strlen(path)) assigns+=100;
    return out;
}
static int original(void *archive,void *id,void *out,uint64_t *offset,uint64_t *size) {
    (void)archive;(void)id; translations++;
    if(stock_result) {*(const char **)out="loose.resource";*offset=7;*size=99;}
    return stock_result;
}
static struct { char path[1040]; void *archive; } id;
static void name(const char *s) {size_t i=0; do{id.path[i]=s[i];}while(s[i++]);}
int main(void) {
    const char *path=NULL;uint64_t offset=1,size=2;
    nx_native_string_assign=assign;
    name("sharedassets15.resource");
    if(!nx_resource_file_location(&id,&path,&offset,&size) || assigns!=1 ||
       strcmp(path,g_pack_path) || offset!=0x100000080ULL || size!=0x9000000ULL) return 1;
    uintptr_t vtable[42]={0}; vtable[41]=(uintptr_t)original;
    uintptr_t *archive=vtable; id.archive=&archive;stock_result=1;
    if(!nx_resource_file_location(&id,&path,&offset,&size) || translations!=1 || assigns!=1 ||
       strcmp(path,"loose.resource") || offset!=7 || size!=99) return 2;
    stock_result=0;name("archive:/scene/sharedassets15.resource");
    if(!nx_resource_file_location(&id,&path,&offset,&size) || assigns!=2 || translations!=2) return 3;
    id.archive=NULL;
    name("sharedassets999.resource");
    if(nx_resource_file_location(&id,&path,&offset,&size)) return 4;
    name("sharedassets15.resource.bad");
    if(nx_resource_file_location(&id,&path,&offset,&size)) return 5;
    name("sharedassets.resource");
    if(nx_resource_file_location(&id,&path,&offset,&size)) return 6;
    for(size_t i=0;i<1040;i++) id.path[i]='x';
    if(nx_resource_file_location(&id,&path,&offset,&size)) return 7;
    name("sharedassets15.resource");g_pack_fd=-1;offset=11;size=22;
    if(nx_resource_file_location(&id,&path,&offset,&size) || offset!=11 || size!=22) return 8;
    g_pack_fd=5;
    if(asset_pack_file_location("../bin/Data/sharedassets15.resource",&path,&offset,&size) ||
       asset_pack_file_location("bin/Data/sharedassets15.resource",NULL,&offset,&size)) return 9;
    return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='phigros-video-location-') as directory:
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
