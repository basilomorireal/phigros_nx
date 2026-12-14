/* Bounded reads into an embedded movie; offsets are relative to that movie. */
#ifndef NX_MEDIA_IO_H
#define NX_MEDIA_IO_H
#include <stdint.h>
#include <stddef.h>

typedef struct {
    void *opaque;
    int64_t size, pos;
    int (*read_at)(void *, int64_t, uint8_t *, int);
} NxMediaReader;

static inline int nx_media_read(NxMediaReader *r, uint8_t *out, int count) {
    if (!r || !r->read_at || count < 0 || (!out && count) ||
        r->size < 0 || r->pos < 0 || r->pos > r->size) return -1;
    if ((int64_t)count > r->size - r->pos) count = (int)(r->size - r->pos);
    if (!count) return 0;
    int n = r->read_at(r->opaque, r->pos, out, count);
    if (n < 0 || n > count) return -1;
    r->pos += n;
    return n;
}

static inline int64_t nx_media_seek(NxMediaReader *r, int64_t offset, int whence) {
    if (!r || r->size < 0 || r->pos < 0 || r->pos > r->size) return -1;
    int64_t base;
    switch (whence) {
        case 0: base = 0; break;
        case 1: base = r->pos; break;
        case 2: base = r->size; break;
        default: return -1;
    }
    if (offset < -base || offset > r->size - base) return -1;
    r->pos = base + offset;
    return r->pos;
}
#endif
