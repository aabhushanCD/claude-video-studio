"""ASS subtitle preparation shared by subtitles.py and build.py.

libass renders SRT against a 384x288 canvas, so pixel font sizes are not
predictable. We convert to ASS first and set PlayResX/PlayResY to the real
video size, which makes "60 px" mean 60 px.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import ffmpeg_common as fc

STYLE_FIELDS = 22


def hex_to_ass(value: str) -> str:
    """#RRGGBB or #RRGGBBAA -> &HAABBGGRR (ASS alpha: 00 opaque, FF transparent)."""
    raw = value.strip().lstrip("#")
    if len(raw) == 6:
        raw += "00"
    if len(raw) != 8:
        raise SystemExit(f"invalid colour '{value}'; use #RRGGBB or #RRGGBBAA")
    rr, gg, bb, aa = raw[0:2], raw[2:4], raw[4:6], raw[6:8]
    return f"&H{aa}{bb}{gg}{rr}".upper()


def convert_to_ass(src: Path, dest: Path) -> Path:
    dest = fc.ensure_parent(dest)
    if src.suffix.lower() in {".ass", ".ssa"}:
        shutil.copyfile(src, dest)
        return dest
    fc.ffmpeg("-i", str(src), "-c:s", "ass", str(dest))
    return dest


def style_ass(
    ass_path: Path,
    width: int,
    height: int,
    size: int,
    margin_v: int,
    *,
    font: str = "Arial",
    color: str = "#FFFFFF",
    outline_colour: str = "#000000",
    box: bool = False,
    box_colour: str = "#000000B4",
    bold: bool = False,
    italic: bool = False,
    outline: float = 3.0,
    shadow: float = 1.0,
) -> Path:
    text = ass_path.read_text(encoding="utf-8", errors="replace")
    if "[Script Info]" not in text:
        text = "[Script Info]\nScriptType: v4.00+\n\n" + text

    def header(name: str, value: str, body: str) -> str:
        pattern = re.compile(rf"^{name}:\s*.*$", re.MULTILINE)
        if pattern.search(body):
            return pattern.sub(f"{name}: {value}", body, count=1)
        return body.replace("[Script Info]", f"[Script Info]\n{name}: {value}", 1)

    text = header("PlayResX", str(width), text)
    text = header("PlayResY", str(height), text)
    text = header("ScaledBorderAndShadow", "yes", text)

    primary = hex_to_ass(color)
    style = ",".join(
        [
            "Default", font, str(size), primary, primary, hex_to_ass(outline_colour),
            hex_to_ass(box_colour) if box else "&H80000000",
            "-1" if bold else "0",
            "-1" if italic else "0",
            "0", "0", "100", "100", "0", "0",
            "3" if box else "1", str(outline), str(shadow),
            "2", "40", "40", str(margin_v), "1",
        ]
    )

    style_re = re.compile(rf"^Style:\s*[^,\r\n]+(?:,[^,\r\n]*){{{STYLE_FIELDS}}}\s*$", re.MULTILINE)
    if style_re.search(text):
        text = style_re.sub(f"Style: {style}", text, count=1)
    elif "[Events]" in text:
        text = text.replace("[Events]", f"Style: {style}\n\n[Events]", 1)
    ass_path.write_text(text, encoding="utf-8")
    return ass_path


def prepare(
    src: Path,
    dest: Path,
    width: int,
    height: int,
    size: int,
    margin_v: int,
    **kwargs,
) -> Path:
    """Convert any subtitle file to a styled ASS at the given canvas size."""
    convert_to_ass(src, dest)
    return style_ass(dest, width, height, size, margin_v, **kwargs)


def preset_style(preset: dict, video_height: int, overrides: dict | None = None) -> dict:
    """Scale the preset's pixel values to the actual video height."""
    factor = video_height / preset["height"] if preset.get("height") else 1.0
    values = {
        "width": preset["width"],
        "height": preset["height"],
        "size": max(12, round(preset["sub_font_size"] * factor)),
        "margin_v": max(10, round(preset["sub_margin_v"] * factor)),
        "font": "Arial",
        "color": "#FFFFFF",
        "outline_colour": "#000000",
        "box": False,
        "bold": False,
        "italic": False,
    }
    values.update({k: v for k, v in (overrides or {}).items() if v is not None})
    return values
