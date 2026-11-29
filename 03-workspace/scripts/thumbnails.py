"""Extract still frames and platform-ready cover images.

Usage:
  python 03-workspace/scripts/thumbnails.py -i 01-assets/raw-footage/clip.mp4 --at 5,50%,00:01:12
  python 03-workspace/scripts/thumbnails.py -i clip.mp4 --grid --count 12
  python 03-workspace/scripts/thumbnails.py -i clip.mp4 --cover --at 8

Cover images are sized for the configured platform and checked against the
2 MB upload limit.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import ffmpeg_common as fc

MAX_THUMB_BYTES = 2 * 1024 * 1024


def parse_time(token: str, duration: float | None) -> float:
    token = token.strip()
    if token.endswith("%"):
        if not duration:
            raise SystemExit("Percentage timestamps need a known duration.")
        return max(0.0, duration * float(token[:-1]) / 100.0)
    if ":" in token:
        parts = [float(p) for p in token.split(":")]
        while len(parts) < 3:
            parts.insert(0, 0.0)
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return float(token)


def grab(src: Path, at: float, dest: Path) -> Path:
    fc.ensure_parent(dest)
    fc.ffmpeg("-ss", f"{at:.3f}", "-i", str(src), "-frames:v", "1", "-q:v", "2", "-update", "1", str(dest))
    return dest


def grid(src: Path, dest: Path, count: int, duration: float) -> Path:
    count = max(1, min(count, 60))
    cols = 4 if count > 6 else 3
    rows = (count + cols - 1) // cols
    step = max(duration / count, 0.04)
    vf = f"fps=1/{step:.6f},scale=320:-2,tile={cols}x{rows}:padding=4:margin=4"
    fc.ensure_parent(dest)
    fc.ffmpeg("-i", str(src), "-vf", vf, "-frames:v", "1", "-q:v", "3", "-update", "1", str(dest))
    return dest


def cover(src: Path, at: float, dest: Path, width: int, height: int) -> tuple[Path, int]:
    """Fit-fill crop to the platform thumbnail size, shrinking quality to fit 2 MB."""
    fc.ensure_parent(dest)
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1"
    )
    for quality in range(2, 12):
        fc.ffmpeg("-ss", f"{at:.3f}", "-i", str(src), "-frames:v", "1", "-vf", vf, "-q:v", str(quality), "-update", "1", str(dest))
        size = dest.stat().st_size
        if size <= MAX_THUMB_BYTES:
            return dest, size
    return dest, dest.stat().st_size


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract frames, contact grids, and cover images.")
    ap.add_argument("-i", "--input", required=True, help="source video")
    ap.add_argument("--at", default="25%,50%,75%", help="comma list: seconds, MM:SS, HH:MM:SS, or percent")
    ap.add_argument("--out", help="output directory (default 04-output/thumbnails)")
    ap.add_argument("--prefix", help="filename prefix (default: source stem)")
    ap.add_argument("--grid", action="store_true", help="also render one contact sheet")
    ap.add_argument("--count", type=int, default=12, help="frames in the contact sheet")
    ap.add_argument("--cover", action="store_true", help="render a platform-sized cover image")
    ap.add_argument("--platform", help="override platform preset for the cover size")
    args = ap.parse_args()

    src = Path(args.input)
    if not src.is_file():
        raise SystemExit(f"not found: {src}")
    info = fc.probe_media(src)
    duration = info.get("duration") or 0
    if not duration:
        raise SystemExit("could not read duration; pass an explicit --at instead of percentages")

    outdir = Path(args.out) if args.out else fc.OUTPUT / "thumbnails"
    outdir.mkdir(parents=True, exist_ok=True)
    prefix = args.prefix or src.stem

    made = []
    for token in [t for t in args.at.split(",") if t.strip()]:
        at = parse_time(token, duration)
        dest = outdir / f"{prefix}-frame-{at:07.2f}.jpg"
        made.append(grab(src, at, dest))
        print(f"frame  {fc.rel(dest)}  @ {fc.human_duration(at)}")

    if args.grid:
        dest = outdir / f"{prefix}-contact-sheet.jpg"
        grid(src, dest, args.count, duration)
        made.append(dest)
        print(f"grid   {fc.rel(dest)}")

    if args.cover:
        cfg = None
        try:
            cfg = fc.load_config().get("config", {})
        except SystemExit:
            pass
        platform = args.platform or (cfg or {}).get("platform")
        preset = fc.preset_for(platform)
        at = parse_time(args.at.split(",")[0], duration)
        dest = outdir / f"{prefix}-cover.jpg"
        path, size = cover(src, at, dest, preset["thumb_width"], preset["thumb_height"])
        made.append(path)
        flag = "OK" if size <= MAX_THUMB_BYTES else "TOO LARGE"
        print(f"cover  {fc.rel(path)}  {fc.human_size(size)}  [{flag}]")

    print(f"\n{len(made)} image(s) in {fc.rel(outdir)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
