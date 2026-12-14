/* SurfaceTexture compatibility. Original adapter code: MIT (LICENSE).
 * Decoding publishes CPU pixels; only updateTexImage touches the engine GL context. */
#include "video_surface.h"
#include "unity_jni.h"
#include "util.h"
#include <switch.h>
#include <stdlib.h>
#include <string.h>
#include <EGL/eglext.h>
#include <GLES2/gl2ext.h>

#define MAX_PIXELS (4096u * 2160u)
#define EXTERNAL_TEXTURE 0x8d65u
#define EXTERNAL_BINDING 0x8d67u
typedef struct VideoState VideoState;
typedef struct VideoGL {
    struct VideoGL *next;
    EGLContext context;
    GLuint backing;
} VideoGL;
typedef struct VideoJava {
    uint32_t tag;
    unsigned refs;
    int is_texture, released;
    VideoState *state;
    struct VideoJava *next;
} VideoJava;
struct VideoState {
    VideoState *next;
    unsigned refs;
    Mutex lock;
    CondVar consumed;
    GLuint texture;
    VideoGL *gl;
    int width, height, uploaded_w, uploaded_h;
    int released, pending;
    uint8_t *pixels;
    size_t capacity;
    int64_t timestamp, pending_timestamp;
    void *listener;
    VideoJava *java_texture;
};
static Mutex states_lock;
static VideoState *states;
static VideoGL *garbage;
static Mutex java_lock;
static VideoJava *java_objects;
static unsigned java_count;
static void wake_producer(VideoState *s) {
    Result rc = condvarWakeAll(&s->consumed);
    if (R_FAILED(rc)) debugLogNote("[video] cannot wake surface producer: 0x%x\n",rc);
}

/* JNI/decoder threads may release a movie without owning a GL context. */
static void retire_gl(VideoGL *gl) {
    if (!gl) return;
    mutexLock(&states_lock); gl->next = garbage; garbage = gl; mutexUnlock(&states_lock);
}
void nx_video_gl_collect(void) {
    EGLContext context = eglGetCurrentContext();
    if (context == EGL_NO_CONTEXT) return;
    mutexLock(&states_lock);
    VideoGL **link = &garbage;
    while (*link) {
        VideoGL *gl = *link;
        if (gl->context == context) {
            *link = gl->next; glDeleteTextures(1,&gl->backing); free(gl);
        } else link = &gl->next;
    }
    mutexUnlock(&states_lock);
}

static VideoJava *java_obj(const void *obj) {
    /* This is called for arbitrary JNI values, including poisoned array items.
     * Identify by registered address without dereferencing a foreign pointer. */
    if (!obj || !__atomic_load_n(&java_count,__ATOMIC_RELAXED)) return NULL;
    VideoJava *found = NULL;
    mutexLock(&java_lock);
    for (VideoJava *v = java_objects; v; v = v->next) if (v == obj) { found = v; break; }
    mutexUnlock(&java_lock);
    return found;
}
const char *nx_video_java_class(const void *obj) {
    VideoJava *v = java_obj(obj);
    return v ? v->is_texture ? "android/graphics/SurfaceTexture" : "android/view/Surface" : NULL;
}
int nx_video_surface_valid(void *ptr) {
    int found = 0;
    mutexLock(&states_lock);
    for (VideoState *s = states; s; s = s->next) if (s == ptr) { found = 1; break; }
    mutexUnlock(&states_lock); return found;
}
void nx_video_surface_retain(void *ptr) {
    VideoState *s = ptr;
    mutexLock(&states_lock); ++s->refs; mutexUnlock(&states_lock);
}
void nx_video_surface_release(void *ptr) {
    if (!ptr) return;
    VideoState *s = ptr;
    mutexLock(&states_lock);
    int dead = --s->refs == 0;
    if (dead) {
        VideoState **link = &states;
        while (*link && *link != s) link = &(*link)->next;
        if (*link) *link = s->next;
    }
    mutexUnlock(&states_lock);
    if (dead) { retire_gl(s->gl); free(s->pixels); free(s); }
}
void nx_video_java_retain(void *obj) {
    VideoJava *v = java_obj(obj);
    if (v) __atomic_add_fetch(&v->refs,1,__ATOMIC_RELAXED);
}
static void release_java_resource(VideoJava *v) {
    if (!v || v->released) return;
    v->released = 1;
    VideoState *s = v->state;
    if (v->is_texture) {
        mutexLock(&s->lock);
        s->released = 1; s->pending = 0; s->listener = NULL; s->java_texture = NULL;
        wake_producer(s);
        free(s->pixels); s->pixels = NULL; s->capacity = 0;
        retire_gl(s->gl); s->gl = NULL;
        mutexUnlock(&s->lock);
    }
}
void nx_video_java_release(void *obj) {
    VideoJava *v = java_obj(obj);
    if (!v || __atomic_sub_fetch(&v->refs,1,__ATOMIC_ACQ_REL)) return;
    mutexLock(&java_lock);
    VideoJava **link = &java_objects;
    while (*link && *link != v) link = &(*link)->next;
    if (*link) *link = v->next;
    __atomic_sub_fetch(&java_count,1,__ATOMIC_RELAXED);
    mutexUnlock(&java_lock);
    release_java_resource(v); nx_video_surface_release(v->state); v->tag = 0; free(v);
}
void *nx_video_java_new(const char *cls, void *first) {
    if (!cls) return NULL;
    int texture = !strcmp(cls,"android/graphics/SurfaceTexture");
    if (!texture && strcmp(cls,"android/view/Surface")) return NULL;
    VideoJava *v = calloc(1,sizeof *v);
    if (!v) return NULL;
    if (texture) {
        v->state = calloc(1,sizeof *v->state);
        if (!v->state) { free(v); return NULL; }
        v->state->refs = 1; v->state->texture = (GLuint)(uintptr_t)first;
        v->state->java_texture = v;
        mutexLock(&states_lock); v->state->next = states; states = v->state; mutexUnlock(&states_lock);
    } else {
        VideoJava *from = java_obj(first);
        if (!from || !from->is_texture || from->released) { free(v); return NULL; }
        v->state = from->state; nx_video_surface_retain(v->state);
    }
    v->tag = NX_VIDEO_JAVA_TAG; v->refs = 1; v->is_texture = texture;
    mutexLock(&java_lock); v->next = java_objects; java_objects = v;
    __atomic_add_fetch(&java_count,1,__ATOMIC_RELAXED); mutexUnlock(&java_lock);
    debugLogNote("[video] created %s texture=%u, state=%p\n",texture ? "SurfaceTexture" : "Surface",
                 v->state->texture,(void *)v->state);
    return v;
}
void *nx_video_window_from_java(void *obj) {
    VideoJava *v = java_obj(obj);
    if (!v || v->released) return NULL;
    nx_video_surface_retain(v->state); return v->state;
}
void nx_video_surface_dimensions(void *ptr, int *w, int *h) {
    VideoState *s = ptr;
    mutexLock(&s->lock); if (w) *w = s->width; if (h) *h = s->height; mutexUnlock(&s->lock);
}
int nx_video_surface_present(void *ptr, const uint8_t *rgba, int w, int h, int64_t pts) {
    if (!nx_video_surface_valid(ptr) || !rgba || w < 1 || h < 1 ||
        (uint64_t)w*h > MAX_PIXELS || pts < 0 || pts > INT64_MAX/1000) return -1;
    VideoState *s = ptr;
    mutexLock(&s->lock);
    /* One pending frame plus the displayed EGLImage bounds memory and preserves
     * producer backpressure. Never decode the whole movie over an unread frame. */
    for (unsigned n = 0; s->pending && !s->released && n < 32; ++n) {
        Result rc = condvarWaitTimeout(&s->consumed,&s->lock,16000000ull);
        if (R_FAILED(rc) && R_VALUE(rc) != KERNELRESULT(TimedOut)) {
            debugLogNote("[video] surface wait failed: 0x%x\n",rc);
            mutexUnlock(&s->lock); return -1;
        }
    }
    if (s->pending && !s->released) {
        debugLogNote("[video] surface consumer stalled (>512ms), frame not overwritten\n");
        mutexUnlock(&s->lock); return -1;
    }
    if (s->released) { mutexUnlock(&s->lock); return -1; }
    size_t size = (size_t)w*h*4;
    if (s->capacity < size) {
        void *p = realloc(s->pixels,size);
        if (!p) { mutexUnlock(&s->lock); return -1; }
        s->pixels = p; s->capacity = size;
    }
    memcpy(s->pixels,rgba,size); s->width = w; s->height = h;
    s->pending_timestamp = pts*1000; s->pending = 1;
    mutexUnlock(&s->lock);
    return 0;
}
void nx_video_surface_notify(void *ptr) {
    VideoState *s = ptr;
    mutexLock(&s->lock);
    void *listener = s->listener;
    VideoJava *java = s->java_texture;
    if (java) {
        unsigned count = __atomic_load_n(&java->refs,__ATOMIC_RELAXED);
        while (count && !__atomic_compare_exchange_n(&java->refs,&count,count+1,0,__ATOMIC_ACQUIRE,__ATOMIC_RELAXED)) {}
        if (!count) java = NULL;
    }
    mutexUnlock(&s->lock);
    if (listener && java) jni_video_frame_available(listener,java);
    if (java) nx_video_java_release(java);
}
static void update_texture(VideoState *s) {
    if (eglGetCurrentContext() == EGL_NO_CONTEXT) {
        debugLogNote("[video] updateTexImage called without GL context\n"); return;
    }
    mutexLock(&s->lock);
    if (!s->pending || s->released || !s->texture) { mutexUnlock(&s->lock); return; }
    PFNEGLCREATEIMAGEKHRPROC create_image = (PFNEGLCREATEIMAGEKHRPROC)eglGetProcAddress("eglCreateImageKHR");
    PFNEGLDESTROYIMAGEKHRPROC destroy_image = (PFNEGLDESTROYIMAGEKHRPROC)eglGetProcAddress("eglDestroyImageKHR");
    PFNGLEGLIMAGETARGETTEXTURE2DOESPROC image_target = (PFNGLEGLIMAGETARGETTEXTURE2DOESPROC)eglGetProcAddress("glEGLImageTargetTexture2DOES");
    if (!create_image || !destroy_image || !image_target) {
        debugLogNote("[video] EGLImage/external-texture entry points unavailable\n");
        mutexUnlock(&s->lock); return;
    }
    GLint binding, external, alignment, row, skip_rows, skip_pixels, unpack;
    glGetIntegerv(GL_TEXTURE_BINDING_2D,&binding);
    glGetIntegerv(EXTERNAL_BINDING,&external);
    glGetIntegerv(GL_UNPACK_ALIGNMENT,&alignment); glGetIntegerv(GL_UNPACK_ROW_LENGTH,&row);
    glGetIntegerv(GL_UNPACK_SKIP_ROWS,&skip_rows); glGetIntegerv(GL_UNPACK_SKIP_PIXELS,&skip_pixels);
    glGetIntegerv(GL_PIXEL_UNPACK_BUFFER_BINDING,&unpack);
    glBindBuffer(GL_PIXEL_UNPACK_BUFFER,0);
    glPixelStorei(GL_UNPACK_ALIGNMENT,1); glPixelStorei(GL_UNPACK_ROW_LENGTH,0);
    glPixelStorei(GL_UNPACK_SKIP_ROWS,0); glPixelStorei(GL_UNPACK_SKIP_PIXELS,0);
    EGLContext context = eglGetCurrentContext();
    if (s->gl && s->gl->context != context) {
        retire_gl(s->gl); s->gl = NULL; s->uploaded_w = s->uploaded_h = 0;
    }
    if (!s->gl) {
        s->gl = calloc(1,sizeof *s->gl);
        if (s->gl) { s->gl->context = context; glGenTextures(1,&s->gl->backing); }
    }
    if (!s->gl || !s->gl->backing) goto restore;
    glBindTexture(GL_TEXTURE_2D,s->gl->backing);
    if (s->uploaded_w != s->width || s->uploaded_h != s->height) {
        glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA,s->width,s->height,0,GL_RGBA,GL_UNSIGNED_BYTE,s->pixels);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
        const EGLint attrs[] = {EGL_GL_TEXTURE_LEVEL_KHR,0,EGL_IMAGE_PRESERVED_KHR,EGL_TRUE,EGL_NONE};
        EGLDisplay display = eglGetCurrentDisplay();
        EGLImageKHR image = create_image(display,context,EGL_GL_TEXTURE_2D_KHR,
                                    (EGLClientBuffer)(uintptr_t)s->gl->backing,attrs);
        if (image == EGL_NO_IMAGE_KHR) {
            debugLogNote("[video] cannot create EGLImage: 0x%x\n",eglGetError()); goto restore;
        }
        glBindTexture(EXTERNAL_TEXTURE,s->texture);
        image_target(EXTERNAL_TEXTURE,(GLeglImageOES)image);
        GLenum image_error = glGetError();
        if (!destroy_image(display,image)) debugLogNote("[video] cannot destroy EGLImage handle: 0x%x\n",eglGetError());
        if (image_error != GL_NO_ERROR) {
            debugLogNote("[video] cannot bind external image: GL error 0x%x\n",image_error); goto restore;
        }
        s->uploaded_w = s->width; s->uploaded_h = s->height;
        debugLogNote("[video] uploaded first/resized texture: %dx%d id=%u\n",s->width,s->height,s->texture);
    } else glTexSubImage2D(GL_TEXTURE_2D,0,0,0,s->width,s->height,GL_RGBA,GL_UNSIGNED_BYTE,s->pixels);
    s->timestamp = s->pending_timestamp;
    s->pending = 0;
    wake_producer(s);
restore:
    glBindTexture(EXTERNAL_TEXTURE,external);
    glBindTexture(GL_TEXTURE_2D,binding); glBindBuffer(GL_PIXEL_UNPACK_BUFFER,unpack);
    glPixelStorei(GL_UNPACK_ALIGNMENT,alignment); glPixelStorei(GL_UNPACK_ROW_LENGTH,row);
    glPixelStorei(GL_UNPACK_SKIP_ROWS,skip_rows); glPixelStorei(GL_UNPACK_SKIP_PIXELS,skip_pixels);
    mutexUnlock(&s->lock);
}
int nx_video_java_void(void *obj, const char *method, va_list args) {
    VideoJava *v = java_obj(obj);
    if (!v || !method) return 0;
    VideoState *s = v->state;
    if (!strcmp(method,"release")) { release_java_resource(v); return 1; }
    if (v->released) return 1;
    if (!strcmp(method,"updateTexImage")) { update_texture(s); return 1; }
    if (!strcmp(method,"getTransformMatrix")) {
        void *array = va_arg(args,void *); int n = 0;
        float *data = jni_floatarray_data(array,&n);
        if (data && n >= 16) {
            memset(data,0,16*sizeof(float)); data[0] = data[10] = data[15] = 1;
            data[5] = -1; data[13] = 1;
        }
        return 1;
    }
    if (!strcmp(method,"setOnFrameAvailableListener")) {
        void *listener = va_arg(args,void *);
        mutexLock(&s->lock); s->listener = listener; mutexUnlock(&s->lock); return 1;
    }
    if (!strcmp(method,"attachToGLContext")) {
        GLuint texture = va_arg(args,int);
        mutexLock(&s->lock); s->texture = texture; s->uploaded_w = s->uploaded_h = 0; mutexUnlock(&s->lock); return 1;
    }
    if (!strcmp(method,"detachFromGLContext")) {
        mutexLock(&s->lock); s->texture = 0; s->uploaded_w = s->uploaded_h = 0; mutexUnlock(&s->lock); return 1;
    }
    if (!strcmp(method,"setDefaultBufferSize")) {
        int w = va_arg(args,int), h = va_arg(args,int);
        if (w > 0 && h > 0 && (uint64_t)w*h <= MAX_PIXELS) {
            mutexLock(&s->lock); if (!s->pixels) { s->width = w; s->height = h; } mutexUnlock(&s->lock);
        }
        return 1;
    }
    debugLogNote("[video] unhandled surface method: %s\n",method); return 1;
}
int nx_video_java_int(void *obj, const char *method, uint64_t *value) {
    VideoJava *v = java_obj(obj);
    if (!v || !method || !value) return 0;
    if (!strcmp(method,"isReleased")) { *value = v->released; return 1; }
    if (!strcmp(method,"isValid")) { *value = !v->released; return 1; }
    if (!strcmp(method,"getTimestamp")) {
        mutexLock(&v->state->lock); *value = v->state->timestamp; mutexUnlock(&v->state->lock); return 1;
    }
    *value = 0; return 1;
}

