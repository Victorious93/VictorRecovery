# VictorRecovery as the VictoriousOS recovery/rescue component

**Source integration plan — not an installation or flashing endorsement.**

## Verified baseline (29 November 2026)

- VictorRecovery has an experimental OnePlus 7T (`hotdogb`) TWRP-derived device tree and a separate Android companion skeleton.
- [CI build #45527914939](https://github.com/Victorious93/VictorRecovery/actions/runs/45527914939), run on 25 November 2026, completed successfully and uploaded a recovery image under the artifact name `recovery-hotdogb-experimental-untested`.
- The artifact archive contains a 79,450,112-byte Android boot/recovery image with boot header v2, 4 KiB pages and nonzero kernel and ramdisk. Its embedded `SHA256SUMS.txt` matches the image: `dc8fe4eb8cd09de1aad87759480f6820b108bfd5587a6f6a8407ed4ec870d5e3`.
- This verifies structural packaging and a self-consistent checksum **only**. No trusted release signature, device boot, decryption, backup/restore, OTA, recovery partition layout or rollback is verified.
- [VictoriousOS](https://github.com/Victorious93/VictoriousOS) has source-level ROM scaffolding for the same `hotdogb` codename, targeting LineageOS 24.0. It has not yet built or booted a complete ROM image.

## Experimental build provenance (future manual runs)

The manual GitHub Actions recovery build now validates its selected TWRP manifest
and device-tree branch names before syncing sources. Each subsequent build
artifact includes BUILD-PROVENANCE.json with the exact synchronized manifest,
device-tree and VictorRecovery repository commit SHAs, Actions run ID, image
digest, and explicit false status for boot testing, compatibility and flashing.

This is **CI-generated traceability, not cryptographic source attestation or
a signed release**. The older 25 November artifact predates this provenance
format and remains untested. The amended manual build workflow itself still
requires a successful rerun before these outputs are claimed as produced.

## Integration boundaries

1. **VictorRecovery** owns offline restore, backups, optional TWRP flash operations and future rescue diagnostics. It should continue to work independently of VictoriousOS.
2. **VictorRecovery-Companion** will be an optional owner-facing Android UI for local backups and verified recovery downloads. It must not auto-flash, silently unlock the bootloader, or grant root merely because the device has VictoriousOS.
3. **VictoriousOS** may advertise compatible recovery metadata and link the companion app, but must not bake the **Android 11-era TWRP device tree or its prebuilt kernel** directly into a LineageOS 24.0 ROM build.
4. **Victorious Flash / VictorLinux** may later inspect backup manifests and perform explicit, authenticated, user-approved transfer/restore steps. Remote actions remain off by default. No automatic network control of recovery is assumed.
5. **DroidCommand-AI** can help inspect a read-only probe report, compare checksums, guide the user and generate a checklist. A chatbot is not authority to flash partitions or bypass signature / device checks.

## Mandatory preflight before first hardware test

- Verify the exact phone model, variant, `ro.product.device`, running kernel, firmware, bootloader lock state, active slot, boot/recovery partition devices and dynamic-partition layout.
- Preserve the device's current boot, recovery, dtbo and vbmeta *where applicable*, and verify their hashes and a restoration procedure on an external PC. Never copy or publish private user data or keys.
- Check the chosen build's device assertions, kernel and ramdisk compatibility, file-based encryption and vendor keymaster/keymint support against the **actual** firmware.
- Resolve the device-tree `PLATFORM_SECURITY_PATCH` / `VENDOR_SECURITY_PATCH` placeholder values and cross-model OTA assertions before accepting builds as a release. A reported `2099-12-31` patch level does **not** prove any 2099-level security patches.
- Prefer a non-daily-driver test phone and a temporary `fastboot boot` test **only if supported for that exact partition/bootloader topology**. Do not assume every device or recovery image supports that command.
- Validate display, touch, storage mounting, FBE decryption, sideload, USB, backup/restore, boot slots, stock boot recovery and eventual OTA handling. Never run destructive tests on the daily driver.

## Compatibility decision matrix

| Component | Current status | Eligible for production integration? |
|---|---|---|
| Recovery TWRP 11-derived `hotdogb` image | CI built, untested on hardware | **No** |
| VictoriousOS LineageOS 24 `hotdogb` ROM | Manifest/product/service code, no full image | **No** |
| VictorRecovery-Companion | Debug APK built, launch screen only | **No recovery operations implemented** |
| Read-only artifact SHA-256/boot-header inspection | Implemented by `scripts/verify_recovery_artifact.py` | **Yes, as a necessary but insufficient preflight** |

Release labels must distinguish **source committed**, **image built**, **image structurally validated**, **booted on verified device**, **tested recovery functions**, and **signed production release**. Do not collapse those into one "ready" status.
