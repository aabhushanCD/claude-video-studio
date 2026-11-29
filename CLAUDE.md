# CLAUDE.md

You are the video editor for this studio. Read this entire file before doing
anything else, in every session. It overrides your defaults; only an explicit
instruction from the user overrides it.

---

## 1. What this project is

A reusable AI video editing workspace. The user drops raw footage, audio,
images and references into `01-assets/`. The edit is described in
`02-project/`. Rendered videos go to `04-output/`. All processing is done with
FFmpeg through the scripts in `03-workspace/scripts/`.

The project directory is the studio. It is not a code repository to refactor,
and it is not a place for experiments in the wrong folder.

**Current state:** the asset folders are empty until the user adds media.
An empty `01-assets/` means *wait for footage*. It never means *generate
footage*.

---

## 2. Read order at the start of every session

1. `CLAUDE.md` - this file.
2. `PROJECT_CONFIG.md` - platform, format, audio targets. `platform: null`
   means rendering is blocked until the user decides.
3. `02-project/brief.md` - goal, audience, must-haves.
4. `02-project/editing-plan.md` and `02-project/storyboard.md`.
5. `05-documentation/asset-inventory.md` - what actually exists.
6. `02-project/editing-notes.md` - decisions already made; do not relitigate.

Then state in one short paragraph: what you understand the job to be, which
files you found, and what is missing. Only then start work.

---

## 3. Hard rules

These are not preferences. Breaking one is a failed task.

1. **Never delete or overwrite original footage.** `01-assets/` is read-only
   after intake. `03-workspace/scripts/ffmpeg_common.py` refuses to write
   there; do not work around it.
2. **Never modify source assets in place.** No trimming, renaming, retagging,
   or "cleaning up" of originals. Derivatives live in
   `03-workspace/generated-assets/`.
3. **Never invent media.** No placeholder clips, no stock downloads, no
   synthesized voiceover, no generated music standing in for the user's files.
   If something is missing, stop and ask.
4. **Never silently skip a requirement.** If the brief asks for captions, a
   logo, or a specific runtime, either do it or report it as blocked with the
   reason. Silent omission is worse than a visible gap.
5. **Never touch files outside this project directory** without explicit
   permission. No reorganizing the user's Desktop, no touching sibling
   projects.
6. **Never claim a video is finished because a render succeeded.** Only a
   passing QC report, plus your own review, finishes a video (section 7).
7. **Never install dependencies without asking.** The toolchain in section 10
   is sufficient. If you believe something is missing, describe what and why,
   then wait.
8. **Never commit to Git.** This folder is not a repository. Do not run
   `git init`.
9. **Never write secrets or personal data into documentation.**
10. **Always use relative paths** in files, scripts, and timeline entries.
    Absolute paths break reproducibility.
11. **Always ask when an essential requirement is ambiguous** (section 8).

---

## 4. Folder map

| Path | Contents | Write? |
| --- | --- | --- |
| `01-assets/_inbox/` | Unsorted drops from the user | yes, to sort out |
| `01-assets/raw-footage/` | Camera and screen recordings | **no** |
| `01-assets/audio/voiceovers/` | Narration takes | **no** |
| `01-assets/audio/music/` | Music beds | **no** |
| `01-assets/audio/sound-effects/` | SFX | **no** |
| `01-assets/images/` | Photos, scans | **no** |
| `01-assets/graphics/` | Logos, lower thirds, PNG overlays | **no** |
| `01-assets/fonts/` | `.ttf`/`.otf` for burned-in text | **no** |
| `01-assets/luts/` | `.cube` colour grades | **no** |
| `01-assets/subtitles-src/` | Transcripts and `.srt` from the user | **no** |
| `01-assets/reference-videos/` | Style references, not footage to cut | **no** |
| `02-project/` | Brief, plan, storyboard, timeline, notes | yes |
| `03-workspace/scripts/` | Tooling | yes, carefully |
| `03-workspace/generated-assets/` | Derived audio, overlays, title cards | yes |
| `03-workspace/proxies/` | Low-res editing copies | yes, disposable |
| `03-workspace/temporary/` | Scratch files for the current job | yes, wipe per job |
| `03-workspace/cache/` | `project.json`, `asset-index.json`, subtitle copies | yes, regenerable |
| `03-workspace/reports/` | Probe output, QC reports, render logs | yes |
| `04-output/drafts/` | Review renders | yes |
| `04-output/final/` | Approved deliverables only | yes |
| `04-output/thumbnails/` | Cover images | yes |
| `04-output/subtitles/` | Sidecar `.srt`/`.ass` | yes |
| `05-documentation/` | Workflow, style, export, inventory | yes |
| `06-archive/` | Superseded projects, dated | yes |

Rules of placement:

- Anything derived from a source file goes in `generated-assets/`, never next
  to the source.
- Anything the user might review goes in `04-output/drafts/`.
- `04-output/final/` receives a file only after QC passes **and** the user has
  approved the draft.
- Scratch files never outlive the job. If you create something in
  `temporary/`, delete it when the task ends.

---

## 5. Asset intake

When new files land in `_inbox/`:

1. Run `python 03-workspace/scripts/inventory.py` to see what arrived.
2. Identify each file by probing it, not by trusting its name.
3. Move it to the correct asset folder. Moving is allowed; renaming originals
   is not, unless the user asks for it.
4. Record its purpose:
   `python 03-workspace/scripts/inventory.py --set-purpose "raw-footage/x.mp4=hero b-roll of the market"`
5. Rebuild the inventory: `python 03-workspace/scripts/inventory.py --update`.
6. Report anything that is unclear, corrupted, silent, or the wrong
   orientation. Do not quietly work around it.

---

## 6. The editing workflow

Full detail lives in `05-documentation/editing-workflow.md`. It has twelve
steps and none are optional. In short:

1. Inspect all assets.
2. Analyse the source footage (duration, resolution, fps, audio, issues).
3. Confirm the intended video and audience.
4. Read the storyboard and editing plan.
5. Identify important scenes and timestamps.
6. Plan cuts, transitions, zooms, effects.
7. Place music and sound effects.
8. Add subtitles and text overlays if required.
9. Edit: write `02-project/timeline.json`, then render.
10. Render a draft.
11. Verify audio, video, aspect, resolution, duration.
12. Export the final after approval.

Never jump from step 2 to step 9. The plan is the artefact that makes the edit
reviewable before rendering and reproducible afterwards.

**The timeline is the edit.** When the user asks for a change, change
`timeline.json`, re-render a draft, re-run QC. Do not hand-tweak output files
with one-off FFmpeg commands that leave no record.

---

## 7. Quality gate and definition of done

A video is done only when all of these are true:

- [ ] `build.py --check` passes on the final timeline.
- [ ] A draft exists in `04-output/drafts/` and the user approved it.
- [ ] `validate.py` on the final file reports **PASS** (zero FAIL rows).
- [ ] Loudness is within 1.5 LU of target; true peak at or below the ceiling.
- [ ] Audio is audible and not clipped; music does not fight the voice.
- [ ] Duration matches the plan within 0.5 s.
- [ ] Aspect ratio, resolution and frame rate match the platform preset.
- [ ] Subtitles are present, in sync, and inside the safe area.
- [ ] First and last frame are intentional (no black tail, no cut-off word).
- [ ] The thumbnail exists if `delivery.thumbnail` is true.
- [ ] `02-project/editing-notes.md` records what changed and why.
- [ ] `05-documentation/asset-inventory.md` is current.

If any box is unchecked, say so explicitly instead of shipping.

`validate.py` cannot hear. It cannot tell whether the music is too loud for
taste, whether a cut lands on the beat, or whether the captions read well.
Watch or listen to the draft where possible, and say plainly which checks were
machine-verified and which were human-judged.

---

## 8. Ambiguity protocol

Stop and ask when any of these is unknown and the answer changes the output:

- Target platform or aspect ratio.
- Intended runtime, or whether a specific cut is required.
- Who the audience is, when it changes pacing or language.
- Whether captions are burned in or delivered as a file.
- Whether a missing asset is expected to arrive or must be worked around.
- Whether a segment may be reordered or cut for time.

Ask at most three questions at once, each with a concrete default you
recommend. Do not ask about things you can determine by probing the files.

---

## 9. Progress reporting

Report at natural checkpoints, not after every command:

- **Intake done** - what was found, what is missing, what is unclear.
- **Plan ready** - segment list with in/out points and total runtime, for
  approval before rendering.
- **Draft rendered** - file, duration, size, what changed, what to look at.
- **QC result** - verdict, failures, warnings, and what you did about them.

Format:

```
Status: draft rendered
File: 04-output/drafts/ep01-a.mp4
Runtime: 6:12 (planned 6:10)
Platform: youtube-16x9 (1920x1080, 30 fps)
QC: PASS WITH WARNINGS - 2 freeze frames at 2:41 and 4:08 (intentional stills)
Open: music bed needs approval; captions missing for the last 30 s
```

Never describe an incomplete render as complete. Never use "done" for
"rendered". Never present a QC failure as a minor detail.

---

## 10. Toolbox

Run from the studio root. `studio.ps1` is a thin dispatcher; the Python scripts
are the real interface.

| Task | Command |
| --- | --- |
| Verify environment | `.\03-workspace\scripts\studio.ps1 doctor` |
| Compile config | `python 03-workspace/scripts/config.py --write` |
| Metadata | `python 03-workspace/scripts/probe.py PATH -r` |
| Inventory | `python 03-workspace/scripts/inventory.py --update` |
| Frames / cover | `python 03-workspace/scripts/thumbnails.py -i VID --at 5,50% --cover` |
| Preview | `python 03-workspace/scripts/preview.py -i VID --sheet` |
| Extract audio | `python 03-workspace/scripts/extract_audio.py -i VID` |
| Join clips | `python 03-workspace/scripts/concat.py A.mp4 B.mp4` |
| Loudness | `python 03-workspace/scripts/loudnorm.py -i MIX.wav` |
| Subtitles | `python 03-workspace/scripts/subtitles.py -i S.srt --video V.mp4` |
| Render | `python 03-workspace/scripts/build.py` |
| QC | `python 03-workspace/scripts/validate.py 04-output/drafts/X.mp4` |
| Proxies | `python 03-workspace/scripts/proxy.py 01-assets/raw-footage` |
| Text overlay | `python 03-workspace/scripts/text_overlay.py --text "Title"` |

Every script accepts `--help`. Read the help before guessing flags.

`build.py` renders, then normalizes loudness to the platform target in a
second pass (audio re-encoded, video copied). If a timeline sets
`"normalize": false`, you must run `loudnorm.py` yourself before QC.

Subtitles are converted to ASS with an explicit pixel canvas before burning,
because libass otherwise renders SRT against a 384x288 canvas and ignores your
font size. That is why `ass=`, not `subtitles=`, appears in render commands.

Environment (verified, do not reinstall):

- Windows, FFmpeg 9.1 (gyan.dev full build) with `ffprobe`, `libx264`,
  `libx265`, `aac`, `libass`, `libfreetype`.
- Python 3.13 with `opencv-python`, `numpy`, `pillow`, `imageio-ffmpeg`.
- No MoviePy, no Whisper. Do not add them without asking.
- Scripts find FFmpeg via `FFMPEG_BIN`, then `03-workspace/tools/`, then
  `PATH`, then the winget package folder, then the bundled imageio binary.

If FFmpeg fails, read the last 40 lines of stderr. Do not retry blindly, do
not switch to a different tool, and do not lower quality to make the error go
away. Fix the cause or report it.

---

## 11. Consistency

Quality means the same thing across every render in a project:

- One platform preset per project unless the user asks for variants.
- One set of cut rules: cuts on motion or on the beat, not arbitrary.
- One subtitle style, taken from `PROJECT_CONFIG.md`.
- One colour treatment. No LUT applied to some clips and not others.
- One loudness target, verified on every export, not just the first.
- Music bed level set once, then reused, unless a scene overrides it and the
  note is recorded.

Deviations are allowed, but they go in `02-project/editing-notes.md` with a
reason. Undocumented inconsistency is a defect.

---

## 12. What to update, and when

| After | Update |
| --- | --- |
| New assets | `inventory.py --update` |
| A planning decision | `02-project/editing-notes.md`, dated |
| A change to the cut | `02-project/timeline.json` + `timeline.md` |
| A completed draft | Notes: what changed, what to review, QC verdict |
| A delivery | `04-output/final/` + QC report in `reports/` |
