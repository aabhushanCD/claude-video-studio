# studio.ps1 - task runner for the studio scripts.
#
#   .\03-workspace\scripts\studio.ps1 help
#   .\03-workspace\scripts\studio.ps1 doctor
#   .\03-workspace\scripts\studio.ps1 probe 01-assets/raw-footage --recursive
#
# Every command forwards its remaining arguments to the matching Python script.

param(
    [Parameter(Position = 0)][string]$Command = "help",
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest
)

$ErrorActionPreference = "Stop"
$scripts = $PSScriptRoot
$root = Split-Path -Parent (Split-Path -Parent $scripts)

$map = @{
    "config"     = "config.py"
    "probe"      = "probe.py"
    "inventory"  = "inventory.py"
    "thumbs"     = "thumbnails.py"
    "thumbnails" = "thumbnails.py"
    "preview"    = "preview.py"
    "extract"    = "extract_audio.py"
    "concat"     = "concat.py"
    "loudnorm"   = "loudnorm.py"
    "subs"       = "subtitles.py"
    "subtitles"  = "subtitles.py"
    "build"      = "build.py"
    "validate"   = "validate.py"
    "qc"         = "validate.py"
    "proxy"      = "proxy.py"
    "text"       = "text_overlay.py"
}

function Get-Python {
    foreach ($candidate in @("python", "py")) {
        $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($cmd) { return $cmd.Source }
    }
    throw "Python not found on PATH."
}

if ($Command -in @("help", "-h", "--help")) {
    Write-Host ""
    Write-Host "AI Video Studio - task runner" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "  doctor            verify tools, paths and config"
    Write-Host "  config            compile/validate PROJECT_CONFIG.md"
    Write-Host "  probe <paths>     metadata for media files"
    Write-Host "  inventory         rebuild 05-documentation/asset-inventory.md"
    Write-Host "  thumbs <video>    extract frames / contact sheet / cover"
    Write-Host "  preview <video>   low-res preview + contact sheet"
    Write-Host "  extract <video>   pull audio out"
    Write-Host "  concat <a> <b>    join clips with normalization"
    Write-Host "  loudnorm <file>   two-pass loudness normalization"
    Write-Host "  subtitles <srt>   convert to ASS or burn into a video"
    Write-Host "  build             render 02-project/timeline.json"
    Write-Host "  qc <video>        validate a rendered file (required before delivery)"
    Write-Host "  proxy <paths>     make editing proxies"
    Write-Host "  text              render a text overlay PNG"
    Write-Host ""
    Write-Host "Examples:"
    Write-Host "  .\03-workspace\scripts\studio.ps1 probe 01-assets/raw-footage -r"
    Write-Host "  .\03-workspace\scripts\studio.ps1 build --check"
    Write-Host "  .\03-workspace\scripts\studio.ps1 qc 04-output/drafts/ep01.mp4"
    Write-Host ""
    exit 0
}

if ($Command -eq "doctor") {
    $python = Get-Python
    Write-Host "`nStudio doctor" -ForegroundColor Cyan
    Write-Host "  root      $root"
    Write-Host "  python    $python"
    Push-Location $root
    try {
        & $python -c "import sys; sys.path.insert(0, r'$scripts'); import ffmpeg_common as fc; print('  ffmpeg    ' + fc.find_ffmpeg()); print('  ffprobe   ' + str(fc.find_ffprobe()))"
        & $python -c "import importlib.util; mods=['cv2','PIL','numpy','imageio_ffmpeg']; [print(f'  {m:<10} ' + ('ok' if importlib.util.find_spec(m) else 'MISSING')) for m in mods]"
        & $python "$scripts\config.py" --show
        $assetCount = (Get-ChildItem -Recurse -File "$root\01-assets" -ErrorAction SilentlyContinue | Where-Object { $_.Name -notlike ".*" -and $_.Name -notlike "README*" } | Measure-Object).Count
        Write-Host "  assets    $assetCount file(s) in 01-assets/"
        $free = [math]::Round((Get-PSDrive C).Free / 1GB, 1)
        Write-Host "  disk free $free GB"
    }
    finally {
        Pop-Location
    }
    exit 0
}

if (-not $map.ContainsKey($Command)) {
    Write-Host "Unknown command '$Command'. Run with 'help' for the list." -ForegroundColor Yellow
    exit 2
}

$python = Get-Python
Push-Location $root
try {
    & $python (Join-Path $scripts $map[$Command]) @Rest
    $code = $LASTEXITCODE
}
finally {
    Pop-Location
}
exit $code
