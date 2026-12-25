#!/usr/bin/env python3
"""Download and optionally verify specialized anime restoration ONNX models.

Usage:
    python tools/download_anime_models.py [--verify] [--force] [--models-dir AI-onnx] [--only id1,id2]
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Dict, List, Tuple

ANIME_MODELS: List[Dict[str, object]] = [
    {
        "id": "BroadcastToStudiox1",
        "filename": "BroadcastToStudiox1_fp16.onnx",
        "scale": 1,
        "arch": "Compact",
        "min_bytes": 500_000,
        "description": "1x broadcast/MPEG compression & halo cleanup",
        "url": "https://github.com/Kim2091/Kim2091-Models/releases/download/1x-BroadcastToStudio_Compact/1x-BroadcastToStudio_Compact-fp16.onnx",
    },
    {
        "id": "AniSD_DB_SPANx1",
        "filename": "AniSD_DB_SPANx1_fp32.onnx",
        "scale": 1,
        "arch": "SPAN",
        "min_bytes": 1_000_000,
        "description": "1x AniSD DVD MPEG-2 deblock & deband",
        "url": "https://github.com/Sirosky/Upscale-Hub/releases/download/AniSD/1x_AniSD_DB_i2_SPAN_85K_fp32.onnx",
    },
    {
        "id": "AniSD_AC_SPANx2",
        "filename": "AniSD_AC_SPANx2_fp32.onnx",
        "scale": 2,
        "arch": "SPAN",
        "min_bytes": 1_000_000,
        "description": "2x AniSD Analog/Composite DVD (deblock, chroma bleed, dot-crawl, cel-faithful)",
        "url": "https://github.com/Sirosky/Upscale-Hub/releases/download/AniSD/2x_AniSD_AC_G6i2b_SPAN_190K_fp32.onnx",
    },
    {
        "id": "AniSD_DC_SPANx2",
        "filename": "AniSD_DC_SPANx2_fp32.onnx",
        "scale": 2,
        "arch": "SPAN",
        "min_bytes": 1_000_000,
        "description": "2x AniSD heavy de-compression DVD",
        "url": "https://github.com/Sirosky/Upscale-Hub/releases/download/AniSD/2x_AniSD_DC_SPAN_92500_fp32.onnx",
    },
    {
        "id": "AniSD_SPANx2",
        "filename": "AniSD_SPANx2_fp32.onnx",
        "scale": 2,
        "arch": "SPAN",
        "min_bytes": 1_000_000,
        "description": "2x AniSD faithful baseline SD->HD",
        "url": "https://github.com/Sirosky/Upscale-Hub/releases/download/AniSD/2x_AniSD_G6i1_SPAN_215K_fp32.onnx",
    },
    {
        "id": "AniSD_AC_RPLKSRx2",
        "filename": "AniSD_AC_RPLKSRx2_fp32.onnx",
        "scale": 2,
        "arch": "RealPLKSR",
        "min_bytes": 20_000_000,
        "description": "2x AniSD Analog/Composite RealPLKSR large-kernel deep restoration",
        "url": "https://github.com/Sirosky/Upscale-Hub/releases/download/AniSD-RealPLKSR/2x_AniSD_AC_RealPLKSR_127500_fp32_FO_dynamic.onnx",
    },
    {
        "id": "Fallin_CUGAN_Softx2",
        "filename": "Fallin_CUGAN_Softx2_fp16.onnx",
        "scale": 2,
        "arch": "Real-CUGAN",
        "min_bytes": 1_500_000,
        "description": "2x Real-CUGAN Soft fine-tune for clean 2D line art",
        "url": "https://github.com/renarchi/Re-SISR/releases/download/Fallin/2x_Fallin_soft_renarchi_fp16.onnx",
    },
    {
        "id": "Ani4Kv2_Compactx2",
        "filename": "Ani4Kv2_Compactx2_fp32.onnx",
        "scale": 2,
        "arch": "Compact",
        "min_bytes": 1_500_000,
        "description": "2x Ani4K v2 Compact faithful HD->4K finisher",
        "url": "https://github.com/Sirosky/Upscale-Hub/releases/download/Ani4K-v2/2x_Ani4Kv2_G6i2_Compact_107500_fp32.onnx",
    },
    {
        "id": "RealESRGAN_Anime6Bx4",
        "filename": "RealESRGAN_Anime6Bx4_fp32.onnx",
        "scale": 4,
        "arch": "RRDB-6B",
        "min_bytes": 10_000_000,
        "description": "4x RealESRGAN_x4plus_anime_6B rich painted-background restoration",
        "url": "https://huggingface.co/deepghs/imgutils-models/resolve/main/real_esrgan/RealESRGAN_x4plus_anime_6B.onnx",
    },
]


def _default_models_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "AI-onnx"


def _download_atomic(url: str, dest: Path, min_bytes: int, timeout: int = 120) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "QualityScaler-ModelDownloader/1.0"})
    fd, tmp_name = tempfile.mkstemp(prefix=".download-", suffix=".tmp", dir=str(dest.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    downloaded = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, tmp_path.open("wb") as out:
            total = int(resp.headers.get("Content-Length") or 0)
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                downloaded += len(chunk)
        if downloaded < min_bytes:
            raise RuntimeError(
                f"Downloaded file too small ({downloaded} bytes < minimum {min_bytes} bytes)"
            )
        if total > 0 and downloaded != total:
            raise RuntimeError(f"Incomplete download ({downloaded} != {total} bytes)")
        os.replace(tmp_path, dest)
        return downloaded
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def _infer_expected_scale(filename: str) -> int:
    name = filename.lower()
    for token, scale in (("x4", 4), ("4x", 4), ("x3", 3), ("3x", 3), ("x2", 2), ("2x", 2), ("x1", 1), ("1x", 1)):
        if token in name:
            return scale
    return 1


def verify_onnx_model(model_path: Path, expected_scale: int | None = None) -> Tuple[bool, str]:
    import numpy as np
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    opts.intra_op_num_threads = 1
    session = ort.InferenceSession(str(model_path), sess_options=opts, providers=["CPUExecutionProvider"])
    inp = session.get_inputs()[0]
    in_type = inp.type or "tensor(float)"
    dtype = np.float16 if "float16" in in_type else np.float32
    dummy = np.full((1, 3, 64, 64), 0.5, dtype=dtype)
    out = session.run(None, {inp.name: dummy})[0]
    if out.ndim != 4 or out.shape[0] != 1 or out.shape[1] != 3:
        return False, f"unexpected output shape {out.shape}"
    out_h, out_w = out.shape[2], out.shape[3]
    scale = expected_scale if expected_scale is not None else _infer_expected_scale(model_path.name)
    if out_h != 64 * scale or out_w != 64 * scale:
        return False, f"expected {(64 * scale, 64 * scale)}, got {(out_h, out_w)}"
    if not np.isfinite(out).all():
        return False, "output contains NaN/Inf"
    return True, f"in={in_type} out={out.shape} ({out.dtype})"


def download_models(
    models_dir: Path,
    only: set[str] | None = None,
    force: bool = False,
    verify: bool = False,
) -> int:
    models_dir.mkdir(parents=True, exist_ok=True)
    selected = [m for m in ANIME_MODELS if only is None or m["id"] in only]
    if only is not None and len(selected) != len(only):
        known = {str(m["id"]) for m in ANIME_MODELS}
        unknown = sorted(only - known)
        print(f"ERROR: Unknown model id(s): {', '.join(unknown)}", file=sys.stderr)
        return 2

    failures = 0
    for spec in selected:
        model_id = str(spec["id"])
        filename = str(spec["filename"])
        url = str(spec["url"])
        min_bytes = int(spec["min_bytes"])
        dest = models_dir / filename

        if dest.exists() and not force and dest.stat().st_size >= min_bytes:
            print(f"[SKIP] {model_id:22s} already exists ({dest.stat().st_size / 1048576:.2f} MB)")
        else:
            print(f"[GET ] {model_id:22s} -> {filename} ...", flush=True)
            try:
                size = _download_atomic(url, dest, min_bytes)
                print(f"[OK  ] {model_id:22s} saved ({size / 1048576:.2f} MB)", flush=True)
            except Exception as exc:
                print(f"[FAIL] {model_id:22s} download error: {exc}", file=sys.stderr, flush=True)
                failures += 1
                continue

    if verify:
        all_files = sorted(models_dir.glob("*.onnx"))
        if not all_files:
            print(f"ERROR: No .onnx files found in {models_dir}", file=sys.stderr)
            return 1
        print(f"\nVerifying {len(all_files)} ONNX model(s) in {models_dir} ...", flush=True)
        known_scales = {str(m["filename"]): int(m["scale"]) for m in ANIME_MODELS}
        for model_path in all_files:
            try:
                expected = known_scales.get(model_path.name)
                ok, detail = verify_onnx_model(model_path, expected_scale=expected)
                status = "PASS" if ok else "FAIL"
                print(f"[{status}] {model_path.name:34s} {detail}", flush=True)
                if not ok:
                    failures += 1
            except Exception as exc:
                print(f"[FAIL] {model_path.name:34s} {exc}", file=sys.stderr, flush=True)
                failures += 1

    return 0 if failures == 0 else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download specialized anime restoration ONNX models.")
    parser.add_argument("--models-dir", type=Path, default=_default_models_dir(), help="Target AI-onnx directory.")
    parser.add_argument("--only", type=str, default=None, help="Comma-separated model IDs to download.")
    parser.add_argument("--force", action="store_true", help="Re-download even if files already exist.")
    parser.add_argument("--verify", action="store_true", help="Run ORT CPU dummy-tensor inference on all models.")
    args = parser.parse_args(argv)
    only = {part.strip() for part in args.only.split(",") if part.strip()} if args.only else None
    return download_models(args.models_dir, only=only, force=args.force, verify=args.verify)


if __name__ == "__main__":
    raise SystemExit(main())
