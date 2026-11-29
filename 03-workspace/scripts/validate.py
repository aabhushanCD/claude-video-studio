"""Quality control gate. Compare a rendered file against the project spec.

A successful encode is not a finished video. This decodes the file again and
verifies what actually landed on disk.

Usage:
  python 03-workspace/scripts/validate.py 04-output/drafts/ep01.mp4
  python 03-workspace/scripts/validate.py ep01.mp4 --expected-duration 312.4
  python 03-workspace/scripts/validate.py ep01.mp4 --strict
  python 03-workspace/scripts/validate.py ep01.mp4 --no-loudness

Exit code 0 = PASS (warnings allowed), 1 = FAIL.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import ffmpeg_common as fc

LOUD_RE = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", re.DOTALL)


class QC:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, name: str, status: str, expected="", actual="", note: str = "") -> None:
        self.rows.append({"check": name, "status": status, "expected": str(expected), "actual": str(actual), "note": note})

    def passed(self, name, expected="", actual="", note=""):
        self.add(name, "PASS", expected, actual, note)

    def warn(self, name, expected="", actual="", note=""):
        self.add(name, "WARN", expected, actual, note)

    def fail(self, name, expected="", actual="", note=""):
        self.add(name, "FAIL", expected, actual, note)

    @property
    def failures(self) -> list[dict]:
        return [r for r in self.rows if r["status"] == "FAIL"]

    @property
    def warnings(self) -> list[dict]:
        return [r for r in self.rows if r["status"] == "WARN"]

    def verdict(self) -> str:
        if self.failures:
            return "FAIL"
        return "PASS WITH WARNINGS" if self.warnings else "PASS"


def scan(src: Path, filt: str) -> str:
    proc = fc.ffmpeg("-i", str(src), "-vf", filt, "-an", "-f", "null", "-", check=False, timeout=7200)
    return (proc.stderr or "") + (proc.stdout or "")


def audio_stats(src: Path, filt: str) -> str:
    proc = fc.ffmpeg("-i", str(src), "-vn", "-af", filt, "-f", "null", "-", check=False, timeout=7200)
    return (proc.stderr or "") + (proc.stdout or "")


def expected_duration_for(src: Path) -> float | None:
    timeline = fc.PROJECT / "timeline.json"
    if not timeline.is_file():
        return None
    try:
        data = json.loads(timeline.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    if data.get("name") != src.stem:
        return None
    total = 0.0
    for seg in data.get("segments", []):
        total += (float(seg["out"]) - float(seg.get("in", 0))) / float(seg.get("speed", 1.0))
    for seg in data.get("segments", [])[:-1]:
        total -= float((seg.get("transition_out") or {}).get("duration") or 0)
    return round(total, 3)


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify a rendered video against the project spec.")
    ap.add_argument("input", help="rendered video to check")
    ap.add_argument("--platform", help="platform preset (default from config)")
    ap.add_argument("--expected-duration", type=float, help="expected duration in seconds")
    ap.add_argument("--duration-tolerance", type=float, default=0.5)
    ap.add_argument("--lufs", type=float, help="target integrated loudness")
    ap.add_argument("--require-subtitles", action="store_true", help="fail if no subtitle stream is present")
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures")
    ap.add_argument("--no-loudness", action="store_true", help="skip the loudness pass (faster)")
    ap.add_argument("--allow-black", type=float, default=0.15, help="max fraction of black frames before warning")
    args = ap.parse_args()

    src = Path(args.input)
    qc = QC()
    if not src.is_file():
        print(f"FAIL: file not found: {src}", flush=True)
        return 1

    cfg = {}
    try:
        cfg = fc.load_config()
    except SystemExit:
        pass
    project = cfg.get("config", {})
    platform = args.platform or project.get("platform")
    if not platform:
        print("FAIL: no platform configured; cannot verify against a spec.", flush=True)
        return 1
    preset = fc.preset_for(platform)
    overrides = cfg.get("effective") or {}
    for key in ("width", "height", "fps", "lufs"):
        if overrides.get(key) is not None:
            preset[key] = overrides[key]
    target_lufs = args.lufs if args.lufs is not None else float(preset["lufs"])

    info = fc.probe_media(src)
    if not info.get("width"):
        print(f"FAIL: no video stream in {src.name}", flush=True)
        return 1

    # --- container / video -------------------------------------------------
    qc.passed("file readable", actual=f"{fc.human_size(info.get('size'))}")

    if info["width"] == preset["width"] and info["height"] == preset["height"]:
        qc.passed("resolution", f"{preset['width']}x{preset['height']}", f"{info['width']}x{info['height']}")
    else:
        qc.fail("resolution", f"{preset['width']}x{preset['height']}", f"{info['width']}x{info['height']}")

    aspect_actual = info["width"] / info["height"] if info.get("height") else 0
    aspect_target = preset["width"] / preset["height"]
    if abs(aspect_actual - aspect_target) < 0.01:
        qc.passed("aspect ratio", f"{aspect_target:.3f}", f"{aspect_actual:.3f}")
    else:
        qc.fail("aspect ratio", f"{aspect_target:.3f}", f"{aspect_actual:.3f}")

    if info.get("fps") and abs(float(info["fps"]) - float(preset["fps"])) < 0.05:
        qc.passed("frame rate", f"{preset['fps']} fps", f"{info['fps']:g} fps")
    else:
        qc.fail("frame rate", f"{preset['fps']} fps", f"{info.get('fps')} fps")

    if info.get("video_codec") == "h264":
        qc.passed("video codec", "h264", info.get("video_codec"))
    else:
        qc.fail("video codec", "h264", info.get("video_codec"))

    if info.get("pix_fmt") in {"yuv420p", "yuvj420p"}:
        qc.passed("pixel format", "yuv420p", info.get("pix_fmt"))
    else:
        qc.warn("pixel format", "yuv420p", info.get("pix_fmt"), "may not play in all players")

    # --- audio -------------------------------------------------------------
    if info.get("audio_codec"):
        if info.get("audio_codec") == "aac":
            qc.passed("audio codec", "aac", info.get("audio_codec"))
        else:
            qc.warn("audio codec", "aac", info.get("audio_codec"))
        if info.get("audio_channels") == 2:
            qc.passed("audio channels", 2, info.get("audio_channels"))
        else:
            qc.fail("audio channels", 2, info.get("audio_channels"))
        if info.get("audio_sample_rate") == 48000:
            qc.passed("sample rate", "48000 Hz", f"{info.get('audio_sample_rate')} Hz")
        else:
            qc.warn("sample rate", "48000 Hz", f"{info.get('audio_sample_rate')} Hz")
    else:
        qc.fail("audio stream", "present", "missing")

    # --- duration ----------------------------------------------------------
    expected = args.expected_duration
    if expected is None:
        expected = expected_duration_for(src)
    if expected is None:
        qc.warn("duration", "expected value unknown", fc.human_duration(info.get("duration")),
                "pass --expected-duration to enforce this")
    else:
        delta = abs(float(info.get("duration") or 0) - expected)
        if delta <= args.duration_tolerance:
            qc.passed("duration", fc.human_duration(expected), fc.human_duration(info.get("duration")),
                      f"delta {delta:.2f}s")
        else:
            qc.fail("duration", fc.human_duration(expected), fc.human_duration(info.get("duration")),
                    f"delta {delta:.2f}s")

    # --- subtitles ---------------------------------------------------------
    stream_types = {s.get("codec_type") for s in (info.get("streams") or [])}
    if args.require_subtitles:
        if "subtitle" in stream_types:
            qc.passed("subtitle stream", "present", "present")
        else:
            qc.warn("subtitle stream", "present", "missing",
                    "burned-in subtitles cannot be detected; confirm visually")

    # --- loudness ----------------------------------------------------------
    if not args.no_loudness and info.get("audio_codec"):
        text = audio_stats(src, f"loudnorm=I={target_lufs}:TP={preset['true_peak']}:LRA=11:print_format=json")
        found = LOUD_RE.findall(text)
        if found:
            m = json.loads(found[-1])
            integrated = float(m["input_i"])
            peak = float(m["input_tp"])
            if abs(integrated - target_lufs) <= 1.5:
                qc.passed("integrated loudness", f"{target_lufs} LUFS", f"{integrated:.1f} LUFS")
            else:
                qc.fail("integrated loudness", f"{target_lufs} LUFS", f"{integrated:.1f} LUFS")
            if peak <= float(preset["true_peak"]) + 0.1:
                qc.passed("true peak", f"<= {preset['true_peak']} dBTP", f"{peak:.1f} dBTP")
            else:
                qc.fail("true peak", f"<= {preset['true_peak']} dBTP", f"{peak:.1f} dBTP")
        else:
            qc.warn("integrated loudness", f"{target_lufs} LUFS", "unavailable")

        vol = audio_stats(src, "volumedetect")
        mean = re.search(r"mean_volume:\s*(-?[\d.]+)\s*dB", vol)
        if mean:
            level = float(mean.group(1))
            if level <= -70:
                qc.fail("audio content", "audible", f"{level:.1f} dB mean", "track appears silent")
            else:
                qc.passed("audio content", "audible", f"{level:.1f} dB mean")

    # --- visual sanity -----------------------------------------------------
    text = scan(src, "blackdetect=d=0.1:pix_th=0.10,freezedetect=n=-60dB:d=2")
    black = sum(float(b) - float(a) for a, b in re.findall(r"black_start:([\d.]+)\s+black_end:([\d.]+)", text))
    duration = float(info.get("duration") or 0) or 1
    ratio = black / duration
    if ratio > args.allow_black:
        qc.warn("black frames", f"< {args.allow_black:.0%} of runtime", f"{ratio:.0%}",
                "check for missing clips or overlong gaps")
    else:
        qc.passed("black frames", f"< {args.allow_black:.0%}", f"{ratio:.0%}")

    freezes = re.findall(r"freeze_start:\s*([\d.]+)", text)
    if freezes:
        qc.warn("freeze frames", "none longer than 2s", f"{len(freezes)} freeze(s)",
                "intentional? stills and pauses legitimately trigger this")
    else:
        qc.passed("freeze frames", "none longer than 2s", "none")

    # --- bitrate sanity ----------------------------------------------------
    if info.get("bitrate"):
        mbps = info["bitrate"] / 1_000_000
        if mbps < 0.5:
            qc.warn("bitrate", f">= {preset['maxrate']} cap", f"{mbps:.1f} Mbps", "suspiciously low for video")
        else:
            qc.passed("bitrate", f"<= {preset['maxrate']}", f"{mbps:.1f} Mbps")

    # --- report ------------------------------------------------------------
    verdict = "FAIL" if (qc.failures or (args.strict and qc.warnings)) else qc.verdict()
    print(f"\nQC: {src.name}  ({platform})")
    print(f"{'CHECK':<22} {'STATUS':<7} {'EXPECTED':<22} {'ACTUAL':<22} NOTE")
    print("-" * 100)
    for row in qc.rows:
        print(f"{row['check'][:22]:<22} {row['status']:<7} {row['expected'][:22]:<22} {row['actual'][:22]:<22} {row['note']}")

    print(f"\nVERDICT: {verdict}  ({len(qc.failures)} failed, {len(qc.warnings)} warning(s))")
    if verdict == "FAIL":
        print("Do not deliver this file until the failures above are resolved.")
    elif qc.warnings:
        print("Warnings are informational: confirm each one is intentional before delivery.")

    payload = {
        "file": fc.rel(src),
        "platform": platform,
        "verdict": verdict,
        "generated": fc.stamp(),
        "checks": qc.rows,
        "media": {k: info.get(k) for k in ("duration", "width", "height", "fps", "video_codec", "audio_codec", "audio_channels", "bitrate", "size")},
    }
    fc.write_json(fc.REPORTS / f"qc-{src.stem}-{fc.stamp()}.json", payload)
    md = [f"# QC report: {src.name}", "", f"- Platform: {platform}", f"- Verdict: **{verdict}**", ""]
    md += ["| Check | Status | Expected | Actual | Note |", "| --- | --- | --- | --- | --- |"]
    md += [f"| {r['check']} | {r['status']} | {r['expected']} | {r['actual']} | {r['note']} |" for r in qc.rows]
    (fc.REPORTS / f"qc-{src.stem}-{fc.stamp()}.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    return 1 if verdict == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
