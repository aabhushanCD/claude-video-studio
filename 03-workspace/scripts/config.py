"""Compile PROJECT_CONFIG.md into 03-workspace/cache/project.json.

PROJECT_CONFIG.md is the single authoritative source for project settings.
This script reads the ```json block inside it, validates it, and writes the
machine-readable copy the other tools consume.

Usage:
  python 03-workspace/scripts/config.py --check
  python 03-workspace/scripts/config.py --write
  python 03-workspace/scripts/config.py --show
  python 03-workspace/scripts/config.py --set platform=youtube-16x9
  python 03-workspace/scripts/config.py --set audio.target_lufs=-16
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import ffmpeg_common as fc

CONFIG_MD = fc.ROOT / "PROJECT_CONFIG.md"
BLOCK_RE = re.compile(r"```json\s*\n(.*?)\n```", re.DOTALL)

DEFAULTS = {
    "project": {"title": "", "client": "", "audience": "", "goal": "", "deadline": ""},
    "platform": None,
    "format": {"width": None, "height": None, "fps": None, "aspect": None},
    "style": {"look": "", "pace": "", "notes": ""},
    "audio": {"target_lufs": -14.0, "true_peak_dbtp": -1.0, "music_gain_db": -18.0},
    "subtitles": {"required": False, "language": "en", "burn_in": True, "font": "Inter", "style": "auto"},
    "delivery": {"filenames": "descriptive", "thumbnail": True, "contact_sheet": False},
    "overrides": {},
    "notes": [],
}


def read_block() -> dict:
    if not CONFIG_MD.exists():
        raise SystemExit(f"Missing {CONFIG_MD}")
    match = BLOCK_RE.search(CONFIG_MD.read_text(encoding="utf-8"))
    if not match:
        raise SystemExit("PROJECT_CONFIG.md must contain one ```json fenced block.")
    return json.loads(match.group(1))


def write_block(data: dict) -> None:
    text = CONFIG_MD.read_text(encoding="utf-8")
    body = json.dumps(data, indent=2)
    if not BLOCK_RE.search(text):
        raise SystemExit("PROJECT_CONFIG.md must contain one ```json fenced block.")
    text = BLOCK_RE.sub(lambda _m: f"```json\n{body}\n```", text, count=1)
    CONFIG_MD.write_text(text, encoding="utf-8")
    fc.log(f"updated {fc.rel(CONFIG_MD)}")


def coerce(raw: str, current):
    if isinstance(current, bool):
        return raw.strip().lower() in {"1", "true", "yes", "on"}
    if isinstance(current, (int, float)):
        try:
            return float(raw) if "." in raw else int(raw)
        except ValueError:
            raise SystemExit(f"Expected a number, got '{raw}'")
    if current is None:
        low = raw.strip().lower()
        if low in {"null", "none", ""}:
            return None
        if low in {"true", "false"}:
            return low == "true"
        try:
            return float(raw) if "." in raw else int(raw)
        except ValueError:
            return raw
    return raw


def set_value(data: dict, dotted: str, raw: str) -> None:
    keys = dotted.split(".")
    node = data
    for key in keys[:-1]:
        if key not in node or not isinstance(node[key], dict):
            node[key] = {}
        node = node[key]
    node[keys[-1]] = coerce(raw, node.get(keys[-1]))


def validate(data: dict) -> list[str]:
    errors: list[str] = []
    platform = data.get("platform")
    if platform is not None and platform not in fc.PLATFORMS:
        errors.append(f"platform '{platform}' is not one of: {', '.join(fc.PLATFORMS)}")

    fmt = data.get("format") or {}
    for dim in ("width", "height"):
        value = fmt.get(dim)
        if value is not None and (not isinstance(value, int) or value <= 0 or value % 2):
            errors.append(f"format.{dim} must be a positive even integer")
    fps = fmt.get("fps")
    if fps is not None and fps not in (23.976, 24, 25, 29.97, 30, 50, 59.94, 60):
        errors.append(f"format.fps {fps} is non-standard; use 24/25/30/50/60")

    audio = data.get("audio") or {}
    lufs = audio.get("target_lufs")
    if not isinstance(lufs, (int, float)) or not -30 <= lufs <= -8:
        errors.append("audio.target_lufs must be between -30 and -8")
    peak = audio.get("true_peak_dbtp")
    if not isinstance(peak, (int, float)) or not -6 <= peak <= 0:
        errors.append("audio.true_peak_dbtp must be between -6 and 0")

    if data.get("subtitles", {}).get("burn_in") and platform and platform not in fc.PLATFORMS:
        errors.append("subtitles.burn_in needs a valid platform so sizing can be resolved")

    if not platform:
        errors.append("platform is null: Claude must ask the user before rendering")
    return errors


def compile_config(data: dict) -> dict:
    platform = data.get("platform")
    effective = fc.preset_for(platform) if platform else None
    if effective:
        for key, value in (data.get("format") or {}).items():
            if value is not None:
                effective[key if key != "aspect" else "aspect"] = value
        overrides = data.get("overrides") or {}
        effective.update({k: v for k, v in overrides.items() if v is not None})
        if effective.get("width") and effective.get("height"):
            from math import gcd

            g = gcd(int(effective["width"]), int(effective["height"]))
            effective["aspect"] = f"{int(effective['width']) // g}:{int(effective['height']) // g}"
    return {"config": data, "effective": effective}


def main() -> int:
    ap = argparse.ArgumentParser(description="Compile PROJECT_CONFIG.md -> project.json")
    ap.add_argument("--check", action="store_true", help="validate only, do not write")
    ap.add_argument("--write", action="store_true", help="validate and write project.json")
    ap.add_argument("--show", action="store_true", help="print the compiled settings")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="update a setting in PROJECT_CONFIG.md")
    args = ap.parse_args()

    data = read_block()
    if args.set:
        for item in args.set:
            if "=" not in item:
                raise SystemExit(f"--set expects KEY=VALUE, got '{item}'")
            key, raw = item.split("=", 1)
            set_value(data, key.strip(), raw)
        write_block(data)

    errors = validate(data)
    hard = [e for e in errors if "platform is null" not in e]

    if args.show or not (args.check or args.write):
        print(json.dumps(compile_config(data), indent=2))

    if errors:
        print("\nValidation:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)

    if hard:
        print("\nFAIL: fix the errors above.", file=sys.stderr)
        return 1

    if args.write:
        fc.write_json(fc.CONFIG_JSON, compile_config(data))

    if not data.get("platform"):
        print("\nWAITING ON USER: no platform set, so rendering is blocked until one is chosen.")
    else:
        label = fc.PLATFORMS[data["platform"]]["label"]
        print(f"\nPASS: config valid for {label}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
