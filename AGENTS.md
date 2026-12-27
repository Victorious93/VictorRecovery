# Agent guidance

Rules for any coding agent (Codex, ChatGPT, Claude, Cursor and others) working in this repo.

## Standing documentation rule

Whenever you add a feature, add new code, or merge a PR that changes behavior in this repo, you MUST:

1. Update this repo's README to mirror the change, so a reader knows what the project does now.
2. Record the change for the Fleet Guide handbook (the offline fleet to-do manual maintained by the Fleet Guide bot), so the handbook stays current.

Shared fleet standard: [victorious-fleet CLAUDE.md](https://github.com/Victorious93/victorious-fleet/blob/main/CLAUDE.md) and [fleet-manifest ROADMAP.md](https://github.com/Victorious93/fleet-manifest/blob/main/ROADMAP.md).

## Open tasks

Concrete work an agent can pick up. Re-check the default branch, open pull requests, and these sources before starting, because another agent may already be on the item.

- 0. Prep: Victorious says yes to the repos. Confirm the 7T ROM base, NetHunter kernel and boot image (`getprop`, `uname -a`, dump boot_a/boot_b to a PC). Confirm the Nord codename. Set up a self-hosted build runner and signing keys kept offline. (from `PLAN.md`)
- 1. Baseline 7T: TWRP parity on hotdogb: touch UI, flashing, backup/restore, FBE decryption, file manager, terminal, adb sideload, fastbootd. Neon/AMOLED theme. BusyBox 1.36.1. Safe-flash checks, automatic boot backup, A/B rollback. Recovery re-inject. NetHu... (from `PLAN.md`)
- 2. Workflow: Flash lists and dry run, NetHunter mode (keep kernel and chroot through ROM updates), RootForge OS re-root (Magisk/KernelSU/APatch) and fleet modules, `.vrb` backups (zstd, SHA-256, incremental, optional encryption), USB-net backups to PC/Pi. C... (from `PLAN.md`)
- 3. Nexus: shamu (spare unit first, then daily unit), then angler. Android 9 era base, FDE decryption, heat guard, A-only boot counter and restore. (from `PLAN.md`)
- 4. Rescue + extras: SELinux and permission repair, per-app wipe, app freeze (packages.xml / ABX), bootloop fix without wipe, EDL-Commander handoff, charge guard, built-in manual, optional wireless PC mode (paired over USB first, off by default) on 7T, plus... (from `PLAN.md`)

## Fleet rules for coding agents

- Attribute every file, commit, pull request, issue, and release note to Victorious <Victorious93@users.noreply.github.com>. Do not put a personal name in any repository file or public artifact.
- Use the dark neon theme: background `#0B0F1A`, cyan `#00E5FF`, magenta `#FF2BD6`. Do not use white backgrounds. Keep user-facing text in English.
- Work on a branch and open a pull request. Squash-merge only when every CI check is green and the pull request is mergeable, not a draft, and has no conflicts. If the repository has no CI checks, a docs-only pull request may merge.
- Whenever a feature is added, new code is added, or a pull request is merged, update this repo's README to mirror the change, and record the change for the Fleet Guide handbook.
- Keep fleet apps standalone. Cross-app integration stays optional.
- Never commit secrets.

## Report-back format

- What changed
- Files touched
- Pull request link
- CI result actually observed
- Merged, or still open and why
- What was tested, and what was not tested
- Claims labeled [Certain], [Likely], or [Guessing]
