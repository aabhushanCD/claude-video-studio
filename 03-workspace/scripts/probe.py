"""Extract media metadata for one or many files.

Usage:
  python 03-workspace/scripts/probe.py 01-assets/raw-footage
  python 03-workspace/scripts/probe.py clip.mp4 --json
  python 03-workspace/scripts/probe.py 01-assets --recursive --save

Works with ffprobe when available and falls back to parsing `ffmpeg -i`.
"""

from __future__ import annotations

import argparse
import json
import sys

import ffmpeg_common as fc

COLUMNS = ("FILE", "TYPE", "DURATION", "RESOLUTION", "FPS", "VCODEC", "ACODEC", "CH", "SIZE")


def table(rows: list[dict]) -> str:
    values = []
    for r in rows:
        res = f"{r['width']}x{r['height']}" if r.get("width") and r.get("height") else "-"
        values.append(
            [
                r["filename"],
                r["type"],
                fc.human_duration(r.get("duration")),
                res,
                f"{r['fps']:g}" if r.get("fps") else "-",
                r.get("video_codec") or "-",
                r.get("audio_codec") or "-",
                str(r.get("audio_channels") or "-"),
                fc.human_size(r.get("size")),
            ]
        )
    widths = [len(c) for c in COLUMNS]
    for row in values:
        widths = [max(w, len(str(v))) for w, v in zip(widths, row)]
    widths[0] = min(widths[0], 46)
    out = ["  ".join(c.ljust(w) for c, w in zip(COLUMNS, widths)), "  ".join("-" * w for w in widths)]
    for row in values:
        cells = [str(v) for v in row]
        if len(cells[0]) > widths[0]:
            cells[0] = cells[0][: widths[0] - 3] + "..."
        out.append("  ".join(c.ljust(w) for c, w in zip(cells, widths)))
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description="Probe media files (ffprobe or ffmpeg fallback).")
    ap.add_argument("paths", nargs="+", help="files or directories")
    ap.add_argument("--recursive", "-r", action="store_true", help="descend into subdirectories")
    ap.add_argument("--json", action="store_true", help="print JSON instead of a table")
    ap.add_argument("--save", metavar="NAME", help="also write JSON to 03-workspace/reports/NAME.json")
    args = ap.parse_args()

    files = fc.iter_media(args.paths, recurse=args.recursive)
    if not files:
        print("No media files found.", file=sys.stderr)
        return 1

    results = []
    for f in files:
        info = fc.probe_media(f)
        info["relative_path"] = fc.rel(f)
        results.append(info)

    if args.json:
        print(json.dumps(results if len(results) > 1 else results[0], indent=2, ensure_ascii=False))
    else:
        print(table(results))
        print(f"\n{len(results)} file(s) probed via {results[0].get('probe_method')}")

    if args.save:
        out = fc.REPORTS / f"{args.save}.json"
        fc.write_json(out, results)

    problems = [r for r in results if r.get("error")]
    for p in problems:
        print(f"warning: {p['filename']}: {p['error']}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
