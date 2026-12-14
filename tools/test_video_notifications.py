"""Frame notifications must be deferred and release references on every exit."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_oc_commit_failure import VCVARS


class VideoNotificationChecks(unittest.TestCase):
    @unittest.skipUnless(VCVARS.exists(), 'MSVC host compiler is not installed')
    def test_deferred_delivery_cancel_and_queue_failure(self):
        source = (Path(__file__).resolve().parents[1] / 'source/jni_fake.c').read_text()
        start = source.index('typedef struct { void *listener, *texture; } VideoNotification;')
        source = source[start:source.index('/* Message.sendToTarget()', start)]
        harness = r'''
typedef unsigned __int64 uint64_t; typedef unsigned __int64 size_t;
#define NULL ((void *)0)
static uint64_t storage[4];static void *queued,*fake_env;
static int refs=1,live,accept=1,allocation_fail,released,array_fail,called,arrays,decoder_side=1,bad;
static void *malloc(size_t n){(void)n;if(allocation_fail||live)return NULL;live=1;return storage;}
static void free(void*p){if(p!=storage||!live)bad=1;live=0;}
static void nx_video_java_retain(void*p){(void)p;refs++;}
static void nx_video_java_release(void*p){(void)p;refs--;}
static int nx_video_java_int(void*p,const char*n,uint64_t*v){(void)p;(void)n;*v=released;return 1;}
static int proxy_ptr_of(void*p){return p!=NULL;}
static int debugLogNote(char*s,...){(void)s;return 0;}
static void *j_NewObjectArray(void*e,int n,void*c,void*t){(void)e;(void)n;(void)c;(void)t;if(array_fail)return NULL;arrays++;return (void*)3;}
static void *intern_class(const char*n){(void)n;return (void*)4;}
static void *get_id(const char*c,const char*n,const char*s){(void)c;(void)n;(void)s;return (void*)5;}
static void proxy_invoke(void*l,void*c,void*m,void*a){(void)l;(void)c;(void)m;(void)a;if(decoder_side)bad=1;called++;}
static void delete_local(void*a){(void)a;arrays--;}
'''
        harness += source + r'''
static int runq_post(void *p,int kind){if(kind!=2)bad=1;if(accept)queued=p;return accept;}
int main(void){
 jni_video_frame_available((void*)1,(void*)2);
 if(called||refs!=2||live!=1||!queued)return 1;
 decoder_side=0;deliver_video_frame(queued);queued=NULL;
 if(called!=1||refs!=1||live||arrays||bad)return 2;
 accept=0;decoder_side=1;jni_video_frame_available((void*)1,(void*)2);
 if(refs!=1||live||queued||called!=1)return 3;
 accept=1;released=1;jni_video_frame_available((void*)1,(void*)2);
 decoder_side=0;deliver_video_frame(queued);queued=NULL;
 if(refs!=1||live||called!=1||arrays)return 4;
 released=0;allocation_fail=1;jni_video_frame_available((void*)1,(void*)2);
 if(refs!=1||live||queued)return 5;
 allocation_fail=0;array_fail=1;jni_video_frame_available((void*)1,(void*)2);
 deliver_video_frame(queued);queued=NULL;if(refs!=1||live||arrays||called!=1)return 6;
 array_fail=0;jni_video_frame_available(NULL,(void*)2);
 deliver_video_frame(queued);if(refs!=1||live||arrays||bad)return 7;
 return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='phigros-video-notify-') as directory:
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
            result = subprocess.run([str(root / 'check.exe')], cwd=root)
            self.assertEqual(result.returncode, 0, 'Deferred video notification contract failed')
