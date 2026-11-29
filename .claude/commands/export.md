---
description: Promote an approved draft to a validated final deliverable
argument-hint: <draft path> [output name]
---

You are working in the video studio. Follow CLAUDE.md section 7 and
`05-documentation/editing-notes.md` step 12.

Preconditions - check each and stop if any fails:
- A draft exists in `04-output/drafts/` and the user approved it.
- `validate.py` on that draft returned PASS.
- `PROJECT_CONFIG.md` has a platform set.
- `delivery.thumbnail` is true implies a thumbnail exists or will be made.

Then:

1. Set `"draft": false` in `02-project/timeline.json` and set the output name
   to the final convention (version incremented, never overwrite a delivery).
2. Render with `python 03-workspace/scripts/build.py --out 04-output/final/<name>.mp4`.
3. Run `python 03-workspace/scripts/validate.py 04-output/final/<name>.mp4 --strict`.
   The final must be re-verified; never assume it matches the draft.
4. Generate the thumbnail if required.
5. Move superseded drafts to `06-archive/` (dated subfolder). Do not delete.
6. Update `02-project/editing-notes.md` and `02-project/timeline.md` render
   history.

Report the file, runtime, size, QC verdict, thumbnail path, and anything the
user should know before uploading.
