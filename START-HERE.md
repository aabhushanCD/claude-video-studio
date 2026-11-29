# START HERE - handing this folder to Claude

This folder is already set up. You do not need to explain the structure to
Claude; `CLAUDE.md` does that. You only need to open the folder and give one
clear instruction.

---

## Option A: Claude Code (terminal or IDE)

1. Open a terminal in this folder:

   ```powershell
   cd "C:\path\to\claude-video-studio"
   claude
   ```

2. Claude Code loads `CLAUDE.md` automatically. Say:

   > Read CLAUDE.md and PROJECT_CONFIG.md, then tell me what you found and what
   > you need from me before editing.

3. Approve tool use when asked. The included `.claude/settings.json` allows the
   FFmpeg and Python commands this studio uses, and blocks writes to
   `01-assets/`.

That is all. Claude will inspect the folders, report that assets are empty, and
ask for footage and a platform.

---

## Option B: Claude Desktop or web chat

Desktop does not automatically read files from a folder, so be explicit.

1. Attach or paste `CLAUDE.md` and `PROJECT_CONFIG.md` into the conversation.
2. Paste this:

   > You are the editor for my video studio. The project root is
   > `C:\path\to\claude-video-studio`. Read the attached CLAUDE.md and
   > follow it exactly, including the hard rules and the quality gate. The
   > asset folders are currently empty. Ask me for whatever you need before
   > doing any work.

3. For file work, use an agentic setup (Claude Code, or a Desktop build with
   filesystem access). A chat-only Claude can plan and write documents but
   cannot read or render your media.

---

## What to give Claude, in order

1. **The footage.** Drop files into `01-assets/_inbox/` and say
   *"sort the inbox and inventory it"*.
2. **The target.** Platform and runtime, e.g. *"a 6-minute YouTube video"*.
   Claude will write this into `PROJECT_CONFIG.md`.
3. **The intent.** Goal, audience, tone, must-include moments. Claude records
   this in `02-project/brief.md`.
4. **Any constraints.** Captions burned in or separate, logo, music you own,
   deadline.

You do not need to fill in the templates yourself. Claude should fill them from
your answers, then show you the plan before rendering.

---

## A good first message

> Read CLAUDE.md. Then:
> 1. inventory 01-assets and tell me what is missing,
> 2. ask me the questions you need to write the brief,
> 3. draft 02-project/editing-plan.md and timeline.json for my approval.
> Do not render anything until I approve the plan.

---

## What Claude is allowed to do

- Read anything in this folder.
- Write in `02-project/`, `03-workspace/`, `04-output/`, `05-documentation/`.
- Run `ffmpeg`, `ffprobe` and the scripts in `03-workspace/scripts/`.
- Move files out of `01-assets/_inbox/` into the right asset folder.

## What it must not do

- Modify, delete or overwrite anything in `01-assets/` outside `_inbox/`.
- Render a final without a passing QC report.
- Invent footage, music, voiceover or logos.
- Touch files outside this folder.
- Install packages without asking.
- Commit to Git.

If Claude proposes any of these, point it back to `CLAUDE.md` section 3.

---

## Reviewing the result

Ask for a draft first: `04-output/drafts/`. Watch it. Then approve or request
changes. Claude should change `02-project/timeline.json`, re-render, and re-run:

```powershell
python 03-workspace/scripts/validate.py 04-output/drafts/your-file.mp4
```

Deliverables land in `04-output/final/` only after that passes and you approve.

---

## If something is broken

```powershell
.\03-workspace\scripts\studio.ps1 doctor
```

That prints the resolved FFmpeg/FFprobe paths, Python libraries, current
platform, asset count and free disk space. Paste the output when asking for
help.

Note: FFmpeg was installed with winget, so a terminal that was already open
before the install may not see it on `PATH`. The scripts search the winget
package folder directly, so they work anyway. Restart the terminal if you want
`ffmpeg` to work globally.
