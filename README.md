# Phigros NX Global

Unofficial Nintendo Switch homebrew compatibility layer / loader for **Phigros Global 4.1.0.1, Android ARM64 (version code 162)**.

**Want to play?** Follow the [step-by-step installation instructions](INSTRUCTIONS.md) to extract your game files and install the port on your Switch.

Based on [6eone6/phigros_nx_cn](https://github.com/6eone6/phigros_nx_cn), which continues [ChanseyIsTheBest/phigros_nx](https://github.com/ChanseyIsTheBest/phigros_nx). This project is not affiliated with or endorsed by Pigeon Games.

## Status

**Current version:** `4.1.0.1-video14` (merged to `main`) adds an H.264/AAC playback adapter with fixed JNI `Handler` `Message` ownership and end-of-stream handling. See [video development and test instructions](docs/video-playback.md) and [third-party licensing](THIRD_PARTY.md) before building or distributing it.

On Nintendo Switch hardware, **Igallta** cutscenes (picture, audio, touch, and return to gameplay across two runs) and **Rrhar'il** (Chapter 7 unlock cutscene and transition to gameplay) are verified working with no crashes. **Distorted Fate** (Chapter 8) and other cutscenes remain untested. The prior **4.1.0.1-stab2** baseline verified working pack cards and resolved menu lag. This remains an experimental community port.

The development machine passes the Switch cross-build and 24 host tests. Broader hardware compatibility, extended-session reliability, and sleep/resume remain unverified. An encrypted Chapter 9 bundle has produced a PKCS7 padding error; related content is not validated.

## Prepare game files

**No APK/XAPK, game libraries, music, artwork, charts, or saves are included.** Supply files from your own legally obtained copy. Only the exact supported global distribution is accepted; other versions, CN files, and modified libraries fail fingerprint checks.

Open the XAPK as a ZIP archive and extract these four APKs into one directory:

- `com.PigeonGames.Phigros.apk`
- `config.arm64_v8a.apk`
- `UnityDataAssetPack.apk`
- `UnityStreamingAssetsPack.apk`

With Python 3.11 or later, prepare a **new** output directory:

```bash
python tools/stage_global_4_1_0_1.py "Phigros APK/extracted-4.1.0.1" "Phigros APK/staged-global-4.1.0.1"
python tools/verify_global_4_1_0_1.py "Phigros APK/staged-global-4.1.0.1"
```

The staging tool extracts and merges assets, joins Unity `.splitN` files numerically, and checks library/metadata fingerprints. Do not manually copy only the asset folders. It never overwrites an existing output directory. A failed run can leave a partial directory; use a fresh destination for a retry. Keep the original archives.

Game files belong outside version control; the example `Phigros APK/` directory is ignored.

## Build

Requirements: devkitPro, devkitA64, libnx, and the Switch SDL2, Mesa, libdrm_nouveau, libpng, and zlib packages. This video development branch additionally requires `switch-ffmpeg` and its dependencies. The tested toolchain uses devkitA64 r30 and libnx 4.12.0. Configure `DEVKITPRO` for your installation.

From a devkitPro shell:

```bash
make -j2
```

For Windows MSYS2 projects in a path containing spaces:

```bash
make -j2 'CURDIR=$(shell cygpath -ams .)'
```

Output: `phigros_nx.nro` (`4.1.0.1-video14`).

## Install and run

Add the built NRO to the staged directory, then copy that directory to the SD card:

```text
sdmc:/switch/phigros-global/
  phigros_nx.nro
  libmain.so
  libunity.so
  libil2cpp.so
  libnativeaudioe7.so
  assets/
```

Launch using **title override** for full application memory. The first launch may take longer while the loader builds `assets.nxpack`; successful conversion can replace loose assets with the pack.

Back up `prefs.kv` before updates or save migration. For an NRO-only update using the same game distribution, retain the existing asset pack and preferences. Compatibility with older saves is not generally guaranteed.

Routine logging and periodic thread snapshots are disabled. Important events and crashes can still write `debug.log` in the game directory. Include the version, reproduction steps, and log in problem reports; do not upload saves or game files.

## Development checks

```bash
python -m unittest discover -s tools -p 'test_*.py'
python tools/verify_global_4_1_0_1.py "Phigros APK/staged-global-4.1.0.1"
```

Native host regression tests use an existing MSVC installation and skip on machines without it. The video branch adds checks for bounded media reads, decoder queues, surface ownership and deferred frame notifications. See the [porting notes](docs/global-4.1.0.1-porting.md) for implementation details and validation limits. Internal offsets must not be reused with another game build.

## Credits and license

Thanks to 6eone6, ChanseyIsTheBest, and the upstream loader contributors: Andy Nguyen, fgsfds, TheOfficialFloW, the PvZ Fusion NX contributors, and the Zookeeper DX / Very Little Nightmares ports. Existing copyright notices are retained.

Loader source uses the [MIT license](LICENSE). Phigros and its game content remain the property of their respective rights holders; this license does not grant redistribution rights to those files.
