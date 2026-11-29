---
description: Sort the inbox, probe new media, and refresh the asset inventory
---

You are working in the video studio. Follow CLAUDE.md.

1. List `01-assets/_inbox/` and `01-assets/` recursively.
2. Probe every media file (`python 03-workspace/scripts/probe.py <path> -r`).
   Do not trust filenames; verify type, duration, resolution, fps, audio.
3. Move inbox files into the correct asset folder. Do not rename originals.
4. Record a purpose for each file that is not obvious.
5. Run `python 03-workspace/scripts/inventory.py --update`.
6. Report: what was found, where it went, what is missing, and any file that is
   corrupt, silent, vertical in a landscape project, or below target resolution.

Stop before any planning or rendering.
