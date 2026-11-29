# QC Checklist

> Run this before any file reaches `04-output/final/`.
> Machine checks come from `validate.py`; the rest require eyes and ears.

## Machine-verified

```powershell
python 03-workspace/scripts/validate.py 04-output/final/<file>.mp4
```

- [ ] Verdict is **PASS**
- [ ] Resolution matches the platform preset
- [ ] Aspect ratio matches
- [ ] Frame rate matches
- [ ] Video codec is H.264, pixel format `yuv420p`
- [ ] Audio is AAC, 48 kHz, stereo
- [ ] Duration within 0.5 s of plan
- [ ] Integrated loudness within 1.5 LU of target
- [ ] True peak at or below -1 dBTP
- [ ] Audio is not silent
- [ ] Black-frame ratio below 15%
- [ ] No unintended freeze frames

**QC report:** `03-workspace/reports/qc-<name>-<timestamp>.md`

## Human-verified

- [ ] First frame is intentional, not a flash or a mid-blink
- [ ] Last frame holds long enough; no cut-off word or black tail
- [ ] Every cut lands on motion or on the beat
- [ ] No jump cut without a reason
- [ ] Captions are in sync, readable, inside the safe area
- [ ] Names, brands, and numbers are spelled correctly
- [ ] Music does not fight the voice
- [ ] No audio clicks at edit points
- [ ] Colour is consistent shot to shot
- [ ] Nothing important is cropped in vertical
- [ ] Text is legible at phone size
- [ ] Runtime matches the brief
- [ ] Plays correctly on a phone, not only on the desktop

## Delivery

- [ ] Draft approved by the user
- [ ] Superseded drafts moved to `06-archive/`
- [ ] Thumbnail exported if required
- [ ] File named per convention, version incremented
- [ ] `02-project/editing-notes.md` updated
- [ ] `05-documentation/asset-inventory.md` current

## Sign-off

| Field | Value |
| --- | --- |
| File | |
| Platform | |
| Runtime | |
| QC verdict | |
| Reviewed by | |
| Date | |
