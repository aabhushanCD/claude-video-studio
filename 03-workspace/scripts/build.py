"""Render a video from 02-project/timeline.json.

This is the reproducible path from an approved edit plan to a file. Nothing
here decides creative choices: it executes what the timeline says.

Usage:
  python 03-workspace/scripts/build.py --check
  python 03-workspace/scripts/build.py --dry-run
  python 03-workspace/scripts/build.py
  python 03-workspace/scripts/build.py --timeline 02-project/timeline.json --out 04-output/drafts/ep01-a.mp4

Timeline schema (all paths relative to the studio root):
{
  "name": "ep01-draft-a",
  "platform": "youtube-16x9",
  "draft": true,
  "segments": [
    {"source": "01-assets/raw-footage/intro.mp4", "in": 2.0, "out": 9.5,
     "speed": 1.0, "volume_db": 0, "mute": false,
     "transition_out": {"type": "fade", "duration": 0.4}}
  ],
  "music": {"source": "01-assets/audio/music/bed.mp3", "gain_db": -20,
            "duck": true, "fade_in": 1.0, "fade_out": 2.0, "loop": true},
  "subtitles": {"source": "04-output/subtitles/ep01.srt", "burn": true},
  "overlays": [{"source": "01-assets/graphics/lower-third.png",
                "start": 4.0, "end": 8.0, "x": 80, "y": "h-260", "opacity": 1.0}]
}
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import ffmpeg_common as fc


# ---------------------------------------------------------------- validation
def load_timeline(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(f"timeline not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"timeline is not valid JSON: {exc}")
    if not data.get("segments"):
        raise SystemExit("timeline has no segments; nothing to render")
    return data


def validate(data: dict) -> list[str]:
    errors: list[str] = []
    if not data.get("name"):
        errors.append("name is required (used for output filenames and QC reports)")
    for idx, seg in enumerate(data["segments"]):
        tag = f"segments[{idx}]"
        src = seg.get("source")
        if not src:
            errors.append(f"{tag}.source is required")
            continue
        if not (fc.ROOT / src).is_file():
            errors.append(f"{tag}.source does not exist: {src}")
            continue
        start, end = seg.get("in", 0), seg.get("out")
        if end is None:
            errors.append(f"{tag}.out is required")
        elif end <= start:
            errors.append(f"{tag}.out ({end}) must be greater than in ({start})")
        else:
            info = fc.probe_media(fc.ROOT / src)
            available = float(info.get("duration") or 0)
            if available and float(end) > available + 0.05:
                errors.append(
                    f"{tag}.out ({end}s) is past the end of {Path(src).name} ({available:.2f}s)"
                )
        speed = seg.get("speed", 1.0)
        if not 0.25 <= float(speed) <= 4.0:
            errors.append(f"{tag}.speed must be between 0.25 and 4.0")
        trans = seg.get("transition_out") or {}
        if trans.get("duration", 0) and trans.get("type", "fade") not in {"fade", "dissolve", "wipeleft", "slideleft"}:
            errors.append(f"{tag}.transition_out.type is unsupported: {trans.get('type')}")
    music = data.get("music") or {}
    if music.get("source") and not (fc.ROOT / music["source"]).is_file():
        errors.append(f"music.source does not exist: {music['source']}")
    subs = data.get("subtitles") or {}
    if subs.get("burn") and not subs.get("source"):
        errors.append("subtitles.burn is true but subtitles.source is missing")
    if subs.get("source") and not (fc.ROOT / subs["source"]).is_file():
        errors.append(f"subtitles.source does not exist: {subs['source']}")
    for idx, ov in enumerate(data.get("overlays") or []):
        if not ov.get("source") or not (fc.ROOT / ov["source"]).is_file():
            errors.append(f"overlays[{idx}].source does not exist: {ov.get('source')}")
    return errors


# ---------------------------------------------------------------- helpers
def atempo_chain(speed: float) -> str:
    """FFmpeg atempo only accepts 0.5-2.0 per instance."""
    steps: list[float] = []
    remaining = speed
    while remaining > 2.0:
        steps.append(2.0)
        remaining /= 2.0
    while remaining < 0.5:
        steps.append(0.5)
        remaining /= 0.5
    steps.append(remaining)
    return ",".join(f"atempo={s:.6f}" for s in steps)


def build_filtergraph(data: dict, preset: dict, total: float) -> tuple[str, list[str], str, str]:
    fps = preset["fps"]
    width, height = preset["width"], preset["height"]
    segments = data["segments"]
    filters: list[str] = []
    inputs = len(segments)
    null_inputs: dict[int, int] = {}

    durations: list[float] = []
    for idx, seg in enumerate(segments):
        info = fc.probe_media(fc.ROOT / seg["source"])
        dur = float(seg["out"]) - float(seg.get("in", 0))
        durations.append(dur)
        if seg.get("mute") or not info.get("audio_codec"):
            null_inputs[idx] = inputs
            inputs += 1

    for idx, seg in enumerate(segments):
        speed = float(seg.get("speed", 1.0))
        out_dur = durations[idx] / speed
        filters.append(
            f"[{idx}:v]trim=0:{durations[idx]:.3f},setpts=(PTS-STARTPTS)/{speed:.6f},"
            f"fps={fps},scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,"
            f"format=yuv420p[v{idx}]"
        )
        gain = float(seg.get("volume_db", 0) or 0)
        source = f"{idx}:a" if idx not in null_inputs else f"{null_inputs[idx]}:a"
        chain = (
            f"[{source}]atrim=0:{durations[idx]:.3f},asetpts=PTS-STARTPTS,"
            f"{atempo_chain(speed)},volume={gain}dB:precision=double,"
            f"aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a{idx}]"
        )
        filters.append(chain)

    # joins
    eff = [d / float(seg.get("speed", 1.0)) for d, seg in zip(durations, segments)]
    fades = [
        float((seg.get("transition_out") or {}).get("duration") or 0)
        for seg in segments[:-1]
    ]
    any_fade = any(f > 0 for f in fades)
    if not any_fade:
        stack = "".join(f"[v{i}][a{i}]" for i in range(len(segments)))
        filters.append(f"{stack}concat=n={len(segments)}:v=1:a=1[vcat][acat]")
        video_tag, audio_tag = "vcat", "acat"
    else:
        prev_v, prev_a = "v0", "a0"
        cumulative = eff[0]
        for k in range(1, len(segments)):
            fade = fades[k - 1] if fades[k - 1] > 0 else 1.0 / fps
            fade = min(fade, min(eff[k - 1], eff[k]) / 2 - 0.01)
            if fade <= 0:
                raise SystemExit(f"segment {k - 1} is too short for its transition")
            transition = (segments[k - 1].get("transition_out") or {}).get("type", "fade")
            offset = cumulative - fade
            filters.append(f"[{prev_v}][v{k}]xfade=transition={transition}:duration={fade:.3f}:offset={offset:.3f}[xv{k}]")
            filters.append(f"[{prev_a}][a{k}]acrossfade=d={fade:.3f}:c1=tri:c2=tri[xa{k}]")
            prev_v, prev_a = f"xv{k}", f"xa{k}"
            cumulative = cumulative + eff[k] - fade
        video_tag, audio_tag = prev_v, prev_a

    # overlays
    last = video_tag
    for idx, ov in enumerate(data.get("overlays") or []):
        src_index = inputs
        inputs += 1
        start = float(ov.get("start", 0))
        end = float(ov.get("end", total))
        opacity = float(ov.get("opacity", 1.0))
        prep = f"[{src_index}:v]format=rgba,colorchannelmixer=aa={opacity:.2f}[ov{idx}]"
        filters.append(prep)
        x = ov.get("x", "(W-w)/2")
        y = ov.get("y", "(H-h)/2")
        filters.append(
            f"[{last}][ov{idx}]overlay=x={x}:y={y}:enable='between(t,{start:.3f},{end:.3f})':eof_action=pass[nv{idx}]"
        )
        last = f"nv{idx}"
    video_tag = last

    # subtitles
    subs = data.get("subtitles") or {}
    if subs.get("burn") and subs.get("source"):
        import ass_style as ast

        src = (fc.ROOT / subs["source"]).resolve()
        style = ast.preset_style(
            preset,
            preset["height"],
            {
                "font": subs.get("font"),
                "size": subs.get("size"),
                "margin_v": subs.get("margin_v"),
            },
        )
        ass = ast.prepare(
            src,
            fc.CACHE / "subs" / "timeline.ass",
            preset["width"],
            preset["height"],
            style["size"],
            style["margin_v"],
            font=style["font"],
            box=bool(subs.get("box", False)),
        )
        rel = ass.relative_to(fc.ROOT).as_posix()
        filters.append(f"[{video_tag}]ass={rel}:fontsdir=01-assets/fonts[vsub]")
        video_tag = "vsub"

    # music bed
    music = data.get("music") or {}
    if music.get("source"):
        m_index = inputs
        inputs += 1
        gain = float(music.get("gain_db", -18))
        fade_in = float(music.get("fade_in", 0) or 0)
        fade_out = float(music.get("fade_out", 0) or 0)
        chain = (
            f"[{m_index}:a]atrim=0:{total:.3f},asetpts=PTS-STARTPTS,"
            f"volume={gain}dB:precision=double,aresample=48000,"
            f"aformat=sample_fmts=fltp:channel_layouts=stereo"
        )
        if fade_in:
            chain += f",afade=t=in:st=0:d={fade_in:.3f}"
        if fade_out:
            chain += f",afade=t=out:st={max(total - fade_out, 0):.3f}:d={fade_out:.3f}"
        filters.append(chain + "[bg]")
        if music.get("duck"):
            # The dialogue is needed twice: as the sidechain key and in the mix.
            filters.append(f"[{audio_tag}]asplit=2[dial_key][dial_mix]")
            filters.append("[bg][dial_key]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[bgduck]")
            filters.append("[dial_mix][bgduck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[amix]")
        else:
            filters.append(f"[{audio_tag}][bg]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[amix]")
        audio_tag = "amix"

    filters.append(f"[{video_tag}]format=yuv420p,setsar=1[vout]")
    filters.append(f"[{audio_tag}]alimiter=limit=0.97,aresample=48000[aout]")
    return ";".join(filters), inputs, "vout", "aout"


def main() -> int:
    ap = argparse.ArgumentParser(description="Render the video described by timeline.json.")
    ap.add_argument("--timeline", default="02-project/timeline.json")
    ap.add_argument("--out", help="override output path")
    ap.add_argument("--check", action="store_true", help="validate only")
    ap.add_argument("--dry-run", action="store_true", help="print the command without running it")
    ap.add_argument("--draft", action="store_true", help="force faster/lower-quality encode")
    ap.add_argument("--no-normalize", action="store_true", help="skip the two-pass loudness pass")
    args = ap.parse_args()

    timeline_path = Path(args.timeline)
    data = load_timeline(timeline_path if timeline_path.is_absolute() else fc.ROOT / timeline_path)
    errors = validate(data)
    if errors:
        print("Timeline is not renderable:", flush=True)
        for err in errors:
            print(f"  - {err}")
        return 1
    if args.check:
        total = sum(float(s["out"]) - float(s.get("in", 0)) for s in data["segments"])
        for seg in data["segments"][:-1]:
            total -= float((seg.get("transition_out") or {}).get("duration") or 0)
        print(f"Timeline OK: {len(data['segments'])} segment(s), net runtime {fc.human_duration(total)}.")
        return 0

    platform = data.get("platform")
    if not platform:
        raise SystemExit("timeline.platform is not set; choose a platform before rendering")
    preset = fc.preset_for(platform)
    draft = args.draft or bool(data.get("draft"))

    # timeline duration (approximate; transitions shorten it)
    total = 0.0
    for seg in data["segments"]:
        total += (float(seg["out"]) - float(seg.get("in", 0))) / float(seg.get("speed", 1.0))
    for seg in data["segments"][:-1]:
        total -= float((seg.get("transition_out") or {}).get("duration") or 0)

    out = Path(args.out) if args.out else fc.ROOT / "04-output" / "drafts" / f"{data['name']}.mp4"
    out = fc.guarded_output(out)
    fc.ensure_parent(out)

    filtergraph, _count, vtag, atag = build_filtergraph(data, preset, total)

    cmd: list[str] = []
    for seg in data["segments"]:
        cmd += ["-ss", f"{float(seg.get('in', 0)):.3f}", "-t", f"{float(seg['out']) - float(seg.get('in', 0)):.3f}", "-i", str(fc.ROOT / seg["source"])]
    # null audio inputs, in the same order build_filtergraph assigned them
    seg_infos = [fc.probe_media(fc.ROOT / s["source"]) for s in data["segments"]]
    for idx, seg in enumerate(data["segments"]):
        if seg.get("mute") or not seg_infos[idx].get("audio_codec"):
            dur = (float(seg["out"]) - float(seg.get("in", 0))) / float(seg.get("speed", 1.0))
            cmd += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
    for ov in data.get("overlays") or []:
        # Bound the image input: an unbounded -loop 1 stream makes overlay
        # keep producing frames after the main video ends.
        cmd += ["-loop", "1", "-t", f"{total + 1.0:.3f}", "-framerate", str(preset["fps"]), "-i", str(fc.ROOT / ov["source"])]
    music = data.get("music") or {}
    if music.get("source"):
        if music.get("loop", True):
            cmd += ["-stream_loop", "-1"]
        cmd += ["-i", str(fc.ROOT / music["source"])]

    crf = preset["crf"] + 6 if draft else preset["crf"]
    encode = [
        "-filter_complex", filtergraph,
        "-map", f"[{vtag}]", "-map", f"[{atag}]",
        "-c:v", "libx264", "-preset", "veryfast" if draft else preset["preset"],
        "-crf", str(crf), "-pix_fmt", "yuv420p", "-profile:v", "high",
        "-maxrate", preset["maxrate"], "-bufsize", preset["bufsize"],
        "-g", str(int(preset["fps"] * 2)),
        "-c:a", "aac", "-b:a", preset["audio_bitrate"], "-ar", "48000", "-ac", "2",
        "-t", f"{total:.3f}", "-movflags", "+faststart",
        str(out),
    ]
    full = [fc.find_ffmpeg(), "-hide_banner", "-y", *cmd, *encode]

    if args.dry_run:
        print(" ".join(f'"{c}"' if " " in c else c for c in full))
        return 0

    fc.log("rendering " + fc.rel(out))
    fc.run(full, timeout=14400, cwd=fc.ROOT)
    info = fc.probe_media(out)

    # Loudness compliance. Two-pass, audio-only: the video stream is copied,
    # so this costs seconds, not a re-encode.
    if data.get("normalize", True) and not args.no_normalize and info.get("audio_codec"):
        import loudnorm as ln

        print("normalizing audio (two-pass)")
        staging = out.with_name(f"{out.stem}.norm{out.suffix}")
        ln.normalize_file(out, staging, float(preset["lufs"]), float(preset["true_peak"]))
        staging.replace(out)
        info = fc.probe_media(out)

    print(f"\nout      {fc.rel(out)}")
    print(f"size     {fc.human_size(info.get('size'))}  {info.get('width')}x{info.get('height')}  {info.get('fps'):g}fps")
    print(f"duration {fc.human_duration(info.get('duration'))} (planned ~{fc.human_duration(total)})")
    print("\nNext: run validate.py against this file. A successful encode is not a finished video.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
