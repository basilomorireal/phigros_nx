# Third-party components in the video development build

The root [LICENSE](LICENSE) and existing copyright notices continue to cover the original MIT loader source. The new media adapter's original code is MIT as well. Dependencies retain their own licenses.

The video-enabled NRO statically links the devkitPro **FFmpeg 7.1-5** build. That build enables GPL components, including the NVTEGRA hardware-decoding backend. Its license is GPL version 2 or later; the resulting NRO must not be distributed as an MIT-only binary. Include the applicable license and complete corresponding source/build materials when distributing it. See FFmpeg's [license documentation](https://ffmpeg.org/legal.html).

Added decoder dependency notices:

| Component | Development version | License / notice |
| --- | --- | --- |
| FFmpeg and NVTEGRA patches | FFmpeg 7.1, devkitPro release 5 | [GPL v2 text](licenses/FFmpeg-GPL-2.0.txt); FFmpeg also contains LGPL components ([LGPL v2.1 text](licenses/FFmpeg-LGPL-2.1.txt)). Preserve per-file notices in the matching sources. |
| dav1d | 1.5.0 | BSD-2-Clause, [notice](licenses/dav1d-COPYING.txt). Included by the packaged FFmpeg decoder library even though this adapter requests H.264/AAC. |
| bzip2 | 1.0.8 | [bzip2 license](licenses/bzip2-LICENSE.txt). |

The loader also retains its existing SDL2, Mesa, libdrm_nouveau, libpng, zlib and libnx/toolchain dependencies. Their notices and corresponding build/source requirements must be accounted for in a public binary distribution. This file identifies the newly added decoder dependencies; it is not a claim that a complete public-release source bundle has been audited.

Phigros game code, videos, artwork, audio, charts and other game data are not included and are not licensed by these notices.
