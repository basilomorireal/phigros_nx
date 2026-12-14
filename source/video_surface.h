#ifndef NX_VIDEO_SURFACE_H
#define NX_VIDEO_SURFACE_H
#include <stdint.h>
#include <stdarg.h>
#include <GLES3/gl3.h>
#include <EGL/egl.h>

#define NX_VIDEO_JAVA_TAG 0x56535431u
void *nx_video_java_new(const char *cls, void *first);
const char *nx_video_java_class(const void *obj);
void nx_video_java_retain(void *obj);
void nx_video_java_release(void *obj);
int nx_video_java_void(void *obj, const char *method, va_list args);
int nx_video_java_int(void *obj, const char *method, uint64_t *value);
void *nx_video_window_from_java(void *obj);
int nx_video_surface_valid(void *window);
void nx_video_surface_retain(void *window);
void nx_video_surface_release(void *window);
int nx_video_surface_present(void *window, const uint8_t *rgba, int w, int h, int64_t pts);
void nx_video_surface_notify(void *window);
void nx_video_surface_dimensions(void *window, int *w, int *h);
void nx_video_gl_collect(void);

/* JNI glue: invoke the stored listener using Unity's registered proxy bridge. */
void jni_video_frame_available(void *listener, void *texture);
#endif
