"""Build low-resolution proxies for smooth editing of heavy footage.

Usage:
  python 03-workspace/scripts/proxy.py 01-assets/raw-footage
  python 03-workspace/scripts/proxy.py 01-assets/raw-footage --height 540 --skip-existing

Proxies are written to 03-workspace/proxies/ with a relink.json map. Originals
are never touched; never export from a proxy.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import ffmpeg_common as fc

RELINK = fc.PROXIES / "relink.json"


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate editing proxies.")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--recursive", "-r", action="store_true")
    ap.add_argument("--height", type=int, default=540)
    ap.add_argument("--crf", type=int, default=30)
    ap.add_argument("--skip-existing", action="store_true")
    args = ap.parse_args()

    files = fc.iter_media(args.paths, recurse=args.recursive, kinds={"video"})
    if not files:
        raise SystemExit("no video files found")

    mapping: dict[str, str] = {}
    if RELINK.exists():
        import json

        mapping = json.loads(RELINK.read_text(encoding="utf-8"))

    made = 0
    for src in files:
        dest = fc.PROXIES / f"{src.stem}-{args.height}p.mp4"
        if args.skip_existing and dest.is_file():
            mapping[fc.rel(src)] = fc.rel(dest)
            continue
        info = fc.probe_media(src)
        landscape = (info.get("width") or 16) >= (info.get("height") or 9)
        scale = f"scale=-2:{args.height}" if landscape else f"scale={args.height}:-2"
        print(f"proxy  {fc.rel(src)} -> {fc.rel(dest)}")
        fc.ffmpeg(
            "-i", str(src),
            "-vf", f"{scale},setsar=1",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", str(args.crf), "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k", "-ac", "2",
            "-map_metadata", "-1",
            "-movflags", "+faststart",
            str(dest),
        )
        mapping[fc.rel(src)] = fc.rel(dest)
        made += 1

    fc.write_json(RELINK, mapping)
    print(f"\n{made} proxy file(s) created, {len(mapping)} mapping(s) in {fc.rel(RELINK)}")
    print("Proxies are for editing preview only. Always render from 01-assets/ originals.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
