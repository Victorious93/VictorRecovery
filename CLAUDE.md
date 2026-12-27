# CLAUDE.md — VictorRecovery

Notes for AI coding agents working in this repository. The plan is [PLAN.md](PLAN.md) (phases, per-device risk,
decisions and open questions); the design is [docs/DESIGN.md](docs/DESIGN.md); devices, research, boot-backup
integrity, the companion app and VictoriousOS integration each have a file in [docs/](docs/).

## What this repo is

A TWRP-based custom recovery, starting with the OnePlus 7T (`hotdogb`). This repo holds the build manifest work,
docs, CI and the Python validation scripts; the device tree lives in
`android_device_oneplus_hotdogb_victorrecovery`, and the Android app in `VictorRecovery-Companion`. The repo is
**public**. An image has been built in CI but has **never been booted on a device**.

## Hard rules — this can brick a phone

1. **Never claim a build works on a device** until someone has booted it there. Keep "built, not device tested"
   wording until then.
2. **Releases are drafts marked "untested"** until tested on that device (PLAN.md release rule). Do not publish,
   tag or flash anything without the owner's say-so.
3. **Only the exact device codename.** Build and document each image for one codename. Never relax the image
   checks in `scripts/verify_*.py` or the input validation in `scripts/recovery_build_metadata.py`.
4. **Keep the warnings.** The README's brick, bootloader-unlock and `fastboot boot`-first warnings stay.
5. **Upstream credit.** TWRP and other upstream code keep their licences; keep [CREDITS.md](CREDITS.md) and
   [NOTICE](NOTICE) accurate.
6. Merge only when CI is green and the owner approves (PLAN.md rule).

## Build and test

```sh
python3 -m unittest discover -s tests -p "test_*.py" -v    # validation scripts
```

CI: `validate-recovery-preflight.yml` runs those tests on PRs. `build-hotdogb.yml` is manual (`workflow_dispatch`
with manifest and device-tree branch inputs): it validates the inputs, records source provenance and builds the
recovery image.

## Where to start

PLAN.md "Open questions for Victorious" lists choices that still need the owner (runner, licence, ROM base and others).
Check which are answered in "Decisions recorded" before acting on any of them.

---
*Victorious Framework*

## Standing documentation rule

Whenever you add a feature, add new code, or merge a PR that changes behavior in this repo, you MUST:

1. Update this repo's README to mirror the change, so a reader knows what the project does now.
2. Record the change for the Fleet Guide handbook (the offline fleet to-do manual maintained by the Fleet Guide bot), so the handbook stays current.

Shared fleet standard: [victorious-fleet CLAUDE.md](https://github.com/Victorious93/victorious-fleet/blob/main/CLAUDE.md) and [fleet-manifest ROADMAP.md](https://github.com/Victorious93/fleet-manifest/blob/main/ROADMAP.md).
