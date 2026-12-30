# LineageOS 23.2 device tree for the Lenovo Tab P11 (TB-J606F)

Unofficial, work in progress.

| | |
|---|---|
| Device | Lenovo Tab P11 TB-J606F (Wi-Fi), codename J606F |
| SoC | Qualcomm SM6115 (`bengal`), Adreno 610 |
| Android | 16 (LineageOS 23.2) on the Android 11 vendor (Lenovo S320383) |
| Base | Fxtec Pro1-X tree (same SoC), adapted to the Lenovo hardware |

## Repositories

- `device/lenovo/J606F`: this repository, with `patches/` for AOSP/LineageOS projects
- `vendor/lenovo/J606F`: [proprietary_vendor_lenovo_J606F](https://github.com/pablocpas/proprietary_vendor_lenovo_J606F)
- `kernel/lenovo/sm6115`: [android_kernel_lenovo_sm6115](https://github.com/pablocpas/android_kernel_lenovo_sm6115),
  branch `j606f-4.19.325` (LineageOS `kernel_fxtec_sm6115` 4.19.325 + the Lenovo drivers)

`manifests/j606f.xml` is a local manifest for all three.

## Build

```sh
repo init -u https://github.com/LineageOS/android.git -b lineage-23.2 --git-lfs
mkdir -p .repo/local_manifests && cp <this repo>/manifests/j606f.xml .repo/local_manifests/
repo sync
bash device/lenovo/J606F/patches/aplicar.sh
source build/envsetup.sh && breakfast J606F userdebug && m bacon
```

Build switches (environment variables):

| Variable | Default | Effect |
|---|---|---|
| `J606F_KERNEL` | `stock` | `stock`: Lenovo 4.19.157 prebuilt (`prebuilt/kernel`). `4.19.325`: the new kernel, from `prebuilt/kernel-4.19.325/` (Image.gz, dtb, modules), which you have to build from the kernel repo |
| `J606F_WIDEVINE_L3` | `false` | `true` forces Widevine L3 |
| `J606F_SELINUX_PERMISSIVE` | `false` | Permissive SELinux, only for debugging |

## Patches

`patches/<project path>/` holds what Android 16 needs on this old vendor and kernel:
`epoll_pwait2` and `close_range` fallbacks (bionic), BPF on 4.19 (Connectivity), sdcardfs
fallback (vold), non-fatal cgroup errors, Qualcomm perf HAL hints, and
`frameworks/av`: **SecureBuffer keeps its range**. Since `MediaCodecBuffer::setRange()`
uses `ABuffer::setRangeWithStatus()`, the range of secure buffers (no CPU-visible data)
is silently dropped, and the OMX secure decoder gets the whole buffer: green, corrupted
video or Venus crashes with Widevine L1. Devices on Codec2 do not use this path.

## Status

Releases use the 4.19.325 kernel (`J606F_KERNEL=4.19.325`).

Working: display, touch and pen, Wi-Fi, Bluetooth audio (SBC, AAC, aptX, aptX HD), speakers,
both cameras, flashlight, vibration, USB-C, charging, Widevine L1 (with the patch above).

Not confirmed on hardware yet:

- `frameworks/base/0060`: View based quick settings with the look of the new ones. The Compose panel of
  Android 16 drops many more frames on this tablet.
- `frameworks/base/0061`: quick settings tiles are no longer selected when the panel reaches full
  expansion. Upstream does it only to make the labels marquee, which 0060 replaces with an
  ellipsis. On the tablet, panel jank went from 4.34 % to 3.63 % of frames.
- `frameworks/base/0062`: the shade window is shown when the finger touches the status bar, and the
  notifications are drawn one by one while they are still transparent, instead of doing each of
  those in a single frame. The same change made on the SystemUI.apk of the 20261228-r2 release
  dropped 0 frames in 112 openings, against 50 without it. This source version has not been built yet.
- microSD: the driver for the BH201 bridge was missing up to the 20261110 release. It is now in
  the kernel, but nobody has tested it with a card.
- LDAC. The dock keyboard charging modes are not ported.

Known issue: some users get 0 Wi-Fi networks after installing
([#4](https://github.com/pablocpas/android_device_lenovo_J606F/issues/4)). Cause unknown.
