/* Android MediaNDK ABI implemented by the native Switch media adapter. */
#ifndef NX_MEDIA_NDK_H
#define NX_MEDIA_NDK_H
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
#include <sys/types.h>

typedef struct NxMediaFormat AMediaFormat;
typedef struct NxMediaSource AMediaDataSource;
typedef struct NxMediaExtractor AMediaExtractor;
typedef struct NxMediaCodec AMediaCodec;
typedef struct { int32_t offset, size; int64_t presentationTimeUs; uint32_t flags; } AMediaCodecBufferInfo;
typedef ssize_t (*AMediaReadAt)(void *, int64_t, void *, size_t);
typedef int64_t (*AMediaGetSize)(void *);
typedef void (*AMediaClose)(void *);

AMediaDataSource *AMediaDataSource_new(void);
void AMediaDataSource_delete(AMediaDataSource *);
void AMediaDataSource_setUserdata(AMediaDataSource *, void *);
void AMediaDataSource_setReadAt(AMediaDataSource *, AMediaReadAt);
void AMediaDataSource_setGetSize(AMediaDataSource *, AMediaGetSize);
void AMediaDataSource_setClose(AMediaDataSource *, AMediaClose);
AMediaExtractor *AMediaExtractor_new(void);
int AMediaExtractor_delete(AMediaExtractor *);
int AMediaExtractor_setDataSourceCustom(AMediaExtractor *, AMediaDataSource *);
int AMediaExtractor_setDataSourceFd(AMediaExtractor *, int, int64_t, int64_t);
int AMediaExtractor_setDataSource(AMediaExtractor *, const char *);
size_t AMediaExtractor_getTrackCount(AMediaExtractor *);
AMediaFormat *AMediaExtractor_getTrackFormat(AMediaExtractor *, size_t);
int AMediaExtractor_selectTrack(AMediaExtractor *, size_t);
bool AMediaExtractor_advance(AMediaExtractor *);
ssize_t AMediaExtractor_readSampleData(AMediaExtractor *, uint8_t *, size_t);
int64_t AMediaExtractor_getSampleTime(AMediaExtractor *);
ssize_t AMediaExtractor_getSampleTrackIndex(AMediaExtractor *);
int AMediaExtractor_seekTo(AMediaExtractor *, int64_t, int);
int AMediaFormat_delete(AMediaFormat *);
bool AMediaFormat_getInt32(AMediaFormat *, const char *, int32_t *);
bool AMediaFormat_getInt64(AMediaFormat *, const char *, int64_t *);
bool AMediaFormat_getFloat(AMediaFormat *, const char *, float *);
bool AMediaFormat_getString(AMediaFormat *, const char *, const char **);
void AMediaFormat_setInt32(AMediaFormat *, const char *, int32_t);
AMediaCodec *AMediaCodec_createDecoderByType(const char *);
int AMediaCodec_delete(AMediaCodec *);
int AMediaCodec_configure(AMediaCodec *, const AMediaFormat *, void *, void *, uint32_t);
int AMediaCodec_start(AMediaCodec *);
int AMediaCodec_stop(AMediaCodec *);
int AMediaCodec_flush(AMediaCodec *);
ssize_t AMediaCodec_dequeueInputBuffer(AMediaCodec *, int64_t);
uint8_t *AMediaCodec_getInputBuffer(AMediaCodec *, size_t, size_t *);
int AMediaCodec_queueInputBuffer(AMediaCodec *, size_t, off_t, size_t, uint64_t, uint32_t);
ssize_t AMediaCodec_dequeueOutputBuffer(AMediaCodec *, AMediaCodecBufferInfo *, int64_t);
uint8_t *AMediaCodec_getOutputBuffer(AMediaCodec *, size_t, size_t *);
AMediaFormat *AMediaCodec_getOutputFormat(AMediaCodec *);
int AMediaCodec_releaseOutputBuffer(AMediaCodec *, size_t, bool);
int AMediaCodec_setOutputSurface(AMediaCodec *, void *);
#endif
