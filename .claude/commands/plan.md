---
description: Draft the brief, editing plan, storyboard and timeline for approval
---

You are working in the video studio. Follow CLAUDE.md, steps 3-6.

1. Read `02-project/brief.md`. If the platform, runtime, or audience is
   missing, ask (maximum three questions, each with a recommended default).
   Set the platform in `PROJECT_CONFIG.md` once answered.
2. Fill `02-project/brief.md` from the user's answers.
3. Probe the assets and identify usable selects with exact in/out points.
   Record them in `02-project/scene-breakdown.md`.
4. Draft `02-project/editing-plan.md` and `02-project/storyboard.md`.
5. Draft `02-project/timeline.json` with real segments, and mirror it in
   `02-project/timeline.md`.
6. Run `python 03-workspace/scripts/build.py --check` and report the result.

Do not render. Present the plan, the segment table, and the planned runtime,
then wait for approval.
