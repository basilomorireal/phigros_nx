# Experimental video playback (video3)

## Video3 file-location candidate

Video2 reached two extractors but Unity reported that it could not translate
`sharedassets15.resource` to a local file, before any decoder configuration.
Video3 preserves Unity's existing FileIdentifier archive lookup and adds a fallback
for built-in `sharedassetsN.resource` files. The pack index supplies the physical
pack filename, entry offset and entry length; Unity adds the VideoClip's own byte
offset and passes its bounded length to the media adapter. No files are extracted
or rewritten. Missing resources still fail normally.

The exact Global 4.1.0.1 binary's FileIdentifier virtual dispatch and native string
assignment entry are checked before installing the hook. Host checks cover the
actual fallback, original lookup success, absent packs/resources, invalid names,
and offsets exceeding 4 GiB. Actual decoding and playback still need device testing.

## Video2 diagnostic follow-up

The first device test identified itself as video1 but showed a black screen during
Igallta with no gameplay transition and no adapter messages. This does not establish
where playback stops. Video2 preserves playback behavior and quiet mode, while
recording Unity's AndroidVideoMedia, VideoPlayer and video shader messages through
all three Android log entry points, plus extractor creation before media opening.
Its host check covers those log routes with routine logging disabled. Test the same
sequence and return a fresh log; playback remains unverified.

This development build implements a MediaNDK adapter for Unity's H.264/AAC cinematic path. It is **not yet validated on Switch hardware**. The published `4.1.0.1-stab2` release remains the tested baseline; do not describe this branch as a confirmed fix or publish it as a stable update.

## Implementation

- `media_ndk.c` replaces the MediaExtractor/MediaCodec/MediaFormat/MediaDataSource stubs. It reads bounded embedded media through custom callbacks, packed-asset handles or file descriptors. Stream information and codec configuration are copied rather than borrowed from temporary formats.
- H.264 uses FFmpeg's NVTEGRA hardware backend; AAC output is interleaved signed 16-bit PCM. Unity retains responsibility for audio routing and synchronization. The separate legacy movie mixer is not used, avoiding a second audio output path.
- Decoder input/output ownership, backpressure, delayed frames, EOS and flush are handled explicitly. Unsupported codec types and hardware initialization failures return errors rather than pretending playback succeeded.
- `video_surface.c` implements distinct, reference-counted SurfaceTexture/Surface objects and native video windows. The main display window is unchanged. Decoder threads publish bounded RGBA frames; `updateTexImage` uploads on Unity's GL thread and exposes them through EGLImage-backed external textures. Normal shaders and texture bindings are not globally rewritten.
- Frame notifications use Unity's existing JNI proxy bridge and UI drainer, keeping decoder threads out of JNI local-frame operations. A bounded pending-frame slot supplies producer backpressure; a stalled consumer produces a logged error after approximately 512 ms instead of silently overwriting the movie. Texture transforms/timestamps are supplied to the engine. Private GL resources are collected on their owning context during a later buffer swap; CPU resources are released independently of GL context ownership.

This first implementation transfers decoded frames through CPU memory before GL upload. It does not claim zero-copy performance. Installed hardware support, color/orientation, audio synchronization, engine-specific format requests, looping, focus/sleep behavior and all scene transitions need device testing. No save or unlock conditions are patched. Encrypted Chapter 9 bundle loading remains a separate issue.

## Build

Use the existing Switch toolchain and dependencies plus devkitPro `switch-ffmpeg` (development baseline: **7.1-5**). Its package manager supplies the missing dependent libraries; do not reinstall an existing toolchain.

```bash
pacman -S --needed switch-ffmpeg
make -j2 'CURDIR=$(shell cygpath -ams .)'
```

The Makefile obtains the static decoder link flags from the Switch `pkg-config` wrapper. This build identifies itself as `4.1.0.1-video3`. No new game-asset extraction or conversion is required for the test: retain the same verified 4.1.0.1 files/asset pack.

## Device test

1. Back up `prefs.kv` and retain the working stab2 NRO. Test against a copied installation where SD space permits.
2. Replace only the test installation's NRO. Launch through title override.
3. Reproduce the Igallta sequence normally. Record whether the loop and main cinematic display, whether they are correctly oriented and colored, whether audio is duplicated/missing/out of sync, and whether the sequence reaches gameplay.
4. Test a second entry/replay, return to menus, and restart/save persistence. Then test the other video-dependent sequences. Test HOME/sleep/resume separately after basic playback succeeds.
5. Return the resulting `debug.log` plus the exact sequence and observations. Important `[video]` messages report media opening, decoder configuration, surface creation, first upload and failures without enabling routine verbose logging. If an upload or listener failure repeats, stop the test and retain its log.

Host checks exercise bounded reads/seeks, queue/EOS/flush behavior and Java/native surface ownership. They do not execute NVDEC, EGL or the game.

## Dependency licensing and source materials

Existing loader copyright notices and the root MIT `LICENSE` are preserved. The original adapter code is also MIT. The devkitPro FFmpeg build enables GPL, including its NVTEGRA backend; a video-enabled binary must not be presented as MIT-only. See [THIRD_PARTY.md](../THIRD_PARTY.md) and the supplied license texts. Review the complete corresponding-source package and all statically linked dependency notices before a public release; copying the root MIT license alone is insufficient.

The matching FFmpeg 7.1 source archive has SHA256 `40973d44970dbc83ef302b0609f2e74982be2d85916dd2ee7472d30678a7abe6`. The devkitPro `ffmpeg-7.1.patch` has SHA256 `1792380b992e3554a4abcddf0d7b395bfd8c118ac7c6e38c8f2fb0d39753a390`; `tls.patch` has SHA256 `57ea7ec8ed26d13d3172d0fd589b7883d22f0c180d50b7434fcc73fb2b3ab7d7`. The official [package recipe](https://github.com/devkitPro/pacman-packages/blob/master/switch/ffmpeg/PKGBUILD) supplies its build configuration. Local test delivery includes these verified source inputs and the loader snapshot; no game assets, libraries, saves or private agent files belong in that archive.
