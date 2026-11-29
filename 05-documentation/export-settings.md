# Export Settings

The scripts are authoritative. The commands here exist so you can read,
verify, or debug what `build.py` does - not so you can hand-roll renders that
bypass the timeline.

Preferred path:

```powershell
python 03-workspace/scripts/build.py --check
python 03-workspace/scripts/build.py --dry-run   # prints the real command
python 03-workspace/scripts/build.py
python 03-workspace/scripts/validate.py 04-output/drafts/<file>.mp4
```

---

## 1. Encoder settings

### YouTube 16:9 (final)

```powershell
ffmpeg -y -i input.mp4 `
  -c:v libx264 -preset slow -crf 18 -maxrate 16M -bufsize 32M `
  -profile:v high -level 4.1 -g 60 -pix_fmt yuv420p -s 1920x1080 -r 30 `
  -c:a aac -b:a 384k -ar 48000 -ac 2 `
  -movflags +faststart `
  04-output/final/name-youtube-v1.mp4
```

### Shorts / TikTok / Reels 9:16 (final)

```powershell
ffmpeg -y -i input.mp4 `
  -c:v libx264 -preset slow -crf 20 -maxrate 12M -bufsize 24M `
  -profile:v high -level 4.1 -g 60 -pix_fmt yuv420p -s 1080x1920 -r 30 `
  -c:a aac -b:a 192k -ar 48000 -ac 2 `
  -movflags +faststart `
  04-output/final/name-shorts-v1.mp4
```

### Draft (fast review)

Same as above with `-preset veryfast -crf 24`. Drafts are for judgement, never
for delivery.

---

## 2. Why these flags

| Flag | Reason |
| --- | --- |
| `-pix_fmt yuv420p` | The only widely safe chroma format. 4:2:2 or 4:4:4 fails on phones and in browsers. |
| `-profile:v high -level 4.1` | Maximum compatibility for 1080p30. Do not rely on encoder defaults. |
| `-g 60` | 2-second GOP at 30 fps; improves seeking and platform ingest. |
| `-movflags +faststart` | Moves the index to the front so playback starts before full download. |
| `-crf` | Constant quality. Lower is better and bigger; 18 is visually clean for 1080p. |
| `-maxrate`/`-bufsize` | Caps spikes on busy frames. Keeps uploads predictable. |
| `-ar 48000 -ac 2` | Standard for every platform. Stereo avoids mono-collapse surprises. |

Do not use `-c copy` for the final unless you have verified the stream is
already exactly the target spec. Container remuxes silently keep the wrong
pixel format, profile, or audio layout.

---

## 3. Loudness (run before final export)

Two-pass, EBU R128, -14 LUFS / -1 dBTP:

```powershell
python 03-workspace/scripts/loudnorm.py -i 03-workspace/generated-assets/audio/mix.wav --lufs -14 --tp -1
```

Equivalent manual two-pass:

```powershell
# pass 1 - measure
ffmpeg -i mix.wav -af loudnorm=I=-14:TP=-1:LRA=11:print_format=json -f null -

# pass 2 - apply, using the printed measured_* values
ffmpeg -i mix.wav -af loudnorm=I=-14:TP=-1:LRA=11:measured_I=-19.2:measured_TP=-2.1:measured_LRA=6.4:measured_thresh=-29.7:offset=0.3:linear=true:print_format=summary -ar 48000 mix-norm.wav
```

Why two passes: one-pass loudnorm is dynamic and audibly pumps. Linear gain
preserves the mix.

`build.py` performs this normalization automatically after every render: it
re-encodes only the audio and stream-copies the video, so it costs seconds.
Disable it with `"normalize": false` in the timeline or `--no-normalize`, and
in that case you must run `loudnorm.py` yourself before QC.

---

## 4. Subtitles

Convert to a styled ASS (keeps timing, adds styling):

```powershell
python 03-workspace/scripts/subtitles.py -i 01-assets/subtitles-src/talk.srt --convert
```

Burn in (hard-coded captions):

```powershell
python 03-workspace/scripts/subtitles.py -i talk.srt --video draft.mp4 -o 04-output/drafts/draft-subbed.mp4
```

Delivery as a sidecar file: copy the `.srt` to `04-output/subtitles/` named to
match the video, and do not burn it in.

---

## 5. Timeline schema

`02-project/timeline.json` is the machine-readable edit. Paths are relative to
the studio root.

```json
{
  "name": "ep01-draft-a",
  "platform": "youtube-16x9",
  "draft": true,
  "segments": [
    {
      "source": "01-assets/raw-footage/intro.mp4",
      "in": 2.0,
      "out": 9.5,
      "speed": 1.0,
      "volume_db": 0,
      "mute": false,
      "transition_out": { "type": "fade", "duration": 0.4 }
    }
  ],
  "music": {
    "source": "01-assets/audio/music/bed.mp3",
    "gain_db": -20,
    "duck": true,
    "fade_in": 1.0,
    "fade_out": 2.0,
    "loop": true
  },
  "subtitles": { "source": "04-output/subtitles/ep01.srt", "burn": true },
  "overlays": [
    { "source": "01-assets/graphics/lower-third.png", "start": 4.0, "end": 8.0, "x": 80, "y": "h-260" }
  ]
}
```

| Field | Notes |
| --- | --- |
| `in` / `out` | Seconds, decimals allowed. `out` must not exceed the clip. |
| `speed` | 0.25-4.0. Audio is time-stretched, not pitch-shifted. |
| `volume_db` | Per-segment gain in dB. |
| `transition_out` | `fade` supported for build.py; `dissolve`, `wipeleft`, `slideleft` are FFmpeg xfade names. Duration 0 = hard cut. |
| `music.duck` | Sidechain-compresses music under dialogue. |
| `overlays` | PNG with alpha. `x`/`y` accept integers or expressions like `h-260`. |
| `normalize` | Default `true`: two-pass loudness normalization after render. |
| `platform` | Must match a preset or rendering is refused. |

---

## 6. Platform delivery notes

| Platform | Notes |
| --- | --- |
| YouTube | Accepts up to 4K/60. Upload SDR Rec.709 unless HDR is explicitly requested. |
| Shorts | Max 3 minutes. Vertical only. Keep text out of the bottom 420 px. |
| TikTok | Up to 10 minutes. Lower bitrate tolerance; 12 Mbps ceiling is plenty. |
| Reels | Up to 90 s in most surfaces. Bottom 420 px carries UI. |

---

## 7. File naming

Default (`delivery.filenames: descriptive`):

```
<project>-<platform>-v<NN>.mp4
ep01-youtube-v01.mp4
ep01-shorts-v01.mp4
```

Drafts: `<project>-draft-<letter>.mp4`. QC reports mirror the filename:
`reports/qc-ep01-youtube-v01-<timestamp>.json`.

Never overwrite a delivered file. Increment the version.

---

## 8. Pre-delivery checklist

- [ ] `validate.py` verdict is PASS on the exact file being delivered.
- [ ] Runtime matches the brief.
- [ ] Loudness -14 LUFS, true peak at or below -1 dBTP.
- [ ] Captions present, in sync, inside safe area.
- [ ] No black tail, no frozen frame that is not intentional.
- [ ] File plays on a phone, not just in a desktop player.
- [ ] Thumbnail exported if required.
- [ ] Draft archived, notes updated.
