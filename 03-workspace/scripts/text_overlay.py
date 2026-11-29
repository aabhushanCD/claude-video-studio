"""Render text cards / lower thirds as transparent PNGs.

Rendered PNGs go to 03-workspace/generated-assets/overlays/ and are composited
by build.py via the "overlays" section of timeline.json. Doing text in Pillow
avoids FFmpeg drawtext escaping, which breaks on quotes and commas.

Usage:
  python 03-workspace/scripts/text_overlay.py --text "Chapter 1" --out ch1.png
  python 03-workspace/scripts/text_overlay.py --text "Kathmandu" --subtext "2026" --size 72 --color "#FFE066"
  python 03-workspace/scripts/text_overlay.py --text "Note" --box --width 1400
"""

from __future__ import annotations

import argparse
from pathlib import Path

import ffmpeg_common as fc

FONT_EXTS = {".ttf", ".otf", ".ttc"}


def find_font(name: str | None) -> str | None:
    fonts = fc.ASSETS / "fonts"
    if fonts.is_dir():
        candidates = [p for p in fonts.iterdir() if p.suffix.lower() in FONT_EXTS]
        if name:
            for p in candidates:
                if p.stem.lower() == name.lower():
                    return str(p)
        if candidates:
            return str(sorted(candidates, key=lambda p: p.name.lower())[0])
    if name:
        for base in (Path("C:/Windows/Fonts"), Path.home() / "AppData/Local/Microsoft/Windows/Fonts"):
            for ext in FONT_EXTS:
                candidate = base / f"{name}{ext}"
                if candidate.is_file():
                    return str(candidate)
    fallback = Path("C:/Windows/Fonts/arial.ttf")
    return str(fallback) if fallback.is_file() else None


def parse_colour(value: str) -> tuple[int, int, int, int]:
    """#RRGGBB or #RRGGBBAA in ASS alpha order (00 opaque, FF transparent)."""
    raw = value.strip().lstrip("#")
    if len(raw) == 6:
        return (int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16), 255)
    if len(raw) == 8:
        return (
            int(raw[0:2], 16),
            int(raw[2:4], 16),
            int(raw[4:6], 16),
            255 - int(raw[6:8], 16),
        )
    raise SystemExit(f"invalid colour '{value}'; use #RRGGBB or #RRGGBBAA")


def main() -> int:
    ap = argparse.ArgumentParser(description="Render a text overlay PNG with transparency.")
    ap.add_argument("--text", required=True)
    ap.add_argument("--subtext", default="")
    ap.add_argument("--out", help="output PNG (default 03-workspace/generated-assets/overlays/<slug>.png)")
    ap.add_argument("--size", type=int, default=64, help="main text size in px")
    ap.add_argument("--sub-size", type=int, default=None)
    ap.add_argument("--font", help="font family name from 01-assets/fonts/")
    ap.add_argument("--color", default="#FFFFFF")
    ap.add_argument("--sub-color", default="#D0D0D0")
    ap.add_argument("--box", action="store_true", help="draw a rounded background box")
    ap.add_argument("--box-color", default="#000000B4")
    ap.add_argument("--width", type=int, help="fixed canvas width (default: fit text)")
    ap.add_argument("--align", choices=["left", "center", "right"], default="center")
    ap.add_argument("--padding", type=int, default=32)
    args = ap.parse_args()

    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        raise SystemExit("Pillow is required for text overlays: py -m pip install pillow")

    font_path = find_font(args.font)
    if not font_path:
        raise SystemExit("no usable font found; place a .ttf in 01-assets/fonts/")
    main_font = ImageFont.truetype(font_path, args.size)
    sub_font = ImageFont.truetype(font_path, args.sub_size or max(18, args.size // 2))

    probe = Image.new("RGBA", (10, 10))
    draw = ImageDraw.Draw(probe)
    lines = [args.text] + ([args.subtext] if args.subtext else [])
    boxes = [draw.textbbox((0, 0), lines[0], font=main_font)]
    text_w = boxes[0][2] - boxes[0][0]
    text_h = boxes[0][3] - boxes[0][1]
    sub_w = sub_h = 0
    if args.subtext:
        sb = draw.textbbox((0, 0), args.subtext, font=sub_font)
        sub_w, sub_h = sb[2] - sb[0], sb[3] - sb[1]

    content_w = max(text_w, sub_w)
    content_h = text_h + (sub_h + args.size // 4 if args.subtext else 0)
    pad = args.padding
    width = args.width or content_w + pad * 2
    width = max(width, content_w + pad * 2)
    height = content_h + pad * 2

    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    if args.box:
        draw.rounded_rectangle([0, 0, width - 1, height - 1], radius=18, fill=parse_colour(args.box_color))

    def x_for(text_w: int) -> int:
        if args.align == "left":
            return pad
        if args.align == "right":
            return width - pad - text_w
        return (width - text_w) // 2

    y = pad
    draw.text((x_for(text_w), y), args.text, font=main_font, fill=parse_colour(args.color))
    if args.subtext:
        y += text_h + args.size // 4
        draw.text((x_for(sub_w), y), args.subtext, font=sub_font, fill=parse_colour(args.sub_color))

    if args.out:
        dest = Path(args.out)
    else:
        slug = "".join(c if c.isalnum() else "-" for c in args.text.lower())[:40].strip("-")
        dest = fc.ROOT / "03-workspace" / "generated-assets" / "overlays" / f"{slug or 'overlay'}.png"
    fc.ensure_parent(dest)
    canvas.save(dest)
    print(f"overlay  {fc.rel(dest)}  {width}x{height}  font={Path(font_path).stem}")
    print("Add it to timeline.json overlays with start/end/x/y.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
