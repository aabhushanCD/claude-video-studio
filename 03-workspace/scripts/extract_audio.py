"""Extract audio from a video, or normalize audio format for editing.

Usage:
  python 03-workspace/scripts/extract_audio.py -i clip.mp4
  python 03-workspace/scripts/extract_audio.py -i clip.mp4 --format flac --rate 48000
  python 03-workspace/scripts/extract_audio.py -i interview.wav --mono --out 03-workspace/generated-assets/audio/vo.wav

Default output: 03-workspace/generated-assets/audio/<name>.wav (48 kHz, stereo, PCM).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import ffmpeg_common as fc

ENCODERS = {
    "wav": ["-c:a", "pcm_s16le"],
    "flac": ["-c:a", "flac"],
    "mp3": ["-c:a", "libmp3lame", "-q:a", "2"],
    "m4a": ["-c:a", "aac", "-b:a", "192k"],
}


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract or convert audio.")
    ap.add_argument("-i", "--input", required=True)
    ap.add_argument("-o", "--out", help="output file; extension picks the format")
    ap.add_argument("--format", choices=sorted(ENCODERS), help="override output format")
    ap.add_argument("--rate", type=int, default=48000, help="sample rate (default 48000)")
    ap.add_argument("--mono", action="store_true", help="downmix to one channel")
    ap.add_argument("--no-normalize", action="store_true", help="keep source channel layout")
    args = ap.parse_args()

    src = Path(args.input)
    if not src.is_file():
        raise SystemExit(f"not found: {src}")
    info = fc.probe_media(src)
    if not info.get("audio_codec"):
        raise SystemExit(f"no audio stream in {src.name}")

    fmt = args.format or (Path(args.out).suffix.lstrip(".").lower() if args.out else "wav")
    fmt = "m4a" if fmt in {"m4a", "aac", "mp4"} else fmt
    if fmt not in ENCODERS:
        raise SystemExit(f"unsupported format '{fmt}'; choose from {', '.join(ENCODERS)}")

    out = Path(args.out) if args.out else fc.ROOT / "03-workspace" / "generated-assets" / "audio" / f"{src.stem}.{fmt}"
    fc.ensure_parent(out)

    cmd = ["-i", str(src), "-vn"]
    if not args.no_normalize:
        cmd += ["-ac", "1" if args.mono else "2"]
    cmd += ["-ar", str(args.rate), *ENCODERS[fmt], str(out)]
    fc.ffmpeg(*cmd)

    result = fc.probe_media(out)
    print(f"{fc.rel(out)}  {fc.human_duration(result.get('duration'))}  "
          f"{result.get('audio_codec')}  {result.get('audio_sample_rate')} Hz  "
          f"{result.get('audio_channels')}ch  {fc.human_size(result.get('size'))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
