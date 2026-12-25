<html>
<body>
    <div align="center">
        <img src="https://github.com/Djdefrag/QualityScaler/blob/main/Assets/logo.png" width="175">
        <br><br> QualityScaler 2026.5 - Unified Windows &amp; Linux AI Image/Video Upscaler <br><br>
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
    <br>
    <div align="center">
        <img src="https://github.com/user-attachments/assets/4a53b5a4-d2fb-4574-8fee-53f81f75f879">
    </div>
</body>
</html>

<div align="center">

[![Version](https://img.shields.io/badge/version-2026.5-blue?style=flat-square)](https://github.com/yutthaphon/QualityScaler)
[![Upstream](https://img.shields.io/badge/upstream-Djdefrag%2FQualityScaler-blue?style=flat-square)](https://github.com/Djdefrag/QualityScaler)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Ubuntu%20%2F%20Linux-informational?style=flat-square)](#-windows--linux-platform-specifics)
[![Models](https://img.shields.io/badge/bundled%20models-18%20ONNX-success?style=flat-square)](#-bundled-ai-models)
[![License](https://img.shields.io/github/license/Djdefrag/QualityScaler?style=flat-square&color=success)](LICENSE)

</div>

## 📑 Table of Contents
- [Download Pre-Built Releases](#-download-pre-built-releases)
- [What is QualityScaler?](#-what-is-qualityscaler)
- [Features](#-features)
- [Bundled AI Models](#-bundled-ai-models)
- [Multi-Stage Workflows & TEST Benchmark](#-multi-stage-workflows--test-benchmark)
- [Headless CLI (qs_cli.py)](#-headless-cli-qs_clipy)
- [How to use QualityScaler?](#-how-to-use-qualityscaler)
- [Other AI projects](#-other-ai-projects)
- [Credits & Notices](#-credits--notices)
- [Citations](#️-citations)
- [How is made](#️-how-is-made)
- [Make it work by yourself](#-make-it-work-by-yourself)
- [Windows & Linux Platform Specifics](#-windows--linux-platform-specifics)
- [Requirements](#-requirements)
- [Roadmap](#️-roadmap)
- [Examples](#️-examples)

## 📦 Download Pre-Built Releases
Download the latest release packages from [GitHub Releases](https://github.com/yutthaphon/QualityScaler/releases):

| Platform | File | Notes |
|---|---|---|
| **Windows 10/11 (Setup)** | `QualityScaler-2026.5-win64-setup.exe` | Standard Inno Setup installer (supports Current User without Admin or All Users, Start Menu/Desktop shortcuts, and clean uninstall). |
| **Windows 10/11 (Standalone)** | `QualityScaler-2026.5-win64-portable.zip` | Extract and run `QualityScaler.exe` (GUI) or `qs-cli.exe` (console CLI) immediately — includes FFmpeg 8.1 GPL and all 18 ONNX models in editable `AI-onnx\`. |
| **Ubuntu / Linux x86_64** | `QualityScaler-2026.5-linux-x86_64-cuda12.tar.xz` | Self-contained `--onedir` bundle built on Ubuntu 22.04 (`glibc 2.35+`) with `onnxruntime-gpu`, CUDA 12 / cuDNN 9, FFmpeg 8.1 GPL (`NVENC`/CUDA filters), all 18 ONNX models, `qs-cli`, and optional `./install.sh` desktop integration (no `sudo` required). |
| **Checksums** | `SHA256SUMS.txt` | Verify download integrity (`sha256sum -c` / `Get-FileHash`). |

> **Tip**: All packages use `--onedir` layout so startup is instant and you can drop custom `.onnx` models (or the 3 `TinySRx4` files) straight into `AI-onnx/`.

## ❓ What is QualityScaler?
QualityScaler is a local AI application powered by ONNX Runtime to enhance, upscale, restore, and de-noise images and videos — completely offline on your own PC or GPU server.

This unified **2026.5** repository runs from **one codebase on both Windows (DirectML / CPU) and Ubuntu / Linux (CUDA / CPU)**, combining:
- **Upstream `2026.5` AI & video improvements** — optional `TinySRx4` diffusion pipeline support, `pin_video_shape` fixed-shape ONNX inference optimization, **`In-memory`** video pipeline, 16-bit PNG/TIFF depth preservation, automatic subtitle mapping, `-tag:v hvc1` tagging for HEVC in MP4/MOV, and `10%–200%` input/output scaling.
- **Full `CONVERT` tab** — direct FFmpeg encoding controls (`EncodingSettings`: CRF/CQ/QP/ICQ/Bitrate, preset, tune, 10-bit pixel formats, Lanczos/Bicubic scale filter, BT.601→BT.709 color matrix, keyframe interval, audio codec/bitrate, Dual-Mono L/R extraction, subtitle copy, faststart, and extra FFmpeg arguments).
- **Multi-stage anime & DVD restoration suite** — 7 workflow presets, **18 bundled `.onnx` models** with auto-discovery, auto FP16/FP32 I/O, BGR↔RGB handling, mod-16 reflect padding, MPEG pre-clean, non-destructive SAR preservation, and chunked 1,500-frame disk-safe 4K encoding.
- **Responsive virtualized GUI & headless CLI** — 16-card virtualized `FileWidget` queue with async previews and X11-safe proportional scrolling, measured collision-free layout rows, realtime log window, one-click **`TEST`** visual/metric benchmark button, batch error resilience, concurrent multi-file tasks, and `qs_cli.py`.

## ✨ Features

### Core Highlights
- **Privacy focused & 100% local** — no internet connection required once set up; all processing runs locally on your GPU/CPU.
- **Dual-platform single codebase** — DirectML on Windows (NVIDIA/AMD/Intel DirectX 12 GPUs) and CUDA 12 / cuDNN 9 on Linux (NVIDIA GPUs), with automatic CPU fallback.
- **Image & video upscaling** — supports single files, mixed batches, and recursive folder discovery that preserves relative directory structure in the output folder.
- **Multi-stage in-memory AI chaining** — chain 2–4 ONNX models directly in RAM/VRAM with zero intermediate `.jpg` writes.
- **Fixed-shape ONNX speedup (`pin_video_shape`)** — caches video session shapes (with safe axis-index symbolic dimension probing) to accelerate video inference on DirectML and CUDA.
- **Auto FP16/FP32 I/O, BGR ↔ RGB & mod-16 reflect padding** — handles mixed-precision and architectures like U-Net, RealPLKSR, and PixelUnshuffle safely out of the box.
- **16-bit PNG / TIFF output preservation** — retains high bit depth when exporting `.png` or `.tiff` images.
- **Automatic VRAM tiling & GPU auto-detection** — adapts tile size to selected GPU VRAM budget and avoids out-of-memory crashes.
- **Responsive virtualized file queue** — 16-card virtualized `FileWidget` with async thumbnails, live upscaled resolution preview, and X11-safe proportional scrolling for large queues.
- **Batch resilience & concurrent tasks** — per-file error isolation keeps batch jobs running even if one file fails; `Concurrent` (`OFF`, `2 tasks`, `3 tasks`) overlaps FFmpeg encoding with GPU upscaling.
- **Realtime log window** — live structured output with configurable scrollback (`100–500` lines).
- **STOP & RESUME** — pause and resume video upscaling jobs when using the `On disk` pipeline.
- **One-click `TEST` benchmark** — run candidate workflow comparisons directly from the GUI or via CLI before committing to a full batch.

### GUI Settings Tabs (`UPSCALE` & `CONVERT`)

#### `UPSCALE` Tab
| Control | Options / Description |
|---|---|
| **Workflow** | 7 built-in presets (`Cel Anime DVD -> 4K`, `Anime DVD Fast -> 4K`, `Anime CUGAN -> 4K`, `Anime 6B Detail -> 4K`, `HD Anime -> 4K`, `Old Live DVD -> 4K`, `Custom`). |
| **AI model & Stage 2** | Select any discovered model for Stage 1 and optionally chain a second model in memory via **Stage 2**. |
| **Threads** | AI video multi-threading (`OFF`, `2 threads`, `4 threads`, `6 threads`, `8 threads`). |
| **Concurrent** | Parallel multi-file task budget (`OFF`, `2 tasks`, `3 tasks`). |
| **Input % / Output %** | Resize input before AI and/or rescale output after AI (`10%–200%`). |
| **GPU & VRAM GB** | Choose target GPU (multi-GPU supported) and VRAM budget for automatic tiling. |
| **Image output** | `.png`, `.jpg`, `.bmp`, `.tiff` |
| **Video output** | `.mp4`, `.mkv`, `.avi`, `.mov` |
| **Video codec** | `x264`, `x265`, `h264_nvenc`, `hevc_nvenc`, `h264_amf`, `hevc_amf`, `h264_qsv`, `hevc_qsv` (filtered dynamically to encoders supported by the active FFmpeg binary). |
| **Video pipeline** | **`On disk`**: supports STOP & RESUME and disk-safe **1,500-frame chunked encoding** when `Keep frames = OFF`.<br>**`In-memory`**: streams frames through RAM/VRAM directly into FFmpeg (faster, no intermediate JPEG loss, saves SSD; supports deinterlace, pre-clean, and ratio/SAR filters via FFmpeg rawvideo decode pipe). |
| **Sharpening** | `OFF`, `Low`, `High` |
| **Deinterlace** | `Auto`, `OFF`, `IVTC`, `Yadif`, `Bwdif`, `W3fdif`, `ESTdif` (plus **CUDA** hardware toggle when `yadif_cuda` & `bwdif_cuda` are available in FFmpeg). |
| **Pre-clean** | `OFF`, `MPEG Light`, `MPEG Cel` — optional pre-AI cleanup for MPEG/DVD artifacts. |
| **Target res.** | `OFF`, `720p`, `1080p`, `2K` (1440p), `4K` (2160p), matched on the short side. |
| **Target ratio** | `Auto`, `Original`, `1:1`, `4:3`, `16:9`, `21:9` |
| **SAR pixels** | `Standard` or `Preserve` (non-destructive anamorphic pixel aspect ratio, e.g., `352×240` 4:3 → `352×264` instead of shrinking to `320×240`). |
| **Keep frames** | `OFF` / `ON` — retain or discard extracted intermediate frames (`On disk` pipeline). |
| **TEST button** | Runs the visual/metric workflow comparison benchmark on the queued video. |

#### `CONVERT` Tab
| Control | Options / Description |
|---|---|
| **Rate mode & Quality** | Dynamically mapped to the active encoder: `CRF` (`x264`/`x265`), `CQ` (`NVENC`), `QP` (`AMF`), `ICQ` (`QSV`), or `Bitrate` (`100–200000` kbps). |
| **Preset** | Encoder speed/quality preset (`ultrafast`..`veryslow`, `p1`..`p7`, `speed`/`balanced`/`quality`). |
| **Tune** | Encoder-specific tune (`film`, `animation`, `grain`, `hq`, `ll`, `ull`, `lossless`, etc., plus `Auto`). |
| **Pixel format** | `Auto`, `yuv420p`, `yuv422p`, `yuv444p`, `nv12`, `p010le`, `yuv420p10le` |
| **Scale filter** | `Auto`, `Bicubic`, `Lanczos` |
| **Color matrix** | `Auto`, `BT.709` (converts legacy SD BT.601 color matrix properly to HD/4K BT.709). |
| **Keyframes (s)** | `Auto` or custom GOP keyframe interval in seconds. |
| **Audio codec** | `Copy`, `AAC`, `MP3`, `Opus`, `FLAC`, `AC3`, `PCM`, `None` (validated against container compatibility). |
| **Audio bitrate** | Target bitrate in kbps for lossy audio codecs. |
| **Audio chan.** | `Original`, `Left Mono`, `Right Mono` (extracts a single language track from Dual-Mono VCD/DVD discs). |
| **Subtitles** | `Copy`, `OFF` (automatically maps compatible subtitle streams for `.mkv`/`.mp4`/`.mov`). |
| **Apple HEVC tag** | Automatically adds `-tag:v hvc1` for HEVC encodes in `.mp4` / `.mov` containers. |
| **Faststart** | `OFF`, `ON` (`-movflags +faststart` for `.mp4` / `.mov`). |
| **Extra args** | Optional custom FFmpeg CLI arguments parsed safely via `shlex`. |

### Supported Formats
- **Images**: `jpg`, `jpeg`, `png`, `webp`, `bmp`, `tif`, `tiff`
- **Videos**: `mp4`, `webm`, `mkv`, `flv`, `gif`, `m4v`, `avi`, `mov`, `qt`, `3gp`, `mpg`, `mpeg`, `vob`

## 🧠 Bundled AI Models
All **18 `.onnx` models** are committed directly inside [`AI-onnx/`](AI-onnx/) (~183 MB total, each file ≤ 33.9 MB) and arrive automatically when you clone this repository — no external model pack download is needed.

| Group | Model ID | Scale | Architecture | Precision | Primary Use Case |
|---|---|---:|---|---|---|
| Anime Restore 1× | `BroadcastToStudiox1` | 1× | Compact | FP16 | Broadcast/MPEG compression & halo cleanup |
| Anime Restore 1× | `AniSD_DB_SPANx1` | 1× | SPAN | FP32 | AniSD DVD MPEG-2 deblock & deband pre-cleaner |
| Anime DVD 2× | `AniSD_AC_SPANx2` | 2× | SPAN | FP32 | Analog/Composite DVD (deblock, chroma bleed, dot-crawl, cel-faithful) |
| Anime DVD 2× | `AniSD_DC_SPANx2` | 2× | SPAN | FP32 | Heavy de-compression DVD restoration |
| Anime DVD 2× | `AniSD_SPANx2` | 2× | SPAN | FP32 | Faithful baseline SD→HD (ideal Stage 2) |
| Anime DVD 2× | `AniSD_AC_RPLKSRx2` | 2× | RealPLKSR | FP32 | Analog/Composite large-kernel deep restoration |
| Anime CUGAN 2× | `Fallin_CUGAN_Softx2` | 2× | Real-CUGAN | FP16 | Smooth 2D cel line reconstruction |
| Anime HD→4K 2× | `Ani4Kv2_Compactx2` | 2× | Compact | FP32 | Faithful HD→4K finisher (no oversharpening/ringing) |
| Anime RRDB 4× | `RealESRGAN_Anime6Bx4` | 4× | RRDB-6B | FP32 | Rich painted-background texture |
| LVA | `LVAx2` | 2× | Compact | FP16 | Live-action video upscaling |
| RealESR | `RealESR_Gx4` | 4× | Compact | FP16 | Degraded live-action / general video upscaling |
| RealESR | `RealESR_Ax4` | 4× | Compact | FP16 | `realesr-animevideov3` compact video upscaling |
| BSRGAN | `BSRGANx2` | 2× | RRDB-23B | FP16 | High-quality degraded photo / live-action restoration |
| BSRGAN | `BSRGANx4` | 4× | RRDB-23B | FP16 | High-quality degraded photo / live-action restoration |
| RealESRGAN | `RealESRGANx4` | 4× | RRDB-23B | FP16 | High-quality general image upscaling |
| MSharp | `MSharpx4` | 4× | ESRGAN | FP16 | Clean photo upscaling and sharpening |
| IRCNN | `IRCNN_Mx1` | 1× | IRCNN | FP16 | Medium video/image denoiser |
| IRCNN | `IRCNN_Lx1` | 1× | IRCNN | FP16 | Light video/image denoiser |

### Auto-Discovery & Optional `TinySRx4`
- **Custom ONNX drop-in**: Drop any compatible `.onnx` model into `AI-onnx/` and QualityScaler automatically detects its scale (`1×–4×`), precision (`fp16`/`fp32`), and metadata in both the GUI and `qs_cli.py`.
- **Optional `TinySRx4` (4× experimental diffusion upscaler)**: Not bundled in the repo due to size, but automatically enabled in the model menu once all three component files are placed inside `AI-onnx/`:
  - `tinysr_vae_encoder_fp16.onnx`
  - `tinysr_transformer_int8.onnx`
  - `tinysr_vae_decoder_fp16.onnx`

## 🧪 Multi-Stage Workflows & TEST Benchmark
QualityScaler includes 7 built-in Workflow Presets usable from the GUI **Workflow** dropdown or headlessly via `qs_cli.py`:

| Preset ID | GUI Label | Stage Chain | Scale | Target Use Case |
|---|---|---|---:|---|
| `cel_anime_4k` | `Cel Anime DVD -> 4K` | `AniSD_DB_SPANx1` → `AniSD_AC_RPLKSRx2` → `AniSD_SPANx2` → `Ani4Kv2_Compactx2` | 8× | Vintage cel anime DVD/VCD (preserves watercolor backgrounds & line texture) |
| `anime_dvd_fast_4k` | `Anime DVD Fast -> 4K` | `AniSD_AC_SPANx2` → `AniSD_SPANx2` → `Ani4Kv2_Compactx2` | 8× | High-throughput SPAN/Compact batching for many SD episodes |
| `anime_cugan_clean_4k` | `Anime CUGAN -> 4K` | `Fallin_CUGAN_Softx2` → `RealESR_Ax4` | 8× | Smooth denoised modern line-art look |
| `anime_6b_4k` | `Anime 6B Detail -> 4K` | `BroadcastToStudiox1` → `RealESRGAN_Anime6Bx4` → `Ani4Kv2_Compactx2` | 8× | Rich painted background detail (RRDB-6B) |
| `hd_anime_4k` | `HD Anime -> 4K` | `Ani4Kv2_Compactx2` | 2× | 720p/1080p anime to 4K |
| `live_dvd_4k` | `Old Live DVD -> 4K` | `IRCNN_Mx1` → `BSRGANx4` → `LVAx2` | 8× | Classic live-action DVD/VCD |
| `custom` | `Custom` | Manual Stage 1 (+ optional Stage 2) | — | Full manual control |

### Automated Comparison (`TEST` Button & `qs_cli.py test`)
Both the GUI **`TEST`** button and `qs_cli.py test` benchmark candidate workflows on a short sample clip and generate:
- `test_report.md` and `test_report.json` (objective restoration metrics, timing, recommended & fastest workflow)
- `comparison_zoom_01..03.png` (true 1:1 pixel crops centered on the richest detail regions)
- `comparison_overview_01..03.png` (side-by-side full-frame overviews)
- `sample_<workflow_id>.mkv` (short encoded preview clips; skip with `--no-clips`)

## ⌨️ Headless CLI (`qs_cli.py`)
`qs_cli.py` works identically on Windows and headless Linux GPU servers (**no display / X11 required**). `QualityScaler.py` also forwards CLI subcommands directly (`python QualityScaler.py <subcommand> ...`).

```bash
# 1. Inspect installed ONNX models & workflow presets
python qs_cli.py list-models --json
python qs_cli.py list-workflows --json

# 2. (Optional) Re-download and verify specialized anime ONNX models
python qs_cli.py download-models --verify

# 3. Deep-probe a video (SAR/DAR, 2-pass idet IVTC vs Bwdif check, dual-mono L/R audio check)
python qs_cli.py probe episode01.mkv --json

# 4. Benchmark candidate workflows and produce 1:1 visual grids + JSON/MD report
python qs_cli.py test episode01.mkv --output ./wf_test \
  --workflows cel_anime_4k,anime_dvd_fast_4k,anime_cugan_clean_4k,anime_6b_4k \
  --start auto --duration 3.0 --json

# 5. Run full batch restoration headlessly
python qs_cli.py run ./episodes --output ./out_4k \
  --workflow cel_anime_4k \
  --pipeline in_memory \
  --codec hevc_nvenc \
  --quality hq_10bit \
  --audio aac_192k \
  --concurrent 2
```

### Common `qs_cli.py run` Flags
| Flag | Values / Description |
|---|---|
| `--workflow <id>` | Workflow preset ID (default: `custom`). |
| `--model <id>` / `--stage2 <id>` | Single model ID or `+`-joined multi-stage chain, plus optional Stage 2. |
| `--pipeline` | `on_disk` (default, chunked 4K safe) or `in_memory` (direct RAM/VRAM pipe). |
| `--deinterlace` | `Auto`, `OFF`, `IVTC`, `Yadif`, `Bwdif`, `W3fdif`, `ESTdif` |
| `--pre-clean` | `OFF`, `MPEG Light`, `MPEG Cel` |
| `--input-scale` / `--output-scale` | Integer percentage (`10–200`). |
| `--target-res` | `OFF`, `720p`, `1080p`, `2K`, `4K` |
| `--target-ratio` | `Auto`, `Original`, `1:1`, `4:3`, `16:9`, `21:9` |
| `--preserve-sar` / `--no-preserve-sar` | Toggle non-destructive anamorphic SAR pixel preservation. |
| `--sharpen` | `OFF`, `Low`, `High` |
| `--codec` | Any FFmpeg-supported encoder (`x264`, `x265`, `hevc_nvenc`, etc.). |
| `--quality` / `--crf` / `--preset` | Quality preset (`standard`, `hq_10bit`), explicit CRF/CQ/QP/ICQ value, and encoder preset. |
| `--audio` | `copy`, `aac_192k`, `left_mono`, `right_mono` |
| `--keep-subtitles` / `--no-subtitles` | Copy compatible subtitle streams (default: enabled) or strip them. |
| `--color-bt709` / `--no-color-bt709` | Force or disable BT.601 → BT.709 color matrix conversion. |
| `--ext` / `--image-ext` | Output container (`.mp4`, `.mkv`, `.avi`, `.mov`) and image extension (`.png`, `.jpg`, `.bmp`, `.tiff`). |
| `--threads` / `--concurrent` | Worker thread count and concurrent multi-file tasks. |
| `--gpu` / `--vram` | GPU device index and VRAM budget in GB (default: `6`). |
| `--keep-frames` / `--no-keep-frames` | Keep or remove intermediate frames on disk. |
| `--json` | Emit machine-readable JSON summary to stdout (logs go to stderr). |

## 🎬 How to use QualityScaler?
[movie_max_vp9.webm](https://github.com/user-attachments/assets/4a1984be-c8c8-464b-a3d1-43445635b165)

## 🤖 Other AI projects
- [RealScaler](https://github.com/Djdefrag/RealScaler) - image/video AI upscaler (Real-ESRGAN)
- [FluidFrames.RIFE](https://github.com/Djdefrag/FluidFrames.RIFE) - video AI frame generation

## 🙏 Credits & Notices
All credit for the original QualityScaler application belongs to [Djdefrag/QualityScaler](https://github.com/Djdefrag/QualityScaler).

### Model & Research Credits
- [BSRGAN](https://github.com/cszn/BSRGAN) — Kai Zhang (CSZN)
- [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) — Xintao Wang
- [IRCNN](https://github.com/lipengFu/IRCNN) — Kai Zhang et al.
- [TinySR](https://github.com/Microtreei/TinySR) — Linwei Dong et al. (optional `TinySRx4` diffusion pipeline)
- [Upscale-Hub (AniSD & Ani4Kv2)](https://github.com/Sirosky/Upscale-Hub) — Sirosky (`AniSD_DB_SPANx1`, `AniSD_AC_SPANx2`, `AniSD_DC_SPANx2`, `AniSD_SPANx2`, `AniSD_AC_RPLKSRx2`, `Ani4Kv2_Compactx2`)
- [Kim2091-Models (BroadcastToStudio)](https://github.com/Kim2091/Kim2091-Models) — Kim2091 (`BroadcastToStudiox1`)
- [Re-SISR (Fallin Real-CUGAN)](https://github.com/renarchi/Re-SISR) — renarchi (`Fallin_CUGAN_Softx2`)

See [LICENSE](LICENSE), [LICENSE.txt](LICENSE.txt), and [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt) for full licensing terms and third-party notices.

## ❤️ Citations
- [80.lv - Great AI-powered tools for upscaling images](https://80.lv/articles/80-level-digest-great-ai-powered-tools-for-upscaling-images/)
- [TimeSaverVFX - AI Upscale](https://timesavervfx.com/ai-upscale/)

## 🛠️ How is made
QualityScaler is completely written in Python, from backend to frontend.
- [PyTorch](https://github.com/pytorch/pytorch)
- [ONNX](https://github.com/onnx/onnx)
- [onnxconverter-common](https://github.com/microsoft/onnxconverter-common)
- [onnxruntime-directml](https://github.com/microsoft/onnxruntime) (Windows) / [onnxruntime-gpu](https://github.com/microsoft/onnxruntime) (Linux)
- [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter)
- [OpenCV](https://github.com/opencv/opencv)
- [PyInstaller](https://github.com/pyinstaller/pyinstaller)

## 🧑‍💻 Make it work by yourself

### Windows (DirectML / Desktop)

**Prerequisites**
- [Python](https://www.python.org/downloads/) 3.11 – 3.14 installed on your PC
- [VSCode](https://code.visualstudio.com/) (optional, for development)
- [FFmpeg](https://www.gyan.dev/ffmpeg/builds/) (`ffmpeg.exe` and `ffprobe.exe` from `ffmpeg-release-essentials.7z`)

**Getting started**
```powershell
git clone https://github.com/yutthaphon/QualityScaler.git
cd QualityScaler

# All 18 .onnx models are already included in AI-onnx\
# Place ffmpeg.exe and ffprobe.exe in Assets\ (or ensure they are on PATH)

pip install -r requirements.txt
python QualityScaler.py
```

**Build standalone `--onedir` bundle**
```powershell
pyinstaller --noconfirm --clean QualityScaler.spec
# Output: dist\QualityScaler\ (QualityScaler.exe + qs-cli.exe + AI-onnx\)
```

### Ubuntu / Linux (CUDA / Desktop & Headless GPU VPS)

**Prerequisites**
- Python 3.11 – 3.14 with `venv` and `tkinter` (`sudo apt install python3 python3-venv python3-tk`)
- FFmpeg 6 or newer (`sudo apt install ffmpeg`)
- NVIDIA driver supporting CUDA 12 (`nvidia-smi` must work); CPU inference works without it

**Getting started**
```bash
git clone https://github.com/yutthaphon/QualityScaler.git
cd QualityScaler

# All 18 .onnx models are already included in AI-onnx/
sudo apt install python3 python3-venv python3-tk ffmpeg
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements-linux.txt

.venv/bin/python QualityScaler.py
```

`requirements-linux.txt` installs `onnxruntime-gpu` together with the CUDA 12 / cuDNN 9 Python wheels it needs, so nothing has to be downloaded manually from NVIDIA. If no CUDA GPU is found, the app falls back to CPU automatically.

**Remote GPU servers (SSH / Xvfb / Headless)**
- **Headless batch & testing (recommended)**: Run `qs_cli.py` directly over SSH — no display or X server required.
- **Remote desktop GUI**: Forward X11 over SSH (`ssh -X user@gpu-host` or `ssh -Y`), use VNC, or run under `xvfb-run`.

**Build single-file Linux binary**
```bash
./tools/build-linux.sh
# Outputs dist/QualityScaler
```

### Regression Tests & Smoke Verification
```bash
# Run full unit test suite
python -m unittest discover -s tests -v
# Headless Linux without a display:
xvfb-run -a -s '-screen 0 1920x1080x24' .venv/bin/python -m unittest discover -s tests -v

# Smoke checks (use temporary synthetic media)
python tools/gui_smoke.py
python tools/upscale_smoke.py
xvfb-run -a python tools/gui_upscale_smoke.py
```

## 🪟🐧 Windows & Linux Platform Specifics

| Area | Windows | Ubuntu / Linux |
|---|---|---|
| AI engine | `onnxruntime-directml` (any DirectX 12 GPU) or CPU | `onnxruntime-gpu` (CUDA 12 / cuDNN 9) or CPU |
| GPU enumeration | DXGI adapters | `nvidia-smi` (DRM/sysfs fallback for AMD/Intel) |
| FFmpeg discovery | Bundled `Assets/ffmpeg.exe` & `ffprobe.exe` (or `PATH`) | System `ffmpeg` & `ffprobe` (binaries in `Assets/` take precedence) |
| Hardware encoders | Filtered to encoders present in active FFmpeg (`NVENC`/`AMF`/`QSV`) | Filtered to encoders present in active FFmpeg (typically `NVENC`) |
| CUDA deinterlacing | Enabled when `yadif_cuda` & `bwdif_cuda` exist in FFmpeg | Enabled when `yadif_cuda` & `bwdif_cuda` exist in FFmpeg |
| Preferences file | `~/Documents/QualityScaler_2026.5_userpreference.json` | `~/.config/QualityScaler/QualityScaler_2026.5_userpreference.json` |
| Sleep inhibition | `SetThreadExecutionState` | `systemd-inhibit` |
| Completion notification | Windows toast (`winotify`) | `notify-send` (`apt install libnotify-bin`) |

## 💻 Requirements

| Requirement | Minimum |
|---|---|
| OS | Windows 10 / 11, or Ubuntu 22.04 / 24.04 LTS (tested on Debian 13) |
| RAM | 8 GB or more |
| GPU (Windows) | Any DirectX 12 compatible GPU with ≥ 4 GB VRAM |
| GPU (Linux) | NVIDIA GPU with a driver supporting CUDA 12 (tested: RTX 4050) |

## 🗺️ Roadmap

<details>
<summary>Click to expand full changelog</summary>

- [x] 1.X versions
    - [x] Switch to PyTorch-directml to support all DirectX 12 compatible GPUs (AMD, Intel, Nvidia)
    - [x] New GUI with Windows 11 style
    - [x] Include audio for upscaled video
    - [x] Optimizing video frame resize and extraction speed
    - [x] Multi GPU support (for PCs with double GPU, integrated + dedicated)
    - [x] Python 3.10 (expecting ~10% more performance)
- [x] 2.X versions
    - [x] New, completely redesigned graphical interface based on CustomTkinter
    - [x] Upscaling images and videos at once
    - [x] Upscale multiple videos at once
    - [x] Choose upscaled video extension
    - [x] Interpolation between the original and upscaled image/video
    - [x] More Interpolation levels (Low, Medium, High)
    - [x] Show the remaining time to complete video upscaling
    - [x] Support for SRVGGNetCompact AI architecture
    - [x] Metadata extraction and application from original file to upscaled file (via exiftool)
- [x] 3.X versions
    - [x] New AI engine powered by `onnxruntime-directml`
    - [x] Python 3.11 & 3.12 performance improvements
    - [x] Display images/videos upscaled resolution in the GUI
    - [x] Updated FFmpeg to version 7.x
    - [x] Saving user settings (AI model, GPU, CPU etc.)
    - [x] Video AI multi-threading upscale
    - [x] Video upscaling STOP & RESUME
- [x] 4.X versions
    - [x] Hardware accelerated video encoding (`nvenc` / `amf` / `qsv`)
    - [x] More video extensions (`.mp4` / `.mkv` / `.avi` / `.mov`)
    - [x] Choose output resolution scaling
    - [x] Video AI multi-threading improvements
    - [x] Updated AI engine (`onnxruntime-directml`)
    - [x] Video frames extraction by FFmpeg (10× faster)
- [ ] 2026.X versions (2026.5 Unified Windows & Linux)
    - [x] Unified single codebase for Windows (`DirectML`) and Ubuntu/Linux (`CUDA`)
    - [x] 18 bundled ONNX models (9 standard + 9 specialized anime restoration) + auto-discovery
    - [x] Optional `TinySRx4` diffusion pipeline support
    - [x] `pin_video_shape` fixed-shape ONNX inference speedup + mod-16 reflect padding
    - [x] Full `CONVERT` tab (`EncodingSettings`, 10-bit pixel formats, Lanczos, BT.709, Dual-Mono L/R, subtitles, `-tag:v hvc1`, faststart, extra FFmpeg args)
    - [x] Dual video pipelines: `On disk` (1,500-frame chunked 4K safe + STOP & RESUME) & `In-memory`
    - [x] 16-bit PNG / TIFF output depth preservation
    - [x] 7 multi-stage workflow presets + `TEST` visual/metric benchmark button
    - [x] Headless CLI (`qs_cli.py`) for GPU VPS & automation
    - [x] Virtualized 16-card file queue, recursive folders, concurrent multi-file tasks, batch error resilience, realtime log window
    - [x] App interface `%` scaling (`50%–175%`)
    - [ ] TTA upscale mode

</details>

## 🖼️ Examples

#### Videos
![original](https://user-images.githubusercontent.com/32263112/209139620-bdd028f8-d5fc-40de-8f3d-6b80a14f8aab.gif)

https://user-images.githubusercontent.com/32263112/209139639-2b123b83-ac6e-4681-b94a-954ed0aea78c.mp4

#### Images
![test](https://user-images.githubusercontent.com/32263112/166690007-f1601487-7b94-4f2c-b4e2-436bc189a26e.png)

![ORIGINAL](https://user-images.githubusercontent.com/32263112/226847190-e4dbda21-8896-456d-8120-3137f3d2ac62.png)

![Bsrgan x4](https://user-images.githubusercontent.com/32263112/168884625-c869baee-4cca-4a33-bdad-b65d9c29889d.png)

![Bsrgan x4 (2)](https://user-images.githubusercontent.com/32263112/197983965-40785dbd-78c6-48a0-a1eb-39d9c3278f42.png)

![Bsrgan x4 (3)](https://user-images.githubusercontent.com/32263112/197983979-5857a855-d402-4fab-9217-ee5bd057bd01.png)

![Bsrgan x4](https://user-images.githubusercontent.com/32263112/198290909-277e176e-ccb4-4a4b-8531-b182a18d566a.png)
