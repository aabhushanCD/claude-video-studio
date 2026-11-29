# Editing Notes

Dated log of decisions. One entry per meaningful change. Newest first.

**Why this matters:** it is the only record of *why* the cut looks the way it
does. Without it, the next session re-litigates settled choices.

---

## Format

```
### YYYY-MM-DD - <short title>
- Decision:
- Reason:
- Alternative rejected:
- Affected: timeline.json / config / assets
```

---

## 2026-11-29 - Workspace created

- **Decision:** studio built with FFmpeg + Python scripts, no NLE, no MoviePy.
- **Reason:** reproducible, scriptable, reviewable before rendering; the
  toolchain was already present.
- **Alternative rejected:** MoviePy - a wrapper around the same FFmpeg calls
  with an extra dependency and weaker control over filtergraphs.
- **Affected:** whole workspace.

---

_Add new entries above this line._
