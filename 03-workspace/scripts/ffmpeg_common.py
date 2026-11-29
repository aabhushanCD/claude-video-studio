"""Shared helpers for every studio script.

Resolves FFmpeg/FFprobe, runs commands safely, probes media, loads project
config, and provides path/logging utilities.

Resolution order for binaries:
  1. environment variable FFMPEG_BIN / FFPROBE_BIN
  2. 03-workspace/tools/<binary>
  3. system PATH
  4. imageio-ffmpeg bundled build (ffmpeg only)

ASCII-only output on purpose: Windows consoles are frequently cp1252.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "03-workspace" / "scripts"
TOOLS = ROOT / "03-workspace" / "tools"
CACHE = ROOT / "03-workspace" / "cache"
REPORTS = ROOT / "03-workspace" / "reports"
LOGS = ROOT / "03-workspace" / "logs"
TEMP = ROOT / "03-workspace" / "temporary"
PROXIES = ROOT / "03-workspace" / "proxies"
ASSETS = ROOT / "01-assets"
PROJECT = ROOT / "02-project"
OUTPUT = ROOT / "04-output"
CONFIG_JSON = CACHE / "project.json"

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".m4v", ".mts", ".m2ts", ".webm", ".wmv", ".flv", ".mpg", ".mpeg", ".ts", ".prores"}
AUDIO_EXT = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".aif", ".aiff", ".wma"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".heic"}
SUB_EXT = {".srt", ".vtt", ".ass", ".ssa"}

LOG_FILE: Path | None = None
VERBOSE = os.environ.get("STUDIO_VERBOSE") == "1"


# --------------------------------------------------------------------------
# binary discovery
# --------------------------------------------------------------------------
def _exe(name: str) -> str:
    return f"{name}.exe" if os.name == "nt" else name


def _winget_bin(name: str) -> str | None:
    """Find a binary in the winget package cache.

    PATH is only refreshed when a terminal restarts, so a just-installed
    FFmpeg would otherwise be invisible to this session.
    """
    if os.name != "nt":
        return None
    roots = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages",
        Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "WinGet" / "Packages",
    ]
    for root in roots:
        if not root.is_dir():
            continue
        try:
            matches = sorted(root.glob(f"*FFmpeg*/**/bin/{_exe(name)}"))
        except OSError:
            continue
        if matches:
            return str(matches[-1])
    return None


def find_ffmpeg() -> str:
    env = os.environ.get("FFMPEG_BIN")
    if env and Path(env).is_file():
        return env
    local = TOOLS / _exe("ffmpeg")
    if local.is_file():
        return str(local)
    found = shutil.which("ffmpeg")
    if found:
        return found
    winget = _winget_bin("ffmpeg")
    if winget:
        return winget
    try:  # last resort: the bundled binary shipped with imageio-ffmpeg
        import imageio_ffmpeg

        bundled = imageio_ffmpeg.get_ffmpeg_exe()
        if bundled and Path(bundled).is_file():
            return bundled
    except Exception:
        pass
    raise SystemExit(
        "FFmpeg not found.\n"
        "  Install it (winget install --id Gyan.FFmpeg -e), or\n"
        "  place ffmpeg.exe in 03-workspace/tools/, or\n"
        "  set the FFMPEG_BIN environment variable."
    )


def find_ffprobe() -> str | None:
    env = os.environ.get("FFPROBE_BIN")
    if env and Path(env).is_file():
        return env
    local = TOOLS / _exe("ffprobe")
    if local.is_file():
        return str(local)
    found = shutil.which("ffprobe")
    if found:
        return found
    return _winget_bin("ffprobe")


# --------------------------------------------------------------------------
# process helpers
# --------------------------------------------------------------------------
def run(cmd: list[str], *, timeout: int = 7200, check: bool = True, cwd: str | Path | None = None) -> subprocess.CompletedProcess:
    """Run a command, record it in the log, and return the completed process.

    Full stdout/stderr goes to the log file. The console stays readable; use
    STUDIO_VERBOSE=1 to echo everything.
    """
    printable = " ".join(f'"{c}"' if " " in str(c) else str(c) for c in cmd)
    log(f"$ {printable}")
    proc = subprocess.run(
        [str(c) for c in cmd],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        cwd=str(cwd) if cwd else None,
    )
    if proc.stdout.strip():
        log(proc.stdout.strip(), echo=VERBOSE)
    if proc.stderr.strip():
        log(proc.stderr.strip(), echo=VERBOSE)
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"Command failed with exit code {proc.returncode}:\n{printable}\n\n{proc.stderr.strip()[-3000:]}"
        )
    return proc


def ffmpeg(*args: str, timeout: int = 7200, check: bool = True, cwd: str | Path | None = None) -> subprocess.CompletedProcess:
    return run([find_ffmpeg(), "-hide_banner", "-y", *args], timeout=timeout, check=check, cwd=cwd)


def ffmpeg_no_overwrite(*args: str, timeout: int = 7200, check: bool = True) -> subprocess.CompletedProcess:
    """Like ffmpeg() but refuses to clobber an existing destination."""
    return run([find_ffmpeg(), "-hide_banner", "-n", *args], timeout=timeout, check=check)


# --------------------------------------------------------------------------
# logging
# --------------------------------------------------------------------------
def log(message: str, *, echo: bool | None = None) -> None:
    global LOG_FILE
    if LOG_FILE is None:
        LOGS.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        LOG_FILE = LOGS / f"{Path(sys.argv[0]).stem}-{stamp}.log"
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {message}"
    try:
        with LOG_FILE.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass
    show = VERBOSE if echo is None else echo
    if show:
        print(line, flush=True)


def step(message: str) -> None:
    print(f"\n== {message}", flush=True)
    log(f"== {message}")


# --------------------------------------------------------------------------
# probing
# --------------------------------------------------------------------------
_DUR_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
_VIDEO_RE = re.compile(r"Stream #\d+:\d+.*?: Video: ([^,]+)(.*)")
_AUDIO_RE = re.compile(r"Stream #\d+:\d+.*?: Audio: ([^,]+)(.*)")
_RES_RE = re.compile(r"(\d{2,5})x(\d{2,5})")
_FPS_RE = re.compile(r"([\d.]+)\s+fps")
_PIX_RE = re.compile(r"\b(yuv[0-9a-z]+|nv[0-9]+|p0[0-9]+|rgb[0-9a-z]+|gbr[0-9a-z]+|gray[0-9a-z]*)\b")
_RATE_RE = re.compile(r"(\d+)\s+Hz")
_CH_RE = re.compile(r"\b(mono|stereo|quad|5\.1|7\.1|downmix)\b")


def _blank(path: Path) -> dict:
    return {
        "path": str(path),
        "filename": path.name,
        "type": _kind(path),
        "duration": None,
        "size": path.stat().st_size if path.exists() else 0,
        "bitrate": None,
        "width": None,
        "height": None,
        "fps": None,
        "video_codec": None,
        "pix_fmt": None,
        "audio_codec": None,
        "audio_channels": None,
        "audio_channel_layout": None,
        "audio_sample_rate": None,
        "streams": [],
        "probe_method": None,
    }


def _kind(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in VIDEO_EXT:
        return "video"
    if ext in AUDIO_EXT:
        return "audio"
    if ext in IMAGE_EXT:
        return "image"
    if ext in SUB_EXT:
        return "subtitle"
    return "other"


def probe_media(path: str | Path) -> dict:
    path = Path(path)
    info = _blank(path)
    if not path.exists():
        info["error"] = "file not found"
        return info

    ffprobe = find_ffprobe()
    if ffprobe:
        try:
            proc = run(
                [ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
                check=False,
                timeout=120,
            )
            data = json.loads(proc.stdout or "{}")
            if data.get("streams"):
                return _from_ffprobe(info, data)
        except (json.JSONDecodeError, RuntimeError):
            pass

    return _from_ffmpeg_stderr(info, path)


def _from_ffprobe(info: dict, data: dict) -> dict:
    fmt = data.get("format", {})
    if fmt.get("duration"):
        info["duration"] = round(float(fmt["duration"]), 3)
    if fmt.get("bit_rate"):
        info["bitrate"] = int(fmt["bit_rate"])
    if fmt.get("size"):
        info["size"] = int(fmt["size"])
    info["streams"] = [
        {"codec_type": s.get("codec_type"), "codec_name": s.get("codec_name")}
        for s in data.get("streams", [])
    ]
    for st in data.get("streams", []):
        if st.get("codec_type") == "video" and info["width"] is None:
            info["width"] = st.get("width")
            info["height"] = st.get("height")
            info["video_codec"] = st.get("codec_name")
            info["pix_fmt"] = st.get("pix_fmt")
            rate = st.get("avg_frame_rate") or st.get("r_frame_rate") or "0/0"
            try:
                num, den = rate.split("/")
                if float(den):
                    info["fps"] = round(float(num) / float(den), 3)
            except (ValueError, ZeroDivisionError):
                info["fps"] = None
        elif st.get("codec_type") == "audio" and info["audio_codec"] is None:
            info["audio_codec"] = st.get("codec_name")
            info["audio_channels"] = st.get("channels")
            info["audio_channel_layout"] = st.get("channel_layout")
            info["audio_sample_rate"] = int(st["sample_rate"]) if st.get("sample_rate") else None
    info["probe_method"] = "ffprobe"
    return info


def _from_ffmpeg_stderr(info: dict, path: Path) -> dict:
    proc = run([find_ffmpeg(), "-hide_banner", "-i", str(path)], check=False, timeout=120)
    text = (proc.stderr or "") + (proc.stdout or "")
    info["probe_method"] = "ffmpeg-stderr"

    m = _DUR_RE.search(text)
    if m:
        h, mi, s = m.groups()
        info["duration"] = round(int(h) * 3600 + int(mi) * 60 + float(s), 3)
    m = re.search(r"bitrate:\s*(\d+)\s*kb/s", text)
    if m:
        info["bitrate"] = int(m.group(1)) * 1000

    vm = _VIDEO_RE.search(text)
    if vm:
        codec = vm.group(1).strip().split(" ")[0]
        rest = vm.group(2)
        info["video_codec"] = codec
        res = _RES_RE.search(rest)
        if res and codec not in {"png", "mjpeg", "bmp"}:
            info["width"], info["height"] = int(res.group(1)), int(res.group(2))
        fps = _FPS_RE.search(rest)
        if fps:
            info["fps"] = round(float(fps.group(1)), 3)
        pix = _PIX_RE.search(rest)
        if pix:
            info["pix_fmt"] = pix.group(1)

    am = _AUDIO_RE.search(text)
    if am:
        info["audio_codec"] = am.group(1).strip().split(" ")[0]
        rest = am.group(2)
        rate = _RATE_RE.search(rest)
        if rate:
            info["audio_sample_rate"] = int(rate.group(1))
        ch = _CH_RE.search(rest)
        if ch:
            info["audio_channel_layout"] = ch.group(1)
            info["audio_channels"] = {"mono": 1, "stereo": 2, "quad": 4, "5.1": 6, "7.1": 8, "downmix": 2}.get(ch.group(1))
    return info


# --------------------------------------------------------------------------
# config
# --------------------------------------------------------------------------
PLATFORMS = {
    "youtube-16x9": {
        "label": "YouTube (landscape)",
        "width": 1920, "height": 1080, "fps": 30,
        "vcodec": "libx264", "preset": "slow", "crf": 18, "maxrate": "16M", "bufsize": "32M",
        "acodec": "aac", "audio_bitrate": "384k", "audio_rate": 48000, "audio_channels": 2,
        "lufs": -14, "true_peak": -1,
        "sub_font_size": 60, "sub_margin_v": 60, "safe_top": 54, "safe_bottom": 54, "safe_side": 96,
        "thumb_width": 1280, "thumb_height": 720,
    },
    "shorts-9x16": {
        "label": "YouTube Shorts",
        "width": 1080, "height": 1920, "fps": 30,
        "vcodec": "libx264", "preset": "slow", "crf": 20, "maxrate": "12M", "bufsize": "24M",
        "acodec": "aac", "audio_bitrate": "192k", "audio_rate": 48000, "audio_channels": 2,
        "lufs": -14, "true_peak": -1,
        "sub_font_size": 72, "sub_margin_v": 420, "safe_top": 150, "safe_bottom": 420, "safe_side": 60,
        "thumb_width": 1080, "thumb_height": 1920,
    },
    "tiktok-9x16": {
        "label": "TikTok",
        "width": 1080, "height": 1920, "fps": 30,
        "vcodec": "libx264", "preset": "slow", "crf": 20, "maxrate": "12M", "bufsize": "24M",
        "acodec": "aac", "audio_bitrate": "192k", "audio_rate": 48000, "audio_channels": 2,
        "lufs": -14, "true_peak": -1,
        "sub_font_size": 72, "sub_margin_v": 420, "safe_top": 150, "safe_bottom": 420, "safe_side": 60,
        "thumb_width": 1080, "thumb_height": 1920,
    },
    "reels-9x16": {
        "label": "Instagram Reels",
        "width": 1080, "height": 1920, "fps": 30,
        "vcodec": "libx264", "preset": "slow", "crf": 20, "maxrate": "12M", "bufsize": "24M",
        "acodec": "aac", "audio_bitrate": "192k", "audio_rate": 48000, "audio_channels": 2,
        "lufs": -14, "true_peak": -1,
        "sub_font_size": 72, "sub_margin_v": 420, "safe_top": 150, "safe_bottom": 420, "safe_side": 60,
        "thumb_width": 1080, "thumb_height": 1920,
    },
}


def load_config() -> dict:
    if not CONFIG_JSON.exists():
        raise SystemExit(
            "Missing 03-workspace/cache/project.json.\n"
            "Run: python 03-workspace/scripts/config.py --write"
        )
    return json.loads(CONFIG_JSON.read_text(encoding="utf-8"))


def preset_for(platform: str | None) -> dict:
    if not platform:
        raise SystemExit(
            "No target platform selected. Ask the user, then run:\n"
            "  python 03-workspace/scripts/config.py --set platform=<youtube-16x9|shorts-9x16|tiktok-9x16|reels-9x16>"
        )
    if platform not in PLATFORMS:
        raise SystemExit(f"Unknown platform '{platform}'. Options: {', '.join(PLATFORMS)}")
    return dict(PLATFORMS[platform])


# --------------------------------------------------------------------------
# formatting
# --------------------------------------------------------------------------
def human_duration(seconds: float | None) -> str:
    if not seconds:
        return "-"
    total = float(seconds)
    h = int(total // 3600)
    m = int((total % 3600) // 60)
    s = total % 60
    if h:
        return f"{h}:{m:02d}:{s:04.1f}"
    return f"{m}:{s:04.1f}"


def human_size(num: int | None) -> str:
    if not num:
        return "-"
    size = float(num)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} TB"


# --------------------------------------------------------------------------
# paths
# --------------------------------------------------------------------------
def rel(path: str | Path) -> str:
    """Path relative to the studio root, with forward slashes."""
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(path).as_posix()


def ensure_parent(path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def guarded_output(path: str | Path) -> Path:
    """Refuse to write inside 01-assets/: sources are read-only."""
    p = Path(path).resolve()
    try:
        p.relative_to(ASSETS.resolve())
    except ValueError:
        return p
    raise SystemExit(f"Refusing to write inside 01-assets (source assets are read-only): {p}")


def iter_media(paths: list[str], recurse: bool = False, kinds: set[str] | None = None) -> list[Path]:
    found: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            pattern = "**/*" if recurse else "*"
            for f in sorted(p.glob(pattern)):
                if f.is_file() and not f.name.startswith("."):
                    if kinds is None or _kind(f) in kinds:
                        found.append(f)
        elif p.is_file():
            found.append(p)
        else:
            log(f"warning: not found: {raw}")
    return found


def write_json(path: str | Path, data) -> Path:
    p = ensure_parent(path)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"wrote {rel(p)}")
    return p


def stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")
