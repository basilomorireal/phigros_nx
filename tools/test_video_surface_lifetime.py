"""Exercise real video-surface ownership without a GPU or Switch services."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from test_oc_commit_failure import VCVARS


class VideoSurfaceChecks(unittest.TestCase):
    @unittest.skipUnless(VCVARS.exists(), 'MSVC host compiler is not installed')
    def test_java_native_ownership_release_and_notifications(self):
        source = (Path(__file__).resolve().parents[1] / 'source/video_surface.c').read_text()
        source = source[:source.index('static void update_texture(')]
        source = re.sub(r'^#include.*\n', '', source, flags=re.MULTILINE)
        jni = (Path(__file__).resolve().parents[1] / 'source/jni_fake.c').read_text()
        start = jni.index('static void *j_NewObjectArray(void *env, int len, void *cls, void *init) {')
        arrays = jni[start:jni.index('/* Public one-liner', start)]
        start = jni.index('static void *j_GetObjectArrayElement(')
        end = jni.index('static void j_SetObjectArrayElement(', start)
        end = jni.index('\n}', end) + 2
        arrays += jni[start:end]
        start = jni.index('case TAG_OBJARR: {') + len('case TAG_OBJARR: {')
        end = jni.index('break; }', start)
        free_array = 'static void free_array(void *ref) {' + jni[start:end] + '}\n'
        harness = r'''
typedef unsigned __int64 size_t; typedef unsigned __int64 uint64_t; typedef unsigned __int64 uintptr_t;
typedef __int64 int64_t; typedef unsigned int uint32_t; typedef unsigned char uint8_t;
typedef unsigned int GLuint; typedef void *EGLContext;
typedef struct { int held; } Mutex;
typedef int CondVar; typedef unsigned int Result;
#define R_FAILED(v) ((v)!=0)
#define R_VALUE(v) (v)
#define KERNELRESULT(v) 0xea01u
#define NULL ((void *)0)
#define INT64_MAX 0x7fffffffffffffffLL
#define NX_VIDEO_JAVA_TAG 0x56535431u
#define EGL_NO_CONTEXT ((void *)0)
#define SIZE_MAX ((size_t)-1)
#define TAG_OBJARR 0x4f415231u
#define __ATOMIC_RELAXED 0
#define __ATOMIC_ACQUIRE 0
#define __ATOMIC_ACQ_REL 0
#define __atomic_add_fetch(p,n,o) (*(p)+=(n))
#define __atomic_sub_fetch(p,n,o) (*(p)-=(n))
#define __atomic_load_n(p,o) (*(p))
static int cas(unsigned *p,unsigned *old,unsigned v) {
 if(*p==*old){*p=v;return 1;}*old=*p;return 0;
}
#define __atomic_compare_exchange_n(p,e,v,w,s,f) cas(p,e,v)
static unsigned __int64 arena[8192];static size_t used;
static void *allocations[64];static int nalloc,live,fail_after=-1;
static int held,bad_lock,callbacks,bad_callback;
static int waits,consume_next;
static Result condvarWaitTimeout(CondVar*,Mutex*,uint64_t);
static Result condvarWakeAll(CondVar*c){(void)c;return 0;}
static void *malloc(size_t n) {
 if(fail_after==0)return NULL;if(fail_after>0)fail_after--;
 n=(n+7)&~(size_t)7;if(used+n>sizeof(arena)||nalloc>=64)return NULL;
 void *p=(uint8_t*)arena+used;used+=n;allocations[nalloc++]=p;live++;return p;
}
static void *memset(void *p,int v,size_t n){for(size_t i=0;i<n;i++)((uint8_t*)p)[i]=(uint8_t)v;return p;}
static void *calloc(size_t n,size_t s){void*p=malloc(n*s);if(p)memset(p,0,n*s);return p;}
static void free(void *p){if(!p)return;for(int i=0;i<nalloc;i++)if(allocations[i]==p){allocations[i]=NULL;live--;return;}bad_lock=1;}
static void *memcpy(void*d,const void*s,size_t n){for(size_t i=0;i<n;i++)((uint8_t*)d)[i]=((const uint8_t*)s)[i];return d;}
static void *realloc(void*p,size_t n){if(p)return NULL;return malloc(n);}
static int strcmp(const char*a,const char*b){while(*a&&*a==*b){a++;b++;}return (unsigned char)*a-(unsigned char)*b;}
static void mutexLock(Mutex*m){if(m->held)bad_lock=1;m->held=1;held++;}
static void mutexUnlock(Mutex*m){if(!m->held)bad_lock=1;m->held=0;held--;}
static EGLContext eglGetCurrentContext(void){return (void*)1;}
static void glDeleteTextures(int n,GLuint*p){(void)n;(void)p;}
static int debugLogNote(char*s,...){(void)s;return 0;}
static void jni_video_frame_available(void*,void*);
void nx_video_java_retain(void *);
void nx_video_java_release(void *);
'''
        harness += source + r'''
typedef struct { uint32_t tag; int len; void **items; } FakeObjArray;
static void *reg_local(void *p) { return p; }
static void **objarr_items(void *p,int i) {
 FakeObjArray*a=p;return a&&a->tag==TAG_OBJARR&&i>=0&&i<a->len?a->items:NULL;
}
static int queued_message_retain(void *p){(void)p;return 0;}
static int queued_message_release(void *p){(void)p;return 0;}
''' + arrays + free_array + r'''
static Result condvarWaitTimeout(CondVar*c,Mutex*m,uint64_t ns){
 (void)c;(void)m;(void)ns;waits++;
 if(consume_next){states->pending=0;consume_next=0;return 0;}
 return KERNELRESULT(TimedOut);
}
static void jni_video_frame_available(void *listener,void *texture) {
 if(held || !listener || !nx_video_java_class(texture))bad_callback=1;
 callbacks++;
}
int main(void) {
 uint8_t pixels[16]={1};
 VideoJava *t=nx_video_java_new("android/graphics/SurfaceTexture",(void*)42);
 VideoJava *s=nx_video_java_new("android/view/Surface",t);
 if(!t||!s||t==s||strcmp(nx_video_java_class(t),"android/graphics/SurfaceTexture"))return 1;
 if(nx_video_java_class((void*)1)||nx_video_java_class((void*)0xdeadbeef))return 20;
 FakeObjArray *array=j_NewObjectArray(NULL,1,NULL,t);
 if(!array||t->refs!=2)return 15;
 VideoJava *element=j_GetObjectArrayElement(NULL,array,0);
 if(element!=t||t->refs!=3)return 16;
 nx_video_java_release(element);
 j_SetObjectArrayElement(NULL,array,0,NULL);
 if(t->refs!=1)return 17;
 free_array(array);
 array=j_NewObjectArray(NULL,1,NULL,t);if(t->refs!=2)return 18;
 free_array(array);if(t->refs!=1)return 19;
 void*w=nx_video_window_from_java(s);if(!w||!nx_video_surface_valid(w))return 2;
 VideoState *state=w;state->listener=(void*)1;
 if(nx_video_surface_present(w,pixels,2,2,123)||!state->pending||state->pending_timestamp!=123000||state->timestamp)return 3;
 nx_video_surface_notify(w);if(callbacks!=1||t->refs!=1||bad_callback)return 4;
 consume_next=1;
 if(nx_video_surface_present(w,pixels,2,2,124)||waits!=1||state->pending_timestamp!=124000)return 21;
 if(nx_video_surface_present(w,pixels,2,2,125)!=-1||waits!=33||state->pending_timestamp!=124000)return 22;
 nx_video_java_retain(t);nx_video_java_release(t);if(t->refs!=1)return 5;
 nx_video_java_release(s);if(!nx_video_surface_valid(w)||state->released)return 6;
 if(nx_video_surface_present(w,pixels,0,2,123)!=-1)return 7;
 if(nx_video_surface_present(w,pixels,2,2,INT64_MAX)!=-1)return 8;
 nx_video_java_release(t);if(!state->released||state->pixels)return 9;
 if(nx_video_surface_present(w,pixels,2,2,124)!=-1)return 10;
 nx_video_surface_notify(w);if(callbacks!=1)return 11;
 nx_video_surface_release(w);if(states||live||held||bad_lock||garbage)return 12;
 if(nx_video_surface_valid(w))return 13;
 fail_after=1;if(nx_video_java_new("android/graphics/SurfaceTexture",(void*)43)||live)return 14;
 return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='phigros-video-surface-') as directory:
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
            self.assertEqual(result.returncode, 0, 'Video surface ownership/lifetime contract failed')
