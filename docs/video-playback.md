# Video12 completion diagnostics

Video11 device testing confirms visible, touchable Igallta cutscenes, but no return
to gameplay. The log ends after one playback instance is deleted; the other has
no completion record. Video12 preserves playback behavior and logs input EOS,
backend drain acceptance, output EOS, and progress every 300 decoded frames.
This distinguishes input starvation, decoder draining, and later Unity completion
without forcing game progression. The host queue check crosses frame 300 and
exercises delayed EOS; hardware reproduction is still required.

# Experimental video playback (video10)

## Video10 Handler/Message delivery candidate

Video9 captures both workers waiting at `libunity+0xa91ccc`, reached from
`0xa930a4` before codec configuration. This is the native surface initialization
wait. The request at `0xa933ec` sends `obtainMessage(0, playerId, 0)` to
`VideoDecoderLooper`. Its callback at `0xa92dec` reads the Message's `arg1` to
find the player, create the output object and signal completion.

The old JNI bridge discarded `arg1`/`arg2`, shared one global `what`, recreated
an empty Message on delivery, and selected the most recently created proxy as
the callback. An ID of zero cannot identify the waiting player. Video10 creates
distinct Handlers and Messages, captures the constructor's callback, preserves
`what`/`arg1`/`arg2` per Message, and delivers a queue-owned copy to that callback.
Queue ownership allows native callers to release their Message before delivery.
The argument array and queued copy are freed on completion and failure paths.
Message integer field writes also update that specific instance.

The regression check interleaves two handlers/messages, checks both constructor
argument forms (V and A), distinct player IDs, mutation/release before draining,
allocation/queue/argument-array failure and cleanup. Supported obtainMessage
overloads are `()`, `(I)`, and `(III)`; other overloads are reported explicitly.
Callbacks still use the existing shared drainer rather than separate Java Loopers.
This fixes a concrete request-delivery mismatch; full playback needs Switch testing.

API reference: [Handler](https://developer.android.com/reference/android/os/Handler),
[Message](https://developer.android.com/reference/android/os/Message).

## Video9 stalled-setup worker capture

Video8 confirms both clips finish the audio-track setters and FFmpeg returns
success from rewind. The old seek-complete message preceded packet release, so
it did not prove the extractor call had returned. Video9 brackets packet release
and puts the completion marker after it. Bounded post-seek count/format messages
and decoder creation/configuration stages cover the remaining adapter boundaries.

The existing watchdog tracks frame stalls and filters which threads it snapshots.
Neither captures a video worker stall while the render loop remains active, and
its normal output is suppressed in quiet mode. Successful preparation now arms
a per-worker six-second deadline; playback setup return cancels it. On timeout,
the watchdog captures that worker once, resumes it before logging, and writes the
complete buffered stack in bounded quiet-mode notes. It preserves thread names,
does not force playback readiness, and leaves the normal frame watchdog intact.

The host check covers deadline boundaries, cancellation, single capture, completion
racing the deadline, a missing registry slot, and lossless bounded snapshot output.
This build corrects diagnostic coverage; the playback stall itself still requires
the captured device stack before a behavior change can be justified.

## Video8 post-probe audio-track setup trace

The video7 device log confirms successful preparation for both clips (`returned 1`),
but neither playback setup returns. Video8 brackets the next native audio-track
setters: count, channels, sample rate and layout. The trace invokes Unity's original
vtable targets with the original arguments and order, reloading the vtable between
calls as the stock binary does. Extractor seek messages bracket the later rewind.
These changes identify a blocking boundary; no playback fix is confirmed yet.

The verifier checks every instruction replaced or skipped by the two new thunks.
Host checks assemble their register/argument setup and execute the C forwarding
functions against fake vtables, including a vtable change between callbacks.
The native readiness checks and synchronization remain in place.

## Video7 preparation result and playback setup trace

Video6 confirms the temporary AAC/H.264 decoders finish stopping and deleting.
That does not confirm extractor cleanup or return from Unity's preparation probe.
Video7 logs extractor deletion and adds binary-checked return probes for Unity's
media-information preparation function and its caller's playback setup function.
The probes replay each complete stock epilogue and preserve its actual return value;
they do not force readiness, success, callbacks or progression.

The offline verifier checks the complete epilogues against the stock binary. A host
check assembles the actual trace thunks and compares their return-value operations,
register restores and stack restores with the verified original instruction words.
This is a diagnostic build. The remaining preparation/handoff fault is not yet
identified, and no additional playback behavior change is claimed.

## Video6 codec teardown candidate

Video5 confirms two video buffers per clip are handed off and released successfully,
and AAC output reports stereo 44100 Hz PCM. It does not establish which later call
stalls. Unity's cleanup code can stop the same codec repeatedly before deleting it.
The adapter previously implemented every stop as another flush and retained the
configured decoder. Video6 closes the decoder/device on stop, permits repeated
stops, and requires configuration before starting again. Delete stops any remaining
configured decoder before freeing frame containers, mutexes and buffers.

Flush and stop release pending packets and application-held frame references before
resetting or closing the backend. Flush preserves the configured/started state;
stop releases the decoder, device, scaler and retained surface. Stage messages mark
buffer release, backend reset/close, device release and final deletion so a device
stall can be attributed to a specific teardown stage. Host checks exercise the real
functions with a backend that rejects closing/resetting while those references are
held, including repeated stop, delete after stop and delete while configured.
This corrects lifecycle handling; resolution of the observed stall needs device testing.

## Video5 output-format/release trace

Video4 produced first video frames and PCM audio frames on hardware and handed
video buffers to Unity, but the screen and audio remained absent. No remaining
format or release mismatch is confirmed. Video5 preserves playback behavior and
logs the first two output-format requests, up to twelve integer key queries in
each returned format, and the first three buffer handoffs and release calls per
codec. Release logs bracket the operation and retain Unity's render flag and
timestamp. This bounds SD logging while showing which preparation boundary stops
progressing. It is a diagnostic build, not a confirmed playback fix.

## Video4 decoded output candidate

Video3 successfully resolved both Igallta clips, opened their tracks and configured
H.264/AAC decoders, but the device still showed black with no sound. Unity passed
no output surface, selecting its raw-buffer video presentation path. Video4 reports
decoded video as `video/raw` (PCM remains `audio/raw`), announces the initial output
format after conversion of a real frame, and retains that frame across the format
notification until Unity dequeues/releases it. Unity continues to own YUV texture
upload, audio routing and timing. It does not force the unobserved SurfaceTexture path.

One-time per-codec messages identify start, first packet submission/acceptance,
first output poll, first converted frame and raw-buffer handoff. These distinguish
a decoder stall from a later engine presentation issue without enabling verbose
logging. Host checks cover the actual output-format/frame ownership sequence,
EAGAIN, delayed EOS, flush, raw MIME types and notifications outside the codec lock.
Picture, audio and progression still require Switch validation.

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

The Makefile obtains the static decoder link flags from the Switch `pkg-config` wrapper. This build identifies itself as `4.1.0.1-video7`. No new game-asset extraction or conversion is required for the test: retain the same verified 4.1.0.1 files/asset pack.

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
