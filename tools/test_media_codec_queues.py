"""Exercise the adapter's real ownership/EAGAIN/EOS code with a scripted decoder."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_oc_commit_failure import VCVARS


class MediaQueueChecks(unittest.TestCase):
    @unittest.skipUnless(VCVARS.exists(), 'MSVC host compiler is not installed')
    def test_pending_packet_end_of_stream_and_flush(self):
        source = (Path(__file__).resolve().parents[1] / 'source/media_ndk.c').read_text()
        queue = source[source.index('ssize_t AMediaCodec_dequeueInputBuffer('):source.index('static int output_reserve(')]
        output = source[source.index('ssize_t AMediaCodec_dequeueOutputBuffer('):source.index('uint8_t *AMediaCodec_getOutputBuffer(')]
        flush = source[source.index('int AMediaCodec_flush('):source.index('int AMediaCodec_stop(')]
        release = source[source.index('int AMediaCodec_releaseOutputBuffer('):source.index('int AMediaCodec_setOutputSurface(')]
        harness = r'''
typedef __int64 int64_t; typedef unsigned __int64 uint64_t;
typedef unsigned __int64 size_t; typedef __int64 ssize_t; typedef __int64 off_t;
typedef unsigned char uint8_t; typedef unsigned int uint32_t; typedef int int32_t;
typedef int bool;
#define NULL ((void *)0)
#define INT64_MAX 0x7fffffffffffffffLL
#define AV_NOPTS_VALUE (-INT64_MAX-1)
#define EAGAIN 11
#define ENOMEM 12
#define AVERROR(x) (-(x))
#define AVERROR_EOF (-1234)
#define MEDIA_BAD (-10004)
#define MEDIA_ERROR (-10000)
#define MEDIA_EOS 4u
#define INPUT_CAP (4*1024*1024)
typedef struct { uint8_t *data; int size; int64_t pts,dts; } AVPacket;
typedef struct { int width,height; } AVFrame;
typedef struct { int offset,size; int64_t presentationTimeUs; uint32_t flags; } AMediaCodecBufferInfo;
typedef struct {
 void *ctx,*resample,*lock,*surface; AVPacket *pending; AVFrame *frame,*cpu;
 uint8_t *input; size_t output_size; int started,input_owned,output_owned,frame_ready,format_changed;
 int eos_sent,eos_received,pending_eos; int64_t output_pts;
} AMediaCodec;
static int held,bad_lock,alloc_fail,packet_used,send_calls,eos_calls,convert_calls,flush_calls;
static int sends[16],receives[16],si,ri,presents,notifies,refs;
static AVPacket packet; static uint8_t packet_data[32];
static void SDL_LockMutex(void *p) { (void)p; if (held) bad_lock=1; held=1; }
static void SDL_UnlockMutex(void *p) { (void)p; if (!held) bad_lock=1; held=0; }
static void *memcpy(void *d,const void *s,size_t n) { for(size_t i=0;i<n;i++) ((char*)d)[i]=((const char*)s)[i]; return d; }
static AVPacket *av_packet_alloc(void) { if(alloc_fail) return NULL; if(packet_used) return NULL; packet_used=1; return &packet; }
static int av_new_packet(AVPacket *p,int n) { if(n>32) return -12; p->data=packet_data;p->size=n;return 0; }
static void av_packet_free(AVPacket **p) { if(*p) packet_used=0; *p=NULL; }
static int avcodec_send_packet(void *ctx,AVPacket *p) { (void)ctx;send_calls++;if(!p)eos_calls++;return sends[si++]; }
static int avcodec_receive_frame(void *ctx,AVFrame *f) { (void)ctx;(void)f;return receives[ri++]; }
static int convert_output(AMediaCodec *c) { convert_calls++;c->output_size=6;c->output_pts=123;return 0; }
static void media_error(const char *op,int rc) { (void)op;(void)rc; }
static void avcodec_flush_buffers(void *p) { (void)p;flush_calls++; }
static void av_frame_unref(AVFrame *p) { (void)p; }
static void swr_free(void **p) { *p=NULL; }
static int nx_video_surface_present(void *s,const uint8_t *p,int w,int h,int64_t pts) {
 (void)s;(void)p;(void)w;(void)h;(void)pts;presents++;return 0;
}
static void nx_video_surface_retain(void *s) { (void)s;refs++; }
static void nx_video_surface_release(void *s) { (void)s;refs--; }
static void nx_video_surface_notify(void *s) { (void)s;if(held)bad_lock=1;notifies++; }
'''
        # The release path only reads the converted output pointer.
        harness = harness.replace('uint8_t *input; size_t', 'uint8_t *input,*output; size_t')
        harness += queue + output + flush + release + r'''
int main(void) {
 uint8_t input[16]={1,2,3,4};AVFrame frame={2,2};AMediaCodec c={0};AMediaCodecBufferInfo info;
 c.ctx=&c;c.frame=&frame;c.input=input;c.started=1;
 if(AMediaCodec_dequeueInputBuffer(&c,0)!=0 || AMediaCodec_dequeueInputBuffer(&c,0)!=-1) return 1;
 size_t cap=0;if(AMediaCodec_getInputBuffer(&c,0,&cap)!=input || cap!=INPUT_CAP) return 2;
 if(AMediaCodec_queueInputBuffer(&c,0,0,INPUT_CAP+1,0,0)!=MEDIA_BAD || !c.input_owned) return 3;
 sends[0]=AVERROR(EAGAIN);sends[1]=0;receives[0]=AVERROR(EAGAIN);receives[1]=0;
 if(AMediaCodec_queueInputBuffer(&c,0,0,4,100,0) || !c.pending || c.input_owned) return 4;
 if(AMediaCodec_dequeueInputBuffer(&c,0)!=-1) return 5;
 if(AMediaCodec_dequeueOutputBuffer(&c,&info,0)!=0 || c.pending || info.size!=6 || info.presentationTimeUs!=123) return 6;
 if(AMediaCodec_dequeueOutputBuffer(&c,&info,0)!=-1 || convert_calls!=1) return 7;
 c.surface=&c;if(AMediaCodec_releaseOutputBuffer(&c,0,1) || presents!=1 || notifies!=1 || refs) return 8;
 if(AMediaCodec_dequeueInputBuffer(&c,0)!=0 || AMediaCodec_queueInputBuffer(&c,0,0,0,0,MEDIA_EOS)) return 9;
 receives[2]=0; /* delayed frame must be delivered before the EOS marker */
 if(AMediaCodec_dequeueOutputBuffer(&c,&info,0)!=0 || info.flags || eos_calls) return 10;
 if(AMediaCodec_releaseOutputBuffer(&c,0,0)) return 11;
 receives[3]=AVERROR(EAGAIN);receives[4]=AVERROR_EOF;sends[2]=0;
 if(AMediaCodec_dequeueOutputBuffer(&c,&info,0)!=0 || info.flags!=MEDIA_EOS || info.size || eos_calls!=1) return 12;
 if(AMediaCodec_releaseOutputBuffer(&c,0,0) || AMediaCodec_dequeueInputBuffer(&c,0)!=-1) return 13;
 if(AMediaCodec_flush(&c) || !flush_calls || c.eos_sent || c.eos_received || c.pending_eos) return 14;
 if(AMediaCodec_dequeueInputBuffer(&c,0)!=0) return 15;
 alloc_fail=1;if(AMediaCodec_queueInputBuffer(&c,0,0,4,0,0)!=MEDIA_ERROR || !c.input_owned || c.pending) return 16;
 alloc_fail=0;sends[3]=0;if(AMediaCodec_queueInputBuffer(&c,0,0,4,0,0)) return 17;
 if(packet_used || bad_lock || held || refs) return 18;
 return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='phigros-media-queue-') as directory:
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
            self.assertEqual(result.returncode, 0, 'Decoder queue/EOS/flush contract failed')
