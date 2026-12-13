/* Global Phigros 4.1.0.1, Unity 2022.3.62f2 (7670c08855a9).
 * Recovered from this libunity.so: GNU Build ID 2a941de0878f2358.
 * JNI methods come from relocated registration triples; JNI_OnLoad is exported.
 * Verify with tools/verify_global_4_1_0_1.py before changing these addresses.
 */
#ifndef UNITY_ENTRYPOINTS_H
#define UNITY_ENTRYPOINTS_H

#include <stdint.h>
#include "so_util.h"

/* ---- JNI_OnLoad (from .dynsym, not the reloc walk) ---------------------- */
#define OFF_JNI_OnLoad                    0x7575d8 /* (JavaVM*,reserved)->jint */

/* ---- drive-critical ----------------------------------------------------- */
#define OFF_initJni                       0x7567d4 /* (env,thiz,Context)                  */
#define OFF_nativeRecreateGfxState        0x756a08 /* (env,thiz,int,Surface)  set surface */
#define OFF_nativeSendSurfaceChangedEvent 0x756a70 /* (env,thiz)                          */
#define OFF_nativeRender                  0x756ac8 /* (env,thiz)->Z  per-frame; false=stop*/
#define OFF_nativeInjectEvent             0x756b28 /* (env,thiz,InputEvent,int)->Z  INPUT  */
#define OFF_nativePause                   0x756870 /* (env,thiz)->Z                       */
#define OFF_nativeResume                  0x7568d4 /* (env,thiz)                          */
#define OFF_nativeFocusChanged            0x7569b4 /* (env,thiz,Z)                        */
#define OFF_nativeDone                    0x7567e0 /* (env,thiz)->Z  shutdown             */
#define OFF_nativeApplicationUnload       0x756964 /* (env,thiz)                          */
#define OFF_nativeLowMemory               0x75691c /* (env,thiz)                          */
#define OFF_nativeOrientationChanged      0x757520 /* (env,thiz,int,int)                  */

/* ---- messaging / misc --------------------------------------------------- */
#define OFF_nativeUnitySendMessage        0x757134 /* (env,thiz,String,String,byte[])     */
#define OFF_nativeMuteMasterAudio         0x757344 /* (env,thiz,Z)                        */
#define OFF_nativeGetNoWindowMode         0x757580 /* (env,thiz)->Z                       */
#define OFF_nativeIsAutorotationOn        0x7572e4 /* (env,thiz)->Z                       */
#define OFF_nativeSetLaunchURL            0x7573a0 /* (env,thiz,String)                   */
#define OFF_nativeHidePreservedContent    0x7574d8 /* PRESENT in 62f2 (absent in FN's 0f1)*/

/* ---- soft keyboard (all 8 present) -------------------------------------- */
#define OFF_nativeSetInputArea                0x756e1c
#define OFF_nativeSetKeyboardIsVisible        0x756e9c
#define OFF_nativeSetInputString              0x756ef4
#define OFF_nativeSetInputSelection           0x756f94
#define OFF_nativeSoftInputClosed             0x7570e4
#define OFF_nativeSoftInputCanceled           0x756ffc
#define OFF_nativeSoftInputLostFocus          0x75704c
#define OFF_nativeReportKeyboardConfigChanged 0x75709c
#define OFF_nativeGetSoftInputType            0x72c5f8 /* table @0x126c998          */

/* ---- aliases / absent --------------------------------------------------- */
/* The core calls nativeSendSurfaceChanged; this build only has the *Event
 * spelling, which is the same function. Same alias the core already uses. */
#define OFF_nativeSendSurfaceChanged      OFF_nativeSendSurfaceChangedEvent

/* nativeRestartActivityIndicator: ABSENT in this build. Declared by the core
 * but never called from main.c -- dead. Do NOT call. */
#define OFF_nativeRestartActivityIndicator 0x0

/* ---- engine entry-point signatures --------------------------------------
 * These describe the JNI calling convention (env, thiz, ...) that main.c drives
 * the engine through. Carried over unchanged from the loader core -- the
 * signatures come from the JNINativeMethod table above and are identical
 * across the whole 2022.3 line. */
typedef void     (*fn_initJni)(void*,void*,void*);
typedef void     (*fn_gfxstate)(void*,void*,int32_t,void*);
typedef void     (*fn_v)(void*,void*);
typedef uint8_t  (*fn_z)(void*,void*);
typedef void     (*fn_vz)(void*,void*,int32_t);
typedef uint8_t  (*fn_inject)(void*,void*,void*,int32_t);
typedef void     (*fn_orient)(void*,void*,int32_t,int32_t);

/* link-time offset -> runtime address (the .so links at base 0) */
#define UNITY_RESOLVE(mod, off) ((void*)((uintptr_t)(mod).load_virtbase + (off)))

/* ===========================================================================
 * Drive sequence (what the Java UnityPlayer does; main.c does it here):
 *
 *   initJni(env, thiz, fake_context);                   // early init
 *   nativeRecreateGfxState(env, thiz, 0, fake_surface); // give it the surface
 *   nativeSendSurfaceChangedEvent(env, thiz);           // engine builds GL state
 *   for (;;) {
 *       // input: nativeInjectEvent(env, thiz, motionEvent, deviceId);
 *       //        Phigros is finger-indexed multitouch -- see PORTING sec 7.
 *       if (!nativeRender(env, thiz)) break;            // false == engine wants out
 *   }
 *   nativeApplicationUnload(env, thiz);  nativeDone(env, thiz);
 * =========================================================================== */

/* ---- Swappy frame pacing (registered; we force-disable, see patch header) */
#define OFF_nOnChoreographer              0xded87c
#define OFF_nOnRefreshPeriodChanged       0xdefb7c
#define OFF_nSetSupportedRefreshPeriods   0xdef99c

/* ---- AndroidJavaProxy bridge (table @0x11e3800) -------------------------
 * TapTap SDK C# code registers AndroidJavaProxy callbacks. With no JVM these
 * are never driven, but jni_fake must not fault if libil2cpp reaches them.  */
#define OFF_nativeProxyInvoke             0x45cc20
#define OFF_nativeProxyFinalize           0x45cd54
#define OFF_nativeProxyLogJNIInvokeException 0x45cd9c
#define OFF_nativeProxyJNIFreeGCHandle    0x45ce18

/* ---- FMOD java bridge (table @0x11ef990) -- not driven; OpenSL shim used  */
#define OFF_fmodGetInfo                   0xfe8414
#define OFF_fmodProcess                   0xfe84dc
#define OFF_fmodProcessMicData            0xfe8568

/* ---- FYI: registered but never invoked by this port ----------------------
 *   ARCore        initializeARCore/pauseARCore/resumeARCore  @0x11e3178
 *   Camera2       initCamera2Jni/deinitCamera2Jni/...        @0x11e32b0
 *   HFP audio     nativeStatusQueryResult/initHFPStatusJni   @0x11e31f0
 *   volume/orient onAudioVolumeChanged/nativeUpdateOrientationLockState
 * Listed so nobody re-hunts them.                                          */

#endif /* UNITY_ENTRYPOINTS_H */
