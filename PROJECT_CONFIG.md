# PROJECT CONFIG

**This file is the single source of truth for project-wide settings.**

Claude must not guess any value that belongs here. If a value is `null` or empty
and it is required for the current task, Claude stops and asks the user.

The fenced `json` block below is the machine-readable config. Everything else
in this file is explanation. Do not reformat the block; `config.py` reads it
verbatim.

After changing anything in the block, run:

```powershell
python 03-workspace/scripts/config.py --write
```

That validates the values and regenerates `03-workspace/cache/project.json`,
which every script reads. If the two disagree, the markdown block wins and the
cache is stale.

---

## Configuration block

```json
{
  "project": {
    "title": "",
    "client": "",
    "audience": "",
    "goal": ""
  },
  "platform": null,
  "format": {
    "width": null,
    "height": null,
    "fps": null,
    "aspect": null
  },
  "style": {
    "look": "",
    "pace": "",
    "notes": ""
  },
  "audio": {
    "target_lufs": -14.0,
    "true_peak_dbtp": -1.0,
    "music_gain_db": -18.0
  },
  "subtitles": {
    "required": false,
    "language": "en",
    "burn_in": true,
    "font": "Arial",
    "style": "auto"
  },
  "delivery": {
    "filenames": "descriptive",
    "thumbnail": true,
    "contact_sheet": false
  },
  "overrides": {},
  "notes": []
}
```

---

## What each setting means

### `project`

| Key | Meaning |
| --- | --- |
| `title` | Working title. Used in output filenames and QC reports. |
| `client` | Who the video is for. |
| `audience` | Who watches it. Drives pacing, jargon, subtitle size. |
| `goal` | What the video must achieve (teach, sell, announce). |

### `platform`

`null` means **undecided**, and rendering is blocked until it is set.
Pick exactly one:

| Value | Preset |
| --- | --- |
| `youtube-16x9` | 1920x1080, 30 fps, H.264, AAC 384k |
| `shorts-9x16` | 1080x1920, 30 fps, H.264, AAC 192k |
| `tiktok-9x16` | 1080x1920, 30 fps, H.264, AAC 192k |
| `reels-9x16` | 1080x1920, 30 fps, H.264, AAC 192k |

Set it with:

```powershell
python 03-workspace/scripts/config.py --set platform=youtube-16x9
```

### `format`

Leave all values `null` to inherit the platform preset. Override only with a
reason (for example, delivering 60 fps footage):

| Key | Rule |
| --- | --- |
| `width` / `height` | Positive even integers. |
| `fps` | 24, 25, 30, 50 or 60 (29.97/59.94 also accepted). |
| `aspect` | Derived automatically; do not hand-edit. |

### `style`

Free text, but be specific. `"look": "clean, slightly warm, no vignette"` is
useful; `"make it pop"` is not. `05-documentation/video-style-guide.md` holds
the craft rules; this field holds this project's deviations.

### `audio`

| Key | Meaning |
| --- | --- |
| `target_lufs` | Integrated loudness target. `-14` for YouTube/TikTok/Reels. |
| `true_peak_dbtp` | Ceiling. Keep at `-1.0` for streaming platforms. |
| `music_gain_db` | Starting bed level under voice. Adjust by ear, document the change. |

### `subtitles`

| Key | Meaning |
| --- | --- |
| `required` | `true` if the deliverable cannot ship without captions. |
| `language` | BCP-47-ish tag used in subtitle filenames. |
| `burn_in` | `true` burns captions into the picture; `false` ships a sidecar file. |
| `font` | Family name. Must exist in `01-assets/fonts/` or a system font. |
| `style` | `auto` follows the platform preset; or `minimal`, `bold`, `boxed`. |

### `delivery`

| Key | Meaning |
| --- | --- |
| `filenames` | `descriptive` = `title-vNN-platform.mp4`; `strict` = exact name the user gave. |
| `thumbnail` | Produce a platform-sized cover image. |
| `contact_sheet` | Produce a review sheet of the final cut. |

### `overrides`

Escape hatch merged last, over the platform preset. Example:

```json
"overrides": { "crf": 16, "preset": "veryslow" }
```

Every override must be explained in `notes` so the choice is reproducible.

### `notes`

Short dated entries explaining non-obvious decisions:

```json
"notes": ["2026-11-29: client asked for -15 LUFS, softer than platform default"]
```

---

## Precedence

When documents disagree, resolve in this order:

1. An explicit instruction from the user in the current conversation.
2. `02-project/brief.md` (the creative brief).
3. This file, `PROJECT_CONFIG.md`.
4. `05-documentation/video-style-guide.md`.
5. `05-documentation/export-settings.md`.

Claude must state which source it followed whenever the choice is not obvious.

## Platform is null: what happens

`config.py`, `build.py`, `concat.py` and `subtitles.py` refuse to proceed
without a platform. That is intentional. Ask the user which platform the video
is for, set it here, then continue.
