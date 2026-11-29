# Troubleshooting

Symptom first. Each entry names the cause before the fix.

---

## Toolchain

### `ffmpeg: command not found`

**Cause:** FFmpeg was installed after the terminal opened, so `PATH` is stale.

**Fix:** the scripts already search the winget package folder, so
`python 03-workspace/scripts/probe.py ...` still works. For global use, open a
new terminal. Verify with:

```powershell
.\03-workspace\scripts\studio.ps1 doctor
```

### `python` opens the Microsoft Store

**Cause:** the Windows Store alias stub is first on `PATH`.

**Fix:** use `py` instead of `python`, or install Python from python.org. The
scripts work with either interpreter.

### `studio.ps1 cannot be loaded because running scripts is disabled`

**Fix:**

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\03-workspace\scripts\studio.ps1 doctor
```

or use `studio.cmd`, which does that for you.

---

## Input problems

### `Invalid data found when processing input`

**Cause:** wrong extension, partial download, or corrupt file.

**Fix:** probe it. If `probe.py` cannot read a duration, the file is broken.
Ask for a fresh copy. Never assume it is a codec issue and start converting
blindly.

### `moov atom not found`

**Cause:** an MP4 whose index was never written - usually a recording that was
interrupted.

**Fix:** try `ffmpeg -i broken.mp4 -c copy fixed.mp4`. If it fails, the file is
unrecoverable; ask for the original.

### Filenames with spaces or non-ASCII characters

**Cause:** those are fine internally - every script quotes paths - but they
break hand-typed FFmpeg filter strings.

**Fix:** let the scripts handle paths. If you must build a filter manually,
copy the file to `03-workspace/cache/` with a simple ASCII name first.

### Long path errors on Windows

**Cause:** the 260-character limit.

**Fix:** keep filenames short, and avoid deep nesting in
`03-workspace/proxies/`.

---

## Rendering

### `Filtergraph '...' was defined, but not used` / `Cannot find a matching stream`

**Cause:** an input index in the filtergraph does not match the `-i` order -
usually after adding a music track or a null audio source.

**Fix:** check the order in `build.py`: segments, null-audio inputs, overlay
images, music. Run `build.py --dry-run` and count the `-i` arguments.

### `xfade` fails: `First input link ... parameters do not match`

**Cause:** the two clips differ in size, frame rate, or pixel format.

**Fix:** normalize both before the transition. `build.py` already applies
`scale`, `pad`, `fps` and `format` per segment; if you are writing a manual
command, do the same on both branches.

### Transition makes the video shorter than expected

**Cause:** that is correct. A 0.4 s crossfade overlaps two clips, removing
0.4 s from the total.

**Fix:** account for it when planning runtime. `build.py` subtracts
transition durations from the plan.

### Concat output has an audio pop at every join

**Cause:** mismatched sample rates or channel layouts, or audio starting
mid-waveform.

**Fix:** resample and reformat every input (`aresample=48000`,
`aformat=channel_layouts=stereo`) before concatenating. `concat.py` does this.

### Render is much longer than the plan

**Cause:** `-t` applied to an input instead of the output, or an infinite image
or looped music input without an output duration.

**Fix:** `build.py` sets `-t <total>` on the output. If you are debugging a
manual command, verify option placement - input options go before `-i`.

### Render takes forever

**Cause:** software encoding of 4K, or `preset veryslow` on long footage.

**Fix:** render a draft with `--draft`, or use `h264_nvenc` if an NVIDIA GPU is
present. Never change the final preset just to save time; change the workflow.

---

## Audio

### Output is silent

**Cause:** the source has no audio stream, or the wrong stream was mapped.

**Fix:** `probe.py` shows whether audio exists. `build.py` inserts `anullsrc`
for silent clips so the concat does not fail - but silence is still silence.
Report it, do not mask it.

### `loudnorm` result misses the target by more than 1 LU

**Cause:** very dynamic material, or the target is below the source's noise
floor.

**Fix:** acceptable drift is about 1 LU. Beyond that, check for clipping or a
mostly-silent track. Do not stack two `loudnorm` passes back to back.

### Audio clicks at cuts

**Cause:** a cut inside a waveform.

**Fix:** add a 5-10 ms fade at the edit point, or move the cut to a zero
crossing.

---

## Subtitles

### `Unable to open font` / text renders in a fallback face

**Cause:** the configured font is not installed and not in
`01-assets/fonts/`.

**Fix:** place the `.ttf`/`.otf` in `01-assets/fonts/` and pass `--font`. Then
re-run `subtitles.py`; libass reads `fontsdir`.

### Captions appear as boxes

**Cause:** missing glyphs - usually an emoji or a non-Latin script the font
does not cover.

**Fix:** use a font with the required coverage, or replace the characters.

### Captions drift out of sync

**Cause:** the video was trimmed or sped up after captions were timed.

**Fix:** retime captions against the final cut, not the source. Speed changes
stretch timing by the same factor.

### Burned captions sit under the platform UI

**Cause:** margin not adjusted for vertical.

**Fix:** use the platform preset (420 px bottom margin for 9:16). Check on a
phone.

---

## Quality control

### QC fails on resolution but the file looks right

**Cause:** an even-dimension requirement was violated, or the source was
rotated by metadata and the encoder did not apply it.

**Fix:** force the exact output size in the timeline platform preset; probe the
source for a `rotate` side data flag.

### QC warns about freeze frames

**Cause:** intentional stills, or a stalled clip.

**Fix:** confirm with the user. Intentional stills are acceptable and should be
noted in the report; a stall is a defect.

### QC says duration differs by more than 0.5 s

**Cause:** dropped frames, a missing segment, or transitions not accounted for.

**Fix:** compare the timeline's segment list against the rendered duration.
Look for a source shorter than its `out` point.

---

## Workspace

### Disk space is low

Video work eats space. Current free space on `C:` is modest for 4K work.

**Fix:** delete `03-workspace/proxies/`, `temporary/` and old drafts. Archive
finished projects to `06-archive/` and move heavy sources to external storage.

### Generated assets are mixed in with originals

**Cause:** a script wrote next to the source.

**Fix:** everything derived belongs in `03-workspace/generated-assets/`.
`guarded_output()` blocks writes into `01-assets/`; do not bypass it.

### Config changes do not take effect

**Cause:** `cache/project.json` is stale.

**Fix:**

```powershell
python 03-workspace/scripts/config.py --write
```
