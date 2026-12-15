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
        discard = source[source.index('static void codec_discard_buffers('):source.index('int AMediaCodec_flush(')]
        stop = source[source.index('int AMediaCodec_stop('):source.index('ssize_t AMediaCodec_dequeueInputBuffer(')]
        start = source[source.index('int AMediaCodec_start('):source.index('static void codec_discard_buffers(')]
        delete = source[source.index('int AMediaCodec_delete('):source.index('int AMediaCodec_configure(')]
        release = source[source.index('int AMediaCodec_releaseOutputBuffer('):source.index('int AMediaCodec_setOutputSurface(')]
        output_format = source[source.index('AMediaFormat *AMediaCodec_getOutputFormat('):source.index('int AMediaCodec_releaseOutputBuffer(')]
        get_output = source[source.index('uint8_t *AMediaCodec_getOutputBuffer('):source.index('AMediaFormat *AMediaCodec_getOutputFormat(')]
        harness = r'''
typedef __int64 int64_t; typedef unsigned __int64 uint64_t;
typedef unsigned __int64 size_t; typedef __int64 ssize_t; typedef __int64 off_t;
typedef unsigned char uint8_t; typedef unsigned int uint32_t; typedef int int32_t;
typedef int bool;
int _fltused;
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
#define AV_CODEC_ID_AAC 1
#define AV_CODEC_ID_H264 0
typedef struct { uint8_t *data; int size; int64_t pts,dts; } AVPacket;
typedef struct { int width,height,retained; } AVFrame;
typedef struct { int offset,size; int64_t presentationTimeUs; uint32_t flags; } AMediaCodecBufferInfo;
typedef struct {
 void *ctx,*resample,*lock,*surface; AVPacket *pending; AVFrame *frame,*cpu;
 void *device,*scale;
 uint8_t *input; size_t output_size; int started,input_owned,output_owned,frame_ready,format_changed;
 int eos_sent,eos_received,pending_eos; int64_t output_pts,eos_pts;
 unsigned packets,frames;int output_polled;
 unsigned format_requests,releases,handoffs;
 int id;
} AMediaCodec;
static int held,bad_lock,alloc_fail,packet_used,send_calls,eos_calls,convert_calls,flush_calls;
static int closed,devices,scale_frees,freed,destroyed,bad_lifetime,watch;
static AMediaCodec *watched;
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
static int debugLogNote(char *s,...) { (void)s;return 0; }
typedef struct { int unused; } AVCodecParameters;
typedef struct { char mime[48];void *trace_owner;unsigned trace_remaining; } AMediaFormat;
static AVCodecParameters parameters;static AMediaFormat format;
static AVCodecParameters *avcodec_parameters_alloc(void) { return &parameters; }
static int avcodec_parameters_from_context(AVCodecParameters *p,void *ctx) { (void)p;(void)ctx;return 0; }
static void avcodec_parameters_free(AVCodecParameters **p) { *p=NULL; }
static AMediaFormat *format_new(AVCodecParameters *p,int64_t us,float fps) { (void)p;(void)us;(void)fps;return &format; }
static char *strcpy(char *out,const char *s) { char *p=out;while((*p++=*s++));return out; }
static int strcmp(const char *a,const char *b) { while(*a && *a==*b){a++;b++;}return *a-*b; }
static void avcodec_flush_buffers(void *p) {
 (void)p;flush_calls++;
 if(watch && (watched->frame->retained || watched->cpu->retained || watched->pending)) bad_lifetime=1;
}
static void av_frame_unref(AVFrame *p) { if(p) p->retained=0; }
static void avcodec_free_context(void **p) {
 if(*p) {
  if(!held || (watch && (watched->frame->retained || watched->cpu->retained || watched->pending))) bad_lifetime=1;
  closed++;
 }
 *p=NULL;
}
static void av_buffer_unref(void **p) { if(*p){if(watched->ctx)bad_lifetime=1;devices++;}*p=NULL; }
static void av_frame_free(AVFrame **p) { if(*p && (*p)->retained)bad_lifetime=1;*p=NULL; }
static void sws_freeContext(void *p) { if(p)scale_frees++; }
static void av_free(void *p) { (void)p; }
static void free(void *p) { (void)p;freed++; }
static void SDL_DestroyMutex(void *p) { (void)p;if(held)bad_lifetime=1;destroyed++; }
static void swr_free(void **p) { *p=NULL; }
static int nx_video_surface_present(void *s,const uint8_t *p,int w,int h,int64_t pts) {
 (void)s;(void)p;(void)w;(void)h;(void)pts;presents++;return 0;
}
static void nx_video_surface_retain(void *s) { (void)s;refs++; }
static void nx_video_surface_release(void *s) { if(s)refs--; }
static void nx_video_surface_notify(void *s) { (void)s;if(held)bad_lock=1;notifies++; }
'''
        # The release path only reads the converted output pointer.
        harness = harness.replace('uint8_t *input; size_t', 'uint8_t *input,*output; size_t')
        harness += queue + output + discard + flush + stop + start + delete + release + output_format + get_output + r'''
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
 if(AMediaCodec_dequeueOutputBuffer(&c,&info,0)!=0 || info.flags || info.presentationTimeUs!=123 || eos_calls) return 10;
 if(AMediaCodec_releaseOutputBuffer(&c,0,0)) return 11;
 receives[3]=AVERROR(EAGAIN);receives[4]=AVERROR_EOF;sends[2]=0;
 if(AMediaCodec_dequeueOutputBuffer(&c,&info,0)!=0 || info.flags!=MEDIA_EOS || info.size || info.presentationTimeUs!=0 || eos_calls!=1) return 12;
 if(AMediaCodec_releaseOutputBuffer(&c,0,0) || AMediaCodec_dequeueInputBuffer(&c,0)!=-1) return 13;
 if(AMediaCodec_flush(&c) || !flush_calls || c.eos_sent || c.eos_received || c.pending_eos) return 14;
 if(AMediaCodec_dequeueInputBuffer(&c,0)!=0) return 15;
 alloc_fail=1;if(AMediaCodec_queueInputBuffer(&c,0,0,4,0,0)!=MEDIA_ERROR || !c.input_owned || c.pending) return 16;
 alloc_fail=0;sends[3]=0;if(AMediaCodec_queueInputBuffer(&c,0,0,4,0,0)) return 17;
 if(packet_used || bad_lock || held || refs) return 18;
 /* A format notification cannot consume a frame or claim readiness before decoding. */
 AMediaCodec fresh={0};fresh.ctx=&fresh;fresh.frame=&frame;fresh.started=1;fresh.format_changed=1;fresh.frames=299;
 receives[5]=AVERROR(EAGAIN);receives[6]=0;
 if(AMediaCodec_dequeueOutputBuffer(&fresh,&info,0)!=-1 || !fresh.format_changed || fresh.frame_ready) return 19;
 int converted=convert_calls;
 if(AMediaCodec_dequeueOutputBuffer(&fresh,&info,0)!=-2 || fresh.format_changed ||
    !fresh.frame_ready || fresh.output_owned || fresh.frames!=300 || convert_calls!=converted+1) return 20;
 int received=ri;
 if(AMediaCodec_dequeueOutputBuffer(&fresh,&info,0)!=0 || !fresh.output_owned ||
    convert_calls!=converted+1 || ri!=received || info.size!=6 || info.presentationTimeUs!=123) return 21;
 if(AMediaCodec_releaseOutputBuffer(&fresh,0,0) || fresh.frame_ready) return 22;
 if(strcmp(AMediaCodec_getOutputFormat(&fresh)->mime,"video/raw")) return 23;
 fresh.id=AV_CODEC_ID_AAC;
 if(strcmp(AMediaCodec_getOutputFormat(&fresh)->mime,"audio/raw") || bad_lock || held) return 24;
 if(fresh.format_requests!=2 || format.trace_owner!=&fresh || format.trace_remaining!=12 ||
    c.releases!=3 || fresh.releases!=1) return 25;
 fresh.output=input;fresh.output_owned=1;fresh.output_size=6;
 for(int i=0;i<5;i++) if(AMediaCodec_getOutputBuffer(&fresh,0,&cap)!=input || cap!=6) return 26;
 if(fresh.handoffs!=3) return 27;
 /* Unity stops more than once during cleanup. Close the backend exactly once. */
 AVFrame cpu={0};AMediaCodec life={0};life.ctx=&life;life.lock=&life;life.device=&life;life.scale=&life;
 life.frame=&frame;life.cpu=&cpu;life.started=1;life.pending=&packet;packet_used=1;
 life.frame->retained=life.cpu->retained=1;life.input_owned=life.output_owned=life.frame_ready=1;
 life.eos_sent=life.eos_received=life.pending_eos=1;life.output_size=9;
 life.surface=&life;refs=1;watched=&life;watch=1;
 int flushed=flush_calls;
 if(AMediaCodec_flush(&life) || bad_lifetime || !life.started || !life.ctx || flush_calls!=flushed+1 ||
    life.output_owned || life.frame_ready || life.pending || life.output_size) return 28;
 life.frame->retained=life.cpu->retained=1;life.pending=&packet;packet_used=1;
 flushed=flush_calls;
 if(AMediaCodec_stop(&life) || bad_lifetime || life.ctx || life.device || life.scale || life.started ||
    closed!=1 || devices!=1 || scale_frees!=1 || packet_used || flush_calls!=flushed || life.surface || refs) return 29;
 if(AMediaCodec_stop(&life) || closed!=1 || devices!=1 || AMediaCodec_start(&life)!=MEDIA_BAD) return 30;
 if(AMediaCodec_delete(&life) || freed!=1 || destroyed!=1 || bad_lifetime || closed!=1) return 31;
 /* Deleting a configured codec must perform the same safe stop automatically. */
 life.ctx=&life;life.device=&life;life.frame=&frame;life.cpu=&cpu;life.frame->retained=life.cpu->retained=1;
 if(AMediaCodec_start(&life) || !life.started) return 33;
 if(AMediaCodec_delete(&life) || closed!=2 || devices!=2 || destroyed!=2 || bad_lifetime || held || bad_lock) return 32;
 AMediaCodec partial={0};
 if(AMediaCodec_delete(&partial) || AMediaCodec_delete(NULL) || freed!=3 || destroyed!=2 || closed!=2) return 34;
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
