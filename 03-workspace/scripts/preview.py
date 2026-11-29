"""Create lightweight previews: a small proxy MP4 and/or a contact sheet.

Usage:
  python 03-workspace/scripts/preview.py -i 01-assets/raw-footage/clip.mp4
  python 03-workspace/scripts/preview.py -i clip.mp4 --scale 360 --sheet
  python 03-workspace/scripts/preview.py -i clip.mp4 --start 10 --end 40

Previews land in 03-workspace/proxies/ and are safe to delete.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import ffmpeg_common as fc


def main() -> int:
    ap = argparse.ArgumentParser(description="Render a low-res preview MP4 and contact sheet.")
    ap.add_argument("-i", "--input", required=True)
    ap.add_argument("--out", help="output file (default 03-workspace/proxies/<name>-preview.mp4)")
    ap.add_argument("--scale", type=int, default=480, help="target short-side height (default 480)")
    ap.add_argument("--fps", type=float, help="force frame rate (default: keep source)")
    ap.add_argument("--start", type=float)
    ap.add_argument("--end", type=float)
    ap.add_argument("--crf", type=int, default=28)
    ap.add_argument("--sheet", action="store_true", help="also render a contact sheet")
    ap.add_argument("--count", type=int, default=12)
    args = ap.parse_args()

    src = Path(args.input)
    if not src.is_file():
        raise SystemExit(f"not found: {src}")

    info = fc.probe_media(src)
    duration = info.get("duration") or 0
    if args.end and args.start is not None and args.end <= args.start:
        raise SystemExit("--end must be greater than --start")

    out = Path(args.out) if args.out else fc.PROXIES / f"{src.stem}-preview.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)

    scale = f"scale=-2:{args.scale}" if (info.get("width") or 0) >= (info.get("height") or 0) else f"scale={args.scale}:-2"
    cmd = []
    if args.start is not None:
        cmd += ["-ss", f"{args.start:.3f}"]
    if args.end is not None:
        cmd += ["-to", f"{args.end:.3f}"]
    cmd += ["-i", str(src), "-vf", f"{scale},setsar=1"]
    if args.fps:
        cmd += ["-r", f"{args.fps:g}"]
    cmd += [
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(args.crf), "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "96k", "-ac", "2",
        "-movflags", "+faststart",
        str(out),
    ]
    fc.ffmpeg(*cmd)
    size = out.stat().st_size
    print(f"preview  {fc.rel(out)}  {fc.human_size(size)}")

    if args.sheet:
        window = (args.end - args.start) if (args.end and args.start is not None) else duration
        window = window or 1.0
        step = max(window / max(args.count, 1), 0.04)
        cols = 4 if args.count > 6 else 3
        rows = (args.count + cols - 1) // cols
        vf = f"fps=1/{step:.6f},scale=320:-2,tile={cols}x{rows}:padding=4:margin=4"
        sheet = out.with_name(out.stem + "-sheet.jpg")
        extra = []
        if args.start is not None:
            extra += ["-ss", f"{args.start:.3f}"]
        fc.ffmpeg("-i", str(src), *extra, "-vf", vf, "-frames:v", "1", "-q:v", "3", "-update", "1", str(sheet))
        print(f"sheet    {fc.rel(sheet)}")

    print("\nPreviews are disposable. Delete 03-workspace/proxies/ contents when done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
