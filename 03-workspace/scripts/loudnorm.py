"""Two-pass EBU R128 loudness normalization.

Usage:
  python 03-workspace/scripts/loudnorm.py -i mix.wav
  python 03-workspace/scripts/loudnorm.py -i draft.mp4 --lufs -14 --tp -1
  python 03-workspace/scripts/loudnorm.py -i draft.mp4 --measure-only

Pass 1 measures integrated loudness, true peak, LRA and threshold. Pass 2
applies a linear gain using those measurements, so the mix does not pump.
`build.py` imports normalize_file() to guarantee deliverables are compliant.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import ffmpeg_common as fc

JSON_RE = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", re.DOTALL)


def measure(src: Path, lufs: float, tp: float, lra: float = 11.0) -> dict:
    proc = fc.ffmpeg(
        "-i", str(src),
        "-af", f"loudnorm=I={lufs}:TP={tp}:LRA={lra}:print_format=json",
        "-f", "null", "-",
        check=False,
        timeout=7200,
    )
    text = (proc.stderr or "") + (proc.stdout or "")
    found = JSON_RE.findall(text)
    if not found:
        raise RuntimeError("could not parse loudnorm measurements:\n" + text[-1500:])
    return json.loads(found[-1])


def normalize_file(
    src: Path,
    dest: Path,
    lufs: float = -14.0,
    tp: float = -1.0,
    lra: float = 11.0,
    linear: bool = True,
) -> dict:
    """Two-pass normalize `src` into `dest`. Video is stream-copied."""
    info = fc.probe_media(src)
    if not info.get("audio_codec"):
        raise RuntimeError(f"no audio stream in {src.name}")

    m = measure(src, lufs, tp, lra)
    chain = (
        f"loudnorm=I={lufs}:TP={tp}:LRA={lra}"
        f":measured_I={m['input_i']}:measured_TP={m['input_tp']}"
        f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}"
        f":offset={m['target_offset']}:linear={'true' if linear else 'false'}"
        f":print_format=summary"
    )

    dest = fc.ensure_parent(fc.guarded_output(dest))
    suffix = dest.suffix.lower()
    if info["type"] == "video":
        cmd = [
            "-i", str(src), "-map", "0:v:0", "-map", "0:a:0",
            "-c:v", "copy", "-af", chain,
            "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", str(dest),
        ]
    else:
        encoder = ["-c:a", "pcm_s16le"]
        if suffix in {".m4a", ".aac"}:
            encoder = ["-c:a", "aac", "-b:a", "192k"]
        elif suffix == ".mp3":
            encoder = ["-c:a", "libmp3lame", "-q:a", "2"]
        elif suffix in {".flac"}:
            encoder = ["-c:a", "flac"]
        cmd = ["-i", str(src), "-vn", "-af", chain, "-ar", "48000", *encoder, str(dest)]

    fc.ffmpeg(*cmd, timeout=7200)
    return measure(dest, lufs, tp, lra)


def main() -> int:
    ap = argparse.ArgumentParser(description="Normalize loudness to a target LUFS (two-pass).")
    ap.add_argument("-i", "--input", required=True)
    ap.add_argument("-o", "--out", help="output file (default: <name>-loudnorm.<ext>)")
    ap.add_argument("--lufs", type=float, default=None, help="target integrated loudness (default from config, -14)")
    ap.add_argument("--tp", type=float, default=None, help="true peak ceiling in dBTP (default -1)")
    ap.add_argument("--lra", type=float, default=11.0, help="loudness range target")
    ap.add_argument("--measure-only", action="store_true", help="print measurements and stop")
    ap.add_argument("--dynamic", action="store_true", help="use dynamic mode instead of linear gain")
    args = ap.parse_args()

    src = Path(args.input)
    if not src.is_file():
        raise SystemExit(f"not found: {src}")

    lufs, tp = args.lufs, args.tp
    if lufs is None or tp is None:
        try:
            cfg = fc.load_config().get("config", {}).get("audio", {})
        except SystemExit:
            cfg = {}
        lufs = lufs if lufs is not None else float(cfg.get("target_lufs", -14))
        tp = tp if tp is not None else float(cfg.get("true_peak_dbtp", -1))

    if not fc.probe_media(src).get("audio_codec"):
        raise SystemExit(f"no audio stream in {src.name}")

    print(f"pass 1/2  measuring {src.name}")
    m = measure(src, lufs, tp, args.lra)
    print(f"  input {float(m['input_i']):.2f} LUFS  peak {float(m['input_tp']):.2f} dBTP  LRA {float(m['input_lra']):.2f} LU")

    if args.measure_only:
        print(json.dumps(m, indent=2))
        return 0

    out = Path(args.out) if args.out else src.with_name(f"{src.stem}-loudnorm{src.suffix}")
    print("pass 2/2  applying gain")
    final = normalize_file(src, out, lufs, tp, args.lra, linear=not args.dynamic)

    print(f"\nout      {fc.rel(out)}")
    print(f"result   {float(final['input_i']):.2f} LUFS  peak {float(final['input_tp']):.2f} dBTP  (target {lufs} / {tp})")
    if abs(float(final["input_i"]) - lufs) > 1.0:
        print("WARNING: result missed the target by more than 1 LU; review the source audio.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
