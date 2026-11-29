"""Style and burn subtitles, or convert them to a styled ASS file.

Usage:
  python 03-workspace/scripts/subtitles.py -i 01-assets/subtitles-src/talk.srt --convert
  python 03-workspace/scripts/subtitles.py -i talk.srt --video draft.mp4 -o draft-subbed.mp4
  python 03-workspace/scripts/subtitles.py -i talk.srt --video draft.mp4 --size 64 --bold

Styling follows the configured platform (font size, vertical margin) unless
explicit flags override it. Fonts are loaded from 01-assets/fonts/.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import ass_style as ast
import ffmpeg_common as fc

SUB_EXTS = {".srt", ".vtt", ".ass", ".ssa"}
WORK_DIR = fc.CACHE / "subs"


def main() -> int:
    ap = argparse.ArgumentParser(description="Style and burn subtitles; convert to ASS.")
    ap.add_argument("-i", "--input", required=True, help="subtitle file (.srt/.vtt/.ass)")
    ap.add_argument("--video", help="video to burn subtitles into")
    ap.add_argument("-o", "--out", help="output video or .ass path")
    ap.add_argument("--convert", action="store_true", help="only write a styled .ass copy")
    ap.add_argument("--platform", help="platform preset (default from config)")
    ap.add_argument("--font")
    ap.add_argument("--size", type=int)
    ap.add_argument("--margin-v", type=int)
    ap.add_argument("--outline", type=float, default=3.0)
    ap.add_argument("--shadow", type=float, default=1.0)
    ap.add_argument("--color", default="#FFFFFF")
    ap.add_argument("--outline-colour", default="#000000")
    ap.add_argument("--box", action="store_true", help="use an opaque box behind text")
    ap.add_argument("--box-colour", default="#000000B4")
    ap.add_argument("--bold", action="store_true")
    ap.add_argument("--italic", action="store_true")
    ap.add_argument("--crf", type=int)
    args = ap.parse_args()

    src = Path(args.input)
    if not src.is_file():
        raise SystemExit(f"not found: {src}")
    if src.suffix.lower() not in SUB_EXTS:
        raise SystemExit(f"unsupported subtitle type: {src.suffix}")

    platform = args.platform
    if not platform:
        try:
            platform = fc.load_config().get("config", {}).get("platform")
        except SystemExit:
            platform = None
    if not platform:
        raise SystemExit("No platform set; pass --platform so subtitle sizing can be resolved.")
    preset = fc.preset_for(platform)

    video = Path(args.video) if args.video else None
    if video and not video.is_file():
        raise SystemExit(f"not found: {video}")

    if video:
        info = fc.probe_media(video)
        if not info.get("width"):
            raise SystemExit("input has no video stream")
        width, height = int(info["width"]), int(info["height"])
    else:
        width, height = preset["width"], preset["height"]

    style = ast.preset_style(
        preset,
        height,
        {
            "font": args.font,
            "size": args.size,
            "margin_v": args.margin_v,
            "color": args.color,
            "outline_colour": args.outline_colour,
            "box": args.box or None,
            "bold": args.bold or None,
            "italic": args.italic or None,
        },
    )
    if args.box:
        style["box"] = True
        style["box_colour"] = args.box_colour
    if args.font and args.font.lower() not in {p.stem.lower() for p in (fc.ASSETS / "fonts").glob("*")}:
        print(f"warning: font '{args.font}' is not in 01-assets/fonts/; the system may substitute.")

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    ass_path = ast.prepare(
        src,
        WORK_DIR / "working.ass",
        style["width"],
        height,
        style["size"],
        style["margin_v"],
        font=style["font"],
        color=style["color"],
        outline_colour=style["outline_colour"],
        box=style["box"],
        box_colour=style.get("box_colour", "#000000B4"),
        bold=style["bold"],
        italic=style["italic"],
        outline=args.outline,
        shadow=args.shadow,
    )

    if args.convert or not video:
        if args.out and not video and Path(args.out).suffix.lower() in {".ass", ".ssa"}:
            dest = Path(args.out)
        else:
            dest = fc.OUTPUT / "subtitles" / f"{src.stem}.ass"
        fc.ensure_parent(dest)
        shutil.copyfile(ass_path, dest)
        print(f"converted  {fc.rel(dest)}")
        print(f"canvas     {style['width']}x{height}  font {style['size']}px  margin {style['margin_v']}px")
        if not video:
            return 0

    crf = args.crf if args.crf is not None else preset["crf"]
    dest = Path(args.out) if args.out else video.with_name(f"{video.stem}-subbed.mp4")
    dest = fc.guarded_output(dest)
    fc.ensure_parent(dest)

    ass_rel = ass_path.resolve().relative_to(fc.ROOT).as_posix()
    fonts_rel = (fc.ASSETS / "fonts").resolve().relative_to(fc.ROOT).as_posix()

    fc.ffmpeg(
        "-i", str(video.resolve()),
        "-vf", f"ass={ass_rel}:fontsdir={fonts_rel}",
        "-c:v", "libx264", "-preset", preset["preset"], "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        "-movflags", "+faststart",
        str(dest.resolve()),
        cwd=fc.ROOT,
        timeout=10800,
    )
    out_info = fc.probe_media(dest)
    print(f"\nburned   {fc.rel(dest)}")
    print(f"         {out_info.get('width')}x{out_info.get('height')}  {fc.human_duration(out_info.get('duration'))}")
    print(f"canvas   {style['width']}x{height}  font {style['size']}px  margin {style['margin_v']}px")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
