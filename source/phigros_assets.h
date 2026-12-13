/* Global Phigros 4.1.0.1 asset layout, measured from all three asset APKs.
 * tools/stage_global_4_1_0_1.py joins 18 split groups on the PC.
 * The staged assets contain 369 bin/Data files and 2711 Android bundles;
 * the local-only Addressables catalog references 2709 of those bundles.
 */
#ifndef PHIGROS_ASSETS_H
#define PHIGROS_ASSETS_H

#include <stdint.h>

typedef struct { const char *path; const char *sha256; } PhiGameFile;
static const PhiGameFile PHI_GAME_FILES[] = {
  { "libmain.so", "9348cd29bcdec5b677c7124b111a2ebb285bfd6550282619c8fd178f2982eb5d" },
  { "libunity.so", "a9bd48c730f223d8001b355a58d91ee2272bea6ba73e890660353a38815001e6" },
  { "libil2cpp.so", "97c576f40e414124aac69214d74e927229e4c8f3b2cbc56a3329ddab0c0d5a65" },
  { "libnativeaudioe7.so", "994d86b483b7154f04befecedc6bb30e9de39709238aad45bbc242c4476530d9" },
  { "assets/bin/Data/Managed/Metadata/global-metadata.dat", "ade18226f94032a99410d063161284fbdda145752122e78f8cc0bba22f24987c" },
};

/* ---- files that MUST exist, with their known sizes -------------------
 * size 0 means "presence only, do not size-check" (user may have a
 * different game version). A size mismatch is reported as a WARNING, a
 * missing file as a fatal error. */
typedef struct { const char *path; uint64_t size; const char *what; } PhiAssetReq;
static const PhiAssetReq PHI_REQUIRED_ASSETS[] = {
  { "assets/bin/Data/globalgamemanagers", 264420ull, "Unity engine entry point" },
  { "assets/bin/Data/globalgamemanagers.assets", 407260ull, "engine boot assets" },
  { "assets/bin/Data/Managed/Metadata/global-metadata.dat", 11288016ull, "IL2CPP metadata" },
  { "assets/bin/Data/unity_app_guid", 36ull, "app guid" },
  { "assets/aa/catalog.json", 4147364ull, "Addressables catalog" },
  { "assets/aa/settings.json", 1594ull, "Addressables settings" },
  { "assets/aa/AddressablesLink/link.xml", 10141ull, "Addressables link map" },
};
#define PHI_REQUIRED_ASSETS_N ((int)(sizeof(PHI_REQUIRED_ASSETS)/sizeof(PHI_REQUIRED_ASSETS[0])))

/* ---- Addressables ---------------------------------------------------- */
#define PHI_AA_ROOT          "assets/aa"
#define PHI_AA_CATALOG       "assets/aa/catalog.json"
#define PHI_AA_SETTINGS      "assets/aa/settings.json"
#define PHI_AA_BUNDLE_DIR    "assets/aa/Android"
#define PHI_AA_BUNDLE_COUNT  2711   /* staged files; catalog references 2709 */
#define PHI_AA_BUNDLE_EXT    ".bundle"

/* ---- totals, for the staging sanity check ---------------------------- */
/* Split out because bin/Data is the engine's own data -- scenes, resources,
 * IL2CPP metadata. A short bundle count means missing SONGS; a short bin/Data
 * means the engine has nothing to build a scene from and you get a black
 * screen with the render loop happily ticking. They fail differently and are
 * worth counting separately. */
#define PHI_ASSET_DATA_COUNT 369
#define PHI_ASSET_FILE_COUNT 3083
#define PHI_ASSET_TOTAL_BYTES 2804939222ull

#endif /* PHIGROS_ASSETS_H */
