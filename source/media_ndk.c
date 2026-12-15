/* MediaNDK compatibility over FFmpeg. Original adapter code: MIT (LICENSE).
 * Linked FFmpeg/nvtegra has separate GPL terms; see docs/video-playback.md. */
#include "media_ndk.h"
#include "media_io.h"
#include "util.h"
#include <limits.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <libavformat/avformat.h>
#include <libavcodec/avcodec.h>
#include <libavutil/hwcontext.h>
#include <libavutil/imgutils.h>
#include <libswscale/swscale.h>
#include <libswresample/swresample.h>
#include <SDL2/SDL.h>
#include "video_surface.h"
#include "asset_pack.h"

/* Reuse the loader's pack-aware positional-read path (newlib has no pread). */
extern long nx_media_pread(int fd, void *out, size_t size, long offset);

#define MEDIA_BAD (-10004)
#define MEDIA_ERROR (-10000)
#define MEDIA_UNSUPPORTED (-1010)
#define MEDIA_EOS 4u
#define INPUT_CAP (4 * 1024 * 1024)

struct NxMediaSource {
    unsigned refs;
    void *user;
    AMediaReadAt read;
    AMediaGetSize size;
    AMediaClose close;
};
struct NxMediaFormat {
    AVCodecParameters *par;
    int64_t duration;
    float fps;
    int stride, slice_height, color;
    char mime[48];
    void *trace_owner;
    unsigned trace_remaining;
};
struct NxMediaExtractor {
    AVFormatContext *fmt;
    AVIOContext *io;
    AMediaDataSource *source;
    NxMediaReader reader;
    int fd;
    int64_t base;
    uint8_t *selected;
    AVPacket *packet;
    int have_packet;
    unsigned setup_traced, trace_remaining;
};

static void media_error(const char *op, int code) {
    char message[AV_ERROR_MAX_STRING_SIZE];
    av_strerror(code, message, sizeof message);
    debugLogNote("[video] %s failed: %s (%d)\n", op, message, code);
}

AMediaDataSource *AMediaDataSource_new(void) {
    AMediaDataSource *s = calloc(1, sizeof *s);
    if (s) s->refs = 1;
    return s;
}
void AMediaDataSource_delete(AMediaDataSource *s) {
    if (s && --s->refs == 0) { if (s->close) s->close(s->user); free(s); }
}
void AMediaDataSource_setUserdata(AMediaDataSource *s, void *v) { if (s) s->user = v; }
void AMediaDataSource_setReadAt(AMediaDataSource *s, AMediaReadAt v) { if (s) s->read = v; }
void AMediaDataSource_setGetSize(AMediaDataSource *s, AMediaGetSize v) { if (s) s->size = v; }
void AMediaDataSource_setClose(AMediaDataSource *s, AMediaClose v) { if (s) s->close = v; }

static int source_read(void *opaque, int64_t pos, uint8_t *out, int n) {
    AMediaExtractor *e = opaque;
    ssize_t got = e->source ? e->source->read(e->source->user, pos, out, n) :
                            nx_media_pread(e->fd, out, n, e->base + pos);
    return got < 0 || got > n ? -1 : (int)got;
}
static int media_avio_read(void *opaque, uint8_t *out, int n) {
    int got = nx_media_read(opaque, out, n);
    return got > 0 ? got : got == 0 ? AVERROR_EOF : AVERROR(EIO);
}
static int64_t media_avio_seek(void *opaque, int64_t offset, int whence) {
    NxMediaReader *r = opaque;
    if (whence == AVSEEK_SIZE) return r->size;
    int64_t pos = nx_media_seek(r, offset, whence & ~AVSEEK_FORCE);
    return pos < 0 ? AVERROR(EINVAL) : pos;
}
static void extractor_close(AMediaExtractor *e) {
    av_packet_free(&e->packet);
    if (e->fmt) debugLogNote("[video] extractor %p closing demuxer\n",e);
    avformat_close_input(&e->fmt);
    if (e->io) { av_freep(&e->io->buffer); avio_context_free(&e->io); }
    if (e->fd >= 0) {
        if (asset_pack_fd_is(e->fd)) asset_pack_close_fd(e->fd);
        else close(e->fd);
    }
    e->fd = -1;
    if (e->source) debugLogNote("[video] extractor %p closing custom source\n",e);
    AMediaDataSource_delete(e->source); e->source = NULL;
    free(e->selected); e->selected = NULL; e->have_packet = 0;
}
static int extractor_open(AMediaExtractor *e, int64_t size) {
    if (size <= 0) { extractor_close(e); return MEDIA_BAD; }
    e->reader = (NxMediaReader){e, size, 0, source_read};
    uint8_t *buffer = av_malloc(32768);
    if (!buffer) { extractor_close(e); return MEDIA_ERROR; }
    e->io = avio_alloc_context(buffer, 32768, 0, &e->reader, media_avio_read, NULL, media_avio_seek);
    if (!e->io) { av_free(buffer); extractor_close(e); return MEDIA_ERROR; }
    e->fmt = avformat_alloc_context();
    if (!e->fmt) { extractor_close(e); return MEDIA_ERROR; }
    e->fmt->pb = e->io; e->fmt->flags |= AVFMT_FLAG_CUSTOM_IO;
    int rc = avformat_open_input(&e->fmt, NULL, NULL, NULL);
    if (rc >= 0) rc = avformat_find_stream_info(e->fmt, NULL);
    if (rc < 0) { media_error("open media", rc); extractor_close(e); return MEDIA_ERROR; }
    e->selected = calloc(e->fmt->nb_streams, 1);
    e->packet = av_packet_alloc();
    if (!e->selected || !e->packet) { extractor_close(e); return MEDIA_ERROR; }
    debugLogNote("[video] opened bounded media: %lld bytes, %u tracks\n",
                 (long long)size, e->fmt->nb_streams);
    return 0;
}
AMediaExtractor *AMediaExtractor_new(void) {
    AMediaExtractor *e = calloc(1, sizeof *e);
    debugLogNote("[video] extractor requested: %p\n", e);
    if (e) e->fd = -1;
    return e;
}
int AMediaExtractor_delete(AMediaExtractor *e) {
    if (e) {
        debugLogNote("[video] extractor %p delete: begin\n",e);
        extractor_close(e);
        debugLogNote("[video] extractor %p delete: complete\n",e);
        free(e);
    }
    return 0;
}
int AMediaExtractor_setDataSourceCustom(AMediaExtractor *e, AMediaDataSource *s) {
    if (!e || !s || !s->read || !s->size) return MEDIA_BAD;
    int64_t size = s->size(s->user);
    if (size <= 0) return MEDIA_BAD;
    s->refs++; extractor_close(e); e->source = s;
    return extractor_open(e, size);
}
int AMediaExtractor_setDataSourceFd(AMediaExtractor *e, int fd, int64_t offset, int64_t size) {
    if (!e || offset < 0 || size <= 0 || size > INT64_MAX-offset) return MEDIA_BAD;
    int packed = asset_pack_fd_is(fd);
    int copy = packed ? asset_pack_dup_fd(fd) : dup(fd);
    if (copy < 0) return MEDIA_BAD;
    struct stat st; uint64_t pack_size = 0, ino; int directory;
    int valid = packed ? !asset_pack_fstat_fd(copy,&pack_size,&ino,&directory) && !directory && pack_size <= INT64_MAX :
                         !fstat(copy,&st);
    int64_t length = packed ? (int64_t)pack_size : valid ? st.st_size : 0;
    if (!valid || offset > length || size > length-offset) {
        if (packed) asset_pack_close_fd(copy); else close(copy);
        return MEDIA_BAD;
    }
    extractor_close(e); e->fd = copy; e->base = offset;
    return extractor_open(e, size);
}
int AMediaExtractor_setDataSource(AMediaExtractor *e, const char *path) {
    if (!e || !path) return MEDIA_BAD;
    if (!strncmp(path, "file://", 7)) path += 7;
    int fd = asset_pack_open_path(path); struct stat st;
    if (fd >= 0) {
        uint64_t size, ino; int dir;
        int rc = asset_pack_fstat_fd(fd,&size,&ino,&dir) || dir || size > INT64_MAX ? MEDIA_BAD :
                 AMediaExtractor_setDataSourceFd(e,fd,0,(int64_t)size);
        asset_pack_close_fd(fd); return rc;
    }
    fd = open(path, O_RDONLY);
    if (fd < 0) return MEDIA_BAD;
    int rc = fstat(fd, &st) ? MEDIA_BAD : AMediaExtractor_setDataSourceFd(e, fd, 0, st.st_size);
    close(fd); return rc;
}
size_t AMediaExtractor_getTrackCount(AMediaExtractor *e) {
    size_t count = e && e->fmt ? e->fmt->nb_streams : 0;
    if (e && e->trace_remaining) {
        e->trace_remaining--;
        debugLogNote("[video] extractor %p post-seek track count: %zu\n",e,count);
    }
    return count;
}

static AMediaFormat *format_new(const AVCodecParameters *par, int64_t duration, float fps) {
    AMediaFormat *f = calloc(1, sizeof *f);
    if (!f) return NULL;
    f->par = avcodec_parameters_alloc();
    if (!f->par || avcodec_parameters_copy(f->par, par) < 0) { AMediaFormat_delete(f); return NULL; }
    f->duration = duration; f->fps = fps;
    f->stride = par->width; f->slice_height = par->height; f->color = 19;
    const char *mime = par->codec_id == AV_CODEC_ID_H264 ? "video/avc" :
                       par->codec_id == AV_CODEC_ID_AAC ? "audio/mp4a-latm" : "application/octet-stream";
    snprintf(f->mime, sizeof f->mime, "%s", mime);
    return f;
}
AMediaFormat *AMediaExtractor_getTrackFormat(AMediaExtractor *e, size_t index) {
    if (index >= AMediaExtractor_getTrackCount(e)) return NULL;
    int trace = e->trace_remaining != 0;
    if (trace) {
        e->trace_remaining--;
        debugLogNote("[video] extractor %p track format: begin index=%zu\n",e,index);
    }
    AVStream *s = e->fmt->streams[index];
    int64_t duration = s->duration == AV_NOPTS_VALUE ? e->fmt->duration :
                       av_rescale_q(s->duration, s->time_base, AV_TIME_BASE_Q);
    AMediaFormat *f = format_new(s->codecpar, duration, av_q2d(s->avg_frame_rate));
    if (trace) debugLogNote("[video] extractor %p track format: complete index=%zu format=%p mime=%s\n",
                            e,index,f,f ? f->mime : "allocation failed");
    return f;
}
int AMediaExtractor_selectTrack(AMediaExtractor *e, size_t i) {
    if (i >= AMediaExtractor_getTrackCount(e)) return MEDIA_BAD;
    e->selected[i] = 1; return 0;
}
static bool extractor_packet(AMediaExtractor *e) {
    if (!e || !e->fmt || !e->packet) return false;
    if (e->have_packet) return true;
    int selected = 0;
    for (unsigned i = 0; i < e->fmt->nb_streams; ++i) selected |= e->selected[i];
    if (!selected) return false;
    while (av_read_frame(e->fmt, e->packet) >= 0) {
        if (e->packet->stream_index >= 0 && (unsigned)e->packet->stream_index < e->fmt->nb_streams &&
            e->selected[e->packet->stream_index]) {
            /* MP4 edit lists can expose a wholly pre-roll AAC packet before time zero.
             * MediaCodec's public timestamp is unsigned; do not wrap it to UINT64_MAX. */
            if (e->fmt->streams[e->packet->stream_index]->codecpar->codec_type == AVMEDIA_TYPE_AUDIO &&
                e->packet->pts != AV_NOPTS_VALUE && e->packet->duration > 0 &&
                e->packet->pts <= -e->packet->duration) { av_packet_unref(e->packet); continue; }
            e->have_packet = 1; return true;
        }
        av_packet_unref(e->packet);
    }
    return false;
}
bool AMediaExtractor_advance(AMediaExtractor *e) {
    if (!extractor_packet(e)) return false;
    av_packet_unref(e->packet); e->have_packet = 0; return extractor_packet(e);
}
ssize_t AMediaExtractor_readSampleData(AMediaExtractor *e, uint8_t *out, size_t cap) {
    if (!extractor_packet(e)) return -1;
    if (!out || e->packet->size < 0 || (size_t)e->packet->size > cap) return -1;
    memcpy(out, e->packet->data, e->packet->size); return e->packet->size;
}
int64_t AMediaExtractor_getSampleTime(AMediaExtractor *e) {
    if (!extractor_packet(e) || e->packet->pts == AV_NOPTS_VALUE) return -1;
    int64_t us = av_rescale_q(e->packet->pts, e->fmt->streams[e->packet->stream_index]->time_base, AV_TIME_BASE_Q);
    return us < 0 ? 0 : us;
}
ssize_t AMediaExtractor_getSampleTrackIndex(AMediaExtractor *e) { return extractor_packet(e) ? e->packet->stream_index : -1; }
int AMediaExtractor_seekTo(AMediaExtractor *e, int64_t us, int mode) {
    if (!e || !e->fmt || us < 0 || mode < 0 || mode > 2) return MEDIA_BAD;
    int flags = mode == 1 ? 0 : AVSEEK_FLAG_BACKWARD;
    debugLogNote("[video] extractor %p seek: begin us=%lld mode=%d\n", e, (long long)us, mode);
    int rc = av_seek_frame(e->fmt, -1, us, flags);
    if (rc < 0) { media_error("seek", rc); return MEDIA_ERROR; }
    debugLogNote("[video] extractor %p seek: backend complete, releasing packet\n",e);
    av_packet_unref(e->packet); e->have_packet = 0;
    if (!e->setup_traced) { e->setup_traced = 1; e->trace_remaining = 16; }
    debugLogNote("[video] extractor %p seek: complete rc=0\n",e);
    return 0;
}

int AMediaFormat_delete(AMediaFormat *f) { if (f) { avcodec_parameters_free(&f->par); free(f); } return 0; }
bool AMediaFormat_getInt64(AMediaFormat *f, const char *key, int64_t *out) {
    if (!f || !f->par || !key || !out) return false;
    AVCodecParameters *p = f->par;
    if (!strcmp(key,"durationUs")) *out = f->duration;
    else if (!strcmp(key,"width")) *out = p->width;
    else if (!strcmp(key,"height")) *out = p->height;
    else if (!strcmp(key,"stride")) *out = f->stride;
    else if (!strcmp(key,"slice-height")) *out = f->slice_height;
    else if (!strcmp(key,"color-format")) *out = f->color;
    else if (!strcmp(key,"sample-rate")) *out = p->sample_rate;
    else if (!strcmp(key,"channel-count")) *out = p->ch_layout.nb_channels;
    else if (!strcmp(key,"frame-rate")) *out = (int64_t)(f->fps+0.5f);
    else if (!strcmp(key,"crop-right")) *out = p->width-1;
    else if (!strcmp(key,"crop-bottom")) *out = p->height-1;
    else if (!strcmp(key,"pcm-encoding")) *out = 2; /* Android PCM 16-bit */
    else if (!strcmp(key,"max-input-size")) *out = INPUT_CAP;
    else if (!strcmp(key,"rotation-degrees") || !strcmp(key,"crop-left") || !strcmp(key,"crop-top") || !strcmp(key,"encoder-delay") ||
             !strcmp(key,"encoder-padding")) *out = 0;
    else {
        if (f->trace_remaining) {
            f->trace_remaining--;
            debugLogNote("[video] codec %p format key %s: absent\n",f->trace_owner,key);
        }
        return false;
    }
    if (f->trace_remaining) {
        f->trace_remaining--;
        debugLogNote("[video] codec %p format key %s: %lld\n",f->trace_owner,key,(long long)*out);
    }
    return true;
}
bool AMediaFormat_getInt32(AMediaFormat *f, const char *key, int32_t *out) {
    int64_t v; if (!out || !AMediaFormat_getInt64(f,key,&v) || v < INT32_MIN || v > INT32_MAX) return false;
    *out = v; return true;
}
bool AMediaFormat_getFloat(AMediaFormat *f, const char *key, float *out) {
    if (!f || !key || !out || strcmp(key,"frame-rate")) return false;
    *out = f->fps; return true;
}
bool AMediaFormat_getString(AMediaFormat *f, const char *key, const char **out) {
    if (!f || !key || !out || strcmp(key,"mime")) return false;
    if (f->trace_remaining) {
        f->trace_remaining--;
        debugLogNote("[video] codec %p format key mime: %s\n",f->trace_owner,f->mime);
    }
    *out = f->mime; return true;
}
void AMediaFormat_setInt32(AMediaFormat *f, const char *key, int32_t v) {
    if (!f || !key) return;
    if (!strcmp(key,"color-format")) f->color = v;
    else if (!strcmp(key,"stride")) f->stride = v;
    else if (!strcmp(key,"slice-height")) f->slice_height = v;
}

struct NxMediaCodec {
    enum AVCodecID id;
    AVCodecContext *ctx;
    AVBufferRef *device;
    AVPacket *pending;
    AVFrame *frame, *cpu;
    struct SwsContext *scale;
    SwrContext *resample;
    SDL_mutex *lock;
    void *surface;
    uint8_t *input, *output;
    size_t output_cap, output_size;
    int started, input_owned, output_owned, frame_ready, format_changed;
    int eos_sent, eos_received, pending_eos;
    unsigned packets, frames;
    unsigned format_requests, releases, handoffs;
    int output_polled;
    int64_t output_pts, eos_pts;
};

static enum AVPixelFormat hardware_format(AVCodecContext *ctx, const enum AVPixelFormat *formats) {
    (void)ctx;
    for (const enum AVPixelFormat *p = formats; *p != AV_PIX_FMT_NONE; ++p)
        if (*p == AV_PIX_FMT_NVTEGRA) return *p;
    return AV_PIX_FMT_NONE;
}
AMediaCodec *AMediaCodec_createDecoderByType(const char *mime) {
    enum AVCodecID id;
    if (!mime) return NULL;
    if (!strcmp(mime,"video/avc")) id = AV_CODEC_ID_H264;
    else if (!strcmp(mime,"audio/mp4a-latm")) id = AV_CODEC_ID_AAC;
    else { debugLogNote("[video] unsupported decoder mime: %s\n",mime); return NULL; }
    debugLogNote("[video] decoder creation: begin mime=%s\n",mime);
    AMediaCodec *c = calloc(1,sizeof *c);
    if (!c) return NULL;
    c->id = id; c->lock = SDL_CreateMutex();
    c->frame = av_frame_alloc(); c->cpu = av_frame_alloc();
    c->input = av_malloc(INPUT_CAP + AV_INPUT_BUFFER_PADDING_SIZE);
    if (!c->lock || !c->frame || !c->cpu || !c->input) { AMediaCodec_delete(c); return NULL; }
    debugLogNote("[video] decoder creation: complete codec=%p\n",c);
    return c;
}
int AMediaCodec_delete(AMediaCodec *c) {
    if (!c) return 0;
    debugLogNote("[video] codec %p delete: begin\n",c);
    if (c->ctx) AMediaCodec_stop(c);
    av_packet_free(&c->pending); av_frame_free(&c->frame); av_frame_free(&c->cpu);
    sws_freeContext(c->scale); swr_free(&c->resample);
    av_free(c->input); av_free(c->output);
    if (c->lock) SDL_DestroyMutex(c->lock);
    debugLogNote("[video] codec %p delete: complete\n",c);
    free(c); return 0;
}
int AMediaCodec_configure(AMediaCodec *c, const AMediaFormat *f, void *surface, void *crypto, uint32_t flags) {
    debugLogNote("[video] codec %p configure: begin format=%p surface=%p\n",c,f,surface);
    if (!c || !f || !f->par || crypto || flags || c->ctx || f->par->codec_id != c->id) return MEDIA_BAD;
    if (surface && !nx_video_surface_valid(surface)) {
        debugLogNote("[video] rejecting decoder output to non-video surface %p\n",surface);
        return MEDIA_UNSUPPORTED;
    }
    const AVCodec *decoder = avcodec_find_decoder(c->id);
    if (!decoder) return MEDIA_UNSUPPORTED;
    c->ctx = avcodec_alloc_context3(decoder);
    int rc = c->ctx ? avcodec_parameters_to_context(c->ctx,f->par) : AVERROR(ENOMEM);
    if (rc < 0) goto fail;
    c->ctx->pkt_timebase = AV_TIME_BASE_Q;
    c->ctx->thread_count = 1;
    if (c->id == AV_CODEC_ID_H264) {
        debugLogNote("[video] codec %p configure: creating NVTEGRA device\n",c);
        rc = av_hwdevice_ctx_create(&c->device,AV_HWDEVICE_TYPE_NVTEGRA,NULL,NULL,0);
        if (rc < 0) goto fail;
        c->ctx->hw_device_ctx = av_buffer_ref(c->device);
        if (!c->ctx->hw_device_ctx) { rc = AVERROR(ENOMEM); goto fail; }
        c->ctx->get_format = hardware_format;
    }
    debugLogNote("[video] codec %p configure: opening decoder\n",c);
    rc = avcodec_open2(c->ctx,decoder,NULL);
    if (rc < 0) goto fail;
    c->surface = surface;
    if (surface) nx_video_surface_retain(surface);
    c->format_changed = 1;
    debugLogNote("[video] configured %s decoder: %dx%d, surface=%p\n",
                 c->id == AV_CODEC_ID_H264 ? "NVTEGRA H.264" : "AAC",
                 c->ctx->width,c->ctx->height,surface);
    return 0;
fail:
    media_error("configure decoder",rc);
    avcodec_free_context(&c->ctx); av_buffer_unref(&c->device); return MEDIA_ERROR;
}
int AMediaCodec_start(AMediaCodec *c) {
    if (!c || !c->ctx) return MEDIA_BAD;
    SDL_LockMutex(c->lock); c->started = 1; SDL_UnlockMutex(c->lock);
    debugLogNote("[video] codec %p started (%s)\n",c,c->id == AV_CODEC_ID_H264 ? "H.264" : "AAC");
    return 0;
}
static void codec_discard_buffers(AMediaCodec *c) {
    /* NVTEGRA frame-private state can refer to its decoder context. */
    av_packet_free(&c->pending);
    av_frame_unref(c->frame); av_frame_unref(c->cpu);
    swr_free(&c->resample);
    c->input_owned = c->output_owned = c->frame_ready = 0;
    c->eos_sent = c->eos_received = c->pending_eos = 0;
    c->output_size = 0; c->output_pts = 0;
}
int AMediaCodec_flush(AMediaCodec *c) {
    if (!c || !c->ctx) return MEDIA_BAD;
    debugLogNote("[video] codec %p flush: begin\n",c);
    SDL_LockMutex(c->lock);
    codec_discard_buffers(c);
    debugLogNote("[video] codec %p flush: buffers released, resetting decoder\n",c);
    avcodec_flush_buffers(c->ctx);
    debugLogNote("[video] codec %p flush: complete\n",c);
    SDL_UnlockMutex(c->lock); return 0;
}
int AMediaCodec_stop(AMediaCodec *c) {
    if (!c || !c->lock) return MEDIA_BAD;
    debugLogNote("[video] codec %p stop: begin\n",c);
    SDL_LockMutex(c->lock);
    if (!c->ctx) {
        SDL_UnlockMutex(c->lock);
        debugLogNote("[video] codec %p stop: already stopped\n",c);
        return 0;
    }
    c->started = 0;
    codec_discard_buffers(c);
    debugLogNote("[video] codec %p stop: buffers released, closing decoder\n",c);
    avcodec_free_context(&c->ctx);
    debugLogNote("[video] codec %p stop: decoder closed, releasing device\n",c);
    av_buffer_unref(&c->device);
    sws_freeContext(c->scale); c->scale = NULL;
    void *surface = c->surface; c->surface = NULL;
    SDL_UnlockMutex(c->lock);
    nx_video_surface_release(surface);
    debugLogNote("[video] codec %p stop: complete\n",c);
    return 0;
}
ssize_t AMediaCodec_dequeueInputBuffer(AMediaCodec *c, int64_t timeout) {
    (void)timeout;
    if (!c) return -1;
    SDL_LockMutex(c->lock);
    int ready = c->started && !c->input_owned && !c->pending && !c->pending_eos && !c->eos_sent;
    if (ready) c->input_owned = 1;
    SDL_UnlockMutex(c->lock); return ready ? 0 : -1;
}
uint8_t *AMediaCodec_getInputBuffer(AMediaCodec *c, size_t index, size_t *cap) {
    if (cap) *cap = 0;
    if (!c || index || !c->input_owned) return NULL;
    if (cap) *cap = INPUT_CAP;
    return c->input;
}
int AMediaCodec_queueInputBuffer(AMediaCodec *c, size_t index, off_t offset, size_t size, uint64_t pts, uint32_t flags) {
    if (!c || index || offset < 0 || (uint64_t)offset > INPUT_CAP ||
        size > INPUT_CAP-(size_t)offset || pts > INT64_MAX || (flags & ~7u)) return MEDIA_BAD;
    SDL_LockMutex(c->lock);
    if (!c->started || !c->input_owned || c->pending || c->pending_eos || c->eos_sent) {
        SDL_UnlockMutex(c->lock); return MEDIA_BAD;
    }
    int rc = 0;
    if (size && !(flags & 2u)) {
        AVPacket *p = av_packet_alloc();
        if (!p || av_new_packet(p,(int)size) < 0) { av_packet_free(&p); rc = AVERROR(ENOMEM); }
        else {
            memcpy(p->data,c->input+offset,size); p->pts = (int64_t)pts; p->dts = AV_NOPTS_VALUE;
            if (!c->packets) debugLogNote("[video] codec %p submitting first packet: %zu bytes pts=%llu\n",c,size,(unsigned long long)pts);
            rc = avcodec_send_packet(c->ctx,p);
            if (rc == AVERROR(EAGAIN)) { c->pending = p; p = NULL; rc = 0; }
            if (rc >= 0) {
                if (!c->packets) debugLogNote("[video] codec %p accepted first packet\n",c);
                c->packets++;
            }
            av_packet_free(&p);
        }
    }
    if (rc >= 0 && (flags & MEDIA_EOS)) {
        c->pending_eos = 1;
        c->eos_pts = (int64_t)pts;
        debugLogNote("[video] codec %p input EOS: packets=%u pts=%llu\n",c,c->packets,(unsigned long long)pts);
    }
    if (rc >= 0) c->input_owned = 0;
    SDL_UnlockMutex(c->lock);
    if (rc < 0) { media_error("queue packet",rc); return MEDIA_ERROR; }
    return 0;
}
static int output_reserve(AMediaCodec *c, size_t size) {
    if (size > 32u*1024u*1024u) return AVERROR(EINVAL);
    if (size <= c->output_cap) return 0;
    uint8_t *p = av_realloc(c->output,size);
    if (!p) return AVERROR(ENOMEM);
    c->output = p; c->output_cap = size; return 0;
}
static int convert_output(AMediaCodec *c) {
    AVFrame *f = c->frame;
    if (f->format == AV_PIX_FMT_NVTEGRA) {
        av_frame_unref(c->cpu);
        int rc = av_hwframe_transfer_data(c->cpu,f,0);
        if (rc < 0) return rc;
        rc = av_frame_copy_props(c->cpu,f);
        if (rc < 0) return rc;
        f = c->cpu;
    }
    c->output_pts = c->frame->best_effort_timestamp;
    if (c->output_pts == AV_NOPTS_VALUE) c->output_pts = 0;
    if (c->id == AV_CODEC_ID_AAC) {
        if (!c->resample) {
            int rc = swr_alloc_set_opts2(&c->resample,&f->ch_layout,AV_SAMPLE_FMT_S16,f->sample_rate,
                                         &f->ch_layout,f->format,f->sample_rate,0,NULL);
            if (rc < 0) return rc;
            rc = swr_init(c->resample); if (rc < 0) return rc;
        }
        int samples = swr_get_out_samples(c->resample,f->nb_samples);
        if (samples < 0 || f->ch_layout.nb_channels < 1 || f->ch_layout.nb_channels > 8) return AVERROR(EINVAL);
        size_t size = (size_t)samples*f->ch_layout.nb_channels*2;
        int rc = output_reserve(c,size); if (rc < 0) return rc;
        samples = swr_convert(c->resample,&c->output,samples,(const uint8_t **)f->extended_data,f->nb_samples);
        if (samples < 0) return samples;
        c->output_size = (size_t)samples*f->ch_layout.nb_channels*2;
        return 0;
    }
    enum AVPixelFormat pix = c->surface ? AV_PIX_FMT_RGBA : AV_PIX_FMT_YUV420P;
    int size = av_image_get_buffer_size(pix,f->width,f->height,1);
    if (size < 0) return size;
    int rc = output_reserve(c,size); if (rc < 0) return rc;
    c->scale = sws_getCachedContext(c->scale,f->width,f->height,f->format,
                    f->width,f->height,pix,SWS_BILINEAR,NULL,NULL,NULL);
    if (!c->scale) return AVERROR(ENOMEM);
    if (c->surface) {
        int space = f->colorspace == AVCOL_SPC_BT709 ? SWS_CS_ITU709 : SWS_CS_DEFAULT;
        const int *coeff = sws_getCoefficients(space);
        rc = sws_setColorspaceDetails(c->scale,coeff,f->color_range == AVCOL_RANGE_JPEG,
                                     coeff,1,0,1 << 16,1 << 16);
        if (rc < 0) return rc;
    }
    uint8_t *planes[4]; int strides[4];
    rc = av_image_fill_arrays(planes,strides,c->output,pix,f->width,f->height,1);
    if (rc < 0) return rc;
    rc = sws_scale(c->scale,(const uint8_t *const *)f->data,f->linesize,0,f->height,planes,strides);
    if (rc != f->height) return AVERROR(EIO);
    c->output_size = size; return 0;
}
ssize_t AMediaCodec_dequeueOutputBuffer(AMediaCodec *c, AMediaCodecBufferInfo *info, int64_t timeout) {
    (void)timeout;
    if (!c || !info) return -1;
    SDL_LockMutex(c->lock);
    if (!c->started || c->output_owned || c->eos_received) { SDL_UnlockMutex(c->lock); return -1; }
    if (!c->frame_ready) {
        if (!c->output_polled) {
            c->output_polled = 1;
            debugLogNote("[video] codec %p polling decoder output\n",c);
        }
        int rc = avcodec_receive_frame(c->ctx,c->frame);
        if (rc == AVERROR(EAGAIN)) {
            if (c->pending) {
                rc = avcodec_send_packet(c->ctx,c->pending);
                if (rc >= 0) av_packet_free(&c->pending);
            } else if (c->pending_eos) {
                rc = avcodec_send_packet(c->ctx,NULL);
                if (rc >= 0) {
                    c->pending_eos = 0; c->eos_sent = 1;
                    debugLogNote("[video] codec %p decoder drain accepted\n",c);
                }
            }
            if (rc >= 0) rc = avcodec_receive_frame(c->ctx,c->frame);
        }
        if (rc == AVERROR_EOF) {
            debugLogNote("[video] codec %p output EOS: frames=%u pts=%lld\n",c,c->frames,(long long)c->eos_pts);
            *info = (AMediaCodecBufferInfo){0,0,c->eos_pts,MEDIA_EOS};
            c->eos_received = c->output_owned = 1;
            c->output_size = 0; SDL_UnlockMutex(c->lock); return 0;
        }
        if (rc == AVERROR(EAGAIN)) { SDL_UnlockMutex(c->lock); return -1; }
        if (rc >= 0) rc = convert_output(c);
        if (rc < 0) { media_error("decode frame",rc); av_frame_unref(c->frame); SDL_UnlockMutex(c->lock); return MEDIA_ERROR; }
        c->frame_ready = 1;
        if (!c->frames) debugLogNote("[video] codec %p decoded first frame: %zu bytes pts=%lld\n",c,c->output_size,(long long)c->output_pts);
        c->frames++;
        if (c->frames % 300 == 0) debugLogNote("[video] codec %p progress: frames=%u pts=%lld packets=%u\n",c,c->frames,(long long)c->output_pts,c->packets);
    }
    /* Announce decoded output, retaining that first frame until Unity dequeues it. */
    if (c->format_changed) { c->format_changed = 0; SDL_UnlockMutex(c->lock); return -2; }
    *info = (AMediaCodecBufferInfo){0,(int32_t)c->output_size,c->output_pts,0};
    c->output_owned = c->frame_ready = 1;
    SDL_UnlockMutex(c->lock); return 0;
}
uint8_t *AMediaCodec_getOutputBuffer(AMediaCodec *c, size_t index, size_t *size) {
    if (size) *size = 0;
    if (!c || index || !c->output_owned) return NULL;
    if (c->output_size && c->handoffs < 3) {
        c->handoffs++;
        debugLogNote("[video] codec %p buffer handoff #%u: %zu bytes pts=%lld\n",c,c->handoffs,c->output_size,(long long)c->output_pts);
    }
    if (size) *size = c->output_size;
    return c->output;
}
AMediaFormat *AMediaCodec_getOutputFormat(AMediaCodec *c) {
    if (!c || !c->ctx) return NULL;
    SDL_LockMutex(c->lock);
    unsigned request = ++c->format_requests;
    if (request <= 2) debugLogNote("[video] codec %p output format request #%u: begin\n",c,request);
    AVCodecParameters *p = avcodec_parameters_alloc();
    AMediaFormat *f = NULL;
    if (p && avcodec_parameters_from_context(p,c->ctx) >= 0) {
        f = format_new(p,0,0);
        if (f) {
            strcpy(f->mime,c->id == AV_CODEC_ID_AAC ? "audio/raw" : "video/raw");
            if (request <= 2) { f->trace_owner = c; f->trace_remaining = 12; }
        }
    }
    avcodec_parameters_free(&p);
    SDL_UnlockMutex(c->lock);
    if (request <= 2) debugLogNote("[video] codec %p output format request #%u: returned %p\n",c,request,f);
    return f;
}
int AMediaCodec_releaseOutputBuffer(AMediaCodec *c, size_t index, bool render) {
    if (!c || index) return MEDIA_BAD;
    SDL_LockMutex(c->lock);
    if (!c->output_owned) { SDL_UnlockMutex(c->lock); return MEDIA_BAD; }
    unsigned release = ++c->releases;
    if (release <= 3) debugLogNote("[video] codec %p buffer release #%u: begin render=%d pts=%lld\n",c,release,render,(long long)c->output_pts);
    int rc = 0;
    void *notify = NULL;
    if (render && c->surface && c->frame_ready) {
        rc = nx_video_surface_present(c->surface,c->output,c->frame->width,c->frame->height,c->output_pts);
        if (!rc) { notify = c->surface; nx_video_surface_retain(notify); }
    }
    c->output_owned = c->frame_ready = 0; av_frame_unref(c->frame);
    SDL_UnlockMutex(c->lock);
    if (notify) { nx_video_surface_notify(notify); nx_video_surface_release(notify); }
    if (release <= 3) debugLogNote("[video] codec %p buffer release #%u: complete rc=%d\n",c,release,rc);
    return rc ? MEDIA_ERROR : 0;
}
int AMediaCodec_setOutputSurface(AMediaCodec *c, void *surface) {
    if (!c || !nx_video_surface_valid(surface)) return MEDIA_BAD;
    nx_video_surface_retain(surface);
    SDL_LockMutex(c->lock); void *old = c->surface; c->surface = surface; SDL_UnlockMutex(c->lock);
    nx_video_surface_release(old); return 0;
}
