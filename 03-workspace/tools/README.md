# Tools

Optional local binaries. The scripts check this folder before `PATH`.

## When to use it

- You want the project to be portable to a machine without FFmpeg installed.
- You need a specific FFmpeg build (different codecs, hardware encoder).
- `PATH` is locked down on a managed machine.

## How

Place the executable here with the expected name:

```
03-workspace/tools/ffmpeg.exe
03-workspace/tools/ffprobe.exe
```

Nothing else is required. `ffmpeg_common.find_ffmpeg()` picks it up
automatically and `studio.ps1 doctor` will show the resolved path.

## Resolution order

1. `FFMPEG_BIN` / `FFPROBE_BIN` environment variables
2. This folder
3. System `PATH`
4. The winget package folder (handles a stale `PATH` after install)
5. The `imageio-ffmpeg` bundled binary (ffmpeg only, no ffprobe)

## Currently

Empty. FFmpeg 9.1 is installed system-wide via winget, so nothing is needed
here. Do not copy a second FFmpeg build in "just in case".
