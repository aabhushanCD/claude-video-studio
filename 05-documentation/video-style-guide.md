# Video Style Guide

Defaults for this studio. `PROJECT_CONFIG.md` and an explicit user instruction
take precedence; when they differ, follow them and record the deviation in
`02-project/editing-notes.md`.

These values are implemented in `03-workspace/scripts/ffmpeg_common.py`
(`PLATFORMS`). If you change a number here, change it there too, or the docs
and the renders will disagree.

---

## 1. Platform presets

| | YouTube 16:9 | Shorts 9:16 | TikTok 9:16 | Reels 9:16 |
| --- | --- | --- | --- | --- |
| Config value | `youtube-16x9` | `shorts-9x16` | `tiktok-9x16` | `reels-9x16` |
| Resolution | 1920x1080 | 1080x1920 | 1080x1920 | 1080x1920 |
| Frame rate | 30 fps | 30 fps | 30 fps | 30 fps |
| Video codec | H.264 High, `yuv420p` | same | same | same |
| CRF (final) | 18 | 20 | 20 | 20 |
| Max bitrate | 16 Mbps | 12 Mbps | 12 Mbps | 12 Mbps |
| Audio codec | AAC 384 kbps | AAC 192 kbps | AAC 192 kbps | AAC 192 kbps |
| Sample rate | 48 kHz stereo | 48 kHz stereo | 48 kHz stereo | 48 kHz stereo |
| Loudness | -14 LUFS | -14 LUFS | -14 LUFS | -14 LUFS |
| True peak | -1 dBTP | -1 dBTP | -1 dBTP | -1 dBTP |
| Subtitle size | 60 px | 72 px | 72 px | 72 px |
| Subtitle margin | 60 px | 420 px | 420 px | 420 px |
| Safe area top | 54 px | 150 px | 150 px | 250 px |
| Safe area bottom | 54 px | 420 px | 420 px | 420 px |
| Safe area sides | 96 px | 60 px | 60 px | 60 px |
| Thumbnail | 1280x720 | 1080x1920 | 1080x1920 | 1080x1920 |

Notes:

- CRF is quality-based; `maxrate` is a ceiling so a busy frame cannot balloon
  the file. Do not raise `maxrate` without a reason.
- 24 and 60 fps are supported via `format.fps` in `PROJECT_CONFIG.md`. Mixed
  frame rates must be conformed to one rate before concatenation.
- YouTube re-encodes everything. Delivering at CRF 18 is deliberate headroom,
  not waste.

---

## 2. Aspect ratio and reframing

**16:9 to 9:16 is a re-frame, not a crop.** Decide per shot:

1. **Scale and pad** - safest, keeps the whole frame, adds bars. Use for
   screen recordings and wide establishing shots.
2. **Centre crop** - only when the subject is centred and nothing important is
   at the edges.
3. **Tracked crop** - follow the subject. Requires manual keyframing; do not
   fake it with a fixed crop.

Never let a face or a caption land under platform UI. Respect the safe areas
in the table above; for 9:16, the bottom 420 px is where TikTok/Reels put
captions and buttons.

**Do not stretch.** Any `scale` that changes the aspect ratio without a
matching `pad` or `crop` is a defect.

---

## 3. Subtitles and captions

| Rule | Value |
| --- | --- |
| Font size | 60 px at 1080p landscape, 72 px vertical |
| Max characters per line | 42 |
| Max lines on screen | 2 |
| Reading speed | 15-20 characters per second |
| Minimum duration | 1.0 s, maximum 6 s |
| Fill | `#FFFFFF` |
| Outline | 3 px, `#000000` |
| Shadow | 1 px |
| Position | bottom centre, inside safe area |
| Case | Sentence case, not ALL CAPS (caps only for emphasis) |

- Prefer burned-in captions for short-form (sound-off viewing is the norm).
- Deliver a sidecar `.srt` when the platform allows captions, or when the user
  asks for them.
- Never let a caption cover a face, a product, or on-screen text that matters.
- Verify names, brands, and numbers against the brief. Auto-transcription
  errors are the most common quality failure.
- Avoid more than ~15 words per two lines; if it does not fit, split the cue.

Fonts come from `01-assets/fonts/`. If the configured font is missing, libass
substitutes silently, which changes every caption's width. Check the font
exists before burning.

---

## 4. Audio

| Element | Target |
| --- | --- |
| Programme loudness | -14 LUFS integrated (streaming) |
| True peak | -1 dBTP |
| Dialogue | sits at the top of the mix; peaks around -6 dBFS |
| Music bed under voice | -18 dB to -24 dB relative |
| Music with no voice | -12 dB to -16 dB relative |
| SFX | -12 dB to -6 dB, transient-forward |
| Music fade in/out | 0.5-1.5 s, never a hard cut |
| Silence | remove dead air over 0.4 s unless it is intentional |

- Duck music under narration instead of lowering the whole track.
- Two-pass `loudnorm.py` for every final. One-pass normalization pumps.
- Check mono compatibility: wide stereo music can vanish on phone speakers.
- Never normalise a track that is already clipped; ask for a better source.

---

## 5. Cuts and transitions

| Rule | Guidance |
| --- | --- |
| Default | Hard cut |
| Dissolve | 6-12 frames (0.2-0.4 s), signals a passage of time |
| Fade from/to black | Start or end of a section only, 0.5-1.0 s |
| Zoom | Max 8% over 2 s, motivated by a reveal or emphasis |
| Whip pan / glitch / 3D | At most one per 30 s, and only if the brief asks |
| Cut placement | On motion or on the beat, never mid-word |

Avoid: cross-dissolving every cut, unmotivated speed ramps, transitions longer
than half a second, and stacking effects on the same join.

Every jump cut in a talking-head segment needs a reason: b-roll, a push-in, or
a caption. Otherwise the cut reads as an accident.

---

## 6. Colour

- Work in Rec.709, legal range (16-235). Do not clip highlights or crush
  blacks below 16.
- Match shots to each other before grading the sequence. Consistent skin tone
  matters more than a stylish look.
- Apply one LUT to the whole project, from `01-assets/luts/`. If a shot needs a
  different treatment, note why.
- LUTs at 100% are usually too strong. 50-70% is a normal starting point.
- Do not add vignettes, grain, or film emulation unless the brief asks.
- Check the final on a phone-sized screen at 50% brightness, not only on a
  calibrated monitor.

---

## 7. Thumbnails

| Rule | Value |
| --- | --- |
| YouTube size | 1280x720, 16:9 |
| Vertical size | 1080x1920, 9:16 |
| Format | JPG or PNG |
| File size | under 2 MB (YouTube limit) |
| Text | 3-4 words maximum, 20% of the area or less |
| Readability | legible at 320 px wide |
| Faces | eyes visible, expression matches the promise |
| Contrast | subject separated from background, not low-contrast |
| Accuracy | the thumbnail must represent the video, no fake claims |

Generate candidates with `thumbnails.py --cover`, then improve with
`text_overlay.py` if text is needed. Never ship a thumbnail that is just a
random frame with no consideration of composition.

---

## 8. Text overlays and lower thirds

- One typeface family per project, two weights maximum.
- Title: 1.1-1.3x the subtitle size. Subtext: 0.5-0.6x.
- Leave 32 px padding inside any box.
- Keep overlays on screen at least 2 s, at most 6 s.
- Position inside safe areas; on 9:16 avoid the bottom 420 px.
- Do not animate text unless the brief asks; if you do, keep it under 0.4 s.

---

## 9. Project overrides

If the user's brief specifies something different - a different aspect ratio, a
house style, a client brand font - put it in `PROJECT_CONFIG.md` under
`style` / `format` / `overrides`, and note it in `02-project/editing-notes.md`.

A style is only violated when it is violated **without a recorded decision**.
