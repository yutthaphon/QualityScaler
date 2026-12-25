"""Tk-free workflow presets, ONNX model auto-discovery, deep media probe,
restoration quality metrics, and automated comparison benchmark engine.

Designed to work identically in the desktop GUI and headlessly on a Linux GPU VPS
(no tkinter or customtkinter imports).
"""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import cv2
import numpy as np


# ---------------------------------------------------------------------------
# Constants & Model Catalog
# ---------------------------------------------------------------------------

PRE_CLEAN_OPTIONS: List[str] = ["OFF", "MPEG Light", "MPEG Cel"]
AUDIO_MODE_OPTIONS: List[str] = ["copy", "aac_192k", "left_mono", "right_mono"]
ENCODE_QUALITY_OPTIONS: List[str] = ["standard", "hq_10bit"]

ORIGINAL_VRAM_MODEL_USAGE: Dict[str, float] = {
    "TinySRx4": 0.8,
    "LVAx2": 2.0,
    "RealESR_Gx4": 2.5,
    "RealESR_Ax4": 2.5,
    "BSRGANx2": 0.8,
    "BSRGANx4": 0.75,
    "RealESRGANx4": 0.75,
    "MSharpx4": 1.5,
    "IRCNN_Mx1": 4.0,
    "IRCNN_Lx1": 4.0,
}

TINYSR_COMPONENT_FILES: Tuple[str, ...] = (
    "tinysr_vae_encoder_fp16.onnx",
    "tinysr_transformer_int8.onnx",
    "tinysr_vae_decoder_fp16.onnx",
)

BUILTIN_MODEL_GROUPS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("TinySR Diffusion 4x", ("TinySRx4",)),
    ("Anime Restore 1x", ("BroadcastToStudiox1", "AniSD_DB_SPANx1")),
    ("Anime DVD 2x", ("AniSD_AC_SPANx2", "AniSD_DC_SPANx2", "AniSD_SPANx2", "AniSD_AC_RPLKSRx2")),
    ("Anime CUGAN 2x", ("Fallin_CUGAN_Softx2",)),
    ("Anime HD->4K 2x", ("Ani4Kv2_Compactx2",)),
    ("Anime RRDB 4x", ("RealESRGAN_Anime6Bx4",)),
    ("LVA", ("LVAx2",)),
    ("RealESR", ("RealESR_Gx4", "RealESR_Ax4")),
    ("BSRGAN", ("BSRGANx2", "BSRGANx4")),
    ("RealESRGAN", ("RealESRGANx4",)),
    ("MSharp", ("MSharpx4",)),
    ("IRCNN", ("IRCNN_Mx1", "IRCNN_Lx1")),
)

BUILTIN_MODEL_METADATA: Dict[str, Dict[str, Any]] = {
    "TinySRx4": {
        "scale": 4,
        "arch": "TinySR-Diffusion",
        "vram_usage": 0.8,
        "description": "4x experimental diffusion-based upscaler (VAE + int8 transformer)",
    },
    "BroadcastToStudiox1": {
        "scale": 1,
        "arch": "Compact",
        "vram_usage": 2.5,
        "description": "1x broadcast/MPEG compression & halo cleanup",
    },
    "AniSD_DB_SPANx1": {
        "scale": 1,
        "arch": "SPAN",
        "vram_usage": 2.5,
        "description": "1x AniSD DVD MPEG-2 deblock & deband pre-cleaner",
    },
    "AniSD_AC_SPANx2": {
        "scale": 2,
        "arch": "SPAN",
        "vram_usage": 2.5,
        "description": "2x AniSD Analog/Composite DVD (deblock, chroma bleed, dot-crawl, cel-faithful)",
    },
    "AniSD_DC_SPANx2": {
        "scale": 2,
        "arch": "SPAN",
        "vram_usage": 2.5,
        "description": "2x AniSD heavy de-compression DVD restoration",
    },
    "AniSD_SPANx2": {
        "scale": 2,
        "arch": "SPAN",
        "vram_usage": 2.5,
        "description": "2x AniSD faithful baseline SD->HD (ideal Stage 2)",
    },
    "AniSD_AC_RPLKSRx2": {
        "scale": 2,
        "arch": "RealPLKSR",
        "vram_usage": 1.2,
        "description": "2x AniSD Analog/Composite RealPLKSR large-kernel deep restoration",
    },
    "Fallin_CUGAN_Softx2": {
        "scale": 2,
        "arch": "Real-CUGAN",
        "vram_usage": 1.6,
        "description": "2x Real-CUGAN Soft fine-tune for smooth 2D cel line reconstruction",
    },
    "Ani4Kv2_Compactx2": {
        "scale": 2,
        "arch": "Compact",
        "vram_usage": 2.5,
        "description": "2x Ani4K v2 Compact faithful HD->4K finisher (no oversharpening/ringing)",
    },
    "RealESRGAN_Anime6Bx4": {
        "scale": 4,
        "arch": "RRDB-6B",
        "vram_usage": 1.4,
        "description": "4x RealESRGAN_x4plus_anime_6B rich painted-background texture",
    },
    "LVAx2": {
        "scale": 2,
        "arch": "Compact",
        "vram_usage": 2.0,
        "description": "2x live-action video upscaling",
    },
    "RealESR_Gx4": {
        "scale": 4,
        "arch": "Compact",
        "vram_usage": 2.5,
        "description": "4x degraded live-action/general video upscaling",
    },
    "RealESR_Ax4": {
        "scale": 4,
        "arch": "Compact",
        "vram_usage": 2.5,
        "description": "4x realesr-animevideov3 compact video upscaling",
    },
    "BSRGANx2": {
        "scale": 2,
        "arch": "RRDB-23B",
        "vram_usage": 0.8,
        "description": "2x high-quality degraded photo/live-action restoration",
    },
    "BSRGANx4": {
        "scale": 4,
        "arch": "RRDB-23B",
        "vram_usage": 0.75,
        "description": "4x high-quality degraded photo/live-action restoration",
    },
    "RealESRGANx4": {
        "scale": 4,
        "arch": "RRDB-23B",
        "vram_usage": 0.75,
        "description": "4x high-quality image upscaling",
    },
    "MSharpx4": {
        "scale": 4,
        "arch": "ESRGAN",
        "vram_usage": 1.5,
        "description": "4x clean photo upscaling and sharpening",
    },
    "IRCNN_Mx1": {
        "scale": 1,
        "arch": "IRCNN",
        "vram_usage": 4.0,
        "description": "1x medium video/image denoiser",
    },
    "IRCNN_Lx1": {
        "scale": 1,
        "arch": "IRCNN",
        "vram_usage": 4.0,
        "description": "1x light video/image denoiser",
    },
}

_BUILTIN_GROUP_BY_ID: Dict[str, str] = {
    model_id: group_name
    for group_name, ids in BUILTIN_MODEL_GROUPS
    for model_id in ids
}

_SCALE_PATTERNS = (
    re.compile(r"(?:^|[_\-\s])([1-4])[xX](?:$|[_\-\s])"),
    re.compile(r"(?:^|[_\-\s])[xX]([1-4])(?:$|[_\-\s])"),
    re.compile(r"[xX]([1-4])(?:$|[_\-\s])"),
    re.compile(r"(?:^|[_\-\s])([1-4])[xX]"),
    re.compile(r"([1-4])[xX]$"),
    re.compile(r"[xX]([1-4])$"),
)


@dataclass(frozen=True)
class ModelSpec:
    id: str
    filename: str
    path: str
    scale: int
    arch: str
    vram_usage: float
    description: str
    builtin: bool
    group: str
    precision: str = "fp32"


@dataclass(frozen=True)
class WorkflowPreset:
    id: str
    label: str
    description: str
    stages: Tuple[str, ...]
    fallback_stages: Tuple[str, ...]
    pre_clean: str
    deinterlace: str
    input_scale_percent: int
    target_resolution: str
    target_ratio: str
    sharpening: str
    preserve_sar_pixels: bool
    encode_quality: str
    audio_mode: str
    color_bt709: bool
    keep_frames: bool


# Keep labels <= 23 chars so GUI dropdowns stay compact without clipping.
WORKFLOW_PRESETS: Tuple[WorkflowPreset, ...] = (
    WorkflowPreset(
        id="custom",
        label="Custom",
        description="Manual settings; no preset overrides applied.",
        stages=(),
        fallback_stages=(),
        pre_clean="OFF",
        deinterlace="Auto",
        input_scale_percent=100,
        target_resolution="OFF",
        target_ratio="Auto",
        sharpening="Low",
        preserve_sar_pixels=False,
        encode_quality="standard",
        audio_mode="copy",
        color_bt709=False,
        keep_frames=False,
    ),
    WorkflowPreset(
        id="cel_anime_4k",
        label="Cel Anime DVD -> 4K",
        description="4-stage 8x cel-faithful DVD restoration (1x deblock -> RealPLKSR 2x -> AniSD 2x -> Ani4K v2 2x).",
        stages=("AniSD_DB_SPANx1", "AniSD_AC_RPLKSRx2", "AniSD_SPANx2", "Ani4Kv2_Compactx2"),
        fallback_stages=("RealESR_Ax4", "LVAx2"),
        pre_clean="MPEG Cel",
        deinterlace="Auto",
        input_scale_percent=100,
        target_resolution="4K",
        target_ratio="4:3",
        sharpening="OFF",
        preserve_sar_pixels=True,
        encode_quality="hq_10bit",
        audio_mode="aac_192k",
        color_bt709=True,
        keep_frames=False,
    ),
    WorkflowPreset(
        id="anime_dvd_fast_4k",
        label="Anime DVD Fast -> 4K",
        description="3-stage 8x ultra-fast SPAN/Compact chain for multi-episode VPS batch processing.",
        stages=("AniSD_AC_SPANx2", "AniSD_SPANx2", "Ani4Kv2_Compactx2"),
        fallback_stages=("RealESR_Ax4", "LVAx2"),
        pre_clean="MPEG Light",
        deinterlace="Auto",
        input_scale_percent=100,
        target_resolution="4K",
        target_ratio="4:3",
        sharpening="OFF",
        preserve_sar_pixels=True,
        encode_quality="hq_10bit",
        audio_mode="aac_192k",
        color_bt709=True,
        keep_frames=False,
    ),
    WorkflowPreset(
        id="anime_cugan_clean_4k",
        label="Anime CUGAN -> 4K",
        description="2-stage 8x clean modern line-art reconstruction (Real-CUGAN Soft 2x -> RealESR AnimeVideo v3 4x).",
        stages=("Fallin_CUGAN_Softx2", "RealESR_Ax4"),
        fallback_stages=("RealESR_Ax4", "LVAx2"),
        pre_clean="MPEG Light",
        deinterlace="Auto",
        input_scale_percent=100,
        target_resolution="4K",
        target_ratio="4:3",
        sharpening="OFF",
        preserve_sar_pixels=True,
        encode_quality="hq_10bit",
        audio_mode="aac_192k",
        color_bt709=True,
        keep_frames=False,
    ),
    WorkflowPreset(
        id="anime_6b_4k",
        label="Anime 6B Detail -> 4K",
        description="3-stage 8x RRDB-6B detailed painted backgrounds (BroadcastToStudio 1x -> Anime6B 4x -> Ani4K v2 2x).",
        stages=("BroadcastToStudiox1", "RealESRGAN_Anime6Bx4", "Ani4Kv2_Compactx2"),
        fallback_stages=("RealESR_Ax4", "LVAx2"),
        pre_clean="OFF",
        deinterlace="Auto",
        input_scale_percent=100,
        target_resolution="4K",
        target_ratio="4:3",
        sharpening="OFF",
        preserve_sar_pixels=True,
        encode_quality="hq_10bit",
        audio_mode="aac_192k",
        color_bt709=True,
        keep_frames=False,
    ),
    WorkflowPreset(
        id="hd_anime_4k",
        label="HD Anime -> 4K",
        description="Single-stage 2x Ani4K v2 Compact upscaler for 720p/1080p anime.",
        stages=("Ani4Kv2_Compactx2",),
        fallback_stages=("RealESR_Ax4",),
        pre_clean="OFF",
        deinterlace="OFF",
        input_scale_percent=100,
        target_resolution="4K",
        target_ratio="Auto",
        sharpening="OFF",
        preserve_sar_pixels=False,
        encode_quality="hq_10bit",
        audio_mode="copy",
        color_bt709=False,
        keep_frames=False,
    ),
    WorkflowPreset(
        id="live_dvd_4k",
        label="Old Live DVD -> 4K",
        description="3-stage 8x live-action DVD/VCD restoration (IRCNN_Mx1 -> BSRGANx4 -> LVAx2).",
        stages=("IRCNN_Mx1", "BSRGANx4", "LVAx2"),
        fallback_stages=("BSRGANx4", "LVAx2"),
        pre_clean="MPEG Light",
        deinterlace="Auto",
        input_scale_percent=100,
        target_resolution="4K",
        target_ratio="Auto",
        sharpening="Low",
        preserve_sar_pixels=True,
        encode_quality="hq_10bit",
        audio_mode="aac_192k",
        color_bt709=True,
        keep_frames=False,
    ),
)

WORKFLOW_BY_ID: Dict[str, WorkflowPreset] = {p.id: p for p in WORKFLOW_PRESETS}
WORKFLOW_BY_LABEL: Dict[str, WorkflowPreset] = {p.label: p for p in WORKFLOW_PRESETS}

# Default anime restoration candidates used by GUI TEST and CLI auto-test.
DEFAULT_TEST_WORKFLOWS_SD_ANIME: Tuple[str, ...] = (
    "cel_anime_4k",
    "anime_dvd_fast_4k",
    "anime_cugan_clean_4k",
    "anime_6b_4k",
)


def workflow_labels() -> List[str]:
    return [preset.label for preset in WORKFLOW_PRESETS]


def get_workflow_preset(id_or_label: str) -> WorkflowPreset:
    if id_or_label in WORKFLOW_BY_ID:
        return WORKFLOW_BY_ID[id_or_label]
    if id_or_label in WORKFLOW_BY_LABEL:
        return WORKFLOW_BY_LABEL[id_or_label]
    lowered = id_or_label.strip().lower()
    for preset in WORKFLOW_PRESETS:
        if preset.id.lower() == lowered or preset.label.lower() == lowered:
            return preset
    raise KeyError(f"Unknown workflow preset: {id_or_label!r}")


def infer_model_scale(model_name: str) -> int:
    if model_name in BUILTIN_MODEL_METADATA:
        return int(BUILTIN_MODEL_METADATA[model_name]["scale"])
    stem = os.path.splitext(os.path.basename(model_name))[0]
    stem = re.sub(r"_(fp16|fp32)$", "", stem, flags=re.IGNORECASE)
    for pattern in _SCALE_PATTERNS:
        match = pattern.search(stem)
        if match:
            return int(match.group(1))
    return 1


def _guess_arch_and_vram(model_id: str) -> Tuple[str, float]:
    meta = BUILTIN_MODEL_METADATA.get(model_id)
    if meta is not None:
        return str(meta["arch"]), float(meta["vram_usage"])
    low = model_id.lower()
    if "rplksr" in low or "realplksr" in low or "plksr" in low:
        return "RealPLKSR", 1.2
    if "cugan" in low:
        return "Real-CUGAN", 1.6
    if "6b" in low:
        return "RRDB-6B", 1.4
    if "bsrgan" in low or "esrgan" in low or "rrdb" in low:
        return "RRDB-23B", 0.75
    if "span" in low:
        return "SPAN", 2.5
    if "compact" in low:
        return "Compact", 2.5
    return "Custom ONNX", 1.5


def discover_onnx_models(ai_onnx_dir: str) -> Dict[str, ModelSpec]:
    """Scan AI-onnx directory and return ModelSpec dict keyed by clean model ID."""
    found: Dict[str, ModelSpec] = {}
    if not os.path.isdir(ai_onnx_dir):
        return found

    for entry in sorted(os.listdir(ai_onnx_dir)):
        if not entry.lower().endswith(".onnx"):
            continue
        # TinySRx4 is a multi-session diffusion pipeline; never list component files separately.
        if entry.lower().startswith("tinysr_"):
            continue
        full_path = os.path.join(ai_onnx_dir, entry)
        if not os.path.isfile(full_path):
            continue
        stem = entry[:-5]
        precision = "fp16" if stem.lower().endswith("_fp16") else ("fp32" if stem.lower().endswith("_fp32") else "unknown")
        model_id = re.sub(r"_(fp16|fp32)$", "", stem, flags=re.IGNORECASE)

        # Prefer fp16 when both fp16 and fp32 exist for the same model id.
        existing = found.get(model_id)
        if existing is not None and existing.precision == "fp16" and precision != "fp16":
            continue

        meta = BUILTIN_MODEL_METADATA.get(model_id)
        arch, vram_usage = _guess_arch_and_vram(model_id)
        scale = int(meta["scale"]) if meta is not None else infer_model_scale(model_id)
        description = str(meta["description"]) if meta is not None else f"Custom ONNX model ({scale}x, {entry})"
        builtin = model_id in BUILTIN_MODEL_METADATA
        group = _BUILTIN_GROUP_BY_ID.get(model_id, "Custom")
        found[model_id] = ModelSpec(
            id=model_id,
            filename=entry,
            path=full_path,
            scale=scale,
            arch=arch,
            vram_usage=vram_usage,
            description=description,
            builtin=builtin,
            group=group,
            precision=precision,
        )
    if all(os.path.isfile(os.path.join(ai_onnx_dir, fn)) for fn in TINYSR_COMPONENT_FILES):
        meta = BUILTIN_MODEL_METADATA["TinySRx4"]
        found["TinySRx4"] = ModelSpec(
            id="TinySRx4",
            filename=TINYSR_COMPONENT_FILES[0],
            path=os.path.join(ai_onnx_dir, TINYSR_COMPONENT_FILES[0]),
            scale=int(meta["scale"]),
            arch=str(meta["arch"]),
            vram_usage=float(meta["vram_usage"]),
            description=str(meta["description"]),
            builtin=True,
            group=_BUILTIN_GROUP_BY_ID["TinySRx4"],
            precision="fp16",
        )
    return found


def build_model_menu_list(discovered: Optional[Dict[str, ModelSpec]] = None, separator: str = "----") -> List[str]:
    """Return dropdown list preserving builtin group order plus any custom .onnx files."""
    menu: List[str] = []
    seen: set[str] = set()
    for _group_name, model_ids in BUILTIN_MODEL_GROUPS:
        group_items = [m for m in model_ids if discovered is None or m in discovered]
        if not group_items:
            continue
        if menu:
            menu.append(separator)
        menu.extend(group_items)
        seen.update(group_items)
    if discovered:
        extras = sorted(m for m in discovered if m not in seen)
        if extras:
            if menu:
                menu.append(separator)
            menu.extend(extras)
    if not menu:
        for _group_name, model_ids in BUILTIN_MODEL_GROUPS:
            if menu:
                menu.append(separator)
            menu.extend(model_ids)
    return menu


def parse_model_chain(model_or_chain: str) -> Tuple[str, ...]:
    if not model_or_chain:
        return ()
    parts = tuple(part.strip() for part in str(model_or_chain).split("+") if part.strip() and part.strip().upper() != "OFF")
    return parts


def format_model_chain(stages: Sequence[str]) -> str:
    return "+".join(part.strip() for part in stages if part and part.strip() and part.strip().upper() != "OFF")


def chain_upscale_factor(model_or_chain: str, catalog: Optional[Dict[str, ModelSpec]] = None) -> int:
    stages = parse_model_chain(model_or_chain)
    if not stages:
        return 1
    factor = 1
    for stage in stages:
        if catalog and stage in catalog:
            factor *= max(1, catalog[stage].scale)
        else:
            factor *= max(1, infer_model_scale(stage))
    return factor


def resolve_model_path(model_name: str, ai_onnx_dir: str) -> str:
    """Locate an ONNX file for model_name (supports _fp16, _fp32, plain .onnx, or exact filename)."""
    if os.path.isfile(model_name):
        return model_name
    candidates = [
        f"{model_name}_fp16.onnx",
        f"{model_name}_fp32.onnx",
        f"{model_name}.onnx",
        model_name,
    ]
    for name in candidates:
        path = os.path.join(ai_onnx_dir, name)
        if os.path.isfile(path):
            return path
    discovered = discover_onnx_models(ai_onnx_dir)
    if model_name in discovered:
        return discovered[model_name].path
    return os.path.join(ai_onnx_dir, f"{model_name}_fp16.onnx")


def resolve_preset_stages(
    preset: WorkflowPreset,
    available_models: Dict[str, ModelSpec] | set[str],
) -> Tuple[str, ...]:
    avail = set(available_models.keys()) if isinstance(available_models, dict) else set(available_models)
    if preset.stages and all(stage in avail for stage in preset.stages):
        return preset.stages
    if preset.fallback_stages and all(stage in avail for stage in preset.fallback_stages):
        return preset.fallback_stages
    present_primary = tuple(s for s in preset.stages if s in avail)
    if present_primary:
        return present_primary
    if avail:
        return (sorted(avail)[0],)
    return preset.stages or preset.fallback_stages


def build_short_chain_tag(model_or_chain: str, workflow_id: str = "") -> str:
    """Produce a concise, Windows-MAX_PATH-safe suffix tag for workdirs & frame files."""
    if workflow_id and workflow_id.lower() != "custom":
        safe_wf = re.sub(r"[^A-Za-z0-9_\-]", "_", workflow_id)
        return safe_wf[:28]
    stages = parse_model_chain(model_or_chain)
    if not stages:
        return "Model"
    if len(stages) == 1:
        return stages[0]
    first = stages[0][:18]
    return f"{first}_plus{len(stages) - 1}"


# ---------------------------------------------------------------------------
# Aspect-ratio / Target 4K math helpers (Tk-free mirrors)
# ---------------------------------------------------------------------------

def parse_rational_fps(value: str) -> float:
    if not value or value in ("0/0", "N/A"):
        return 0.0
    if "/" in value:
        num_s, _, den_s = value.partition("/")
        try:
            num, den = float(num_s), float(den_s)
            if num > 0 and den > 0:
                return num / den
        except ValueError:
            return 0.0
        return 0.0
    try:
        fps = float(value)
        return fps if fps > 0 else 0.0
    except ValueError:
        return 0.0


def parse_ratio_str(value: str) -> float:
    if not value or value in ("0:1", "N/A"):
        return 1.0
    if ":" in value:
        num_s, _, den_s = value.partition(":")
        try:
            num, den = float(num_s), float(den_s)
            if num > 0 and den > 0:
                return num / den
        except ValueError:
            return 1.0
    return 1.0


def calc_preserved_sar_dims(width: int, height: int, target_dar: float) -> Tuple[int, int]:
    """Scale UP the shorter side so no source pixels are discarded (e.g. 352x240 4:3 -> 352x264)."""
    if width <= 0 or height <= 0 or target_dar <= 0:
        return width, height
    current_dar = width / height
    if abs(current_dar - target_dar) < 0.01:
        return width, height
    if current_dar > target_dar:
        new_h = round((width / target_dar) / 2) * 2
        return width, max(height, new_h)
    new_w = round((height * target_dar) / 2) * 2
    return max(width, new_w), height


def calc_target_resolution_size(width: int, height: int, target_short: int = 2160) -> Tuple[int, int]:
    if width <= 0 or height <= 0 or target_short <= 0:
        return width, height
    if width >= height:
        out_h = target_short
        out_w = round((width * (target_short / height)) / 2) * 2
    else:
        out_w = target_short
        out_h = round((height * (target_short / width)) / 2) * 2
    return out_w, out_h


# ---------------------------------------------------------------------------
# Deep Media Probe (For AI Agent on VPS & GUI TEST)
# ---------------------------------------------------------------------------

def _run_subprocess(cmd, **kwargs):
    if "env" not in kwargs:
        try:
            import quality_scaler_platform as _platform
            clean_env = _platform.host_subprocess_env()
            if clean_env is not None:
                kwargs["env"] = clean_env
        except Exception:
            pass
    return subprocess.run(cmd, **kwargs)


def _get_hidden_startupinfo():
    if sys.platform != "win32":
        return None
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    return si


def _run_idet_stats(
    ffmpeg_path: str,
    video_path: str,
    start_sec: float,
    extra_filter: str = "",
    frames: int = 240,
    timeout: int = 90,
) -> Dict[str, int]:
    vf = f"{extra_filter},idet" if extra_filter else "idet"
    cmd = [ffmpeg_path, "-nostdin", "-v", "info"]
    if start_sec > 0:
        cmd.extend(["-ss", f"{start_sec:.3f}"])
    cmd.extend(["-i", video_path, "-vf", vf, "-frames:v", str(frames), "-an", "-f", "null", "-"])
    stats = {"tff": 0, "bff": 0, "progressive": 0, "undetermined": 0}
    try:
        proc = _run_subprocess(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=timeout,
            startupinfo=_get_hidden_startupinfo(),
            check=False,
        )
        text = proc.stderr.decode("utf-8", errors="ignore")
        for line in text.splitlines():
            if "Multi frame detection:" in line:
                parts = line.split(":")[-1].split()
                if len(parts) == 4:
                    stats = {
                        "tff": int(parts[0]),
                        "bff": int(parts[1]),
                        "progressive": int(parts[2]),
                        "undetermined": int(parts[3]),
                    }
    except Exception:
        pass
    return stats


def _analyze_dual_mono(
    ffmpeg_path: str,
    video_path: str,
    start_sec: float,
    sample_sec: float = 10.0,
) -> Dict[str, Any]:
    """Check stereo L/R correlation to detect dual-language audio (e.g. Thai L / JP R)."""
    cmd = [ffmpeg_path, "-nostdin", "-v", "error"]
    if start_sec > 0:
        cmd.extend(["-ss", f"{start_sec:.3f}"])
    cmd.extend([
        "-i", video_path,
        "-t", f"{sample_sec:.2f}",
        "-vn",
        "-ac", "2",
        "-ar", "16000",
        "-f", "s16le",
        "pipe:1",
    ])
    try:
        proc = _run_subprocess(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=45,
            startupinfo=_get_hidden_startupinfo(),
            check=False,
        )
        if proc.returncode != 0 or len(proc.stdout) < 4096:
            return {"checked": False, "dual_mono_likely": False}
        samples = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
        n = (samples.size // 2) * 2
        if n < 2000:
            return {"checked": False, "dual_mono_likely": False}
        stereo = samples[:n].reshape(-1, 2)
        left, right = stereo[:, 0], stereo[:, 1]
        rms_l = float(np.sqrt(np.mean(left * left)))
        rms_r = float(np.sqrt(np.mean(right * right)))
        if rms_l < 1e-4 or rms_r < 1e-4:
            return {
                "checked": True,
                "correlation": 0.0,
                "rms_left": round(rms_l, 5),
                "rms_right": round(rms_r, 5),
                "dual_mono_likely": False,
            }
        l_c = left - np.mean(left)
        r_c = right - np.mean(right)
        denom = float(np.linalg.norm(l_c) * np.linalg.norm(r_c))
        corr = float(np.dot(l_c, r_c) / denom) if denom > 1e-9 else 1.0
        likely = (rms_l > 0.005 and rms_r > 0.005 and abs(corr) < 0.15)
        return {
            "checked": True,
            "correlation": round(corr, 4),
            "rms_left": round(rms_l, 5),
            "rms_right": round(rms_r, 5),
            "dual_mono_likely": likely,
        }
    except Exception as exc:
        return {"checked": False, "dual_mono_likely": False, "error": str(exc)}


def probe_media_deep(
    video_path: str,
    ffmpeg_path: str = "ffmpeg",
    ffprobe_path: str = "ffprobe",
    check_telecine: bool = True,
    check_audio: bool = True,
) -> Dict[str, Any]:
    """Deep media inspection tailored for DVD/VCD anime restoration planning."""
    cmd = [
        ffprobe_path, "-v", "error",
        "-print_format", "json",
        "-show_format", "-show_streams",
        video_path,
    ]
    proc = _run_subprocess(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=30,
        startupinfo=_get_hidden_startupinfo(),
        check=False,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="ignore").strip()
        raise RuntimeError(f"ffprobe failed for {video_path}: {err}")

    info = json.loads(proc.stdout.decode("utf-8", errors="replace"))
    streams = info.get("streams", [])
    fmt = info.get("format", {})

    vstream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if vstream is None:
        raise RuntimeError(f"No video stream found in {video_path}")

    width = int(vstream.get("width") or 0)
    height = int(vstream.get("height") or 0)
    sar_str = str(vstream.get("sample_aspect_ratio") or "1:1")
    dar_str = str(vstream.get("display_aspect_ratio") or "")
    sar = parse_ratio_str(sar_str)
    if dar_str and ":" in dar_str and dar_str != "0:1":
        dar = parse_ratio_str(dar_str)
    else:
        dar = (width * sar / height) if height > 0 else 1.0

    avg_fps_str = str(vstream.get("avg_frame_rate") or "0/0")
    r_fps_str = str(vstream.get("r_frame_rate") or "0/0")
    avg_fps = parse_rational_fps(avg_fps_str)
    r_fps = parse_rational_fps(r_fps_str)
    effective_fps = avg_fps if avg_fps > 0 else (r_fps if r_fps > 0 else 30.0)

    duration_sec = float(vstream.get("duration") or fmt.get("duration") or 0.0)
    nb_frames_raw = vstream.get("nb_frames")
    if nb_frames_raw and str(nb_frames_raw).isdigit():
        estimated_frames = int(nb_frames_raw)
    else:
        estimated_frames = int(round(duration_sec * effective_fps)) if duration_sec > 0 else 0

    raw_bitrate = vstream.get("bit_rate") or fmt.get("bit_rate") or 0
    try:
        bit_rate_kbps = round(int(raw_bitrate) / 1000.0, 1)
    except (TypeError, ValueError):
        bit_rate_kbps = 0.0

    field_order = str(vstream.get("field_order") or "unknown")
    color_space = str(vstream.get("color_space") or "unknown")
    video_codec = str(vstream.get("codec_name") or "unknown")

    audio_streams = []
    for idx, s in enumerate(streams):
        if s.get("codec_type") != "audio":
            continue
        tags = s.get("tags") or {}
        audio_streams.append({
            "index": s.get("index", idx),
            "codec": s.get("codec_name", "unknown"),
            "channels": int(s.get("channels") or 0),
            "sample_rate": int(s.get("sample_rate") or 0),
            "language": tags.get("language", "und"),
            "bit_rate_kbps": round(int(s.get("bit_rate") or 0) / 1000.0, 1) if s.get("bit_rate") else 0.0,
        })

    # Snap common broadcast DARs so 352x240 SAR 10:11 (1.333) reports 4:3 cleanly.
    if abs(dar - 4 / 3) < 0.04:
        target_ratio = "4:3"
        snapped_dar = 4 / 3
    elif abs(dar - 16 / 9) < 0.05:
        target_ratio = "16:9"
        snapped_dar = 16 / 9
    else:
        target_ratio = "Auto"
        snapped_dar = dar

    sar_w, sar_h = calc_preserved_sar_dims(width, height, snapped_dar)
    target_4k_w, target_4k_h = calc_target_resolution_size(sar_w, sar_h, 2160)

    # Telecine / Interlace analysis around 15% into the file (avoids black intros).
    sample_offset = duration_sec * 0.15 if duration_sec > 8.0 else 0.0
    raw_idet = None
    ivtc_idet = None
    recommended_deinterlace = "OFF"
    if check_telecine:
        raw_idet = _run_idet_stats(ffmpeg_path, video_path, sample_offset, frames=240)
        raw_interlaced = raw_idet["tff"] + raw_idet["bff"]
        raw_prog = raw_idet["progressive"]
        is_interlaced_flag = field_order in ("tt", "bb", "tb", "bt")
        if is_interlaced_flag or (raw_interlaced > 0 and raw_interlaced >= max(2, int(raw_prog * 0.25))):
            ivtc_idet = _run_idet_stats(
                ffmpeg_path,
                video_path,
                sample_offset,
                extra_filter="fieldmatch=mode=pcn_ub:combmatch=full",
                frames=240,
            )
            ivtc_interlaced = ivtc_idet["tff"] + ivtc_idet["bff"]
            ivtc_total = max(1, ivtc_interlaced + ivtc_idet["progressive"])
            if raw_interlaced > 0 and (ivtc_interlaced <= raw_interlaced * 0.25 or ivtc_interlaced / ivtc_total < 0.08):
                recommended_deinterlace = "IVTC"
            else:
                recommended_deinterlace = "Bwdif"
        else:
            recommended_deinterlace = "OFF"

    audio_analysis: Dict[str, Any] = {"checked": False, "dual_mono_likely": False}
    if check_audio and any(a["channels"] >= 2 for a in audio_streams):
        audio_analysis = _analyze_dual_mono(ffmpeg_path, video_path, sample_offset)

    # Recommend workflows based on resolution & bitrate.
    is_sd = min(width, height) <= 576
    is_low_bitrate = 0 < bit_rate_kbps <= 2500
    if is_sd:
        recommended_workflows = list(DEFAULT_TEST_WORKFLOWS_SD_ANIME)
        if not is_low_bitrate:
            recommended_workflows = ["anime_dvd_fast_4k", "cel_anime_4k", "anime_6b_4k", "anime_cugan_clean_4k"]
    else:
        recommended_workflows = ["hd_anime_4k", "anime_dvd_fast_4k"]

    recommended_audio = "aac_192k" if any(a["codec"] in ("mp2", "pcm_dvd", "ac3", "mp1") for a in audio_streams) else "copy"

    return {
        "file_path": os.path.abspath(video_path),
        "width": width,
        "height": height,
        "sar": sar_str,
        "sar_float": round(sar, 5),
        "dar": dar_str or f"{dar:.3f}",
        "dar_float": round(dar, 5),
        "target_ratio": target_ratio,
        "sar_preserved_size": [sar_w, sar_h],
        "target_4k_size": [target_4k_w, target_4k_h],
        "avg_frame_rate": avg_fps_str,
        "r_frame_rate": r_fps_str,
        "fps": round(effective_fps, 6),
        "duration_sec": round(duration_sec, 3),
        "estimated_frames": estimated_frames,
        "video_codec": video_codec,
        "bit_rate_kbps": bit_rate_kbps,
        "field_order": field_order,
        "color_space": color_space,
        "audio_streams": audio_streams,
        "audio_analysis": audio_analysis,
        "idet_raw": raw_idet,
        "idet_after_fieldmatch": ivtc_idet,
        "recommended_deinterlace": recommended_deinterlace,
        "recommended_audio": recommended_audio,
        "recommended_workflows": recommended_workflows,
    }


# ---------------------------------------------------------------------------
# Objective Restoration Metrics & Comparison Grid Builders
# ---------------------------------------------------------------------------

def compute_restoration_metrics(
    source_bgr: np.ndarray,
    upscaled_bgr: np.ndarray,
    prev_upscaled_bgr: Optional[np.ndarray] = None,
) -> Dict[str, float]:
    """Compute deterministic objective quality metrics for restoration comparison."""
    up_gray = cv2.cvtColor(upscaled_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)

    gx = cv2.Sobel(up_gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(up_gray, cv2.CV_32F, 0, 1, ksize=3)
    grad = np.hypot(gx, gy)

    edge_sharpness = float(np.percentile(grad, 95) / 255.0)

    # Flat regions = lowest 30% of gradient energy (measures MPEG mosquito/block noise left behind).
    flat_thresh = float(np.percentile(grad, 30))
    flat_mask = grad <= flat_thresh
    lap = cv2.Laplacian(up_gray, cv2.CV_32F, ksize=3)
    flat_noise_std = float(np.std(lap[flat_mask])) if np.any(flat_mask) else 0.0

    # Halo / ringing overshoot in the band right around strong edges.
    strong_thresh = max(30.0, float(np.percentile(grad, 96)))
    edge_mask = (grad >= strong_thresh).astype(np.uint8)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    ring_band = (cv2.dilate(edge_mask, kernel) > 0) & (edge_mask == 0)
    if np.any(ring_band):
        smooth = cv2.GaussianBlur(up_gray, (0, 0), sigmaX=2.0)
        halo_ringing = float(np.mean(np.abs(up_gray[ring_band] - smooth[ring_band])))
    else:
        halo_ringing = 0.0

    # Color drift: downsample upscaled image back to source resolution & compare in Lab.
    src_h, src_w = source_bgr.shape[:2]
    down_bgr = cv2.resize(upscaled_bgr, (src_w, src_h), interpolation=cv2.INTER_AREA)
    src_lab = cv2.cvtColor(source_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    down_lab = cv2.cvtColor(down_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    color_drift = float(np.mean(np.abs(src_lab - down_lab)))

    metrics: Dict[str, float] = {
        "edge_sharpness": round(edge_sharpness, 4),
        "flat_noise_std": round(flat_noise_std, 4),
        "halo_ringing": round(halo_ringing, 4),
        "color_drift": round(color_drift, 4),
    }

    if prev_upscaled_bgr is not None and prev_upscaled_bgr.shape == upscaled_bgr.shape:
        prev_gray = cv2.cvtColor(prev_upscaled_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
        motion = np.abs(up_gray - prev_gray)
        cur_hp = up_gray - cv2.GaussianBlur(up_gray, (0, 0), sigmaX=1.2)
        prev_hp = prev_gray - cv2.GaussianBlur(prev_gray, (0, 0), sigmaX=1.2)
        hp_delta = np.abs(cur_hp - prev_hp)
        static_weight = 1.0 / (1.0 + motion / 8.0)
        flicker = float(np.sum(hp_delta * static_weight) / max(1e-6, float(np.sum(static_weight))))
        metrics["temporal_flicker"] = round(flicker, 4)

    return metrics


def _find_best_detail_crop(src_bgr: np.ndarray, crop_w: int, crop_h: int) -> Tuple[int, int, int, int]:
    """Pick the most informative crop (high edge density + moderate variance, avoiding pure black/flat)."""
    h, w = src_bgr.shape[:2]
    cw = max(16, min(crop_w, w))
    ch = max(16, min(crop_h, h))
    gray = cv2.cvtColor(src_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    energy = np.hypot(gx, gy)
    # Weight slightly against the very borders (overscan/logos/noise).
    score_map = cv2.blur(energy, (cw, ch))
    margin_y = ch // 2
    margin_x = cw // 2
    sub = score_map[margin_y: max(margin_y + 1, h - margin_y), margin_x: max(margin_x + 1, w - margin_x)]
    if sub.size == 0:
        return 0, 0, cw, ch
    idx = int(np.argmax(sub))
    sy, sx = divmod(idx, sub.shape[1])
    x0 = max(0, min(w - cw, sx))
    y0 = max(0, min(h - ch, sy))
    return x0, y0, cw, ch


def _add_header_bar(image: np.ndarray, title: str, subtitle: str = "", bar_height: int = 56) -> np.ndarray:
    canvas = np.zeros((image.shape[0] + bar_height, image.shape[1], 3), dtype=np.uint8)
    canvas[:bar_height, :] = (24, 24, 24)
    canvas[bar_height:, :] = image
    cv2.putText(canvas, title, (12, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (240, 240, 240), 2, cv2.LINE_AA)
    if subtitle:
        cv2.putText(canvas, subtitle, (12, 46), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (160, 205, 255), 1, cv2.LINE_AA)
    return canvas


def build_comparison_grid(
    source_bgr: np.ndarray,
    results_by_workflow: Dict[str, np.ndarray],
    target_size: Tuple[int, int],
    labels: Optional[Dict[str, str]] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Return (full_overview_bgr, zoom_1to1_crop_bgr) comparison panels."""
    labels = labels or {}
    target_w, target_h = target_size
    src_h, src_w = source_bgr.shape[:2]

    # 1. Full overview grid (up to 3 columns per row)
    panel_w = 512
    panel_h = max(128, round(panel_w * target_h / max(1, target_w)))
    overview_panels: List[np.ndarray] = []

    src_preview = cv2.resize(source_bgr, (panel_w, panel_h), interpolation=cv2.INTER_NEAREST)
    overview_panels.append(_add_header_bar(src_preview, f"Original {src_w}x{src_h}", "INTER_NEAREST view"))

    for wf_id, img in results_by_workflow.items():
        resized = cv2.resize(img, (panel_w, panel_h), interpolation=cv2.INTER_AREA)
        overview_panels.append(_add_header_bar(resized, wf_id, labels.get(wf_id, f"{target_w}x{target_h}")))

    cols = min(3, len(overview_panels))
    rows = math.ceil(len(overview_panels) / cols)
    ph, pw = overview_panels[0].shape[:2]
    full_overview = np.zeros((rows * ph, cols * pw, 3), dtype=np.uint8)
    for idx, panel in enumerate(overview_panels):
        r, c = divmod(idx, cols)
        full_overview[r * ph: (r + 1) * ph, c * pw: (c + 1) * pw] = panel

    # 2. True 1:1 pixel zoom crop centered on the richest detail region
    scale_ratio = max(target_w / max(1, src_w), target_h / max(1, src_h))
    crop_src_h = max(32, min(src_h, round(512 / max(1.0, scale_ratio))))
    crop_src_w = max(32, min(src_w, crop_src_h))
    x0, y0, cw, ch = _find_best_detail_crop(source_bgr, crop_src_w, crop_src_h)

    zoom_w = min(512, max(256, round(cw * scale_ratio)))
    zoom_h = min(512, max(256, round(ch * scale_ratio)))

    src_crop = source_bgr[y0: y0 + ch, x0: x0 + cw]
    src_zoom = cv2.resize(src_crop, (zoom_w, zoom_h), interpolation=cv2.INTER_NEAREST)
    zoom_panels: List[np.ndarray] = [
        _add_header_bar(src_zoom, f"Original ({cw}x{ch} crop)", "Nearest-neighbor 1:1")
    ]

    for wf_id, img in results_by_workflow.items():
        ih, iw = img.shape[:2]
        tx0 = int(round(x0 * iw / max(1, src_w)))
        ty0 = int(round(y0 * ih / max(1, src_h)))
        tcw = max(1, int(round(cw * iw / max(1, src_w))))
        tch = max(1, int(round(ch * ih / max(1, src_h))))
        tx1 = min(iw, tx0 + tcw)
        ty1 = min(ih, ty0 + tch)
        crop = img[ty0:ty1, tx0:tx1]
        if crop.shape[1] != zoom_w or crop.shape[0] != zoom_h:
            # Pad or center-crop to exact zoom_w x zoom_h without blurring 1:1 pixels.
            if crop.shape[1] >= zoom_w and crop.shape[0] >= zoom_h:
                ox = (crop.shape[1] - zoom_w) // 2
                oy = (crop.shape[0] - zoom_h) // 2
                crop = crop[oy: oy + zoom_h, ox: ox + zoom_w]
            else:
                crop = cv2.resize(crop, (zoom_w, zoom_h), interpolation=cv2.INTER_NEAREST)
        zoom_panels.append(_add_header_bar(crop, wf_id, labels.get(wf_id, "1:1 pixel crop")))

    z_cols = min(3, len(zoom_panels))
    z_rows = math.ceil(len(zoom_panels) / z_cols)
    zh, zw = zoom_panels[0].shape[:2]
    zoom_grid = np.zeros((z_rows * zh, z_cols * zw, 3), dtype=np.uint8)
    for idx, panel in enumerate(zoom_panels):
        r, c = divmod(idx, z_cols)
        zoom_grid[r * zh: (r + 1) * zh, c * zw: (c + 1) * zw] = panel

    return full_overview, zoom_grid


def _write_png_atomic(path: str, image: np.ndarray) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    ok, buf = cv2.imencode(".png", image, [cv2.IMWRITE_PNG_COMPRESSION, 3])
    if not ok:
        raise RuntimeError(f"Failed to encode PNG: {path}")
    fd, tmp_name = tempfile.mkstemp(prefix=".qs-", suffix=".tmp", dir=os.path.dirname(os.path.abspath(path)))
    os.close(fd)
    try:
        buf.tofile(tmp_name)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def _extract_sample_frames(
    ffmpeg_path: str,
    input_path: str,
    timestamps: List[float],
    deinterlace_filter: str,
    pre_clean_filter: str,
    ratio_filter: str,
) -> List[Tuple[float, np.ndarray]]:
    """Extract still BGR frames at timestamps using FFmpeg filters matching the real pipeline."""
    filters = [f for f in (deinterlace_filter, pre_clean_filter, ratio_filter) if f]
    vf = ",".join(filters)
    frames: List[Tuple[float, np.ndarray]] = []
    with tempfile.TemporaryDirectory(prefix="qs-sample-") as tmpdir:
        for idx, ts in enumerate(timestamps):
            out_png = os.path.join(tmpdir, f"sample_{idx:02d}.png")
            cmd = [ffmpeg_path, "-y", "-nostdin", "-loglevel", "error"]
            if ts > 0:
                cmd.extend(["-ss", f"{ts:.3f}"])
            cmd.extend(["-i", input_path])
            if vf:
                cmd.extend(["-vf", vf])
            cmd.extend(["-frames:v", "1", out_png])
            proc = _run_subprocess(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=60,
                startupinfo=_get_hidden_startupinfo(),
                check=False,
            )
            if proc.returncode == 0 and os.path.isfile(out_png):
                img = cv2.imread(out_png, cv2.IMREAD_COLOR)
                if img is not None:
                    frames.append((ts, img))
    return frames


def _score_workflow_result(metrics: Dict[str, float]) -> float:
    """Balanced heuristic score: reward crisp edges while penalizing noise, halos, color drift & flicker."""
    return (
        metrics.get("edge_sharpness", 0.0) * 1.4
        - metrics.get("flat_noise_std", 0.0) * 0.25
        - metrics.get("halo_ringing", 0.0) * 0.08
        - metrics.get("color_drift", 0.0) * 0.06
        - metrics.get("temporal_flicker", 0.0) * 0.35
    )


def _render_markdown_report(report: Dict[str, Any]) -> str:
    probe = report["probe"]
    lines = [
        "# QualityScaler Workflow Comparison Report",
        "",
        f"- **Input**: `{probe['file_path']}`",
        f"- **Source**: `{probe['width']}x{probe['height']}` (SAR `{probe['sar']}`, DAR `{probe['dar']}`, `{probe['bit_rate_kbps']} kbps`, `{probe['fps']:.3f} fps`)",
        f"- **SAR-preserved AI input**: `{probe['sar_preserved_size'][0]}x{probe['sar_preserved_size'][1]}` -> **Target 4K**: `{probe['target_4k_size'][0]}x{probe['target_4k_size'][1]}`",
        f"- **Recommended Deinterlace**: `{probe['recommended_deinterlace']}`",
        f"- **Dual-Mono Audio Likely**: `{probe['audio_analysis'].get('dual_mono_likely', False)}`",
        f"- **Recommended Workflow**: **`{report['recommended_workflow']}`**",
        f"- **Fastest Workflow**: **`{report['fastest_workflow']}`**",
        "",
        "## Workflow Benchmark Summary",
        "",
        "| Workflow | Stages | FPS | ms/frame | Est. min / 24m ep | Sharpness | Flat Noise | Halo | Color Drift | Flicker | Score | Sample Clip |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in report["results"]:
        m = row["metrics"]
        clip = f"`{os.path.basename(row['sample_clip'])}`" if row.get("sample_clip") else "-"
        lines.append(
            f"| `{row['workflow_id']}` | `{row['chain']}` | {row['fps']:.2f} | {row['ms_per_frame']:.1f} | "
            f"{row['estimated_minutes_per_24min_episode']:.1f} | {m.get('edge_sharpness', 0):.4f} | "
            f"{m.get('flat_noise_std', 0):.4f} | {m.get('halo_ringing', 0):.4f} | "
            f"{m.get('color_drift', 0):.4f} | {m.get('temporal_flicker', 0):.4f} | {row['score']:.4f} | {clip} |"
        )
    if report.get("comparison_images"):
        lines.extend(["", "## Visual Comparison Grids", ""])
        for img_path in report["comparison_images"]:
            lines.append(f"- `{img_path}`")
    lines.append("")
    return "\n".join(lines)


def run_workflow_comparison_test(
    input_path: str,
    output_dir: str,
    workflow_ids: Optional[Sequence[str]] = None,
    start_sec: str | float = "auto",
    duration_sec: float = 3.0,
    encode_clips: bool = True,
    gpu_device_id: Optional[str] = None,
    vram_gb: int = 6,
    deinterlace_override: Optional[str] = None,
    progress_cb: Optional[Callable[[str], None]] = None,
    stop_event: Any = None,
) -> Dict[str, Any]:
    """Run quantitative + visual comparison across multiple workflows on a short sample."""
    import QualityScaler as q

    def _emit(msg: str) -> None:
        if progress_cb is not None:
            progress_cb(msg)
        else:
            print(msg, flush=True)

    os.makedirs(output_dir, exist_ok=True)
    if gpu_device_id is None:
        q.GPU.detect()
        gpu_device_id = q.GPU.device_id_for(q.GPU.default())

    _emit("Probing media metadata & telecine pattern...")
    probe = probe_media_deep(input_path, q.FFMPEG_EXE_PATH, q.FFPROBE_EXE_PATH)
    discovered = discover_onnx_models(q.AI_ONNX_DIR)

    if not workflow_ids:
        chosen_ids = list(probe["recommended_workflows"])
    else:
        chosen_ids = [w.strip() for w in workflow_ids if w.strip()]

    presets = [get_workflow_preset(wid) for wid in chosen_ids]
    duration = float(probe["duration_sec"] or 0.0)
    if isinstance(start_sec, str) and start_sec.lower() == "auto":
        if duration >= 12.0:
            raw_ts = [duration * 0.2, duration * 0.5, duration * 0.75]
        elif duration >= 3.0:
            raw_ts = [duration * 0.15, duration * 0.5, duration * 0.8]
        else:
            raw_ts = [0.0]
        clip_start = max(0.0, min(max(0.0, duration - duration_sec), raw_ts[len(raw_ts) // 2]))
    else:
        ts_val = max(0.0, float(start_sec))
        raw_ts = [ts_val]
        clip_start = ts_val

    target_w, target_h = probe["target_4k_size"]
    effective_deint = deinterlace_override or probe["recommended_deinterlace"]
    deint_filter = q.DEINTERLACE_FILTERS.get(effective_deint, "") if effective_deint not in ("OFF", "Auto") else ""

    # Prepare clean base frames (without pre-clean so Original panel reflects source).
    ratio_w, ratio_h = probe["sar_preserved_size"]
    ratio_filter = f"scale={ratio_w}:{ratio_h}:flags=lanczos,setsar=1" if (ratio_w, ratio_h) != (probe["width"], probe["height"]) else ""

    _emit(f"Extracting {len(raw_ts)} comparison frame(s)...")
    original_frames = _extract_sample_frames(
        q.FFMPEG_EXE_PATH, input_path, raw_ts, deint_filter, "", ratio_filter
    )
    if not original_frames:
        raise RuntimeError(f"Could not extract any comparison frames from {input_path}")

    # Clip frames for temporal flicker & optional sample MKV encoding.
    clip_frames: List[np.ndarray] = []
    clip_fps = float(probe["fps"] or 24.0)
    if effective_deint == "IVTC" and clip_fps > 26.0:
        clip_fps = 24000.0 / 1001.0

    results: List[Dict[str, Any]] = []
    outputs_by_frame: List[Dict[str, np.ndarray]] = [{} for _ in original_frames]
    grid_labels: Dict[str, str] = {}

    for preset in presets:
        if stop_event is not None and stop_event.is_set():
            break
        stages = resolve_preset_stages(preset, discovered)
        chain = format_model_chain(stages)
        _emit(f"Testing workflow '{preset.id}' ({chain})...")

        pre_clean_filter = q.get_pre_clean_filter(preset.pre_clean)
        wf_frames = _extract_sample_frames(
            q.FFMPEG_EXE_PATH, input_path, [t for t, _ in original_frames], deint_filter, pre_clean_filter, ratio_filter
        )
        if len(wf_frames) != len(original_frames):
            wf_frames = original_frames

        first_stage = stages[0] if stages else "RealESR_Ax4"
        first_mult = discovered[first_stage].vram_usage if first_stage in discovered else q.VRAM_model_usage.get(first_stage, 1.5)
        tiles_res = max(256, int(first_mult * max(1, vram_gb) * 100))

        engine = q.AI_upscale(
            selected_AI_model=chain,
            selected_gpu=gpu_device_id,
            input_resize_factor=preset.input_scale_percent / 100.0,
            tiles_resolution=tiles_res,
            vram_gb=max(1, vram_gb),
        )

        # Warm-up run so ORT session load / CUDA JIT don't skew throughput measurement.
        _ = engine.AI_orchestration(wf_frames[0][1])

        elapsed_total = 0.0
        per_frame_metrics: List[Dict[str, float]] = []
        for idx, ((_ts, src_bgr), (_ts2, clean_bgr)) in enumerate(zip(original_frames, wf_frames)):
            if stop_event is not None and stop_event.is_set():
                break
            t0 = time.perf_counter()
            up_bgr = engine.AI_orchestration(clean_bgr)
            elapsed_total += time.perf_counter() - t0
            if up_bgr.shape[1] != target_w or up_bgr.shape[0] != target_h:
                up_bgr = cv2.resize(up_bgr, (target_w, target_h), interpolation=cv2.INTER_LANCZOS4)
            outputs_by_frame[idx][preset.id] = up_bgr
            per_frame_metrics.append(compute_restoration_metrics(src_bgr, up_bgr))

        n_frames = max(1, len(wf_frames))
        avg_ms = (elapsed_total / n_frames) * 1000.0
        fps_est = 1000.0 / avg_ms if avg_ms > 0 else 0.0
        est_frames_24m = clip_fps * 24.0 * 60.0
        est_min_24m = (est_frames_24m / fps_est) / 60.0 if fps_est > 0 else 0.0

        sample_clip_path = ""
        flicker_values: List[float] = []
        if encode_clips and duration_sec > 0 and (stop_event is None or not stop_event.is_set()):
            clip_target_frames = max(2, min(int(round(clip_fps * duration_sec)), 90))
            if not clip_frames:
                clip_frames = _extract_clip_frames(
                    q.FFMPEG_EXE_PATH, input_path, clip_start, duration_sec, deint_filter, pre_clean_filter, ratio_filter, clip_target_frames
                )
            else:
                clip_frames_wf = _extract_clip_frames(
                    q.FFMPEG_EXE_PATH, input_path, clip_start, duration_sec, deint_filter, pre_clean_filter, ratio_filter, clip_target_frames
                )
                clip_frames = clip_frames_wf or clip_frames

            if clip_frames:
                sample_clip_path = os.path.join(output_dir, f"sample_{preset.id}.mkv")
                prev_up = None
                clip_t0 = time.perf_counter()
                clip_up_count = 0
                with tempfile.TemporaryDirectory(prefix=f"qs-clip-{preset.id}-") as clip_dir:
                    frame_list_path = os.path.join(clip_dir, "frames.txt")
                    with open(frame_list_path, "w", encoding="utf-8") as fl:
                        for c_idx, c_bgr in enumerate(clip_frames):
                            if stop_event is not None and stop_event.is_set():
                                break
                            c_up = engine.AI_orchestration(c_bgr)
                            if c_up.shape[1] != target_w or c_up.shape[0] != target_h:
                                c_up = cv2.resize(c_up, (target_w, target_h), interpolation=cv2.INTER_LANCZOS4)
                            if prev_up is not None:
                                fm = compute_restoration_metrics(c_bgr, c_up, prev_up)
                                flicker_values.append(fm.get("temporal_flicker", 0.0))
                            prev_up = c_up
                            fp = os.path.join(clip_dir, f"f_{c_idx:04d}.png")
                            cv2.imwrite(fp, c_up, [cv2.IMWRITE_PNG_COMPRESSION, 1])
                            safe_fp = os.path.abspath(fp).replace("\\", "/").replace("'", "'\\''")
                            fl.write(f"file '{safe_fp}'\n")
                            clip_up_count += 1
                    clip_elapsed = time.perf_counter() - clip_t0
                    if clip_up_count > 1:
                        avg_ms = (clip_elapsed / clip_up_count) * 1000.0
                        fps_est = 1000.0 / avg_ms if avg_ms > 0 else fps_est
                        est_min_24m = (est_frames_24m / fps_est) / 60.0 if fps_est > 0 else est_min_24m
                    if clip_up_count > 0:
                        _encode_sample_clip(
                            q.FFMPEG_EXE_PATH,
                            frame_list_path,
                            input_path,
                            clip_start,
                            clip_fps,
                            target_w,
                            target_h,
                            sample_clip_path,
                            preset.color_bt709,
                            preset.audio_mode,
                        )

        agg_metrics: Dict[str, float] = {}
        for key in ("edge_sharpness", "flat_noise_std", "halo_ringing", "color_drift"):
            vals = [m[key] for m in per_frame_metrics if key in m]
            agg_metrics[key] = round(float(np.mean(vals)), 4) if vals else 0.0
        agg_metrics["temporal_flicker"] = round(float(np.mean(flicker_values)), 4) if flicker_values else 0.0

        score = round(_score_workflow_result(agg_metrics), 4)
        grid_labels[preset.id] = f"{fps_est:.2f} fps | {est_min_24m:.0f}m/ep | score {score:.2f}"
        results.append({
            "workflow_id": preset.id,
            "label": preset.label,
            "chain": chain,
            "stages": list(stages),
            "pre_clean": preset.pre_clean,
            "deinterlace": effective_deint,
            "fps": round(fps_est, 3),
            "ms_per_frame": round(avg_ms, 2),
            "estimated_minutes_per_24min_episode": round(est_min_24m, 2),
            "metrics": agg_metrics,
            "score": score,
            "sample_clip": sample_clip_path,
        })

    comparison_images: List[str] = []
    for idx, (_ts, src_bgr) in enumerate(original_frames):
        if not outputs_by_frame[idx]:
            continue
        overview, zoom = build_comparison_grid(src_bgr, outputs_by_frame[idx], (target_w, target_h), grid_labels)
        zoom_path = os.path.join(output_dir, f"comparison_zoom_{idx + 1:02d}.png")
        overview_path = os.path.join(output_dir, f"comparison_overview_{idx + 1:02d}.png")
        _write_png_atomic(zoom_path, zoom)
        _write_png_atomic(overview_path, overview)
        comparison_images.extend([zoom_path, overview_path])

    recommended = max(results, key=lambda r: r["score"])["workflow_id"] if results else ""
    fastest = max(results, key=lambda r: r["fps"])["workflow_id"] if results else ""

    report: Dict[str, Any] = {
        "probe": probe,
        "output_dir": os.path.abspath(output_dir),
        "recommended_workflow": recommended,
        "fastest_workflow": fastest,
        "results": results,
        "comparison_images": comparison_images,
    }

    json_path = os.path.join(output_dir, "test_report.json")
    md_path = os.path.join(output_dir, "test_report.md")
    with open(json_path, "w", encoding="utf-8") as jf:
        json.dump(report, jf, indent=2, ensure_ascii=False)
    with open(md_path, "w", encoding="utf-8") as mf:
        mf.write(_render_markdown_report(report))

    report["json_report"] = json_path
    report["markdown_report"] = md_path
    _emit(f"Test complete! Recommended: {recommended} | Fastest: {fastest}")
    return report


def _extract_clip_frames(
    ffmpeg_path: str,
    input_path: str,
    start_sec: float,
    duration_sec: float,
    deinterlace_filter: str,
    pre_clean_filter: str,
    ratio_filter: str,
    max_frames: int,
) -> List[np.ndarray]:
    filters = [f for f in (deinterlace_filter, pre_clean_filter, ratio_filter) if f]
    vf = ",".join(filters)
    frames: List[np.ndarray] = []
    with tempfile.TemporaryDirectory(prefix="qs-clipsrc-") as tmpdir:
        pattern = os.path.join(tmpdir, "src_%04d.png")
        cmd = [ffmpeg_path, "-y", "-nostdin", "-loglevel", "error"]
        if start_sec > 0:
            cmd.extend(["-ss", f"{start_sec:.3f}"])
        cmd.extend(["-i", input_path, "-t", f"{duration_sec:.3f}"])
        if vf:
            cmd.extend(["-vf", vf])
        cmd.extend(["-frames:v", str(max_frames), "-an", pattern])
        proc = _run_subprocess(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=90,
            startupinfo=_get_hidden_startupinfo(),
            check=False,
        )
        if proc.returncode != 0:
            return []
        for name in sorted(os.listdir(tmpdir)):
            if name.endswith(".png"):
                img = cv2.imread(os.path.join(tmpdir, name), cv2.IMREAD_COLOR)
                if img is not None:
                    frames.append(img)
    return frames


def _encode_sample_clip(
    ffmpeg_path: str,
    frame_list_path: str,
    source_video_path: str,
    start_sec: float,
    fps: float,
    target_w: int,
    target_h: int,
    output_path: str,
    color_bt709: bool,
    audio_mode: str,
) -> None:
    even_w, even_h = target_w & ~1, target_h & ~1
    if color_bt709:
        vf = f"scale={even_w}:{even_h}:flags=lanczos:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p"
    else:
        vf = f"scale={even_w}:{even_h}:flags=lanczos,format=yuv420p"
    audio_args = ["-c:a", "aac", "-b:a", "192k", "-ac", "2"] if audio_mode == "aac_192k" else ["-c:a", "copy"]
    if audio_mode == "left_mono":
        audio_args = ["-af", "pan=stereo|c0=c0|c1=c0", "-c:a", "aac", "-b:a", "192k"]
    elif audio_mode == "right_mono":
        audio_args = ["-af", "pan=stereo|c0=c1|c1=c1", "-c:a", "aac", "-b:a", "192k"]
    cmd = [
        ffmpeg_path, "-y", "-nostdin", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-r", f"{fps:.6f}", "-i", frame_list_path,
    ]
    if start_sec > 0:
        cmd.extend(["-ss", f"{start_sec:.3f}"])
    cmd.extend([
        "-i", source_video_path,
        "-map", "0:v:0", "-map", "1:a?",
        "-c:v", "libx264", "-crf", "18", "-preset", "fast",
        "-vf", vf,
        *audio_args,
        "-shortest",
    ])
    if color_bt709:
        cmd.extend(["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"])
    cmd.append(output_path)
    proc = _run_subprocess(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=120,
        startupinfo=_get_hidden_startupinfo(),
        check=False,
    )
    if proc.returncode != 0 and audio_mode == "copy":
        # Retry with AAC fallback if source audio codec is incompatible with container.
        cmd_aac = [a if a != "copy" else "aac" for a in cmd]
        _run_subprocess(cmd_aac, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120, startupinfo=_get_hidden_startupinfo(), check=False)
