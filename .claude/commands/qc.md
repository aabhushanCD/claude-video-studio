---
description: Run the quality gate on a rendered file and report the verdict
argument-hint: <path to rendered video>
---

You are working in the video studio. Follow CLAUDE.md section 7.

1. If no path was given, use the most recent file in `04-output/drafts/` and
   say which one you chose.
2. Run `python 03-workspace/scripts/validate.py <path>` (add
   `--expected-duration` when the timeline provides one).
3. Read the report in `03-workspace/reports/`.
4. For each FAIL: state the cause and the specific fix in the timeline or
   config. Do not edit the output file directly.
5. For each WARN: say whether it is intentional, and how you know.
6. Report human-review items separately: cut placement, caption legibility,
   music balance. Be explicit that these were not machine-verified.

Do not move anything to `04-output/final/` unless the verdict is PASS and the
user has approved the draft.
