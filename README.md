# AI Video Studio

A workspace that an AI agent (Claude) can operate safely: predictable folders,
an explicit contract in `CLAUDE.md`, a config file that is the single source of
truth, and FFmpeg scripts with a quality gate that refuses to call a render
"finished" until it has been verified.

Nothing is rendered yet, and there is no sample footage. Add your media, set
the platform, and the studio is ready.

---

## Quick start

```powershell
# 1. Verify the toolchain
.\03-workspace\scripts\studio.ps1 doctor

# 2. Set the delivery target (required before any render)
python 03-workspace/scripts/config.py --set platform=youtube-16x9

# 3. Drop footage into the inbox, then see what you have
python 03-workspace/scripts/inventory.py --update
python 03-workspace/scripts/probe.py 01-assets/raw-footage -r

# 4. Write the plan, then render
python 03-workspace/scripts/build.py --check
python 03-workspace/scripts/build.py --dry-run

# 5. Verify before delivering
python 03-workspace/scripts/validate.py 04-output/drafts/your-video.mp4
```

Open the folder with Claude and it reads `CLAUDE.md` first. For the handover
instructions, see `START-HERE.md`.

---

## Structure

```
01-assets/        source media - read-only after intake
02-project/       brief, plan, storyboard, timeline, notes
03-workspace/     scripts, generated assets, proxies, cache, reports
04-output/        drafts, final, thumbnails, subtitles
05-documentation/ workflow, style guide, export settings, inventory
06-archive/       superseded work
```

Full detail and write permissions: `CLAUDE.md` section 4.

---

## Documents

| File | Purpose |
| --- | --- |
| `CLAUDE.md` | Operating contract for the AI editor. Read first, always. |
| `PROJECT_CONFIG.md` | Authoritative settings: platform, format, audio, subtitles. |
| `START-HERE.md` | How to hand this folder to Claude. |
| `02-project/brief.md` | Goal, audience, must-haves. |
| `05-documentation/editing-workflow.md` | The 12-step process, with stop conditions. |
| `05-documentation/video-style-guide.md` | Platform presets and craft rules. |
| `05-documentation/export-settings.md` | Exact FFmpeg settings per platform. |
| `05-documentation/asset-inventory.md` | Generated asset list. Do not hand-edit. |
| `05-documentation/troubleshooting.md` | Common FFmpeg and workflow failures. |

---

## Toolchain

Verified on this machine:

| Component | Version |
| --- | --- |
| FFmpeg / FFprobe | 9.1 full build (gyan.dev), via winget `Gyan.FFmpeg` |
| Python | 3.13 |
| Libraries | `opencv-python`, `numpy`, `pillow`, `imageio-ffmpeg` |
| Encoders | `libx264`, `libx265`, `h264_nvenc`, `aac`, `libmp3lame`, `libopus`, `prores` |
| Subtitles | `libass`, `libfreetype` |

No MoviePy, no Whisper, no extra installs. The scripts use FFmpeg directly,
which keeps behaviour explicit and reproducible.

---

## Design principles

1. **Sources are immutable.** Derivatives are separate files, always.
2. **The plan is reviewable before it is rendered.** `timeline.json` is a small
   text file you can read and approve.
3. **The render is reproducible.** Same timeline and config produce the same
   file.
4. **Success is verified, not assumed.** `validate.py` decodes the output and
   compares it to the spec.
5. **Missing information is asked for, never invented.**
