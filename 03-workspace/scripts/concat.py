"""Join clips into one file, normalizing mismatched sources.

Usage:
  python 03-workspace/scripts/concat.py a.mp4 b.mp4 c.mp4
  python 03-workspace/scripts/concat.py a.mp4 b.mp4 --crossfade 0.5
  python 03-workspace/scripts/concat.py --list clips.txt --platform youtube-16x9 --draft

Every input is scaled, padded, re-framed at the target rate, and given a
stereo 48 kHz audio stream before concatenation, so mixed sources work.
Silent clips get an anullsrc track rather than breaking the join.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import ffmpeg_common as fc


def main() -> int:
    ap = argparse.ArgumentParser(description="Concatenate clips with normalization.")
    ap.add_argument("inputs", nargs="*", help="input clips, in order")
    ap.add_argument("--list", help="text file with one input path per line")
    ap.add_argument("-o", "--out", help="output file (default 04-output/drafts/concat-<stamp>.mp4)")
    ap.add_argument("--platform", help="target platform preset")
    ap.add_argument("--width", type=int)
    ap.add_argument("--height", type=int)
    ap.add_argument("--fps", type=float)
    ap.add_argument("--crf", type=int)
    ap.add_argument("--preset", default="medium")
    ap.add_argument("--crossfade", type=float, default=0.0, help="crossfade seconds (0 = hard cuts)")
    ap.add_argument("--draft", action="store_true", help="faster, lower quality encode")
    args = ap.parse_args()

    inputs = list(args.inputs)
    if args.list:
        inputs += [ln.strip() for ln in Path(args.list).read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    paths = [Path(p) for p in inputs]
    if len(paths) < 2:
        raise SystemExit("need at least two input clips")
    for p in paths:
        if not p.is_file():
            raise SystemExit(f"not found: {p}")

    platform = args.platform
    if not platform:
        try:
            platform = fc.load_config().get("config", {}).get("platform")
        except SystemExit:
            platform = None
    if not platform:
        raise SystemExit("No platform set. Pass --platform or run config.py --set platform=...")
    preset = fc.preset_for(platform)
    width = args.width or preset["width"]
    height = args.height or preset["height"]
    fps = args.fps or preset["fps"]
    crf = args.crf if args.crf is not None else (preset["crf"] + 6 if args.draft else preset["crf"])

    infos = [fc.probe_media(p) for p in paths]
    durations = [float(i.get("duration") or 0) for i in infos]
    for p, d in zip(paths, durations):
        if d <= 0:
            raise SystemExit(f"could not read duration for {p.name}")

    out = Path(args.out) if args.out else fc.OUTPUT / "drafts" / f"concat-{fc.stamp()}.mp4"
    out = fc.guarded_output(out)
    fc.ensure_parent(out)

    cmd: list[str] = []
    for p in paths:
        cmd += ["-i", str(p)]
    extra = 0
    null_src: dict[int, int] = {}
    for idx, info in enumerate(infos):
        if not info.get("audio_codec"):
            cmd += ["-f", "lavfi", "-t", f"{durations[idx]:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
            null_src[idx] = len(paths) + extra
            extra += 1

    filters: list[str] = []
    for idx in range(len(paths)):
        filters.append(
            f"[{idx}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,"
            f"fps={fps},format=yuv420p,setpts=PTS-STARTPTS[v{idx}]"
        )
        audio_src = f"{idx}:a" if idx not in null_src else f"{null_src[idx]}:a"
        filters.append(
            f"[{audio_src}]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"asetpts=PTS-STARTPTS,apad=whole_dur={durations[idx]:.3f},atrim=0:{durations[idx]:.3f}[a{idx}]"
        )

    if args.crossfade and args.crossfade > 0 and len(paths) > 1:
        fade = min(args.crossfade, min(durations) / 2 - 0.01)
        if fade <= 0:
            raise SystemExit("clips are too short for the requested crossfade")
        prev_v, prev_a = "v0", "a0"
        cumulative = durations[0]
        for idx in range(1, len(paths)):
            offset = cumulative - fade
            filters.append(f"[{prev_v}][v{idx}]xfade=transition=fade:duration={fade:.3f}:offset={offset:.3f}[xv{idx}]")
            filters.append(f"[{prev_a}][a{idx}]acrossfade=d={fade:.3f}:c1=tri:c2=tri[xa{idx}]")
            prev_v, prev_a = f"xv{idx}", f"xa{idx}"
            cumulative = cumulative + durations[idx] - fade
        filter_complex = ";".join(filters)
        maps = ["-map", f"[{prev_v}]", "-map", f"[{prev_a}]"]
        expected = cumulative
    else:
        stack = "".join(f"[v{i}][a{i}]" for i in range(len(paths)))
        filters.append(f"{stack}concat=n={len(paths)}:v=1:a=1[vout][aout]")
        filter_complex = ";".join(filters)
        maps = ["-map", "[vout]", "-map", "[aout]"]
        expected = sum(durations)

    fc.ffmpeg(
        *cmd,
        "-filter_complex", filter_complex,
        *maps,
        "-c:v", "libx264", "-preset", args.preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-profile:v", "high", "-level", "4.1", "-g", str(int(fps * 2)),
        "-c:a", "aac", "-b:a", preset["audio_bitrate"], "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart",
        str(out),
        timeout=10800,
    )

    result = fc.probe_media(out)
    actual = float(result.get("duration") or 0)
    print(f"\nout      {fc.rel(out)}")
    print(f"size     {fc.human_size(result.get('size'))}  {result.get('width')}x{result.get('height')}  {result.get('fps'):g}fps")
    print(f"duration {fc.human_duration(actual)} (expected ~{fc.human_duration(expected)})")
    delta = abs(actual - expected)
    if delta > 0.5:
        print(f"WARNING: duration differs by {delta:.2f}s; inspect the output before using it.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
