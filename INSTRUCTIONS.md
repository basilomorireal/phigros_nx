# Installation instructions

This guide explains how to prepare your own Phigros game files and install the loader on a modded Nintendo Switch. The NRO alone cannot run the game.

## What you need

- A modded Nintendo Switch with custom firmware and hbmenu already working.
- A computer with Python 3.11 or newer.
- Your own legally obtained **Phigros Global 4.1.0.1 ARM64 XAPK (version code 162)**.
- The release's `phigros_nx.nro` and this repository's `tools` folder.

Only the exact supported distribution is accepted. Other versions, CN files, and modified libraries fail fingerprint checks. No APK/XAPK, game libraries, music, artwork, charts, or saves are included with this project.

## 1. Download the loader and tools

Download either `phigros_nx-debug-off.nro` for everyday play or `phigros_nx-debug-on.nro` for troubleshooting from this fork's **Releases** page. Rename the chosen file to `phigros_nx.nro`. Debug OFF disables all file logging, including crash logs. Debug ON retains video14's diagnostic logging.

On the repository's main page, select **Code → Download ZIP**, then extract the downloaded ZIP. The extracted repository contains the `tools` folder. Use the tools from the same release tag when available.

You do not need devkitPro or a compiler to use a prebuilt NRO.

## 2. Extract the XAPK

Open the `.xapk` with an archive manager, or rename a copy to `.zip` and extract it. Keep the original archive.

Inside the extracted repository, create a folder named `apk-input` and put these four APKs from the XAPK inside it:

```text
phigros_nx/
  tools/
  apk-input/
    com.PigeonGames.Phigros.apk
    config.arm64_v8a.apk
    UnityDataAssetPack.apk
    UnityStreamingAssetsPack.apk
```

Keep these four APKs intact. The preparation script opens them itself.

**A base APK alone is insufficient.** If you only have `com.PigeonGames.Phigros.apk`, you also need the matching ARM64 split and both asset-pack APKs from the same supported distribution. Do not mix versions.

## 3. Prepare the assets and libraries

Open a terminal in the extracted repository folder, where you can see `tools`. On Windows, you can open that folder in File Explorer, type `powershell` in the address bar, and press Enter.

Run:

```powershell
py -3 tools/stage_global_4_1_0_1.py "apk-input" "switch-ready"
```

If your Python installation uses `python` instead of `py`, run:

```powershell
python tools/stage_global_4_1_0_1.py "apk-input" "switch-ready"
```

The script extracts the game assets and libraries, including `libil2cpp.so`, merges the asset packs, joins Unity `.splitN` files in numerical order, and checks library/metadata fingerprints. You do not need to locate or extract each `.so` manually. Do not manually copy only an APK's `assets` folder.

`switch-ready` must be a **new directory**. The script refuses to overwrite an existing output directory. If preparation fails, read the error; a partial directory may remain. Use a fresh output directory for a retry and use that same directory in the verification command below.

## 4. Verify the prepared files

Run:

```powershell
py -3 tools/verify_global_4_1_0_1.py "switch-ready"
```

Use `python` instead of `py -3` if needed.

Continue only if verification passes. A fingerprint mismatch means the files do not match the supported distribution; do not bypass the check or substitute libraries from another version.

## 5. Copy the files to your SD card

Put the downloaded `phigros_nx.nro` inside `switch-ready`. Copy that folder's contents into `switch/phigros-global/` on your Switch SD card:

```text
SD card/
  switch/
    phigros-global/
      phigros_nx.nro
      libmain.so
      libunity.so
      libil2cpp.so
      libnativeaudioe7.so
      assets/
```

Keep all four libraries beside the NRO. Preserve the complete contents and directory structure of `assets/`. Copy into a new installation folder to avoid mixing files from an older version.

## 6. Launch the game

Safely eject the SD card, insert it into your Switch, and boot your custom firmware.

Open hbmenu using **title override** for full application memory, rather than launching in applet mode. With a typical Atmosphere configuration, hold **R** while launching an installed game and continue holding it until hbmenu appears. Follow your custom firmware's configuration if its override controls differ.

Launch **Phigros**. The first launch can take longer while the loader creates `assets.nxpack`; let the conversion finish. Successful conversion can replace the loose assets with the pack. You do not need to download someone else's asset pack or save.

## Updates and troubleshooting

Back up `prefs.kv` before updating. For an NRO-only update supporting the same game distribution, replace `phigros_nx.nro` and retain your existing assets/asset pack and preferences. Compatibility with older saves is not generally guaranteed.

If preparation fails, check the four APK filenames and supported game version. If the game fails to launch, confirm verification passed, all four libraries are beside the NRO, and you used title override. With Debug ON, important events and crashes may write `debug.log` in the game directory. Debug OFF produces no log. Include the loader version, reproduction steps, and log when reporting a problem; do not upload game files or saves.

Igallta and Rrhar'il cutscene sequences have been verified on the video14 baseline. Other cutscenes and encrypted Chapter 9 content remain unvalidated. Extended-session and sleep/resume reliability have not been established. See [README.md](README.md) for the current status and credits.
