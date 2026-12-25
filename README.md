<html>
<body>
    <div align="center">
        <img src="https://github.com/Djdefrag/QualityScaler/blob/main/Assets/logo.png" width="175">
        <br><br> QualityScaler 2026.5 — Unified Windows & Linux AI Image/Video Upscaler <br><br>
        <a href="https://jangystudio.itch.io/qualityscaler">
            <button>
                <img src="https://static.itch.io/images/badge-color.svg" width="225" height="70">
            </button>
        </a>
        <a href="https://store.steampowered.com/app/2463110/QualityScaler/">
            <button>
                 <img src="https://images.squarespace-cdn.com/content/v1/5b45fae8b98a78d9d80b9c5c/1531959264455-E7B8MJ3VMPX0593VGCZG/button-steam-available-fixed-2.png" width="250" height="70">
            </button>
        </a>
    </div>
</body>
</html>

<div align="center">

[![Upstream](https://img.shields.io/badge/upstream-Djdefrag%2FQualityScaler-blue?style=flat-square)](https://github.com/Djdefrag/QualityScaler)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-informational?style=flat-square)](#-cross-platform-support)
[![License](https://img.shields.io/github/license/Djdefrag/QualityScaler?style=flat-square&color=success)](LICENSE)

</div>

## What is QualityScaler?
QualityScaler is a local AI app powered by ONNX Runtime to enhance, upscale, restore, and de-noise images and videos.

This unified repository runs from **one codebase on both Windows (DirectML / CUDA / CPU) and Ubuntu/Linux (CUDA / CPU)**, combining:
- **Upstream `2026.5` AI & video improvements** (`TinySRx4` diffusion pipeline support, `pin_video_shape` fixed-shape ONNX optimization, `In-memory` video pipeline, 16-bit PNG/TIFF output preservation, subtitle mapping, `-tag:v hvc1` tagging for HEVC in MP4/MOV, and `10%–200%` input/output scaling).
- **Full `CONVERT` tab** (`EncodingSettings`: CRF/CQ/QP/ICQ/Bitrate, preset, tune, pixel format including `yuv420p10le`/`p010le`, Lanczos/Bicubic scale filter, BT.601→BT.709 color matrix, keyframe interval, audio codec/bitrate, Dual-Mono L/R extraction, subtitle preservation, faststart, and custom extra FFmpeg args).
- **Multi-stage anime & DVD restoration workflows** (7 presets, 18 bundled `.onnx` models with auto-discovery, auto FP16/FP32 I/O, BGR↔RGB, mod-16 reflect padding, MPEG pre-clean, non-destructive SAR preservation, chunked 1,500-frame disk-safe 4K encoding).
- **Responsive virtualized GUI & headless CLI** (16-card virtualized `FileWidget` with async previews & X11-safe proportional scrolling, measured collision-free rows, realtime logs, `TEST` visual/metric benchmark button, batch error resilience, concurrent multi-file tasks, and `qs_cli.py`).

## Key Features
- **Two settings tabs**: **UPSCALE** (workflows, AI model + Stage 2, GPU, pipelines, deinterlace/IVTC + CUDA, pre-clean, target resolution, target ratio, SAR pixels, keep frames) and **CONVERT** (full FFmpeg control).
- **Video pipelines**:
  - **On disk**: Supports STOP & RESUME and uses disk-safe 1,500-frame chunked encoding when `Keep frames = OFF`.
  - **In-memory**: Streams frames directly through RAM/VRAM into FFmpeg (faster, no intermediate JPEG loss, saves SSD; supports deinterlace, pre-clean, and ratio/SAR filters via FFmpeg rawvideo decode pipe).
- **18 bundled ONNX models** in `AI-onnx/` (9 standard + 9 anime restoration models), plus automatic discovery of custom `.onnx` files and `TinySRx4` when all 3 component files (`tinysr_vae_encoder_fp16.onnx`, `tinysr_transformer_int8.onnx`, `tinysr_vae_decoder_fp16.onnx`) are placed in `AI-onnx/`.
- **Compatible images**: `jpg`, `jpeg`, `png`, `webp`, `bmp`, `tif`, `tiff`
- **Compatible videos**: `mp4`, `webm`, `mkv`, `flv`, `gif`, `m4v`, `avi`, `mov`, `qt`, `3gp`, `mpg`, `mpeg`, `vob`
- **Batch resilience & concurrency**: Per-file failure isolation keeps batches running; `Concurrent` splits thread budgets across 2 or 3 files so encoding overlaps GPU upscaling.
- **Realtime log window** and **recursive folder discovery** preserving relative output paths.

## Workflow Presets

| Preset ID | GUI Label | Stage Chain | Scale | Target Use Case |
|---|---|---|---:|---|
| `cel_anime_4k` | `Cel Anime DVD -> 4K` | `AniSD_DB_SPANx1` → `AniSD_AC_RPLKSRx2` → `AniSD_SPANx2` → `Ani4Kv2_Compactx2` | 8× | Vintage cel anime DVD/VCD |
| `anime_dvd_fast_4k` | `Anime DVD Fast -> 4K` | `AniSD_AC_SPANx2` → `AniSD_SPANx2` → `Ani4Kv2_Compactx2` | 8× | Fast multi-episode SD batching |
| `anime_cugan_clean_4k` | `Anime CUGAN -> 4K` | `Fallin_CUGAN_Softx2` → `RealESR_Ax4` | 8× | Smooth denoised line art |
| `anime_6b_4k` | `Anime 6B Detail -> 4K` | `BroadcastToStudiox1` → `RealESRGAN_Anime6Bx4` → `Ani4Kv2_Compactx2` | 8× | Detailed painted backgrounds |
| `hd_anime_4k` | `HD Anime -> 4K` | `Ani4Kv2_Compactx2` | 2× | 720p/1080p anime to 4K |
| `live_dvd_4k` | `Old Live DVD -> 4K` | `IRCNN_Mx1` → `BSRGANx4` → `LVAx2` | 8× | Classic live-action DVD/VCD |
| `custom` | `Custom` | Manual Stage 1 (+ optional Stage 2) | — | Full manual control |

## Headless CLI (`qs_cli.py`)

Works on both Windows and headless Linux GPU servers (no display / X11 required):

```bash
python qs_cli.py list-models --json
python qs_cli.py list-workflows --json
python qs_cli.py probe episode01.mkv --json
python qs_cli.py test episode01.mkv --output ./wf_test \
  --workflows cel_anime_4k,anime_dvd_fast_4k --start auto --duration 3.0 --json
python qs_cli.py run ./episodes --output ./out_4k \
  --workflow cel_anime_4k --pipeline in_memory --codec hevc_nvenc --quality hq_10bit --audio aac_192k
```

`QualityScaler.py` also forwards CLI subcommands directly (`python QualityScaler.py probe ...`, `test ...`, `run ...`, `list-models`, `list-workflows`, `download-models`).

## Cross-Platform Support

| Area | Windows | Ubuntu / Linux |
|---|---|---|
| AI engine | `onnxruntime-directml` (DirectX 12 GPUs) or CPU | `onnxruntime-gpu` (CUDA 12 / cuDNN 9) or CPU |
| GPU detection | DXGI adapters | `nvidia-smi` (DRM/sysfs fallback for AMD/Intel) |
| FFmpeg | Bundled `Assets/ffmpeg.exe` & `ffprobe.exe` (or `PATH`) | System `ffmpeg` & `ffprobe` (or `Assets/`) |
| Hardware encode | Filtered to encoders present in active FFmpeg | Filtered to encoders present in active FFmpeg |
| Preferences | `~/Documents/QualityScaler_2026.5_userpreference.json` | `~/.config/QualityScaler/QualityScaler_2026.5_userpreference.json` |
| Sleep inhibition | `SetThreadExecutionState` | `systemd-inhibit` |
| Notifications | Windows toast (`winotify`) | `notify-send` |

## Getting Started

### Windows
```powershell
pip install -r requirements.txt
# Place ffmpeg.exe and ffprobe.exe inside Assets\ (models are already in AI-onnx\)
python QualityScaler.py
```

### Ubuntu / Linux
```bash
sudo apt install python3 python3-venv python3-tk ffmpeg
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements-linux.txt
.venv/bin/python QualityScaler.py
```

### Build & Tests
```bash
python -m unittest discover -s tests -v
# Package Windows/Linux binary:
pyinstaller --noconfirm --clean QualityScaler.spec
# Linux helper:
./tools/build-linux.sh
```

## Credits & Notices
All credit for the original QualityScaler application belongs to [Djdefrag/QualityScaler](https://github.com/Djdefrag/QualityScaler). See [LICENSE](LICENSE), [LICENSE.txt](LICENSE.txt), and [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt).
