#!/usr/bin/env python3
"""Headless CLI for QualityScaler (works on both Windows and Linux GPU VPS).

Examples:
    python qs_cli.py list-models --json
    python qs_cli.py list-workflows --json
    python qs_cli.py download-models --verify
    python qs_cli.py probe episode01.mkv --json
    python qs_cli.py test episode01.mkv --output ./wf_test --workflows cel_anime_4k,anime_dvd_fast_4k --json
    python qs_cli.py run episode01.mkv --output ./out --workflow cel_anime_4k --codec hevc_nvenc --pipeline in_memory
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
from dataclasses import replace as dataclass_replace
from pathlib import Path
from typing import Any, List, Optional

import quality_scaler_workflows as wf
from tools import download_anime_models


def _load_qs():
    import QualityScaler as q
    return q


_JSON_STDOUT = None


def _print_json(data: Any) -> None:
    stream = _JSON_STDOUT if _JSON_STDOUT is not None else sys.stdout
    stream.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    stream.flush()


def _cmd_list_models(args: argparse.Namespace) -> int:
    q = _load_qs()
    discovered = wf.discover_onnx_models(q.AI_ONNX_DIR)
    rows = []
    for model_id in sorted(discovered.keys()):
        spec = discovered[model_id]
        rows.append({
            "id": spec.id,
            "filename": spec.filename,
            "scale": spec.scale,
            "arch": spec.arch,
            "precision": spec.precision,
            "vram_usage": spec.vram_usage,
            "group": spec.group,
            "builtin": spec.builtin,
            "description": spec.description,
        })
    if args.json:
        _print_json({"models_dir": q.AI_ONNX_DIR, "count": len(rows), "models": rows})
        return 0
    print(f"Models directory: {q.AI_ONNX_DIR} ({len(rows)} installed)")
    for row in rows:
        print(f"  {row['id']:24s} x{row['scale']}  [{row['arch']:16s} {row['precision']:4s}]  {row['description']}")
    return 0


def _cmd_list_workflows(args: argparse.Namespace) -> int:
    q = _load_qs()
    discovered = wf.discover_onnx_models(q.AI_ONNX_DIR)
    avail = set(discovered.keys())
    rows = []
    for preset in wf.WORKFLOW_PRESETS:
        all_installed = bool(preset.stages) and all(s in avail for s in preset.stages)
        resolved = list(wf.resolve_preset_stages(preset, discovered)) if preset.stages else []
        rows.append({
            "id": preset.id,
            "label": preset.label,
            "description": preset.description,
            "stages": list(preset.stages),
            "resolved_stages": resolved,
            "scale_factor": wf.chain_upscale_factor(wf.format_model_chain(resolved), discovered) if resolved else 1,
            "all_models_installed": True if preset.id == "custom" else all_installed,
            "pre_clean": preset.pre_clean,
            "deinterlace": preset.deinterlace,
            "input_scale_percent": preset.input_scale_percent,
            "target_resolution": preset.target_resolution,
            "target_ratio": preset.target_ratio,
            "preserve_sar_pixels": preset.preserve_sar_pixels,
            "encode_quality": preset.encode_quality,
            "audio_mode": preset.audio_mode,
            "color_bt709": preset.color_bt709,
        })
    if args.json:
        _print_json({"workflows": rows})
        return 0
    for row in rows:
        status = "READY" if row["all_models_installed"] else "FALLBACK"
        chain = " -> ".join(row["stages"]) if row["stages"] else "(manual)"
        print(f"  {row['id']:22s} [{status:8s}] x{row['scale_factor']:<2d}  {row['label']:22s}  {chain}")
    return 0


def _cmd_download_models(args: argparse.Namespace) -> int:
    q = _load_qs()
    only = {p.strip() for p in args.only.split(",") if p.strip()} if args.only else None
    models_dir = Path(args.models_dir) if args.models_dir else Path(q.AI_ONNX_DIR)
    return download_anime_models.download_models(
        models_dir=models_dir,
        only=only,
        force=args.force,
        verify=args.verify,
    )


def _cmd_probe(args: argparse.Namespace) -> int:
    q = _load_qs()
    if not os.path.isfile(args.input):
        print(f"ERROR: Input file not found: {args.input}", file=sys.stderr)
        return 2
    result = wf.probe_media_deep(
        args.input,
        ffmpeg_path=q.FFMPEG_EXE_PATH,
        ffprobe_path=q.FFPROBE_EXE_PATH,
        check_telecine=not args.no_telecine,
        check_audio=not args.no_audio,
    )
    if args.json:
        _print_json(result)
        return 0
    print(f"File: {result['file_path']}")
    print(f"Resolution: {result['width']}x{result['height']} (SAR {result['sar']}, DAR {result['dar']}, ratio {result['target_ratio']})")
    print(f"SAR-preserved AI input: {result['sar_preserved_size'][0]}x{result['sar_preserved_size'][1]} -> 4K target: {result['target_4k_size'][0]}x{result['target_4k_size'][1]}")
    print(f"Video: {result['video_codec']} @ {result['bit_rate_kbps']} kbps | {result['fps']:.3f} fps | {result['duration_sec']:.1f}s (~{result['estimated_frames']} frames)")
    print(f"Field order: {result['field_order']} | Recommended deinterlace: {result['recommended_deinterlace']}")
    print(f"Audio streams: {len(result['audio_streams'])} | Dual-mono likely: {result['audio_analysis'].get('dual_mono_likely', False)} | Recommended audio: {result['recommended_audio']}")
    print(f"Recommended test workflows: {', '.join(result['recommended_workflows'])}")
    return 0


def _cmd_test(args: argparse.Namespace) -> int:
    q = _load_qs()
    if not os.path.isfile(args.input):
        print(f"ERROR: Input file not found: {args.input}", file=sys.stderr)
        return 2
    workflow_ids = [w.strip() for w in args.workflows.split(",") if w.strip()] if args.workflows else None
    start_val: str | float = args.start
    if start_val.lower() != "auto":
        start_val = float(start_val)
    gpu_id = str(args.gpu) if args.gpu is not None else None
    if gpu_id is None:
        q.GPU.detect()
        gpu_id = q.GPU.device_id_for(q.GPU.default())

    report = wf.run_workflow_comparison_test(
        input_path=args.input,
        output_dir=args.output,
        workflow_ids=workflow_ids,
        start_sec=start_val,
        duration_sec=args.duration,
        encode_clips=not args.no_clips,
        gpu_device_id=gpu_id,
        vram_gb=args.vram,
        deinterlace_override=args.deinterlace,
        progress_cb=(lambda msg: print(f"[TEST] {msg}", file=sys.stderr if args.json else sys.stdout, flush=True)),
    )
    if args.json:
        _print_json(report)
    else:
        print(f"\nReport written to:\n  JSON: {report['json_report']}\n  MD:   {report['markdown_report']}")
        print(f"Recommended workflow: {report['recommended_workflow']} | Fastest: {report['fastest_workflow']}")
    return 0


def _expand_inputs(q, raw_inputs: List[str]) -> tuple[List[str], Optional[str]]:
    files: List[str] = []
    source_root: Optional[str] = None
    for item in raw_inputs:
        abs_item = os.path.abspath(item)
        if os.path.isdir(abs_item):
            if source_root is None and len(raw_inputs) == 1:
                source_root = abs_item
            files.extend(q.discover_supported_files(abs_item))
        elif os.path.isfile(abs_item):
            files.append(abs_item)
        else:
            raise FileNotFoundError(f"Input path not found: {item}")
    return list(dict.fromkeys(files)), source_root


def _cmd_run(args: argparse.Namespace) -> int:
    q = _load_qs()
    q.GPU.detect()

    files, source_root = _expand_inputs(q, args.inputs)
    if not files:
        print("ERROR: No supported input files found.", file=sys.stderr)
        return 2

    discovered = wf.discover_onnx_models(q.AI_ONNX_DIR)
    preset = wf.get_workflow_preset(args.workflow or "custom")

    if args.model:
        model_chain = args.model
        if args.stage2 and args.stage2.upper() != "OFF":
            model_chain = wf.format_model_chain([args.model, args.stage2])
    elif preset.id != "custom":
        stages = wf.resolve_preset_stages(preset, discovered)
        model_chain = wf.format_model_chain(stages)
    else:
        stages = [args.stage2] if args.stage2 and args.stage2.upper() != "OFF" else []
        model_chain = wf.format_model_chain(["RealESR_Ax4", *stages])

    stage_list = wf.parse_model_chain(model_chain)
    first_stage = stage_list[0] if stage_list else "RealESR_Ax4"
    vram_mult = discovered[first_stage].vram_usage if first_stage in discovered else q.VRAM_model_usage.get(first_stage, 1.5)
    tiles_resolution = max(256, int(vram_mult * max(1, args.vram) * 100))

    input_scale = (args.input_scale if args.input_scale is not None else preset.input_scale_percent) / 100.0
    output_scale = (args.output_scale if args.output_scale is not None else 100) / 100.0
    deinterlace = args.deinterlace if args.deinterlace is not None else preset.deinterlace
    pre_clean = args.pre_clean if args.pre_clean is not None else preset.pre_clean
    target_res = args.target_res if args.target_res is not None else preset.target_resolution
    target_ratio = args.target_ratio if args.target_ratio is not None else preset.target_ratio
    preserve_sar = True if args.preserve_sar else (False if args.no_preserve_sar else preset.preserve_sar_pixels)
    sharpen_label = args.sharpen if args.sharpen is not None else preset.sharpening
    sharpen_amount = {"OFF": 0.0, "Low": 0.3, "High": 0.5}.get(sharpen_label, 0.0)
    encode_quality = args.quality if args.quality is not None else preset.encode_quality
    audio_mode = args.audio if args.audio is not None else preset.audio_mode
    color_bt709 = True if args.color_bt709 else (False if args.no_color_bt709 else preset.color_bt709)
    keep_frames = True if args.keep_frames else (False if args.no_keep_frames else preset.keep_frames)
    keep_subtitles = False if args.no_subtitles else True
    video_pipeline = "In-memory" if args.pipeline == "in_memory" else "On disk"

    codec = args.codec
    if codec is None:
        gpu_obj = q.GPU.detected[0] if q.GPU.detected else None
        if gpu_obj is not None and gpu_obj.vendor_id == q.GPU.VENDOR_NVIDIA and "hevc_nvenc" in q.video_codec_list:
            codec = "hevc_nvenc"
        elif "x265" in q.video_codec_list:
            codec = "x265"
        else:
            codec = q.video_codec_list[0]

    encoding = q.encoding_settings_for_preset(
        encoder_name=codec,
        encode_quality=encode_quality,
        audio_mode=audio_mode,
        color_bt709=color_bt709,
        keep_subtitles=keep_subtitles,
    )
    if args.crf is not None:
        profile = q.encoder_profile(encoding.encoder)
        mode = profile.quality_mode if profile.quality_mode in profile.quality_modes else "CRF"
        encoding = dataclass_replace(encoding, quality_mode=mode, quality_value=int(args.crf))
    if args.preset is not None:
        encoding = dataclass_replace(encoding, preset=args.preset)

    gpu_device_id = str(args.gpu) if args.gpu is not None else q.GPU.device_id_for(q.GPU.default())
    use_nvidia_deint = (
        q.CUDA_DEINTERLACE_SUPPORTED
        and any(g.device_id == int(gpu_device_id) and g.vendor_id == q.GPU.VENDOR_NVIDIA for g in q.GPU.detected)
    ) if gpu_device_id.isdigit() else False

    os.makedirs(args.output, exist_ok=True)
    log_stream = sys.stderr if args.json else sys.stdout
    print(
        f"[CLI] Running workflow={preset.id} model_chain={model_chain} pipeline={video_pipeline} "
        f"files={len(files)} codec={encoding.encoder} quality={encoding.quality_mode}:{encoding.quality_value} "
        f"audio={encoding.audio_codec}({encoding.audio_channels})",
        file=log_stream,
        flush=True,
    )

    manager = q.multiprocessing_Manager()
    status_q = manager.Queue()
    frame_q = manager.Queue(maxsize=64)
    stop_event = manager.Event()
    log_q = manager.Queue(maxsize=q.LOG_QUEUE_MAXSIZE)

    errors: List[str] = []
    completed_files: List[str] = []
    final_status = ""

    proc = q.multiprocessing_Process(
        target=q.upscale_orchestrator,
        args=(
            status_q,
            frame_q,
            stop_event,
            log_q,
            files,
            source_root,
            os.path.abspath(args.output),
            model_chain,
            max(1, args.threads),
            input_scale,
            output_scale,
            gpu_device_id,
            use_nvidia_deint,
            tiles_resolution,
            sharpen_amount,
            keep_frames,
            deinterlace,
            target_res,
            target_ratio,
            args.image_ext,
            args.ext,
            encoding,
            max(1, args.concurrent),
            preset.id,
            args.stage2 or "OFF",
            pre_clean,
            video_pipeline,
            preserve_sar,
            max(1, args.vram),
        ),
    )
    proc.start()

    while proc.is_alive() or not status_q.empty():
        try:
            msg = status_q.get(timeout=0.5)
        except Exception:
            continue
        if isinstance(msg, dict):
            completed_files.append(msg.get("path", ""))
            continue
        text = str(msg)
        print(f"[STATUS] {text}", file=log_stream, flush=True)
        if text == q.COMPLETED_STATUS:
            final_status = text
            break
        if text.startswith(q.ERROR_STATUS):
            errors.append(text)
        final_status = text

    proc.join(timeout=60)
    ok = (proc.exitcode == 0 and final_status == q.COMPLETED_STATUS and not errors)

    summary = {
        "ok": ok,
        "status": final_status,
        "exitcode": proc.exitcode,
        "workflow": preset.id,
        "model_chain": model_chain,
        "pipeline": video_pipeline,
        "output_dir": os.path.abspath(args.output),
        "input_count": len(files),
        "completed_videos": completed_files,
        "errors": errors,
    }
    if args.json:
        _print_json(summary)
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="qs_cli.py", description="QualityScaler headless CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_models = sub.add_parser("list-models", help="List installed ONNX models")
    p_models.add_argument("--json", action="store_true")
    p_models.set_defaults(func=_cmd_list_models)

    p_wf = sub.add_parser("list-workflows", help="List workflow presets")
    p_wf.add_argument("--json", action="store_true")
    p_wf.set_defaults(func=_cmd_list_workflows)

    p_dl = sub.add_parser("download-models", help="Download specialized anime restoration ONNX models")
    p_dl.add_argument("--models-dir", default=None)
    p_dl.add_argument("--only", default=None)
    p_dl.add_argument("--force", action="store_true")
    p_dl.add_argument("--verify", action="store_true")
    p_dl.set_defaults(func=_cmd_download_models)

    p_probe = sub.add_parser("probe", help="Deep-probe a video for telecine, SAR/DAR, and dual-mono audio")
    p_probe.add_argument("input")
    p_probe.add_argument("--no-telecine", action="store_true")
    p_probe.add_argument("--no-audio", action="store_true")
    p_probe.add_argument("--json", action="store_true")
    p_probe.set_defaults(func=_cmd_probe)

    p_test = sub.add_parser("test", help="Benchmark candidate workflows and emit 1:1 visual grids + JSON/MD report")
    p_test.add_argument("input")
    p_test.add_argument("--output", required=True)
    p_test.add_argument("--workflows", default=None, help="Comma-separated workflow IDs")
    p_test.add_argument("--start", default="auto", help="'auto' or timestamp in seconds")
    p_test.add_argument("--duration", type=float, default=3.0, help="Sample clip duration in seconds")
    p_test.add_argument("--no-clips", action="store_true", help="Skip encoding sample MKV clips")
    p_test.add_argument("--deinterlace", default=None, help="Override detected deinterlace mode")
    p_test.add_argument("--gpu", default=None)
    p_test.add_argument("--vram", type=int, default=6)
    p_test.add_argument("--json", action="store_true")
    p_test.set_defaults(func=_cmd_test)

    p_run = sub.add_parser("run", help="Run batch image/video restoration headlessly")
    p_run.add_argument("inputs", nargs="+")
    p_run.add_argument("--output", required=True)
    p_run.add_argument("--workflow", default="custom")
    p_run.add_argument("--model", default=None, help="Single model ID or '+'-joined multi-stage chain")
    p_run.add_argument("--stage2", default=None)
    p_run.add_argument("--pipeline", default="on_disk", choices=["on_disk", "in_memory"])
    p_run.add_argument("--deinterlace", default=None, choices=["Auto", "OFF", "IVTC", "Yadif", "Bwdif", "W3fdif", "ESTdif"])
    p_run.add_argument("--pre-clean", default=None, choices=wf.PRE_CLEAN_OPTIONS)
    p_run.add_argument("--input-scale", type=int, default=None)
    p_run.add_argument("--output-scale", type=int, default=None)
    p_run.add_argument("--target-res", default=None, choices=["OFF", "720p", "1080p", "2K", "4K"])
    p_run.add_argument("--target-ratio", default=None, choices=["Auto", "Original", "1:1", "4:3", "16:9", "21:9"])
    p_run.add_argument("--preserve-sar", action="store_true")
    p_run.add_argument("--no-preserve-sar", action="store_true")
    p_run.add_argument("--sharpen", default=None, choices=["OFF", "Low", "High"])
    p_run.add_argument("--codec", default=None)
    p_run.add_argument("--quality", default=None, choices=wf.ENCODE_QUALITY_OPTIONS)
    p_run.add_argument("--crf", type=int, default=None, help="Override CRF/CQ/QP/ICQ value")
    p_run.add_argument("--preset", default=None, help="Override encoder preset")
    p_run.add_argument("--audio", default=None, choices=wf.AUDIO_MODE_OPTIONS)
    p_run.add_argument("--keep-subtitles", action="store_true", default=True)
    p_run.add_argument("--no-subtitles", action="store_true")
    p_run.add_argument("--color-bt709", action="store_true")
    p_run.add_argument("--no-color-bt709", action="store_true")
    p_run.add_argument("--ext", default=".mkv", choices=[".mp4", ".mkv", ".avi", ".mov"])
    p_run.add_argument("--image-ext", default=".png", choices=[".png", ".jpg", ".bmp", ".tiff"])
    p_run.add_argument("--threads", type=int, default=1)
    p_run.add_argument("--concurrent", type=int, default=1)
    p_run.add_argument("--gpu", default=None)
    p_run.add_argument("--vram", type=int, default=6)
    p_run.add_argument("--keep-frames", action="store_true")
    p_run.add_argument("--no-keep-frames", action="store_true")
    p_run.add_argument("--json", action="store_true")
    p_run.set_defaults(func=_cmd_run)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    from multiprocessing import freeze_support, set_start_method

    freeze_support()
    if sys.platform != "win32":
        try:
            set_start_method("spawn", force=True)
        except RuntimeError:
            pass
    parser = build_parser()
    global _JSON_STDOUT
    args = parser.parse_args(argv)
    if getattr(args, "json", False):
        _JSON_STDOUT = sys.stdout
        prev_env = os.environ.get("QS_JSON_MODE")
        os.environ["QS_JSON_MODE"] = "1"
        try:
            with contextlib.redirect_stdout(sys.stderr):
                return int(args.func(args))
        finally:
            if prev_env is None:
                os.environ.pop("QS_JSON_MODE", None)
            else:
                os.environ["QS_JSON_MODE"] = prev_env
            _JSON_STDOUT = None
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
