# Phigros NX Global

Play **Phigros Global 4.1.0.1** on Nintendo Switch with this unofficial homebrew port.

This release includes H.264/AAC cutscene playback and a choice of builds with debug logging enabled or disabled. Supply the game files from your own legally obtained copy of **Phigros Global 4.1.0.1, Android ARM64 (version code 162)**.

[Download the release](https://github.com/basilomorireal/phigros_nx/releases) · [Installation guide](INSTRUCTIONS.md)

## Choose your download

The release provides two NROs based on `4.1.0.1-video14`.

| Download | Use |
| --- | --- |
| `phigros_nx-debug-off.nro` | Everyday play. Disables all `debug.log` output, including crash logs. |
| `phigros_nx-debug-on.nro` | Troubleshooting. Keeps video14's important-event, video diagnostic, and crash logging. Routine verbose logging remains disabled. |

Rename your chosen download to **`phigros_nx.nro`** before installing it. Both builds use the same game files and preferences. You can switch builds by replacing the NRO.

Disabling logging removes its SD-card writes. Improvements to menu smoothness or touch responsiveness have not yet been measured on hardware.

## Install and play

Follow the [installation guide](INSTRUCTIONS.md) to prepare and verify the game files, then copy the prepared directory and your chosen NRO to your SD card.

```text
sdmc:/switch/phigros-global/
  phigros_nx.nro
  libmain.so
  libunity.so
  libil2cpp.so
  libnativeaudioe7.so
  assets/
```

Launch through hbmenu using **title override** for full application memory. The first launch can take longer while the loader creates `assets.nxpack`. Allow conversion to finish.

For an update from the same supported game distribution, back up `prefs.kv`, replace the NRO, and keep your existing assets or asset pack and preferences.

**No APK/XAPK, game libraries, music, artwork, charts, or saves are included.** Other game versions, CN distributions, and modified libraries fail fingerprint checks.

## Compatibility

The video14 baseline has been tested on Nintendo Switch hardware.

- Gameplay and pack cards have been reported working.
- Igallta cutscenes played with picture, audio, touch, and return to gameplay across two runs.
- Rrhar'il's Chapter 7 unlock cutscene and transition to gameplay were confirmed working.

Distorted Fate and other cutscene sequences remain untested. Encrypted Chapter 9 bundle loading has produced a PKCS7 padding error and remains unvalidated. Broader hardware compatibility, long sessions, and sleep/resume also need testing.

The two logging variants have passed cross-build and binary checks. Hardware comparison of these variants is pending. Menu lag and possible touch responsiveness issues are under investigation.

## Report a problem

Use the **Debug ON** build to reproduce the issue and collect `debug.log` from the game directory. Include your build choice, Switch setup, and reproduction steps. Debug OFF cannot produce a log, even after a crash.

Do not upload saves or game files. Back up `prefs.kv` before troubleshooting or migrating saves.

## Build from source

Install devkitPro, devkitA64, libnx, and the Switch SDL2, Mesa, libdrm_nouveau, libpng, zlib, and FFmpeg packages with their dependencies. The tested toolchain uses devkitA64 r30 and libnx 4.12.0. Configure `DEVKITPRO` for your installation.

In `source/config.h`, set `DEBUG_LOG` to `1` for Debug ON or `0` for Debug OFF. Clean between variants so all objects use the selected setting.

From a devkitPro shell, run these commands separately.

```bash
make clean
make -j2
```

For Windows MSYS2 projects in a path containing spaces, use this build command after cleaning.

```bash
make -j2 'CURDIR=$(shell cygpath -ams .)'
```

The output is `phigros_nx.nro`, with internal version `4.1.0.1-video14`. The default source configuration builds Debug ON.

## Development

The video14 baseline passed 24 host tests. Run the checks with the supported staged game files.

```bash
python -m unittest discover -s tools -p 'test_*.py'
python tools/verify_global_4_1_0_1.py "Phigros APK/staged-global-4.1.0.1"
```

Native host tests require MSVC and skip where it is unavailable. See the [porting notes](docs/global-4.1.0.1-porting.md) and [video implementation notes](docs/video-playback.md) for technical background. Internal offsets are specific to the supported game build.

## Credits and license

Based on [6eone6/phigros_nx_cn](https://github.com/6eone6/phigros_nx_cn), which continues [ChanseyIsTheBest/phigros_nx](https://github.com/ChanseyIsTheBest/phigros_nx).

Thanks to 6eone6, ChanseyIsTheBest, and the upstream loader contributors, including Andy Nguyen, fgsfds, TheOfficialFloW, the PvZ Fusion NX contributors, and the Zookeeper DX / Very Little Nightmares ports. Existing copyright notices are retained.

Loader source uses the [MIT license](LICENSE). See [third-party licensing](THIRD_PARTY.md) before building or distributing binaries. Phigros and its game content remain the property of their respective rights holders. This project is not affiliated with or endorsed by Pigeon Games, and its license does not grant redistribution rights to game files.
