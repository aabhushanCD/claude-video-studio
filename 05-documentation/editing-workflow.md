# Editing Workflow

The twelve steps below are the whole job. None are optional. Each has an
output that the next step depends on, and a stop condition that means *do not
continue*.

Claude runs this list in order and reports at the four checkpoints marked
**REPORT**.

---

## Step 1 - Inspect all available assets

**Purpose:** know what exists before planning anything.

```powershell
python 03-workspace/scripts/inventory.py --update
python 03-workspace/scripts/inventory.py
```

**Output:** `05-documentation/asset-inventory.md`, `cache/asset-index.json`.

**Do:** read the issue list. Sort anything in `_inbox/`. Record purposes for
files whose role is not obvious.

**Stop if:** `01-assets/` is empty. Ask the user for footage. Do not generate
placeholder media.

---

## Step 2 - Analyse the source footage

**Purpose:** find the constraints that will shape the edit.

```powershell
python 03-workspace/scripts/probe.py 01-assets/raw-footage -r --save footage
python 03-workspace/scripts/preview.py -i 01-assets/raw-footage/clip.mp4 --sheet
```

**Look for:** resolution, frame rate, variable frame rate, rotation metadata,
missing audio, clipping, long static takes, orientation mismatches, footage
that is too dark or too soft to use.

**Output:** notes in `02-project/scene-breakdown.md` and any concerns raised to
the user.

**Stop if:** the footage cannot reach the target resolution, or the frame rates
are incompatible in a way that will visibly judder. Say so before editing.

---

## Step 3 - Understand the intended video and audience

**Purpose:** the edit is wrong if it serves the wrong audience, even when it
renders perfectly.

Fill `02-project/brief.md` from the user's answers. If the platform is still
unset, ask. Then:

```powershell
python 03-workspace/scripts/config.py --set platform=youtube-16x9
python 03-workspace/scripts/config.py --write
```

**Stop if:** platform, runtime, or audience is unknown. All three change the cut.

---

## Step 4 - Read the storyboard and editing plan

**Purpose:** agree on structure before touching a timeline.

Read `02-project/brief.md`, `editing-plan.md`, `storyboard.md`. If they are
empty templates, draft them and get approval.

**Output:** an approved plan with a segment list and target runtime.

**REPORT:** "Plan ready" - segment list, in/out points, total runtime.

---

## Step 5 - Identify important scenes and timestamps

**Purpose:** turn raw footage into a shot list.

```powershell
python 03-workspace/scripts/thumbnails.py -i CLIP.mp4 --at 10,30,50,70 --grid --count 12
```

Record in `02-project/scene-breakdown.md`: timecode, what happens, quality,
usable or not, why. Use `HH:MM:SS.mmm` and be exact - these numbers become
`in`/`out` in the timeline.

**Stop if:** a scene the brief requires does not exist in the footage.

---

## Step 6 - Plan transitions, cuts, zooms, effects

**Purpose:** decide the grammar of the edit, not improvise it during render.

Rules of thumb (details in `video-style-guide.md`):

- Cut on motion or on a beat, not mid-gesture.
- Hard cuts are the default. Dissolves mean a passage of time.
- Zoom is a reframe tool, not decoration. Max ~8% over two seconds.
- Effect count per minute stays low; every effect must have a reason.

**Output:** transition and effect choices recorded per segment in
`02-project/editing-plan.md` and `timeline.json`.

---

## Step 7 - Add background music and sound effects

**Purpose:** audio carries the video. Plan it, do not sprinkle it.

- Music bed at roughly `audio.music_gain_db` (-18 dB under voice to start).
- Duck under narration rather than lowering the whole track.
- SFX only where the picture implies a sound.
- Never use music the user did not supply or license.

```powershell
python 03-workspace/scripts/extract_audio.py -i CLIP.mp4
python 03-workspace/scripts/loudnorm.py -i MIX.wav --lufs -14
```

**Stop if:** the user asks for music that is not in `01-assets/audio/music/`
and has not supplied a licence.

---

## Step 8 - Add subtitles and text overlays

**Purpose:** make the video readable with sound off, and consistent with the
brand.

```powershell
python 03-workspace/scripts/subtitles.py -i TALK.srt --convert
python 03-workspace/scripts/subtitles.py -i TALK.srt --video draft.mp4 -o subbed.mp4
python 03-workspace/scripts/text_overlay.py --text "Chapter 1" --subtext "Kathmandu"
```

Check: reading speed, line length (max ~42 characters per line), safe area,
sync drift, punctuation, capitalisation, names spelled correctly.

**Stop if:** captions are required but no transcript exists. Transcribing is a
separate decision - ask before adding any speech-to-text dependency.

---

## Step 9 - Perform the edit

**Purpose:** express the plan as a reproducible timeline.

Edit `02-project/timeline.json` (schema in the file header and in
`export-settings.md`). Then:

```powershell
python 03-workspace/scripts/build.py --check
python 03-workspace/scripts/build.py --dry-run
```

The dry run prints the exact FFmpeg command. Read it. If it is wrong, fix the
timeline, not the command.

**Stop if:** `--check` reports a missing source, an out point past the end of a
clip, or a segment too short for its transition.

---

## Step 10 - Render a draft

```powershell
python 03-workspace/scripts/build.py
```

Drafts go to `04-output/drafts/` and are allowed to be imperfect. Naming:
`<project>-draft-<letter>.mp4`, so revisions are traceable.

**REPORT:** "Draft rendered" - file, runtime, size, what changed, what to look at.

Loudness is normalized automatically after the encode (audio only, video
copied). That is not optional for delivery; do not disable it to save time.

**Stop if:** the render fails. Read the last 40 lines of stderr, fix the cause,
re-run. Do not lower quality settings to make an error disappear.

---

## Step 11 - Verify audio, video, aspect ratio, resolution, duration

```powershell
python 03-workspace/scripts/validate.py 04-output/drafts/ep01-a.mp4 --expected-duration 372.4
```

This is the gate. It checks resolution, aspect, fps, codecs, pixel format,
audio channels and rate, duration, loudness, true peak, silence, black frames
and freeze frames.

Machine checks are necessary but not sufficient. Also confirm by eye and ear:

- Does the first frame look intentional?
- Do cuts land where they should?
- Are captions legible against every background?
- Is the music audible without competing with the voice?
- Is anything clipped, cropped, or squashed?

**REPORT:** "QC result" - verdict, failures, warnings, what you did.

**Stop if:** any FAIL. Fix, re-render, re-validate. Do not proceed to step 12.

---

## Step 12 - Export the final video

Only after QC passes **and** the user approves the draft.

1. Set `"draft": false` in the timeline.
2. Render to `04-output/final/` with the final name.
3. Run `validate.py` again on the final file. Never assume the final is
   identical to the draft.
4. Confirm the checklist in `02-project/qc-checklist.md`.
5. Create the thumbnail if `delivery.thumbnail` is true.
6. Write the delivery note in `02-project/editing-notes.md`.
7. Archive superseded drafts to `06-archive/`.

**REPORT:** final file, runtime, size, QC verdict, thumbnail, and anything the
user should know before uploading.

---

## Gate summary

| Gate | Between | Must pass before continuing |
| --- | --- | --- |
| G1 Assets | 1 -> 2 | Footage exists and is readable |
| G2 Plan | 4 -> 5 | Platform, runtime, structure approved |
| G3 Draft | 10 -> 11 | Render completed without errors |
| G4 QC | 11 -> 12 | `validate.py` returns PASS, human review done |
| G5 Delivery | 12 | Final re-validated, checklist complete |

If a gate fails, the answer is never "render again and hope".
