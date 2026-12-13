# Global 4.1.0.1 porting notes

## Supported input

This loader targets the stock global ARM64 distribution, version code 162, using Unity 2022.3.62f2 and IL2CPP metadata version 31. Accepted SHA256 fingerprints are recorded in `source/phigros_assets.h` and `tools/verify_global_4_1_0_1.py`. Libraries and metadata are verified before loading or applying internal-address patches.

The staging tool joins 18 numeric split groups. The reference layout contains 3,083 asset files and 2,711 Android bundles. Packing uses the inherited runtime asset-pack implementation. Packed metadata must use the path-normalizing reader, not the relative-key-only reader.

## Compatibility changes

- Recovered Unity JNI entry points, allocator patch sites, IL2CPP VM/GC globals, and audio/pacing sentinels for this exact build. Offline checks verify the associated binary evidence. Installed patches check their expected instructions and write-back where implemented.
- Removed the inherited forced-CN language hook.
- Redirected `Application.streamingAssetsPath` to the local pack-backed assets directory.
- Preserved Java object/class identities for game-specific JNI shims and supplied the NativeAudio device-info fields and a real empty output-device array.
- Preserved reflected field declaring classes, signatures, and IDs through Unity's reflection sequence. This corrected the startup failure associated with missing/unusable chapter cards. Diagnostic assertions exercise the full reflection round trip.
- Supplied the offline TapTap bridge object without claiming a logged-in user session.
- Connected the managed-exception logger through the defined IL2CPP throw PLT slot. Its assembly tail branch restores arguments, link register, and stack before stock exception propagation. Stack-scan candidates are hints, not reconstructed call stacks.

## Stability and runtime overhead

Failed OC commits propagate errors from mmap/mprotect instead of advertising partially backed ranges as usable. Diagnostics include the kernel result and mapping addresses. Host regression checks compile the actual caller paths with injected failures; reverting either old false-success behavior fails the corresponding check.

Routine SD logging, JNI approximation chatter, and periodic thread-context snapshots are disabled. GC recovery and crash/important-event logging remain available. Important messages no longer temporarily change the routine-logging flag, avoiding a race that could re-enable verbose logging. The real note function is covered by a native host regression test.

The existing GC bridge and recovery behavior are retained. A prior diagnostic run crashed in SDL/libnx audio update code after a mapping failure; their causal relationship was not established. The tester subsequently reports no crash and resolved menu lag on crash-test 2 (`4.1.0.1-stab2`). This is bounded hardware evidence, not a guarantee against future crashes.

## Validation limits

The development baseline passes the Switch cross-build, offline verification against the supported game files, and 13 host tests. Native host checks require the MSVC setup named in the tests and skip elsewhere.

Broader Switch configurations, longer sessions, and HOME/sleep/resume need more testing. Story video remains unsupported. The encrypted Chapter 9 bundle path has produced a PKCS7 padding error and is not considered validated. No password, decryption, or content-unlock bypass is included.

Record the exact NRO version and reproduction steps in reports. Back up saves before testing. Keep proprietary archives, extracted files, reverse-engineering dumps, logs, saves, and local agent configuration outside commits.
