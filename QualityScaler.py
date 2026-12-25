
# Standard library imports
import re
import sys
import shlex
from collections import deque
from dataclasses import dataclass, field
from time       import sleep
from webbrowser import open as open_browser

from shutil     import rmtree as remove_directory, disk_usage as shutil_disk_usage
from timeit     import default_timer as timer

from typing    import Any, Callable, ClassVar, Iterable, Iterator, Optional
from threading import Thread, Lock, Event
from queue     import Empty, Full, Queue
from itertools import chain, repeat
from quality_scaler_runtime import BackgroundJobs, FileLRU, WorkerProcess, atomic_destination, process_in_order
import quality_scaler_platform as platform_services
import quality_scaler_workflows as workflow_engine
from multiprocessing import (
    Process          as multiprocessing_Process,
    Queue            as multiprocessing_Queue,
    Event            as multiprocessing_Event,
    Pool             as multiprocessing_Pool,
    Manager          as multiprocessing_Manager,
    freeze_support   as multiprocessing_freeze_support,
    set_start_method as multiprocessing_set_start_method,
)

from json import (
    load  as json_load,
    dumps as json_dumps
)

from os import (
    sep      as os_separator,
    devnull  as os_devnull,
    environ  as os_environ,
    getpid   as os_getpid,
    makedirs as os_makedirs,
    listdir  as os_listdir,
    scandir  as os_scandir,
    walk     as os_walk,
    remove   as os_remove,
    replace  as os_replace,
    fdopen   as os_fdopen,
    open     as os_open,
    O_WRONLY as os_O_WRONLY,
    O_CREAT  as os_O_CREAT,
    O_TRUNC  as os_O_TRUNC
)

from os.path import (
    basename   as os_path_basename,
    dirname    as os_path_dirname,
    abspath    as os_path_abspath,
    join       as os_path_join,
    exists     as os_path_exists,
    splitext   as os_path_splitext,
    relpath    as os_path_relpath,
    getmtime   as os_path_getmtime
)

from subprocess import (
    Popen          as _stdlib_Popen,
    PIPE           as subprocess_PIPE,
    DEVNULL        as subprocess_DEVNULL,
    TimeoutExpired as subprocess_TimeoutExpired
)

def subprocess_Popen(*args, **kwargs):
    if "env" not in kwargs:
        clean_env = platform_services.host_subprocess_env()
        if clean_env is not None:
            kwargs["env"] = clean_env
    return _stdlib_Popen(*args, **kwargs)

if sys.platform == "win32":
    from subprocess import (
        STARTUPINFO          as subprocess_STARTUPINFO,
        STARTF_USESHOWWINDOW as subprocess_STARTF_USESHOWWINDOW,
    )
    from win32api import SetFileAttributes as win32_SetFileAttributes
    from win32con import (
        FILE_ATTRIBUTE_NOT_CONTENT_INDEXED as win32_FILE_ATTRIBUTE_NOT_CONTENT_INDEXED,
        FILE_ATTRIBUTE_SYSTEM              as win32_FILE_ATTRIBUTE_SYSTEM,
        FILE_ATTRIBUTE_HIDDEN              as win32_FILE_ATTRIBUTE_HIDDEN,
    )

# Third-party library imports
from natsort import natsorted
from psutil import (
    Process        as psutil_Process,
    NoSuchProcess  as psutil_NoSuchProcess,
    virtual_memory as psutil_virtual_memory,
)

# Expose CUDA libraries installed as pip wheels to ONNX Runtime before it loads
# its execution providers (no-op on Windows and when they are already findable).
platform_services.configure_cuda_environment()

try:
    from onnxruntime import (
        InferenceSession          as onnxruntime_InferenceSession,
        SessionOptions            as onnxruntime_SessionOptions,
        ExecutionMode             as onnxruntime_ExecutionMode,
        GraphOptimizationLevel    as onnxruntime_GraphOptimizationLevel,
        get_available_providers   as onnxruntime_get_available_providers,
        get_version_string        as onnxruntime_get_version_string
    )
except ImportError as import_error:
    raise SystemExit(
        "ONNX Runtime is not installed.\n"
        "  Windows: pip install -r requirements.txt\n"
        "  Linux:   pip install -r requirements-linux.txt  (GPU build, CUDA provider)\n"
        f"Original error: {import_error}"
    ) from import_error

from PIL.Image import (
    open      as pillow_image_open,
    fromarray as pillow_image_fromarray
)

from cv2 import (
    CAP_PROP_FPS,
    CAP_PROP_FRAME_COUNT,
    CAP_PROP_FRAME_HEIGHT,
    CAP_PROP_FRAME_WIDTH,
    COLOR_BGR2RGB,
    COLOR_RGB2BGR,
    COLOR_GRAY2RGB,
    COLOR_BGR2RGBA,
    COLOR_RGB2GRAY,
    IMREAD_UNCHANGED,
    IMWRITE_JPEG_QUALITY,
    IMWRITE_PNG_COMPRESSION,
    INTER_LINEAR,
    INTER_CUBIC,
    INTER_AREA,
    CV_8U,
    CV_16U,
    VideoCapture as opencv_VideoCapture,
    cvtColor     as opencv_cvtColor,
    imdecode     as opencv_imdecode,
    imencode     as opencv_imencode,
    resize       as opencv_resize,
    GaussianBlur as opencv_GaussianBlur,
    addWeighted  as opencv_addWeighted,
    setNumThreads as opencv_setNumThreads,
)

from numpy import (
    frombuffer        as numpy_frombuffer,
    concatenate       as numpy_concatenate,
    transpose         as numpy_transpose,
    ascontiguousarray as numpy_ascontiguousarray,
    expand_dims       as numpy_expand_dims,
    squeeze     as numpy_squeeze,
    clip        as numpy_clip,
    mean        as numpy_mean,
    repeat      as numpy_repeat,
    array_split as numpy_array_split,
    zeros       as numpy_zeros,
    ones        as numpy_ones,
    arange      as numpy_arange,
    maximum     as numpy_maximum,
    max         as numpy_max,
    ndarray     as numpy_ndarray,
    pad         as numpy_pad,
    float16,
    float32,
    uint8,
    uint16
)

# GUI imports (optional so headless Linux GPU VPS without python3-tk can run CLI)
try:
    from tkinter import StringVar
    from tkinter import DISABLED
    from customtkinter import (
        CTk,
        CTkFrame,
        CTkButton,
        CTkEntry,
        CTkFont,
        CTkImage,
        CTkLabel,
        CTkOptionMenu,
        CTkProgressBar,
        CTkScrollableFrame,
        CTkTextbox,
        CTkToplevel,
        CTkCanvas,
        filedialog,
        set_appearance_mode,
        set_default_color_theme,
        set_widget_scaling,
        set_window_scaling
    )
    GUI_AVAILABLE = True
except ImportError:
    GUI_AVAILABLE = False
    DISABLED = "disabled"

    class _HeadlessStub:
        def __init__(self, *args, **kwargs):
            pass

    StringVar = _HeadlessStub
    CTk = _HeadlessStub
    CTkFrame = _HeadlessStub
    CTkButton = _HeadlessStub
    CTkEntry = _HeadlessStub
    CTkFont = _HeadlessStub
    CTkImage = _HeadlessStub
    CTkLabel = _HeadlessStub
    CTkOptionMenu = _HeadlessStub
    CTkProgressBar = _HeadlessStub
    CTkScrollableFrame = _HeadlessStub
    CTkTextbox = _HeadlessStub
    CTkToplevel = _HeadlessStub
    CTkCanvas = _HeadlessStub
    filedialog = None

    def set_appearance_mode(*_args, **_kwargs): pass
    def set_default_color_theme(*_args, **_kwargs): pass
    def set_widget_scaling(*_args, **_kwargs): pass
    def set_window_scaling(*_args, **_kwargs): pass

if sys.stdout is None: sys.stdout = open(os_devnull, "w", encoding="utf-8", errors="replace")
else:                  sys.stdout.reconfigure(encoding="utf-8", errors="replace")

if sys.stderr is None: sys.stderr = open(os_devnull, "w", encoding="utf-8", errors="replace")
else:                  sys.stderr.reconfigure(encoding="utf-8", errors="replace")

if os_environ.get("QS_JSON_MODE") == "1":
    sys.stdout = sys.stderr

def find_by_relative_path(relative_path: str) -> str:
    if getattr(sys, "frozen", False):
        exe_dir = os_path_dirname(os_path_abspath(sys.executable))
        external_path = os_path_join(exe_dir, relative_path)
        if os_path_exists(external_path):
            return external_path
    base_path = getattr(sys, '_MEIPASS', os_path_dirname(os_path_abspath(__file__)))
    return os_path_join(base_path, relative_path)



app_name   = "QualityScaler"
version    = "2026.5"
githubme   = "https://github.com/Djdefrag/QualityScaler/releases"
telegramme = "https://linktr.ee/j3ngystudio"

app_name_color          = "#F274EE"
background_color        = "#000000"
widget_background_color = "#181818"
text_color              = "#C8C8C8"   # card value tone (was #B8B8B8)

# FileWidget card palette (loaded-files list)
CARD_BACKGROUND_COLOR   = "#1A1A1A"
CARD_BORDER_COLOR       = "#2B2B2B"
CARD_TITLE_COLOR        = "#ECECEC"
CARD_VALUE_COLOR        = "#C8C8C8"
CARD_MUTED_COLOR        = "#7E7E7E"
CARD_FAINT_COLOR        = "#6A6A6A"
CARD_ACCENT_COLOR       = "#5AA9FF"

# Resume badge (partially-processed videos)
RESUME_BADGE_COLOR      = "#16261C"
RESUME_ACCENT_COLOR     = "#4ADE80"
RESUME_BAR_DIM_COLOR    = "#1E4A33"   # dim green the bar fades in from while filling

# Status badge tint by processing state
MESSAGE_SUCCESS_COLOR   = "#4ADE80"   # completed
MESSAGE_WARNING_COLOR   = "#F0B85A"   # stopped
MESSAGE_ERROR_COLOR     = "#FF5C5C"   # error

# Shared UI style (option widgets), aligned with the file cards
UI_ACCENT_COLOR  = CARD_ACCENT_COLOR     # soft blue instead of the harsh #0096FF
UI_BORDER_COLOR  = CARD_BORDER_COLOR     # subtle border instead of #404040
UI_CORNER_RADIUS = 6                     # rounded corners like the cards


AI_ONNX_DIR       = find_by_relative_path("AI-onnx")
DISCOVERED_MODELS = workflow_engine.discover_onnx_models(AI_ONNX_DIR)

VRAM_model_usage = dict(workflow_engine.ORIGINAL_VRAM_MODEL_USAGE)
for _model_id, _model_spec in DISCOVERED_MODELS.items():
    VRAM_model_usage.setdefault(_model_id, _model_spec.vram_usage)

TINYSR_MODEL_NAME              = "TinySRx4"
TINYSR_MODEL_SCALE             = 4
TINYSR_LATENT_SCALING_FACTOR   = 1.0
TINYSR_INPUT_TILE_LIMIT        = 128
TINYSR_TRANSFORMER_TILE_SIZE   = 64
TINYSR_TRANSFORMER_TILE_OVERLAP = 8
ONNXRUNTIME_LOG_SEVERITY_ERROR = 3

MENU_LIST_SEPARATOR = [ "----" ]
LVA_models        = [ "LVAx2"                      ]
RealESR_models    = [ "RealESR_Gx4", "RealESR_Ax4" ]
BSRGAN_models     = [ "BSRGANx2",    "BSRGANx4"    ]
RealESRGAN_models = [ "RealESRGANx4"               ]
MSharp_models     = [ "MSharpx4"                   ]
IRCNN_models      = [ "IRCNN_Mx1",   "IRCNN_Lx1"   ]

AI_models_list       = workflow_engine.build_model_menu_list(DISCOVERED_MODELS, MENU_LIST_SEPARATOR[0])
stage2_models_list   = [ "OFF" ] + AI_models_list
workflow_preset_list = workflow_engine.workflow_labels()
pre_clean_list       = list(workflow_engine.PRE_CLEAN_OPTIONS)

zoom_option_list       = [ "50%", "75%", "100%", "125%", "150%", "175%" ]
AI_multithreading_list = [ "OFF", "2 threads", "4 threads", "6 threads", "8 threads"]
concurrency_list       = [ "OFF", "2 tasks", "3 tasks" ]
sharpening_list        = [ "OFF", "Low", "High" ]
gpus_list              = [ "No GPU found" ]  # placeholder default, replaced at runtime by the detected GPUs
keep_frames_list       = [ "OFF", "ON" ]
video_pipeline_list    = [ "On disk", "In-memory" ]
sar_mode_list          = [ "Standard", "Preserve" ]
deinterlace_list       = [ "Auto", "OFF", "IVTC", "Yadif", "Bwdif", "W3fdif", "ESTdif" ]
resolution_size_list   = [ "OFF", "720p", "1080p", "2K", "4K" ]
target_ratio_list      = [ "Auto", "Original", "1:1", "4:3", "16:9", "21:9" ]
RESIZE_FACTOR_RANGE    = (10, 200)
CHUNK_SIZE_FRAMES      = 1500

# Aspect ratio (long side : short side) each Target ratio option forces, applied
# to the file orientation: landscape gets e.g. 16:9, portrait 9:16.
TARGET_RATIOS = { "1:1": 1.0, "4:3": 4 / 3, "16:9": 16 / 9, "21:9": 21 / 9 }

# Target size (short side) for each Resolution size preset.
# 2K follows the common consumer naming (2560x1440, QHD).
RESOLUTION_TARGET_HEIGHTS = { "720p": 720, "1080p": 1080, "2K": 1440, "4K": 2160 }
image_extension_list   = [ ".png", ".jpg", ".bmp", ".tiff" ]
video_extension_list   = [ ".mp4", ".mkv", ".avi", ".mov" ]

OUTPUT_PATH_CODED    = "Same path as input files"
ASSETS_PATH          = find_by_relative_path("Assets")
FFMPEG_EXE_PATH      = platform_services.find_binary(ASSETS_PATH, "ffmpeg")
FFPROBE_EXE_PATH     = platform_services.find_binary(ASSETS_PATH, "ffprobe")
LOGO_PNG_PATH        = os_path_join(ASSETS_PATH, "logo.png")
LOGO_ICO_PATH        = os_path_join(ASSETS_PATH, "logo.ico")
USER_PREFERENCE_PATH = os_path_join(
    platform_services.config_directory(app_name),
    f"{app_name}_{version}_userpreference.json",
)

# Only expose encoders that the FFmpeg binary in use actually provides.
_VIDEO_CODEC_GROUPS = (
    (("x264", "libx264"), ("x265", "libx265")),
    (("h264_nvenc", "h264_nvenc"), ("hevc_nvenc", "hevc_nvenc")),
    (("h264_amf", "h264_amf"), ("hevc_amf", "hevc_amf")),
    (("h264_qsv", "h264_qsv"), ("hevc_qsv", "hevc_qsv")),
)

def _available_video_codecs() -> list[str]:
    entries: list[str] = []
    for index, group in enumerate(_VIDEO_CODEC_GROUPS):
        if index == 0:
            available = [label for label, _encoder in group]
        else:
            available = [label for label, encoder in group if platform_services.ffmpeg_has_encoder(FFMPEG_EXE_PATH, encoder)]
        if not available:
            continue
        if entries:
            entries.append(MENU_LIST_SEPARATOR[0])
        entries.extend(available)
    return entries

video_codec_list = _available_video_codecs()

CUDA_DEINTERLACE_SUPPORTED = (
    platform_services.ffmpeg_has_filter(FFMPEG_EXE_PATH, "yadif_cuda")
    and platform_services.ffmpeg_has_filter(FFMPEG_EXE_PATH, "bwdif_cuda")
)

# Encoding (Convert tab) -------------------

@dataclass(frozen=True)
class EncoderProfile:
    """ffmpeg encoder plus the flags that encoder actually understands.

    The Convert tab renders its quality / preset / tune controls from this table and
    the encoding command is built from the same data, so exposing an encoder means
    adding one entry here (and its name to video_codec_list).
    """
    codec:           str              # ffmpeg encoder name (-c:v)
    quality_mode:    str              # default rate-control mode
    quality_modes:   tuple            # rate-control modes the encoder supports
    quality_range:   tuple            # valid quality value for the fixed-quality modes
    default_quality: int              # start value when the mode is not Bitrate
    preset_flag:     str              # how the encoder names its speed preset
    presets:         tuple
    default_preset:  str
    tunes:           tuple = ()       # empty -> the encoder has no -tune option

_X26X_PRESETS  = ("ultrafast", "superfast", "veryfast", "faster", "fast",
                  "medium", "slow", "slower", "veryslow")
_X26X_TUNES    = ("film", "animation", "grain", "stillimage", "fastdecode", "zerolatency")
_NVENC_PRESETS = ("p1", "p2", "p3", "p4", "p5", "p6", "p7")
_NVENC_TUNES   = ("hq", "ll", "ull", "lossless")
_QSV_PRESETS   = ("veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow")
_AMF_PRESETS   = ("speed", "balanced", "quality")

ENCODER_PROFILES = {
    "x264":       EncoderProfile("libx264",   "CRF", ("CRF", "Bitrate"),       (0,  51), 20, "-preset",  _X26X_PRESETS,  "medium", _X26X_TUNES),
    "x265":       EncoderProfile("libx265",   "CRF", ("CRF", "Bitrate"),       (0,  51), 22, "-preset",  _X26X_PRESETS,  "medium", _X26X_TUNES),
    "h264_nvenc": EncoderProfile("h264_nvenc", "CQ", ("CQ",  "Bitrate"),       (0,  51), 23, "-preset",  _NVENC_PRESETS, "p5",     _NVENC_TUNES),
    "hevc_nvenc": EncoderProfile("hevc_nvenc", "CQ", ("CQ",  "Bitrate"),       (0,  51), 25, "-preset",  _NVENC_PRESETS, "p5",     _NVENC_TUNES),
    "h264_amf":   EncoderProfile("h264_amf",  "QP",  ("QP",  "Bitrate"),       (0,  51), 22, "-quality", _AMF_PRESETS,   "quality"),
    "hevc_amf":   EncoderProfile("hevc_amf",  "QP",  ("QP",  "Bitrate"),       (0,  51), 24, "-quality", _AMF_PRESETS,   "quality"),
    "h264_qsv":   EncoderProfile("h264_qsv",  "ICQ", ("ICQ", "Bitrate"),       (1,  51), 23, "-preset",  _QSV_PRESETS,   "medium"),
    "hevc_qsv":   EncoderProfile("hevc_qsv",  "ICQ", ("ICQ", "Bitrate"),       (1,  51), 25, "-preset",  _QSV_PRESETS,   "medium"),
}

DEFAULT_ENCODER = "x264"    # also the fallback encoder when an hardware encode fails
BITRATE_RANGE   = (100, 200000)

pixel_format_list  = [ "Auto", "yuv420p", "yuv422p", "yuv444p", "nv12", "p010le", "yuv420p10le" ]
audio_codec_list   = [ "Copy", "AAC", "MP3", "Opus", "FLAC", "AC3", "PCM", "None" ]
scale_filter_list  = [ "Auto", "Bicubic", "Lanczos" ]
color_matrix_list  = [ "Auto", "BT.709" ]
audio_channels_list = [ "Original", "Left Mono", "Right Mono" ]
subtitles_list     = [ "Copy", "OFF" ]
faststart_list     = [ "OFF", "ON" ]
tune_list          = [ "Auto" ]

TEXT_SUBTITLE_CODECS = { "ass", "mov_text", "ssa", "subrip", "text", "webvtt" }
SUBTITLE_STREAM_PATTERN = re.compile(r"Stream #\d+:(\d+)(?:\[[^\]]+\])?(?:\([^)]+\))?: Subtitle: ([^\s,]+)")
SUBTITLE_PROBE_TIMEOUT_SECONDS = 30

AUDIO_ENCODERS        = { "AAC": "aac", "MP3": "libmp3lame", "Opus": "libopus",
                          "FLAC": "flac", "AC3": "ac3", "PCM": "pcm_s16le" }
LOSSLESS_AUDIO_CODECS = ( "FLAC", "PCM" )

# Audio codecs each container can actually store; a mismatch would fail the encode
# after the whole video has been upscaled, so it is rejected up front.
CONTAINER_AUDIO_CODECS = {
    ".mp4": ( "Copy", "AAC", "AC3", "MP3", "None" ),
    ".mov": ( "Copy", "AAC", "AC3", "MP3", "None" ),
    ".mkv": ( "Copy", "AAC", "AC3", "MP3", "Opus", "FLAC", "PCM", "None" ),
    ".avi": ( "Copy", "AC3", "MP3", "PCM", "None" ),
}

FASTSTART_EXTENSIONS = ( ".mp4", ".mov" )

COMPLETED_STATUS = "Completed"
ERROR_STATUS     = "Error"
STOP_STATUS      = "Stop"
CLOSE_APP_STATUS = "CloseApp"

MIN_FREE_DISK_SPACE_GB = 2
LOG_LIMIT_OPTIONS      = (100, 200, 300, 400, 500)
LOG_QUEUE_MAXSIZE      = 1000

@dataclass(frozen=True)
class EncodingSettings:
    # Everything the Convert tab controls. Built from the UI, carried into the
    # upscale process and turned into ffmpeg arguments by the builders below, so
    # the encoding command and the tab always describe the same thing.
    encoder:           str = DEFAULT_ENCODER
    quality_mode:      str = "Bitrate"   # keeps the previous fixed 50 Mbit/s output by default
    quality_value:     int = 50000
    preset:            str = "medium"
    tune:              str = "Auto"
    pixel_format:      str = "Auto"
    keyframe_interval: str = "Auto"
    audio_codec:       str = "Copy"
    audio_bitrate:     int = 192
    faststart:         bool = True
    extra_args:        tuple = ()
    scale_filter:      str = "Auto"
    color_matrix:      str = "Auto"
    audio_channels:    str = "Original"
    keep_subtitles:    bool = True

    @property
    def codec(self) -> str:
        return encoder_profile(self.encoder).codec

    def signature(self) -> tuple:
        # Comparable snapshot of the settings, used to tie a completed video to the
        # exact encoding that produced it.
        return (
            self.encoder, self.quality_mode, str(self.quality_value), self.preset, self.tune,
            self.pixel_format, self.keyframe_interval, self.audio_codec, str(self.audio_bitrate),
            "ON" if self.faststart else "OFF", " ".join(self.extra_args),
            self.scale_filter, self.color_matrix, self.audio_channels,
            "ON" if self.keep_subtitles else "OFF",
        )

def encoder_profile(encoder: str) -> EncoderProfile:
    return ENCODER_PROFILES.get(encoder, ENCODER_PROFILES[DEFAULT_ENCODER])

def parse_int_setting(value, default: Optional[int] = 0) -> Optional[int]:
    try:    return int(float(str(value).strip()))
    except (TypeError, ValueError): return default

def build_video_encoder_args(settings: EncodingSettings, encoder: Optional[str] = None) -> list[str]:
    # -c:v plus the rate-control / preset / tune flags. Values the chosen encoder does
    # not support fall back to its defaults, so the same settings object can drive the
    # x264 retry of a failed hardware encode.
    profile = encoder_profile(encoder if encoder in ENCODER_PROFILES else settings.encoder)

    mode  = settings.quality_mode if settings.quality_mode in profile.quality_modes else profile.quality_mode
    value = settings.quality_value
    if mode == "Bitrate":
        value = min(max(value, BITRATE_RANGE[0]), BITRATE_RANGE[1])
        args  = ["-b:v", f"{value}k"]
    else:
        value = min(max(value, profile.quality_range[0]), profile.quality_range[1])
        if   mode == "CRF": args = ["-crf", str(value)]
        elif mode == "CQ":  args = ["-rc", "vbr", "-cq", str(value), "-b:v", "0"]
        elif mode == "QP":  args = ["-rc", "cqp", "-qp_i", str(value), "-qp_p", str(value)]
        else:               args = ["-global_quality", str(value)]   # QSV ICQ

    preset = settings.preset if settings.preset in profile.presets else profile.default_preset
    args  += [profile.preset_flag, preset]
    if settings.tune in profile.tunes:
        args += ["-tune", settings.tune]

    return ["-c:v", profile.codec] + args

def build_audio_encoder_args(settings: EncodingSettings) -> list[str]:
    if settings.audio_codec == "None":
        return ["-an"]

    pan_args: list[str] = []
    if settings.audio_channels == "Left Mono":
        pan_args = ["-af", "pan=stereo|c0=c0|c1=c0"]
    elif settings.audio_channels == "Right Mono":
        pan_args = ["-af", "pan=stereo|c0=c1|c1=c1"]

    if settings.audio_codec == "Copy":
        if pan_args:
            return [*pan_args, "-c:a", "aac", "-b:a", f"{max(8, settings.audio_bitrate)}k"]
        return ["-c:a", "copy"]

    codec = AUDIO_ENCODERS.get(settings.audio_codec, "aac")
    args  = [*pan_args, "-c:a", codec]
    if settings.audio_codec not in LOSSLESS_AUDIO_CODECS:
        args += ["-b:a", f"{max(8, settings.audio_bitrate)}k"]
    return args

def build_pixel_format(settings: EncodingSettings) -> str:
    return "yuv420p" if settings.pixel_format == "Auto" else settings.pixel_format

def build_video_scale_vf(
        target_width:  int,
        target_height: int,
        settings:      EncodingSettings,
        encoder_label: Optional[str] = None,
        ) -> str:
    even_w = max(2, int(target_width) & ~1)
    even_h = max(2, int(target_height) & ~1)
    pix_fmt = build_pixel_format(settings)
    if encoder_label == "x265" and pix_fmt == "p010le":
        pix_fmt = "yuv420p10le"
    elif encoder_label == "x264" and settings.encoder != "x264" and pix_fmt in ("p010le", "yuv420p10le"):
        pix_fmt = "yuv420p"

    flags = ""
    if settings.scale_filter == "Lanczos":
        flags += ":flags=lanczos"
    elif settings.scale_filter == "Bicubic":
        flags += ":flags=bicubic"
    if settings.color_matrix == "BT.709":
        flags += ":in_color_matrix=bt601:out_color_matrix=bt709"
    return f"scale={even_w}:{even_h}{flags},format={pix_fmt}"

def build_color_metadata_args(settings: EncodingSettings) -> list[str]:
    if settings.color_matrix == "BT.709":
        return ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
    return []

def build_container_tag_args(codec: str, video_extension: str) -> list[str]:
    if video_extension.lower() in FASTSTART_EXTENSIONS and (codec == "libx265" or codec.startswith("hevc")):
        return ["-tag:v", "hvc1"]
    return []

def get_subtitle_streams(ffmpeg_path: str, video_path: str) -> list[tuple[str, str]]:
    if not platform_services.binary_available(ffmpeg_path):
        return []
    try:
        probe_process = subprocess_Popen(
            [str(ffmpeg_path), "-hide_banner", "-i", video_path],
            stdin       = subprocess_DEVNULL,
            stdout      = subprocess_DEVNULL,
            stderr      = subprocess_PIPE,
            startupinfo = get_subprocess_startupinfo(),
        )
        _, stderr = communicate_with_cleanup(probe_process, SUBTITLE_PROBE_TIMEOUT_SECONDS)
    except Exception:
        return []
    return SUBTITLE_STREAM_PATTERN.findall((stderr or b"").decode("utf-8", errors="replace"))

def get_subtitle_arguments(subtitle_streams: list[tuple[str, str]], output_path: str) -> list[str]:
    output_extension = os_path_splitext(output_path)[1].lower()
    if output_extension not in (".mkv", ".mp4", ".mov") or not subtitle_streams:
        return []
    if output_extension == ".mkv":
        mapping = [arg for index, _ in subtitle_streams for arg in ("-map", f"1:{index}")]
        codecs  = [arg for pos, (_, codec) in enumerate(subtitle_streams) for arg in (f"-c:s:{pos}", "srt" if codec == "mov_text" else "copy")]
        return mapping + codecs
    subtitle_indexes = [index for index, codec in subtitle_streams if codec in TEXT_SUBTITLE_CODECS]
    if not subtitle_indexes:
        return []
    return [arg for index in subtitle_indexes for arg in ("-map", f"1:{index}")] + ["-c:s", "mov_text"]

def encoding_settings_for_preset(
        encoder_name:   str,
        encode_quality: str = "standard",
        audio_mode:     str = "copy",
        color_bt709:    bool = False,
        keep_subtitles: bool = True,
        ) -> EncodingSettings:
    encoder = encoder_name if encoder_name in ENCODER_PROFILES else DEFAULT_ENCODER
    profile = encoder_profile(encoder)

    if encode_quality == "hq_10bit":
        if encoder == "x265":
            quality_mode, quality_value, preset, pixel_format = "CRF", 18, "medium", "yuv420p10le"
        elif encoder == "hevc_nvenc":
            quality_mode, quality_value, preset, pixel_format = "CQ", 19, "p5", "p010le"
        elif encoder == "x264":
            quality_mode, quality_value, preset, pixel_format = "CRF", 17, "medium", "yuv420p"
        elif encoder == "h264_nvenc":
            quality_mode, quality_value, preset, pixel_format = "CQ", 18, "p5", "yuv420p"
        else:
            quality_mode, quality_value, preset, pixel_format = profile.quality_mode, profile.default_quality, profile.default_preset, "Auto"
    else:
        quality_mode, quality_value, preset, pixel_format = "Bitrate", 50000, profile.default_preset, "Auto"

    audio_codec = "Copy"
    audio_channels = "Original"
    if audio_mode == "aac_192k":
        audio_codec = "AAC"
    elif audio_mode == "left_mono":
        audio_codec, audio_channels = "AAC", "Left Mono"
    elif audio_mode == "right_mono":
        audio_codec, audio_channels = "AAC", "Right Mono"

    return EncodingSettings(
        encoder        = encoder,
        quality_mode   = quality_mode,
        quality_value  = quality_value,
        preset         = preset,
        tune           = "Auto",
        pixel_format   = pixel_format,
        audio_codec    = audio_codec,
        audio_bitrate  = 192,
        scale_filter   = "Lanczos" if (encode_quality == "hq_10bit" or color_bt709) else "Auto",
        color_matrix   = "BT.709" if color_bt709 else "Auto",
        audio_channels = audio_channels,
        keep_subtitles = keep_subtitles,
    )

def build_keyframe_interval(settings: EncodingSettings, video_fps: float) -> int:
    # "Auto" keeps the previous behaviour: one keyframe per second.
    if str(settings.keyframe_interval).strip().lower() == "auto":
        return max(1, int(round(float(video_fps) or 25)))
    value = parse_int_setting(settings.keyframe_interval, None)
    if value is None or value <= 0: return max(1, int(round(float(video_fps) or 25)))
    return value

def build_movflags_args(settings: EncodingSettings, video_extension: str) -> list[str]:
    if not settings.faststart: return []
    if video_extension.lower() not in FASTSTART_EXTENSIONS: return []
    return ["-movflags", "+faststart"]

def validate_audio_container(selected_video_extension: str, audio_codec: str) -> Optional[str]:
    allowed = CONTAINER_AUDIO_CODECS.get(selected_video_extension.lower())
    if allowed is None or audio_codec in allowed: return None
    return (f"{audio_codec} audio cannot be stored in a {selected_video_extension} file: "
            f"choose {', '.join(allowed)} audio or another Video ext.")

def normalize_encoding_preferences(preferences) -> None:
    # Keep the saved Convert-tab values valid for the encoder currently selected in
    # the Upscale tab (rate-control mode, presets and tunes are encoder specific).
    if preferences.video_codec not in ENCODER_PROFILES: return   # menu separator -> nothing to align yet
    profile = encoder_profile(preferences.video_codec)
    if preferences.codec_quality_mode not in profile.quality_modes:
        preferences.codec_quality_mode  = profile.quality_mode
        preferences.codec_quality_value = str(profile.default_quality)
    if preferences.codec_preset not in profile.presets:
        preferences.codec_preset = profile.default_preset
    if preferences.codec_tune != "Auto" and preferences.codec_tune not in profile.tunes:
        preferences.codec_tune = "Auto"
    if preferences.pixel_format   not in pixel_format_list:   preferences.pixel_format   = "Auto"
    if preferences.audio_codec    not in audio_codec_list:    preferences.audio_codec    = "Copy"
    if preferences.scale_filter   not in scale_filter_list:   preferences.scale_filter   = "Auto"
    if preferences.color_matrix   not in color_matrix_list:   preferences.color_matrix   = "Auto"
    if preferences.audio_channels not in audio_channels_list: preferences.audio_channels = "Original"

class RealtimeLogBuffer:
    def __init__(self, limit: int = 200) -> None:
        self.limit = limit
        self._entries: deque[str] = deque(maxlen=limit)
        self.next_index = 0

    def append(self, entry: str) -> None:
        if entry:
            self._entries.append(entry)
            self.next_index += 1

    def clear(self) -> None:
        self._entries.clear()

    def entries(self) -> tuple[str, ...]:
        return tuple(self._entries)

    def set_limit(self, limit: int) -> None:
        self.limit = limit
        self._entries = deque(self._entries, maxlen=limit)

class RealtimeLogWriter:
    def __init__(self, terminal_stream, log_queue) -> None:
        self.terminal_stream = terminal_stream
        self.log_queue       = log_queue
        self.pending         = ""

    def _enqueue(self, entry: str) -> None:
        if not entry: return
        try: self.log_queue.put_nowait(entry)
        except Full: pass

    def write(self, message: str) -> int:
        written = self.terminal_stream.write(message)
        self.pending += message
        lines = self.pending.split("\n")
        self.pending = lines.pop()
        for line in lines: self._enqueue(line.rstrip("\r"))
        return len(message) if written is None else written

    def flush(self) -> None:
        self.terminal_stream.flush()
        if self.pending:
            self._enqueue(self.pending.rstrip("\r"))
            self.pending = ""

    def __getattr__(self, name: str):
        return getattr(self.terminal_stream, name)

def configure_realtime_logging(log_queue) -> None:
    if not isinstance(sys.stdout, RealtimeLogWriter):
        sys.stdout = RealtimeLogWriter(sys.stdout, log_queue)
    if not isinstance(sys.stderr, RealtimeLogWriter):
        sys.stderr = RealtimeLogWriter(sys.stderr, log_queue)
@dataclass
class UserPreferences:
    app_zoom:             str = "100%"
    workflow:             str = workflow_preset_list[0]
    ai_model:             str = AI_models_list[0]
    stage2_model:         str = "OFF"
    ai_multithreading:    str = AI_multithreading_list[0]
    concurrency:          str = concurrency_list[0]
    gpu:                  str = gpus_list[0]
    keep_frames:          bool = True
    video_pipeline:       str = video_pipeline_list[0]
    deinterlace:          str = deinterlace_list[0]
    pre_clean:            str = pre_clean_list[0]
    target_resolution:    str = resolution_size_list[0]
    target_ratio:         str = target_ratio_list[0]
    preserve_sar_pixels:  bool = False
    image_extension:      str = image_extension_list[0]
    video_extension:      str = video_extension_list[0]
    video_codec:          str = video_codec_list[0]
    sharpening:           str = sharpening_list[1]
    output_path:          str = OUTPUT_PATH_CODED
    input_resize_factor:  str = "50"
    output_resize_factor: str = "100"
    vram_limiter:         str = "4"
    # Convert tab
    codec_quality_mode:   str = "Bitrate"
    codec_quality_value:  str = "50000"
    codec_preset:         str = "medium"
    codec_tune:           str = "Auto"
    pixel_format:         str = "Auto"
    keyframe_interval:    str = "Auto"
    audio_codec:          str = "Copy"
    audio_bitrate:        str = "192"
    faststart:            bool = True
    extra_args:           str = ""
    scale_filter:         str = "Auto"
    color_matrix:         str = "Auto"
    audio_channels:       str = "Original"
    keep_subtitles:       bool = True


@dataclass
class ProcessingConfig:
    selected_file_list:         list[str]
    source_root:                Optional[str]
    selected_output_path:       str
    selected_AI_model:          str
    selected_AI_multithreading: int
    input_resize_factor:        float
    output_resize_factor:       float
    selected_gpu:               str
    use_nvidia_deinterlace:     bool
    tiles_resolution:           int
    selected_sharpening_amount: float
    selected_keep_frames:       bool
    selected_deinterlace:       str
    selected_target_resolution: str
    selected_target_ratio:      str
    selected_image_extension:   str
    selected_video_extension:   str
    selected_encoding:          EncodingSettings
    selected_concurrency:       int = 1
    selected_workflow:          str = "Custom"
    selected_stage2_model:      str = "OFF"
    selected_pre_clean:         str = "OFF"
    selected_video_pipeline:    str = "On disk"
    preserve_sar_pixels:        bool = False
    vram_gb:                    int = 4


@dataclass
class AppState:
    preferences:                   UserPreferences
    window:                        Optional[CTk] = None
    info_message:                  Optional[StringVar] = None
    selected_output_path:          Optional[StringVar] = None
    selected_input_resize_factor:  Optional[StringVar] = None
    selected_output_resize_factor: Optional[StringVar] = None
    selected_VRAM_limiter:         Optional[StringVar] = None
    selected_video_codec:          Optional[StringVar] = None
    selected_quality_value:        Optional[StringVar] = None
    selected_keyframe_interval:    Optional[StringVar] = None
    selected_audio_bitrate:        Optional[StringVar] = None
    selected_extra_args:           Optional[StringVar] = None
    convert_encoder_info:          Optional[StringVar] = None
    convert_container_info:        Optional[StringVar] = None
    selected_workflow_var:         Optional[StringVar] = None
    selected_ai_model_var:         Optional[StringVar] = None
    selected_stage2_var:           Optional[StringVar] = None
    selected_sharpening_var:       Optional[StringVar] = None
    selected_deinterlace_var:      Optional[StringVar] = None
    selected_pre_clean_var:        Optional[StringVar] = None
    selected_target_res_var:       Optional[StringVar] = None
    selected_target_ratio_var:     Optional[StringVar] = None
    selected_keep_frames_var:      Optional[StringVar] = None
    selected_pipeline_var:         Optional[StringVar] = None
    selected_sar_mode_var:         Optional[StringVar] = None
    selected_quality_mode_var:     Optional[StringVar] = None
    selected_preset_var:           Optional[StringVar] = None
    selected_tune_var:             Optional[StringVar] = None
    selected_pixel_format_var:     Optional[StringVar] = None
    selected_scale_filter_var:     Optional[StringVar] = None
    selected_color_matrix_var:     Optional[StringVar] = None
    selected_audio_codec_var:      Optional[StringVar] = None
    selected_audio_channels_var:   Optional[StringVar] = None
    selected_subtitles_var:        Optional[StringVar] = None
    selected_faststart_var:        Optional[StringVar] = None
    file_widget:                   Optional["FileWidget"] = None
    process_upscale_orchestrator:  Optional[Any] = None
    process_status_q:              Optional[multiprocessing_Queue] = None
    process_log_q:                 Optional[Any] = None
    video_frames_and_info_q:       Optional[multiprocessing_Queue] = None
    event_stop_upscale_process:    Optional[any] = None
    log_buffer:                    RealtimeLogBuffer = field(default_factory=RealtimeLogBuffer)
    log_window:                    Optional["RealtimeLogWindow"] = None
    selected_file_list:            list[str] = field(default_factory=list)
    source_root:                   Optional[str] = None
    completed_video_files:         set = field(default_factory=set)
    closing:                       bool = False
    ui_closed:                     bool = False
    starting:                      bool = False
    stopping:                      bool = False
    testing_workflow:              bool = False
    ui_jobs:                       Any = None
    ui_events:                     Any = field(default_factory=Queue)
    refresh_timer:                 Any = None
    active_config:                 Any = None
    status_thread:                 Any = None
    status_stop:                   Any = field(default_factory=Event)
    folder_future:                 Any = None
    folder_cancel:                 Any = None


app_state: Optional[AppState] = None


# Vertical position (rely) of each row in the right-hand options panel
ROW_STEP   = 0.068                   # gap between consecutive option rows
ROW_HEADER = 0.048                   # app title / tabs / zoom / links
_ROW_FIRST = 0.116                   # first option row

def _row(index: int) -> float: return _ROW_FIRST + index * ROW_STEP

# Upscale tab rows (12 rows: 0..11)
ROW_WORKFLOW          = _row(0)
ROW_AI_MODEL          = _row(1)
ROW_STAGE2_SHARPEN    = _row(2)
ROW_AI_MULTITHREADING = _row(3)
ROW_RESOLUTION        = _row(4)
ROW_GPU               = _row(5)
ROW_OUTPUT_FORMAT     = _row(6)
ROW_CODEC_PIPELINE    = _row(7)
ROW_DEINTERLACE       = _row(8)
ROW_TARGET_RESOLUTION = _row(9)
ROW_FRAMES_SAR        = _row(10)
ROW_OUTPUT_PATH       = _row(11)
ROW_ACTIONS           = 0.942

# Convert tab rows (9 rows: 0..8)
ROW_ENCODER            = _row(0)
ROW_ENCODING_QUALITY   = _row(1)
ROW_ENCODING_PRESET    = _row(2)
ROW_ENCODING_FORMAT    = _row(3)
ROW_ENCODING_FILTER    = _row(4)
ROW_ENCODING_AUDIO     = _row(5)
ROW_ENCODING_AUDIO_CH  = _row(6)
ROW_ENCODING_CONTAINER = _row(7)
ROW_ENCODING_EXTRA     = _row(8)

# Backward-compatible aliases
ROW_AI_SHARPENING = ROW_STAGE2_SHARPEN
ROW_CODEC         = ROW_CODEC_PIPELINE

# Measured row layout constants (design window width 1000 px)
APP_DESIGN_WIDTH       = 1000
ROW_INFO_MIN_WIDTH     = 110
ROW_LABEL_OFFSET       = 27
ROW_GAP                = 8
ROW_PANEL_RIGHT_MARGIN = 26
ROW_MIN_VALUE_WIDTH    = 72

# Horizontal position (relx) of widgets, by column slot
COL_INFO_L = 0.585                   # left  info button center
COL_INFO_R = 0.858                   # right info button
COL_TEXT_L = COL_INFO_L + 0.08
COL_TEXT_R = COL_INFO_R + 0.08
COL_MENU_L = COL_TEXT_L - 0.0127
COL_MENU_R = COL_TEXT_R - 0.0127

# Header / zoom / links area
COL_TITLE  = 0.66
COL_ZOOM   = COL_TITLE + 0.2
COL_MENU_C = COL_ZOOM + 0.0355

# Tab bar (center of each tab button)
COL_TAB_UPSCALE = 0.565
COL_TAB_CONVERT = 0.668

# Left panel (file list) starts below the app name
LEFT_PANEL_TOP    = 0.095
LEFT_PANEL_HEIGHT = 1.0 - LEFT_PANEL_TOP

little_textbox_width = 66
little_menu_width = 96



supported_file_extensions = [
    '.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tif', '.tiff',
    '.mp4', '.webm', '.mkv', '.flv', '.gif', '.m4v', '.avi', '.mov',
    '.qt', '.3gp', '.mpg', '.mpeg', '.vob'
]

supported_video_extensions = [
    '.mp4', '.webm', '.mkv', '.flv', '.gif', '.m4v', '.avi', '.mov',
    '.qt', '.3gp', '.mpg', '.mpeg', '.vob'
]

_supported_video_extensions_set = {ext.lower() for ext in supported_video_extensions}

_supported_file_extensions_set = {ext.lower() for ext in supported_file_extensions}

def is_supported_file(file_path: str) -> bool:
    return os_path_splitext(file_path)[1].lower() in _supported_file_extensions_set

def discover_supported_files(source_root: str, cancel=None) -> list[str]:
    source_root = os_path_abspath(source_root)
    files = []
    for directory, _, file_names in os_walk(source_root):
        if cancel is not None and cancel.is_set():
            return []
        files.extend(os_path_join(directory, name) for name in file_names if is_supported_file(name))
    return natsorted(files, key = lambda path: os_path_relpath(path, source_root).casefold())



# GPU -------------------

@dataclass
class GPU:
    # Domain model + registry for the system GPUs and their dedicated VRAM.
    name:      str    # short, readable display name, e.g. "RTX 5060 Ti"
    vram_gb:   float  # dedicated VRAM in GB
    device_id: int    # DirectML device_id (position among hardware adapters)
    vendor_id: int = 0  # PCI vendor id (0x10DE NVIDIA, 0x1002 AMD, 0x8086 Intel); 0 when unknown

    # Internal value used to let DirectML pick the best adapter when no concrete
    # GPU is available (empty registry / unknown selection). Never shown in the menu.
    AUTO:   ClassVar[str] = "Auto"
    # Placeholder shown in the dropdown when no GPU could be detected.
    NO_GPU: ClassVar[str] = "No GPU found"

    # PCI vendor IDs, used to auto-pick the matching hardware video encoder.
    VENDOR_NVIDIA: ClassVar[int] = 0x10DE
    VENDOR_AMD:    ClassVar[int] = 0x1002
    VENDOR_INTEL:  ClassVar[int] = 0x8086

    # Filled once at startup via GPU.detect(), ordered by device_id.
    detected: ClassVar[list["GPU"]] = []

    @property
    def vram_limit(self) -> int:
        # Dedicated VRAM floored to whole GB, never below 1.
        return max(1, int(self.vram_gb))

    @property
    def hardware_codec(self) -> Optional[str]:
        # Preferred H.264 hardware encoder for this GPU's vendor, or None if unknown.
        if sys.platform != "win32" and self.vendor_id != self.VENDOR_NVIDIA:
            return None
        return {
            self.VENDOR_NVIDIA: "h264_nvenc",
            self.VENDOR_AMD:    "h264_amf",
            self.VENDOR_INTEL:  "h264_qsv",
        }.get(self.vendor_id)


    # PUBLIC REGISTRY API

    @classmethod
    def detect(cls) -> None:
        # Populate the registry with the GPUs found on this system.
        cls.detected = cls._enumerate()

    @classmethod
    def find(cls, name: str) -> Optional["GPU"]:
        return next((gpu for gpu in cls.detected if gpu.name == name), None)

    @classmethod
    def menu_list(cls) -> list[str]:
        # Dropdown options: every detected GPU (by name), or a single
        # "No GPU found" placeholder when none are available.
        return [gpu.name for gpu in cls.detected] if cls.detected else [cls.NO_GPU]

    @classmethod
    def default(cls) -> str:
        # First detected GPU name, or the "No GPU found" placeholder.
        return cls.detected[0].name if cls.detected else cls.NO_GPU

    @classmethod
    def device_id_for(cls, selected: str) -> str:
        # Map a GPU display name to its DirectML device_id ("0", "1", ...).
        # No GPUs / unknown selection fall back to "Auto" (DirectML picks the best adapter).
        if not cls.detected:
            return cls.AUTO
        gpu = cls.find(selected)
        return str(gpu.device_id) if gpu is not None else str(cls.detected[0].device_id)

    @classmethod
    def vram_for(cls, selected: str) -> Optional[int]:
        # Dedicated VRAM (GB, floored) for the selected GPU, or None if unknown.
        if not cls.detected:
            return None
        gpu = cls.find(selected)
        return gpu.vram_limit if gpu is not None else None

    @classmethod
    def codec_for(cls, selected: str) -> Optional[str]:
        # Hardware H.264 encoder matching the selected GPU's vendor, or None when
        # there are no GPUs / the selection or vendor is unknown.
        if not cls.detected:
            return None
        gpu = cls.find(selected)
        return gpu.hardware_codec if gpu is not None else None


    # NAME HELPER

    @staticmethod
    def _shorten_name(raw_name: str) -> str:
        # Produce a short, readable GPU label by dropping vendor/brand filler and trademark marks.
        # Examples:
        #   "NVIDIA GeForce RTX 5060 Ti"    -> "RTX 5060 Ti"
        #   "AMD Radeon RX 7900 XTX"        -> "RX 7900 XTX"
        #   "Intel(R) Iris(R) Xe Graphics"  -> "Iris Xe Graphics"
        if not raw_name:
            return raw_name

        cleaned = raw_name
        for marker in ("(R)", "(TM)", "(C)", "\u00ae", "\u2122", "\u00a9"):
            cleaned = cleaned.replace(marker, " ")

        GENERIC_WORDS = {"GRAPHICS", "SERIES", "FAMILY"}

        def _strip_words(text: str, words: set) -> str:
            return " ".join(t for t in text.split() if t.upper() not in words).strip()

        # First pass: drop vendor names and sub-brands (including "Radeon")
        primary = _strip_words(cleaned, {"NVIDIA", "GEFORCE", "AMD", "INTEL", "CORPORATION", "ADVANCED", "MICRO", "DEVICES", "RADEON"})

        # If only generic words survived (e.g. integrated "Radeon Graphics"), keep the sub-brand
        if not primary or all(token.upper() in GENERIC_WORDS for token in primary.split()):
            primary = _strip_words(cleaned, {"NVIDIA", "GEFORCE", "AMD", "INTEL", "CORPORATION", "ADVANCED", "MICRO", "DEVICES"})

        return primary if primary else raw_name.strip()


    # LOW-LEVEL DETECTION

    @staticmethod
    def _enumerate() -> list["GPU"]:
        # Ask the platform layer for the usable adapters, then apply the display
        # naming used by the GUI. device_id is the index the AI runtime expects:
        # the DirectML adapter position on Windows, the CUDA device index on Linux.
        adapters = platform_services.gpu_adapters()

        gpus:       list["GPU"]    = []
        seen_names: dict[str, int] = {}

        for adapter in adapters:
            display_name = GPU._shorten_name(adapter["name"])

            # Disambiguate identical GPUs (e.g. two "RTX 5060 Ti" -> add " (2)")
            if display_name in seen_names:
                seen_names[display_name] += 1
                display_name = f"{display_name} ({seen_names[display_name]})"
            else:
                seen_names[display_name] = 1

            gpus.append(GPU(
                name      = display_name,
                vram_gb   = adapter["vram_gb"],
                device_id = adapter["device_id"],
                vendor_id = adapter["vendor_id"],
            ))

        return gpus



# AI engine -------------------
# Shared ONNX Runtime helpers, used both for the window title and to load the AI model.

def get_available_AI_providers() -> list[str]:
    # Execution providers exposed by the installed ONNX Runtime build.
    try:
        return list(onnxruntime_get_available_providers())
    except Exception:
        return []

def is_directml_available() -> bool:
    return any("Dml" in provider or "DirectML" in provider for provider in get_available_AI_providers())

def is_cuda_available() -> bool:
    return "CUDAExecutionProvider" in get_available_AI_providers()

def get_AI_provider() -> str:
    # GPU provider preferred, CPU as the final fallback:
    #   Windows -> DirectML (any DirectX 12 GPU)
    #   Linux   -> CUDA (NVIDIA, onnxruntime-gpu)
    if is_directml_available(): return "DmlExecutionProvider"
    if is_cuda_available():     return "CUDAExecutionProvider"
    return "CPUExecutionProvider"

def get_AI_providers() -> list[str]:
    return [get_AI_provider()]

def get_AI_provider_label() -> str:
    provider = get_AI_provider()
    if provider == "DmlExecutionProvider": return "DirectML"
    if provider == "CUDAExecutionProvider": return "CUDA"
    return "CPU"

def get_AI_engine_info() -> str:
    # Human-readable engine label, e.g. "AI engine 1.x.y + DirectML".
    try:
        return f"AI engine {onnxruntime_get_version_string()} + {get_AI_provider_label()}"
    except Exception:
        return ""

def build_AI_provider_options(provider: str, selected_gpu: str) -> dict:
    # DirectML and CUDA accept a target device; the CPU provider takes no options.
    # selected_gpu is already resolved to a runtime device id ("0", "1", ...) or "Auto".
    if provider == "DmlExecutionProvider":
        if selected_gpu == "Auto":
            return {"performance_preference": "high_performance"}
        return {"device_id": str(selected_gpu)}

    if provider == "CUDAExecutionProvider":
        options = {"arena_extend_strategy": "kSameAsRequested"}
        if selected_gpu != "Auto":
            options["device_id"] = str(selected_gpu)
        return options

    return {}



# AI -------------------

MOD_PAD_ALIGNMENT = 16
_ONNX_INPUT_SHAPE_CACHE: dict[tuple[str, float], list[Any]] = {}

def resolve_ai_model_path(model_name: str) -> str:
    return workflow_engine.resolve_model_path(model_name, AI_ONNX_DIR)

def get_model_upscale_factor(selected_AI_model: str) -> int:
    # Upscale factor encoded in the model name or '+'-joined multi-stage chain.
    return workflow_engine.chain_upscale_factor(selected_AI_model, DISCOVERED_MODELS)

def _resolve_pinned_dim_overrides(model_path: str, padded_h: int, padded_w: int) -> dict[str, int]:
    """Map actual NCHW symbolic dimension names to concrete values by axis position.

    Several OpenModelDB anime ONNX models swap the symbolic labels ('width' at
    axis 2 and 'height' at axis 3) or use generic names like 'image.1_dim_2'.
    Probing once with ORT_DISABLE_ALL avoids passing inverted shapes.
    """
    is_real_ort = (
        isinstance(onnxruntime_InferenceSession, type)
        and getattr(onnxruntime_InferenceSession, "__module__", "").startswith("onnxruntime")
    )
    if not is_real_ort or not os_path_exists(model_path):
        return {"height": padded_h, "width": padded_w}

    try:
        cache_key = (os_path_abspath(model_path), os_path_getmtime(model_path))
    except OSError:
        cache_key = (os_path_abspath(model_path), 0.0)

    input_shape = _ONNX_INPUT_SHAPE_CACHE.get(cache_key)
    if input_shape is None:
        try:
            probe_opts = onnxruntime_SessionOptions()
            probe_opts.graph_optimization_level = onnxruntime_GraphOptimizationLevel.ORT_DISABLE_ALL
            probe_opts.intra_op_num_threads = 1
            probe_session = onnxruntime_InferenceSession(
                path_or_bytes = model_path,
                sess_options  = probe_opts,
                providers     = ["CPUExecutionProvider"],
            )
            input_shape = list(probe_session.get_inputs()[0].shape)
            _ONNX_INPUT_SHAPE_CACHE[cache_key] = input_shape
        except Exception:
            return {}

    if len(input_shape) != 4:
        return {}

    dim0, dim1, dim2, dim3 = input_shape
    overrides: dict[str, int] = {}
    if isinstance(dim0, str):
        overrides[dim0] = 1
    if isinstance(dim1, str) and dim1 not in overrides:
        overrides[dim1] = 3
    if isinstance(dim2, str) and isinstance(dim3, str) and dim2 == dim3:
        if padded_h == padded_w:
            overrides[dim2] = padded_h
    else:
        if isinstance(dim2, str) and dim2 not in overrides:
            overrides[dim2] = padded_h
        if isinstance(dim3, str) and dim3 not in overrides:
            overrides[dim3] = padded_w
    return overrides

class AI_upscale:

    # CLASS INIT FUNCTIONS

    def __init__(
            self,
            selected_AI_model:   str,
            selected_gpu:        str,
            input_resize_factor: float,
            tiles_resolution:    int,
            vram_gb:             Optional[int] = None,
            pin_video_shape:     bool = False,
        ):

        # Passed variables
        self.selected_AI_model   = selected_AI_model
        self.selected_gpu        = selected_gpu
        self.input_resize_factor = input_resize_factor
        self.vram_gb             = vram_gb
        self.pin_video_shape     = pin_video_shape
        self.tinysr_transformer_tile_size = TINYSR_TRANSFORMER_TILE_SIZE
        self.tiles_resolution    = (
            min(tiles_resolution, TINYSR_INPUT_TILE_LIMIT)
            if selected_AI_model == TINYSR_MODEL_NAME
            else tiles_resolution
        )

        # Multi-stage chain support ("Stage1+Stage2+...")
        self.stage_models = workflow_engine.parse_model_chain(self.selected_AI_model)
        if not self.stage_models:
            self.stage_models = (self.selected_AI_model,)
        self._stage_engines: list["AI_upscale"] = []

        # Calculated variables
        self.selected_AI_model_path = resolve_ai_model_path(self.stage_models[0])
        self.upscale_factor         = get_model_upscale_factor(self.selected_AI_model)

        # Variable assigned later
        self.inferenceSession = None
        self.input_name       = None
        self.onnx_input       = None
        self.input_is_fp16    = False
        self.tinysr_sessions  = None

    def _create_inferenceSession(
            self,
            model_path:          str,
            dimension_overrides: Optional[dict[str, int]] = None,
            log_severity_level:  Optional[int] = None,
        ) -> onnxruntime_InferenceSession:

        providers = get_AI_providers()
        provider_options = [build_AI_provider_options(provider, self.selected_gpu) for provider in providers]

        sess_options                          = onnxruntime_SessionOptions()
        sess_options.enable_profiling         = False
        sess_options.intra_op_num_threads     = 0 if providers == ["CPUExecutionProvider"] else 1
        sess_options.graph_optimization_level = onnxruntime_GraphOptimizationLevel.ORT_ENABLE_ALL
        if log_severity_level is not None:
            sess_options.log_severity_level = log_severity_level
        if "DmlExecutionProvider" in providers:
            sess_options.enable_mem_pattern = False
            sess_options.execution_mode     = onnxruntime_ExecutionMode.ORT_SEQUENTIAL
        for dimension_name, dimension_size in (dimension_overrides or {}).items():
            sess_options.add_free_dimension_override_by_name(dimension_name, dimension_size)

        return onnxruntime_InferenceSession(
            path_or_bytes    = model_path,
            sess_options     = sess_options,
            providers        = providers,
            provider_options = provider_options,
        )

    def _load_inferenceSession(self, input_shape: Optional[tuple[int, int]] = None) -> onnxruntime_InferenceSession:
        dimension_overrides = None
        if input_shape is not None:
            dimension_overrides = _resolve_pinned_dim_overrides(
                self.selected_AI_model_path, input_shape[0], input_shape[1]
            ) or None
        return self._create_inferenceSession(self.selected_AI_model_path, dimension_overrides)

    def _load_tinysr_sessions(
            self,
            input_shape: Optional[tuple[int, int]] = None,
        ) -> dict[str, tuple[onnxruntime_InferenceSession, str, str]]:
        process_height = process_width = None
        if input_shape is not None:
            process_height = ((input_shape[0] + 1) // 2 * 2) * TINYSR_MODEL_SCALE
            process_width  = ((input_shape[1] + 1) // 2 * 2) * TINYSR_MODEL_SCALE

        model_paths = {
            "encoder":     "tinysr_vae_encoder_fp16.onnx",
            "transformer": "tinysr_transformer_int8.onnx",
            "decoder":     "tinysr_vae_decoder_fp16.onnx",
        }
        dimension_overrides = {
            "encoder": {"height": process_height, "width": process_width}
            if process_height is not None and process_width is not None else None,
            "transformer": {
                "latent_height": self.tinysr_transformer_tile_size,
                "latent_width":  self.tinysr_transformer_tile_size,
            },
            "decoder": {
                "latent_height": process_height // 8,
                "latent_width":  process_width // 8,
            } if process_height is not None and process_width is not None else None,
        }
        sessions = {}
        for component, file_name in model_paths.items():
            model_path = find_by_relative_path(os_path_join("AI-onnx", file_name))
            log_severity_level = ONNXRUNTIME_LOG_SEVERITY_ERROR if component == "transformer" else None
            session = self._create_inferenceSession(
                model_path,
                dimension_overrides[component],
                log_severity_level,
            )
            sessions[component] = (
                session,
                session.get_inputs()[0].name,
                session.get_outputs()[0].name,
            )
        return sessions



    # INTERNAL CLASS FUNCTIONS

    def calculate_target_resolution(self, image: numpy_ndarray) -> tuple:
        height, width = get_image_resolution(image)
        target_height = height * self.upscale_factor
        target_width  = width  * self.upscale_factor

        return target_height, target_width

    def resize_with_input_factor(self, image: numpy_ndarray) -> numpy_ndarray:
        if abs(self.input_resize_factor - 1.0) < 1e-6:
            return image
        interpolation = INTER_AREA if self.input_resize_factor < 1.0 else INTER_LINEAR
        return resize_with_factor(image, self.input_resize_factor, interpolation)



    # TILLING FUNCTIONS

    def image_need_tilling(self, image: numpy_ndarray) -> bool:
        height, width = get_image_resolution(image)
        return (height * width) > (self.tiles_resolution * self.tiles_resolution)

    def calculate_tiles_number(self, image: numpy_ndarray) -> tuple:

        height, width = get_image_resolution(image)

        tiles_x = (width  + self.tiles_resolution - 1) // self.tiles_resolution
        tiles_y = (height + self.tiles_resolution - 1) // self.tiles_resolution

        return tiles_x, tiles_y


    # AI CLASS FUNCTIONS

    def normalize_image(self, image: numpy_ndarray, original_dtype) -> tuple:
        # Integer sources have a fixed range, so tiles always share it without a max() scan.
        if original_dtype == uint8:
            max_range = 255.0
        elif original_dtype == uint16:
            max_range = 65535.0
        else:
            max_val   = numpy_max(image)
            max_range = 65535.0 if max_val > 256 else 255.0
        image /= max_range

        return image, max_range

    def preprocess_image(self, image: numpy_ndarray) -> numpy_ndarray:
        image = numpy_ascontiguousarray(numpy_transpose(image, (2, 0, 1)))
        image = numpy_expand_dims(image, axis=0)
        return image

    def onnxruntime_inference(self, image: numpy_ndarray) -> numpy_ndarray:
        tensor = image.astype(float16, copy=False) if self.input_is_fp16 else image.astype(float32, copy=False)
        self.onnx_input[self.input_name] = tensor
        output = self.inferenceSession.run(None, self.onnx_input)[0]
        return output.astype(float32, copy=False) if output.dtype != float32 else output

    def postprocess_output(self, onnx_output: numpy_ndarray) -> numpy_ndarray:
        onnx_output = numpy_squeeze(onnx_output, axis=0)
        onnx_output = numpy_clip(onnx_output, 0, 1)
        onnx_output = numpy_transpose(onnx_output, (1, 2, 0))

        return onnx_output

    def _run_padded_inference(self, rgb_float: numpy_ndarray) -> numpy_ndarray:
        # Reflect-pad height/width to a multiple of MOD_PAD_ALIGNMENT so U-Net /
        # RealPLKSR / PixelUnshuffle models handle arbitrary frame sizes cleanly.
        orig_h, orig_w = rgb_float.shape[0], rgb_float.shape[1]
        pad_h = (MOD_PAD_ALIGNMENT - (orig_h % MOD_PAD_ALIGNMENT)) % MOD_PAD_ALIGNMENT
        pad_w = (MOD_PAD_ALIGNMENT - (orig_w % MOD_PAD_ALIGNMENT)) % MOD_PAD_ALIGNMENT
        if pad_h or pad_w:
            rgb_input = numpy_pad(rgb_float, ((0, pad_h), (0, pad_w), (0, 0)), mode="reflect")
        else:
            rgb_input = rgb_float
        tensor = self.preprocess_image(rgb_input)
        onnx_output = self.onnxruntime_inference(tensor)
        out_img = self.postprocess_output(onnx_output)
        if pad_h or pad_w:
            out_img = out_img[: orig_h * self.upscale_factor, : orig_w * self.upscale_factor]
        return out_img

    def _run_tinysr_transformer(self, latents: numpy_ndarray) -> numpy_ndarray:
        session, input_name, output_name = self.tinysr_sessions["transformer"]
        tile_size = self.tinysr_transformer_tile_size
        overlap = TINYSR_TRANSFORMER_TILE_OVERLAP
        height, width = latents.shape[-2:]
        padded_height = max(height, tile_size)
        padded_width = max(width, tile_size)
        padded_latents = numpy_pad(
            latents,
            ((0, 0), (0, 0), (0, padded_height - height), (0, padded_width - width)),
            mode="edge",
        )
        noise_sum = numpy_zeros(padded_latents.shape, dtype=float32)
        weights = numpy_zeros((1, 1, padded_height, padded_width), dtype=float32)
        weight_y = self._tile_feather_weights(tile_size, overlap)
        weight_x = self._tile_feather_weights(tile_size, overlap)
        tile_weights = (weight_y[:, None] * weight_x[None, :])[None, None, :, :]

        def tile_starts(size: int) -> list[int]:
            if size <= tile_size:
                return [0]
            starts = list(range(0, size - tile_size + 1, tile_size - overlap))
            final_start = size - tile_size
            if starts[-1] != final_start:
                starts.append(final_start)
            return starts

        for y in tile_starts(padded_height):
            for x in tile_starts(padded_width):
                tile = numpy_ascontiguousarray(
                    padded_latents[:, :, y : y + tile_size, x : x + tile_size]
                )
                noise = session.run([output_name], {input_name: tile})[0]
                if noise.shape != tile.shape:
                    raise ValueError(
                        f"TinySR transformer output shape {noise.shape} "
                        f"does not match input shape {tile.shape}"
                    )
                noise_sum[:, :, y : y + tile_size, x : x + tile_size] += noise * tile_weights
                weights[:, :, y : y + tile_size, x : x + tile_size] += tile_weights

        numpy_maximum(weights, 1e-6, out=weights)
        return (noise_sum / weights)[:, :, :height, :width]

    def run_tinysr(self, image: numpy_ndarray) -> numpy_ndarray:
        height, width = image.shape[:2]
        even_height = (height + 1) // 2 * 2
        even_width = (width + 1) // 2 * 2
        padded_image = numpy_pad(
            image,
            ((0, even_height - height), (0, even_width - width), (0, 0)),
            mode="edge",
        )
        process_height = even_height * TINYSR_MODEL_SCALE
        process_width = even_width * TINYSR_MODEL_SCALE
        model_input = opencv_resize(
            padded_image,
            (process_width, process_height),
            interpolation=INTER_CUBIC,
        )
        model_input = numpy_clip(model_input, 0, 1) * 2 - 1
        model_input = numpy_ascontiguousarray(
            numpy_expand_dims(numpy_transpose(model_input, (2, 0, 1)), axis=0),
            dtype=float32,
        )

        encoder, encoder_input, encoder_output = self.tinysr_sessions["encoder"]
        latents = encoder.run([encoder_output], {encoder_input: model_input})[0]
        noise = self._run_tinysr_transformer(latents * TINYSR_LATENT_SCALING_FACTOR)
        output_latents = (latents - noise) / TINYSR_LATENT_SCALING_FACTOR

        decoder, decoder_input, decoder_output = self.tinysr_sessions["decoder"]
        decoded = decoder.run([decoder_output], {decoder_input: output_latents})[0]
        if decoded.shape[-2:] != (process_height, process_width):
            raise ValueError(
                f"TinySR decoder output shape {decoded.shape[-2:]} "
                f"does not match expected shape {(process_height, process_width)}"
            )
        output = numpy_clip(decoded[0] * 0.5 + 0.5, 0, 1)
        output = numpy_transpose(output, (1, 2, 0))
        return output[: height * TINYSR_MODEL_SCALE, : width * TINYSR_MODEL_SCALE]

    def run_model(self, rgb_float: numpy_ndarray) -> numpy_ndarray:
        if self.selected_AI_model == TINYSR_MODEL_NAME:
            return self.run_tinysr(rgb_float)
        return self._run_padded_inference(rgb_float)

    def de_normalize_image(self, onnx_output: numpy_ndarray, max_range: float) -> numpy_ndarray:
        onnx_output *= max_range
        return onnx_output.astype(uint8) if max_range == 255 else onnx_output.astype(uint16)



    def AI_upscale(self, image: numpy_ndarray) -> numpy_ndarray:
        original_dtype = image.dtype
        image          = image.astype(float32, copy=False)
        image_mode     = get_image_mode(image)
        image, norm_range = self.normalize_image(image, original_dtype)

        match image_mode:
            case "RGB":
                # OpenCV arrays are BGR; OpenModelDB / PyTorch / TinySR ONNX models expect RGB.
                rgb = opencv_cvtColor(image, COLOR_BGR2RGB)
                onnx_output  = self.run_model(rgb)
                bgr_output   = opencv_cvtColor(onnx_output, COLOR_RGB2BGR)
                output_image = self.de_normalize_image(bgr_output, norm_range)

                return output_image

            case "RGBA":
                alpha = image[:, :, 3]
                image = image[:, :, :3]
                image = opencv_cvtColor(image, COLOR_BGR2RGB)

                image = image.astype(float32)
                alpha = alpha.astype(float32)

                # Image
                onnx_output_image = self.run_model(image)
                onnx_output_image = opencv_cvtColor(onnx_output_image, COLOR_BGR2RGBA)

                # Alpha
                alpha = numpy_expand_dims(alpha, axis=-1)
                alpha = numpy_repeat(alpha, 3, axis=-1)
                onnx_output_alpha = self.run_model(alpha)
                onnx_output_alpha = opencv_cvtColor(onnx_output_alpha, COLOR_RGB2GRAY)

                # Fusion Image + Alpha
                onnx_output_image[:, :, 3] = onnx_output_alpha
                output_image = self.de_normalize_image(onnx_output_image, norm_range)

                return output_image

            case "Grayscale":
                image = opencv_cvtColor(image, COLOR_GRAY2RGB)
                onnx_output  = self.run_model(image)
                output_image = opencv_cvtColor(onnx_output, COLOR_RGB2GRAY)
                output_image = self.de_normalize_image(output_image, norm_range)

                return output_image

            case _:
                return image

    def _tile_feather_weights(self, length: int, ramp: int) -> numpy_ndarray:
        # Linear ramp 0->1 over the first/last "ramp" pixels, flat 1 in the middle,
        # so overlapping tiles fade into each other instead of leaving a visible seam.
        weights = numpy_ones(length, dtype = float32)
        r       = min(ramp, length // 2)  # r <= length//2 keeps the two ramps from overlapping
        if r > 0:
            edge               = numpy_arange(1, r + 1, dtype = float32) / (r + 1)
            weights[:r]        = edge
            weights[length-r:] = edge[::-1]
        return weights

    def AI_upscale_with_tilling(self, image: numpy_ndarray) -> numpy_ndarray:
        OVERLAP = 16

        output_dtype          = uint16 if image.dtype == uint16 else uint8
        tiles_x, tiles_y      = self.calculate_tiles_number(image)
        img_height, img_width = get_image_resolution(image)
        t_height, t_width     = self.calculate_target_resolution(image)
        uf                    = self.upscale_factor
        ramp                  = OVERLAP * uf

        tile_w = img_width  // tiles_x
        tile_h = img_height // tiles_y

        # Pad with reflect so every tile has OVERLAP pixels of context on each side
        pad_cfg = ((OVERLAP, OVERLAP), (OVERLAP, OVERLAP), (0, 0)) if len(image.shape) == 3 else ((OVERLAP, OVERLAP), (OVERLAP, OVERLAP))
        padded  = numpy_pad(image, pad_cfg, mode = 'reflect')

        image_mode = get_image_mode(image)
        channels   = 1 if image_mode == "Grayscale" else (4 if image_mode == "RGBA" else 3)

        # Accumulators padded by "ramp" on each side: every tile (core + overlap) then writes
        # fully in-bounds at the simple positive offset (cy0*uf, cx0*uf) -> no clipping needed.
        accumulator = numpy_zeros((t_height + 2*ramp, t_width + 2*ramp, channels), dtype = float32)
        weights     = numpy_zeros((t_height + 2*ramp, t_width + 2*ramp, 1),        dtype = float32)

        for ty in range(tiles_y):
            for tx in range(tiles_x):
                cx0 = tx * tile_w
                cy0 = ty * tile_h
                cx1 = img_width  if tx == tiles_x - 1 else (tx + 1) * tile_w
                cy1 = img_height if ty == tiles_y - 1 else (ty + 1) * tile_h

                # Tile = core + OVERLAP on every side, taken from the reflect-padded image
                tile          = padded[cy0 : cy1 + 2*OVERLAP, cx0 : cx1 + 2*OVERLAP]
                upscaled_tile = self.AI_upscale(tile)
                if upscaled_tile.ndim == 2:
                    upscaled_tile = upscaled_tile[:, :, None]

                th, tw = upscaled_tile.shape[0], upscaled_tile.shape[1]

                # Feather mask: fades to 0 at the tile edges so neighbours blend in the overlap
                wy   = self._tile_feather_weights(th, ramp)
                wx   = self._tile_feather_weights(tw, ramp)
                mask = (wy[:, None] * wx[None, :])[:, :, None]

                # Top-left position inside the padded accumulator (always >= 0)
                y0 = cy0 * uf
                x0 = cx0 * uf

                accumulator[y0 : y0 + th, x0 : x0 + tw] += upscaled_tile.astype(float32) * mask
                weights[y0 : y0 + th, x0 : x0 + tw]     += mask

        # Remove the padding, normalize the blend, round, and cast back to output dtype
        accumulator = accumulator[ramp : ramp + t_height, ramp : ramp + t_width]
        weights     = weights[ramp : ramp + t_height, ramp : ramp + t_width]
        numpy_maximum(weights, 1e-6, out = weights)
        accumulator /= weights
        accumulator += 0.5
        blended = accumulator

        if image_mode == "Grayscale":
            return blended[:, :, 0].astype(output_dtype)
        return blended.astype(output_dtype)


    # PUBLIC FUNCTION

    def _ensure_stage_engines(self) -> None:
        if self._stage_engines:
            return
        for stage_model in self.stage_models:
            if self.vram_gb is not None and self.vram_gb > 0:
                mult = VRAM_model_usage.get(stage_model, 1.5)
                stage_tiles = max(256, int(mult * self.vram_gb * 100))
            else:
                stage_tiles = self.tiles_resolution
            self._stage_engines.append(
                AI_upscale(
                    selected_AI_model   = stage_model,
                    selected_gpu        = self.selected_gpu,
                    input_resize_factor = 1.0,
                    tiles_resolution    = stage_tiles,
                    vram_gb             = self.vram_gb,
                    pin_video_shape     = self.pin_video_shape,
                )
            )

    def AI_orchestration(self, image: numpy_ndarray) -> numpy_ndarray:
        if len(self.stage_models) > 1:
            self._ensure_stage_engines()
            current = self.resize_with_input_factor(image)
            for stage_engine in self._stage_engines:
                current = stage_engine.AI_orchestration(current)
            return current

        resized_image = self.resize_with_input_factor(image)
        needs_tilling = self.image_need_tilling(resized_image)

        if self.selected_AI_model == TINYSR_MODEL_NAME:
            if self.tinysr_sessions is None:
                input_shape = get_image_resolution(resized_image) if self.pin_video_shape and not needs_tilling else None
                self.tinysr_sessions = self._load_tinysr_sessions(input_shape)
        elif self.inferenceSession is None:
            input_shape = None
            if self.pin_video_shape and not needs_tilling:
                h, w = get_image_resolution(resized_image)
                padded_h = ((h + MOD_PAD_ALIGNMENT - 1) // MOD_PAD_ALIGNMENT) * MOD_PAD_ALIGNMENT
                padded_w = ((w + MOD_PAD_ALIGNMENT - 1) // MOD_PAD_ALIGNMENT) * MOD_PAD_ALIGNMENT
                input_shape = (padded_h, padded_w)
            self.inferenceSession = self._load_inferenceSession(input_shape)
            first_input           = self.inferenceSession.get_inputs()[0]
            self.input_name       = first_input.name
            self.input_is_fp16    = "float16" in (getattr(first_input, "type", "") or "")
            self.onnx_input       = { self.input_name: None }

        if needs_tilling:
            upscaled_image = self.AI_upscale_with_tilling(resized_image)
        else:
            upscaled_image = self.AI_upscale(resized_image)

        return upscaled_image



# Upscale task -------------------

def _build_name_suffix(
        selected_AI_model:          str,
        selected_sharpening_amount: float,
        selected_target_ratio:      str = "Auto",
        selected_workflow:          str = "Custom",
        ) -> str:

    # ":" is replaced with "." so the suffix stays a valid Windows path component.
    # Multi-stage chains use a concise tag to avoid hitting Windows MAX_PATH.
    tag = workflow_engine.build_short_chain_tag(selected_AI_model, selected_workflow)
    suffix = f"_{tag}"
    if selected_target_ratio != "Auto": suffix += f"_Ratio-{selected_target_ratio.replace(':', '.')}"

    match selected_sharpening_amount:
        case 0.3: suffix += "_Low"
        case 0.5: suffix += "_High"

    return suffix

def _build_output_path_base(
        source_path:          str,
        selected_output_path: str,
        source_root:          Optional[str] = None
        ) -> str:
    # Output path without suffix/extension: next to the source file, or inside the chosen folder.
    if selected_output_path == OUTPUT_PATH_CODED:
        base, _ = os_path_splitext(source_path)
        return base

    base, _ = os_path_splitext(os_path_basename(source_path))
    if source_root is None:
        return os_path_join(selected_output_path, base)

    relative_directory = os_path_dirname(os_path_relpath(source_path, source_root))
    if relative_directory in ("", "."):
        return os_path_join(selected_output_path, base)
    return os_path_join(selected_output_path, relative_directory, base)

def build_upscaled_frame_path(
        raw_frame_path:         str,
        upscaled_frames_folder: str,
        selected_AI_model:      str,
        selected_sharpening_amount: float
        ) -> str:

    frame_name, _ = os_path_splitext(os_path_basename(raw_frame_path))
    return os_path_join(
        upscaled_frames_folder,
        f"{frame_name}{_build_name_suffix(selected_AI_model, selected_sharpening_amount)}.jpg"
    )

class VideoUpscaleTask:

    def __init__(
            self, 
            video_path:                 str,
            selected_output_path:       str,
            selected_AI_model:          str,
            selected_AI_multithreading: int, 
            selected_gpu:               str,
            tiles_resolution:           int,
            input_resize_factor:        float,
            output_resize_factor:       float,
            selected_sharpening_amount: float,
            selected_video_extension:   str,
            selected_encoding:          EncodingSettings,
            selected_deinterlace:       str,
            selected_target_ratio:      str = "Auto",
            source_root:                Optional[str] = None,
            selected_workflow:          str = "Custom",
            selected_pre_clean:         str = "OFF",
            preserve_sar_pixels:        bool = False,
            vram_gb:                    Optional[int] = None,
            ) -> None:
        # Passed variables
        self.video_path                 = video_path
        self.selected_output_path       = selected_output_path
        self.selected_AI_model          = selected_AI_model
        self.selected_AI_multithreading = selected_AI_multithreading
        self.selected_gpu               = selected_gpu
        self.tiles_resolution           = tiles_resolution
        self.input_resize_factor        = input_resize_factor
        self.output_resize_factor       = output_resize_factor
        self.selected_sharpening_amount = selected_sharpening_amount
        self.selected_encoding          = selected_encoding
        self.selected_video_extension   = selected_video_extension
        self.source_root                = source_root
        self.selected_deinterlace       = selected_deinterlace
        self.selected_target_ratio      = selected_target_ratio
        self.selected_workflow          = selected_workflow
        self.selected_pre_clean         = selected_pre_clean
        self.preserve_sar_pixels        = preserve_sar_pixels
        self.vram_gb                    = vram_gb

        # Calculated variables

        # Upscale factor
        self.upscale_factor = get_model_upscale_factor(selected_AI_model)

        # 1. Video work directory
        self.target_directory = self._prepare_output_video_directory_name(
            video_path                 = self.video_path,
            selected_output_path       = self.selected_output_path,
            selected_AI_model          = self.selected_AI_model,
            selected_sharpening_amount = self.selected_sharpening_amount,
            selected_deinterlace       = self.selected_deinterlace,
            selected_target_ratio      = self.selected_target_ratio,
            source_root                = self.source_root,
            selected_workflow          = self.selected_workflow,
        )
        self.raw_frames_directory      = os_path_join(self.target_directory, "Raw")
        self.upscaled_frames_directory = os_path_join(self.target_directory, "Upscale")
        self.chunks_directory          = os_path_join(self.target_directory, "chunks")

        # 2. Video output path
        self.video_output_path = self._prepare_output_video_filename(
            video_path                 = self.video_path,
            selected_output_path       = self.selected_output_path,
            selected_AI_model          = self.selected_AI_model,
            selected_video_extension   = self.selected_video_extension,
            selected_sharpening_amount = self.selected_sharpening_amount,
            selected_deinterlace       = self.selected_deinterlace,
            selected_target_ratio      = self.selected_target_ratio,
            source_root                = self.source_root,
            selected_workflow          = self.selected_workflow,
        )

        # 3. FFMPEG encoding infos
        self.video_fps            = get_video_fps(self.video_path)
        self.effective_codec      = self.selected_encoding.codec
        self.ffmpeg_txt_file_path = f"{os_path_splitext(self.video_output_path)[0]}.txt"
        self.encode_time_estimate = 0.0

        # Variable calculated later
        self.extracted_frames_paths  = None
        self.extracted_frames_number = None
        self.upscaled_frame_paths    = None
        self.original_width          = None
        self.original_height         = None
        self.AI_input_height         = None
        self.AI_input_width          = None
        self.target_height           = None
        self.target_width            = None
        self.optimal_threads_number  = None
        self.frames_paths_to_upscale = None
        self.frames_chunks_list      = None
        self.upscaled_frames_counter = None

    def _complete_init(self, extracted_frames_paths: list[str]):
        
        # Passed variables
        self.extracted_frames_paths = extracted_frames_paths

        # Calculated variables
        
        # 1. Number of extracted frames
        self.extracted_frames_number = len(self.extracted_frames_paths)

        # 2. Original video resolution / AI input resolution / video output resolution
        self.original_height, self.original_width = self._get_video_resolution(image_read(self.extracted_frames_paths[0]))

        self.AI_input_height, self.AI_input_width = self._calculate_input_resolution(
            original_height     = self.original_height,
            original_width      = self.original_width,
            input_resize_factor = self.input_resize_factor
        )
        self.target_height, self.target_width = self._calculate_output_resolution(
            AI_input_height      = self.AI_input_height,
            AI_input_width       = self.AI_input_width,
            upscale_factor       = self.upscale_factor,
            output_resize_factor = self.output_resize_factor
        )

        # 3. Upscaled frames paths
        self.upscaled_frame_paths = self._prepare_upscaled_frame_path_list(
            extracted_frames_paths     = self.extracted_frames_paths,
            selected_AI_model          = self.selected_AI_model,
            selected_sharpening_amount = self.selected_sharpening_amount
        )

        # 4. Optimal threads number
        self.optimal_threads_number = self._calculate_optimal_threads_number(
            tiles_resolution           = self.tiles_resolution,
            selected_AI_multithreading = self.selected_AI_multithreading
        )

        # 5. Already upscaled filter
        self.frames_paths_to_upscale = [
            (i, o) for i, o in zip(self.extracted_frames_paths, self.upscaled_frame_paths) 
            if not os_path_exists(o)
        ]
        
        # 6. Frames paths chuncks
        self.frames_chunks_list = [
            list(c) for c in numpy_array_split(self.frames_paths_to_upscale, self.optimal_threads_number)
        ]

        # 7. Already upscaled counter
        self.upscaled_frames_counter = self.extracted_frames_number - len(self.frames_paths_to_upscale)
        
        self._log_task_infos()



    # Class debug logs

    def _log_task_infos(self) -> None:        
        info_message = (
            f"[VideoUpscaleTask Created]\n"
            f"  > Input:  {self.video_path}\n"
            f"  > Output: {self.video_output_path}\n"
            f"  AI INFO:\n"
            f"      - AI Model:     {self.selected_AI_model}\n"
            f"      - Sharpening:   {self.selected_sharpening_amount}\n"
            f"      - GPU:          {self.selected_gpu}\n"
            f"      - Threads:      x{self.optimal_threads_number}\n"
            f"  RESOLUTIONS INFO:\n"
            f"      - Video Input:  {self.original_width}x{self.original_height}\n"
            f"      - AI Input:     {self.AI_input_width}x{self.AI_input_height}\n"
            f"      - AI Scale:     x{self.upscale_factor}\n"
            f"      - Out Factor:   x{self.output_resize_factor}\n"
            f"      - Final Output: {self.target_width}x{self.target_height}\n"
            f"  FRAMES INFO:\n"
            f"      - Total frames: {self.extracted_frames_number}\n"
            f"      - To upscale:   {len(self.frames_paths_to_upscale)}\n"
            f"      - Already done: {self.upscaled_frames_counter}\n"
            f"  ENCODING INFO:\n"
            f"      - Encoder:      {self.selected_encoding.encoder} ({self.effective_codec})\n"
            f"      - Quality:      {self.selected_encoding.quality_mode} {self.selected_encoding.quality_value}\n"
            f"      - Preset/Tune:  {self.selected_encoding.preset} / {self.selected_encoding.tune}\n"
            f"      - Pixel format: {build_pixel_format(self.selected_encoding)}\n"
            f"      - Audio:        {self.selected_encoding.audio_codec} {self.selected_encoding.audio_bitrate}kbit"
        )
        
        print(info_message)



    # Functions to calculate video file names

    def _prepare_output_video_filename(
            self,
            video_path:                 str,
            selected_output_path:       str,
            selected_AI_model:          str,
            selected_video_extension:   str,
            selected_sharpening_amount: float,
            selected_deinterlace:       str,
            selected_target_ratio:      str = "Auto",
            source_root:                Optional[str] = None,
            selected_workflow:          str = "Custom",
            ) -> str:

        # The output filename is the work directory name plus the chosen video extension.
        output_path  = self._prepare_output_video_directory_name(
            video_path                 = video_path,
            selected_output_path       = selected_output_path,
            selected_AI_model          = selected_AI_model,
            selected_sharpening_amount = selected_sharpening_amount,
            selected_deinterlace       = selected_deinterlace,
            selected_target_ratio      = selected_target_ratio,
            source_root                = source_root,
            selected_workflow          = selected_workflow,
        )
        output_path += selected_video_extension

        return output_path
    def _prepare_output_video_directory_name(
            self,
            video_path:                 str,
            selected_output_path:       str,
            selected_AI_model:          str,
            selected_sharpening_amount: float,
            selected_deinterlace:       str,
            selected_target_ratio:      str = "Auto",
            source_root:                Optional[str] = None,
            selected_workflow:          str = "Custom",
            ) -> str:

        output_path  = _build_output_path_base(video_path, selected_output_path, source_root)
        output_path += _build_name_suffix(
            selected_AI_model          = selected_AI_model,
            selected_sharpening_amount = selected_sharpening_amount,
            selected_target_ratio      = selected_target_ratio,
            selected_workflow          = selected_workflow,
        )
        output_path += f"_{selected_deinterlace}" if selected_deinterlace != "OFF" else ""

        return output_path

    def _prepare_output_video_frame_filename(
            self,
            frame_path:                 str, 
            selected_AI_model:          str, 
            selected_sharpening_amount: float
            ) -> str:
                
        return build_upscaled_frame_path(
            frame_path,
            self.upscaled_frames_directory,
            selected_AI_model,
            selected_sharpening_amount,
        )

    def _prepare_upscaled_frame_path_list(
            self,
            extracted_frames_paths:     list[str],
            selected_AI_model:         str,
            selected_sharpening_amount: float
            ) -> list[str]:

        return [
            self._prepare_output_video_frame_filename(
                frame_path,
                selected_AI_model,
                selected_sharpening_amount
            )
            for frame_path in extracted_frames_paths
        ]



    # Functions to calculate resolutions

    def _get_video_resolution(self, frame: numpy_ndarray) -> tuple[int, int]:
        return frame.shape[0], frame.shape[1] # Ritorna (Altezza, Larghezza)

    def _calculate_input_resolution(self, original_height: int, original_width: int, input_resize_factor: float) -> tuple[int, int]:
        
        aspect_ratio    = original_width / original_height
        AI_input_width  = round((original_width * input_resize_factor) / 2) * 2
        AI_input_height = round((AI_input_width / aspect_ratio) / 2) * 2

        return AI_input_height, AI_input_width
    
    def _calculate_output_resolution(
            self, 
            AI_input_height:      int,
            AI_input_width:       int,
            upscale_factor:       int,
            output_resize_factor: float
        ) -> tuple[int, int]:

        aspect_ratio  = AI_input_width / AI_input_height
        target_width  = round((AI_input_width * upscale_factor * output_resize_factor) / 2) * 2
        target_height = round((target_width / aspect_ratio) / 2) * 2

        return target_height, target_width


    # Functions to calculate optimal threads number

    def _calculate_optimal_threads_number(self, tiles_resolution: int, selected_AI_multithreading: int) -> int:
        if self.selected_AI_model == TINYSR_MODEL_NAME:
            return max(1, selected_AI_multithreading)

        # 1 Calculate resized frame pixels
        AI_input_pixels_number = self.AI_input_height * self.AI_input_width

        # 2. Calculate max supported pixels
        max_supported_pixels                = tiles_resolution * tiles_resolution
        max_supported_frames_simultaneously = int(max_supported_pixels // AI_input_pixels_number)

        # 3. Calculate the suitable number of threads to use
        optimal_threads_number = min(max_supported_frames_simultaneously, selected_AI_multithreading)
        if optimal_threads_number <= 0: optimal_threads_number = 1

        return optimal_threads_number



# File / Media Utils -------------------

def image_read(file_path: str) -> numpy_ndarray:
    with open(file_path, 'rb') as file:
        decoded = opencv_imdecode(numpy_frombuffer(file.read(), uint8), IMREAD_UNCHANGED)
    if decoded is None:
        raise ValueError(f"Cannot decode image: {file_path}")
    return decoded
    
def image_write(
        file_path: str, 
        file_data: numpy_ndarray, 
        file_extension: str = ".jpg",
        jpeg_quality: int = 95,
        png_compression: int = 1,
        ) -> None: 
    
    encode_params = []
    ext_lower = file_extension.lower()
    if ext_lower in (".jpg", ".jpeg"):
        encode_params = [IMWRITE_JPEG_QUALITY, jpeg_quality]
    elif ext_lower == ".png":
        encode_params = [IMWRITE_PNG_COMPRESSION, png_compression]

    success, encoded = opencv_imencode(file_extension, file_data, encode_params)
    if not success:
        raise OSError(f"Cannot encode image: {file_path}")
    with atomic_destination(file_path) as temporary:
        encoded.tofile(temporary)

def delete_file(file_path: str) -> None:
    if os_path_exists(file_path): os_remove(file_path)

def check_if_file_is_video(file: str) -> bool:
    return os_path_splitext(file)[1].lower() in _supported_video_extensions_set

def prepare_output_image_filename(
        image_path:                 str,
        selected_output_path:       str,
        selected_AI_model:          str,
        selected_image_extension:   str,
        selected_sharpening_amount: float,
        source_root:                Optional[str] = None,
        selected_target_ratio:      str = "Auto",
        selected_workflow:          str = "Custom",
        ) -> str:

    output_path  = _build_output_path_base(image_path, selected_output_path, source_root)
    output_path += _build_name_suffix(
        selected_AI_model          = selected_AI_model,
        selected_sharpening_amount = selected_sharpening_amount,
        selected_target_ratio      = selected_target_ratio,
        selected_workflow          = selected_workflow,
    )
    output_path += selected_image_extension

    return output_path

def get_subprocess_startupinfo() -> Optional[subprocess_STARTUPINFO]:
    # Hide the child process (FFMPEG) console window on Windows; None elsewhere.
    if sys.platform != "win32":
        return None
    startupinfo = subprocess_STARTUPINFO()
    startupinfo.dwFlags |= subprocess_STARTF_USESHOWWINDOW
    return startupinfo

def count_ffmpeg_frames(stdout, counter: list) -> None:
    # FFMPEG -progress writes "frame=N" lines; keep the latest count in counter[0].
    for raw_line in stdout:
        line = raw_line.decode("utf-8", errors = "replace").strip()
        if line.startswith("frame="):
            try: counter[0] = int(line.split("=", 1)[1])
            except ValueError: pass

def collect_ffmpeg_errors(stderr, errors: deque[str]) -> None:
    # Keep the latest FFmpeg diagnostics so the UI can report the actual failure.
    for raw_line in stderr:
        line = raw_line.decode("utf-8", errors = "replace").strip()
        if line: errors.append(line)

def stop_ffmpeg_process(ffmpeg_process: subprocess_Popen) -> None:
    if ffmpeg_process.poll() is not None:
        return
    ffmpeg_process.terminate()
    try:
        ffmpeg_process.wait(timeout=10)
    except subprocess_TimeoutExpired:
        ffmpeg_process.kill()
        try:
            ffmpeg_process.wait(timeout=5)
        except subprocess_TimeoutExpired:
            pass

def run_ffmpeg_with_progress(
        command:          list[str],
        frame_counter:    list[int],
        total_frames:     int,
        status_prefix:    str,
        process_status_q: multiprocessing_Queue,
        event_stop:       multiprocessing_Event, # type: ignore
        startupinfo:      Optional[Any],
        idle_priority:    bool = False,
        ) -> Optional[subprocess_Popen]:
    # Run an FFMPEG command, reporting "<status_prefix> N%" progress until it finishes.
    ffmpeg_errors = deque(maxlen = 20)
    ffmpeg_process = subprocess_Popen(
        command,
        stdin       = subprocess_DEVNULL,
        stdout      = subprocess_PIPE,
        stderr      = subprocess_PIPE,
        startupinfo = startupinfo,
        bufsize     = 0,
    )

    if idle_priority:
        platform_services.set_idle_priority(ffmpeg_process.pid)

    progress_thread = Thread(target = count_ffmpeg_frames, args = (ffmpeg_process.stdout, frame_counter), daemon = True)
    error_thread    = Thread(target = collect_ffmpeg_errors, args = (ffmpeg_process.stderr, ffmpeg_errors), daemon = True)
    progress_thread.start()
    error_thread.start()
    while ffmpeg_process.poll() is None:
        if event_stop.is_set():
            print("[FFMPEG] Terminating early due to stop event")
            stop_ffmpeg_process(ffmpeg_process)
            progress_thread.join(timeout=5)
            error_thread.join(timeout=5)
            ffmpeg_process.ffmpeg_errors = list(ffmpeg_errors)
            return None
        percent = min(100, int((frame_counter[0] / total_frames) * 100)) if total_frames > 0 else 0
        write_process_status(process_status_q, f"{status_prefix} {percent}%")
        sleep(1)

    progress_thread.join(timeout=5)
    error_thread.join(timeout=5)
    ffmpeg_process.ffmpeg_errors = list(ffmpeg_errors)
    return ffmpeg_process

def sanitize_fps(frame_rate: float) -> float:
    # Fall back to 30 fps when the source reports an invalid/zero frame rate.
    return frame_rate if frame_rate and frame_rate > 0 else 30.0

def get_video_fps(video_path: str) -> float:
    video_capture = opencv_VideoCapture(video_path)
    frame_rate    = sanitize_fps(video_capture.get(CAP_PROP_FPS))
    video_capture.release()
    return frame_rate

# De-interlacing ----------------------

# Manual deinterlacing filters, all configured to:
#   - output one frame per input frame (send_frame / frame) so the total frame
#     count and the fps filter used during extraction remain unchanged
#   - auto-detect the field order (parity = auto)
#   - deinterlace every frame (deint = all), since the user forced the filter manually
DEINTERLACE_FILTERS = {
    # IVTC (Inverse Telecine): restores film sources (most movies / anime on DVD
    # and Blu-ray) from 29.97i telecine back to clean progressive frames.
    # fieldmatch rebuilds the original progressive frames, yadif cleans the
    # combed frames fieldmatch could not fix, decimate removes the duplicated
    # telecine frames. The fps filter appended by the extraction step restores
    # the original frame rate, so the total frame count stays unchanged.
    "IVTC":   "fieldmatch=mode=pcn_ub:combmatch=full,yadif=deint=interlaced,decimate",
    "Yadif":  "yadif=mode=send_frame:parity=auto:deint=all",
    "Bwdif":  "bwdif=mode=send_frame:parity=auto:deint=all",
    "W3fdif": "w3fdif=mode=frame:parity=auto:deint=all",
    "ESTdif": "estdif=mode=frame:parity=auto:deint=all",
}

# NVIDIA CUDA equivalents available in the bundled FFmpeg. IVTC, W3FDIF, and
# ESTDIF have no CUDA equivalent and deliberately stay on the CPU.
CUDA_DEINTERLACE_FILTERS = {
    "Yadif": "yadif_cuda=mode=send_frame:parity=auto:deint=all",
    "Bwdif": "bwdif_cuda=mode=send_frame:parity=auto:deint=all",
}

def is_cuda_deinterlace_filter(deinterlace_filter: str) -> bool:
    return deinterlace_filter in CUDA_DEINTERLACE_FILTERS.values()

# Filter used by the "Auto" mode when interlacing is detected (fast, good quality)
AUTO_DEINTERLACE_FILTER = DEINTERLACE_FILTERS["Bwdif"]

ACTIVE_PROBES = set()
PROBE_LOCK = Lock()


def communicate_with_cleanup(process, timeout):
    with PROBE_LOCK:
        ACTIVE_PROBES.add(process)
    try:
        return process.communicate(timeout=timeout)
    except subprocess_TimeoutExpired:
        process.kill()
        process.communicate()
        raise
    finally:
        with PROBE_LOCK:
            ACTIVE_PROBES.discard(process)


def is_video_interlaced(video_path: str) -> bool:
    # Detect interlaced video, supporting DVD / VCD / Blu-ray and generic files.
    startupinfo = get_subprocess_startupinfo()

    # 1. Primary check: the stream field order reported by ffprobe
    #    (tt/bb/tb/bt = interlaced, progressive = trusted progressive)
    field_order = ""
    try:
        probe_process = subprocess_Popen(
            [FFPROBE_EXE_PATH, "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=field_order", "-of", "csv=p=0", video_path],
            stdout     = subprocess_PIPE,
            stderr     = subprocess_DEVNULL,
            startupinfo = startupinfo,
        )
        probe_output, _ = communicate_with_cleanup(probe_process, 30)
        field_order     = probe_output.decode(errors = "ignore").strip().strip(",")

        if field_order in ("tt", "bb", "tb", "bt"): return True
        if field_order == "progressive":            return False
    except Exception as e:
        print(f"[Deinterlace] ffprobe field_order check failed: {e}")

    # 2. Fallback (only when the field order is unknown): analyze the first
    #    frames with the ffmpeg idet filter, since many DVD/Blu-ray rips and
    #    re-encoded files report an unreliable "unknown" field order
    try:
        idet_process = subprocess_Popen(
            [FFMPEG_EXE_PATH, "-nostdin", "-v", "info", "-i", video_path,
             "-vf", "idet", "-frames:v", "240", "-an", "-f", "null", "-"],
            stdout     = subprocess_DEVNULL,
            stderr     = subprocess_PIPE,
            startupinfo = startupinfo,
        )
        _, idet_output = communicate_with_cleanup(idet_process, 120)
        idet_output    = idet_output.decode(errors = "ignore") if idet_output else ""

        for line in idet_output.splitlines():
            if "Multi frame detection:" in line:
                values = line.split(":")[-1].split()
                if len(values) == 4:
                    tff, bff, progressive, _undetermined = (int(v) for v in values)
                    # Interlaced when the combing detector sees mostly interlaced frames
                    return (tff + bff) > 0 and (tff + bff) >= progressive
    except Exception as e:
        print(f"[Deinterlace] idet analysis failed: {e}")

    return False

def get_deinterlace_filter(selected_deinterlace: str, video_path: str, use_cuda: bool = False) -> str:
    # Return the ffmpeg deinterlacing filter to prepend to the extraction filter
    # chain, or "" when no deinterlacing must be applied.
    if selected_deinterlace == "Auto":
        if is_video_interlaced(video_path):
            deinterlace_filter = CUDA_DEINTERLACE_FILTERS["Bwdif"] if use_cuda else AUTO_DEINTERLACE_FILTER
            filter_name = deinterlace_filter.split("=")[0].capitalize()
            print(f"[Deinterlace] Interlaced video detected, applying auto deinterlacing ({filter_name})")
            return deinterlace_filter
        print("[Deinterlace] No interlacing detected (Auto mode)")
        return ""

    if selected_deinterlace == "OFF":
        return ""

    if use_cuda and selected_deinterlace in CUDA_DEINTERLACE_FILTERS:
        print(f"[Deinterlace] Using NVIDIA CUDA for {selected_deinterlace}")
        return CUDA_DEINTERLACE_FILTERS[selected_deinterlace]

    if use_cuda and selected_deinterlace in DEINTERLACE_FILTERS:
        print(f"[Deinterlace] {selected_deinterlace} has no NVIDIA CUDA implementation; using CPU")

    return DEINTERLACE_FILTERS.get(selected_deinterlace, "")

def resolve_deinterlace_pipeline(
        selected_deinterlace: str,
        video_path:           str,
        use_nvidia:           bool,
        ) -> tuple[str, bool]:
    deinterlace_filter = get_deinterlace_filter(
        selected_deinterlace,
        video_path,
        use_cuda = use_nvidia,
    )
    return deinterlace_filter, is_cuda_deinterlace_filter(deinterlace_filter)

def get_video_frame_source(video_path: str, work_directory: str, deinterlace_filter: str) -> str:
    # Frame extraction uses a lossless intermediate only when a filter transforms the source.
    if not deinterlace_filter: return video_path
    return os_path_join(work_directory, "Deinterlaced.mkv")

def build_deinterlaced_video_command(
        source_video_path:       str,
        deinterlaced_video_path: str,
        deinterlace_filter:      str,
        use_cuda:                bool = False,
        ) -> list[str]:
    command = [
        FFMPEG_EXE_PATH,
        "-y",
        "-loglevel", "error",
        "-progress", "pipe:1",
        "-nostats",
        "-threads",  "0",
    ]
    if use_cuda:
        command.extend(["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"])

    return command + [
        "-i",   source_video_path,
        "-vf",  f"{deinterlace_filter},hwdownload,format=nv12" if use_cuda else deinterlace_filter,
        "-an",
        "-c:v", "ffv1",
        deinterlaced_video_path,
    ]

def get_video_sample_aspect_ratio(video_path: str) -> float:
    # Anamorphic sources (DVD/HDV) store e.g. 720x480 with SAR 8:9, so players show
    # them as 4:3. Return the sample (pixel) aspect ratio, 1.0 for square pixels,
    # unknown ("0:1") or when probing fails.
    try:
        probe_process = subprocess_Popen(
            [FFPROBE_EXE_PATH, "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=sample_aspect_ratio", "-of", "csv=p=0", video_path],
            stdout      = subprocess_PIPE,
            stderr      = subprocess_DEVNULL,
            startupinfo = get_subprocess_startupinfo(),
        )
        probe_output, _ = communicate_with_cleanup(probe_process, 10)
        value           = probe_output.decode(errors = "ignore").strip().strip(",").split(",")[0]
        if ":" in value:
            numerator, _, denominator = value.partition(":")
            numerator   = float(numerator)
            denominator = float(denominator)
            if numerator > 0 and denominator > 0: return numerator / denominator
    except Exception as e:
        print(f"[Resolution] ffprobe SAR check failed: {e}")
    return 1.0

def get_square_pixel_dimensions(width: int, height: int, sample_aspect_ratio: float) -> tuple[int, int]:
    # Convert storage dimensions to square-pixel (display) dimensions.
    # Video encoders require even sizes.
    if sample_aspect_ratio <= 0 or abs(sample_aspect_ratio - 1.0) < 0.01: return width, height
    display_width = round(width * sample_aspect_ratio)
    if display_width % 2 != 0: display_width += 1
    return display_width, height

def get_video_display_resolution(video_path: str) -> tuple[int, int]:
    # Storage frame dimensions corrected for anamorphic sources (SAR != 1:1)
    video_capture = opencv_VideoCapture(video_path)
    width         = round(video_capture.get(CAP_PROP_FRAME_WIDTH))
    height        = round(video_capture.get(CAP_PROP_FRAME_HEIGHT))
    video_capture.release()
    return get_square_pixel_dimensions(width, height, get_video_sample_aspect_ratio(video_path))

def get_square_pixel_filter(width: int, height: int, sample_aspect_ratio: float) -> str:
    # ffmpeg filter that stretches anamorphic frames to square pixels, "" when not needed
    display_width, display_height = get_square_pixel_dimensions(width, height, sample_aspect_ratio)
    if (display_width, display_height) == (width, height): return ""
    return f"scale={display_width}:{display_height},setsar=1"

def get_pre_clean_filter(selected_pre_clean: str) -> str:
    if not selected_pre_clean or selected_pre_clean == "OFF":
        return ""
    has_deblock = platform_services.ffmpeg_has_filter(FFMPEG_EXE_PATH, "deblock")
    has_ata     = platform_services.ffmpeg_has_filter(FFMPEG_EXE_PATH, "atadenoise")
    if selected_pre_clean == "MPEG Light":
        return "deblock=filter=weak:block=4" if has_deblock else "hqdn3d=1.2:1.2:2:2"
    if selected_pre_clean == "MPEG Cel":
        parts = []
        if has_deblock:
            parts.append("deblock=filter=weak:block=4")
        else:
            parts.append("hqdn3d=1.2:1.2:2:2")
        if has_ata:
            parts.append("atadenoise=0a=0.02:0b=0.04:1a=0.02:1b=0.04:2a=0.02:2b=0.04")
        return ",".join(parts)
    return ""

def get_target_ratio_dimensions(
        width:                 int,
        height:                int,
        selected_target_ratio: str,
        sample_aspect_ratio:   float = 1.0,
        preserve_sar_pixels:   bool = False,
        ) -> tuple[int, int]:
    # Frame dimensions the pipeline must produce for the chosen Target ratio:
    #  - "Auto":     SAR-corrected display dimensions (default behaviour)
    #  - "Original": stored dimensions as-is, ignoring any SAR flag
    #  - "1:1" etc.: forced ratio, matched to orientation
    if selected_target_ratio in TARGET_RATIOS:
        ratio = TARGET_RATIOS[selected_target_ratio]
        if preserve_sar_pixels:
            target_dar = ratio if width >= height else 1.0 / ratio
            return workflow_engine.calc_preserved_sar_dims(width, height, target_dar)
        if width >= height:
            target_width = round(height * ratio)
            if target_width % 2 != 0: target_width += 1
            return target_width, height
        target_height = round(width * ratio)
        if target_height % 2 != 0: target_height += 1
        return width, target_height
    if selected_target_ratio == "Original": return width, height
    if preserve_sar_pixels and sample_aspect_ratio > 0 and abs(sample_aspect_ratio - 1.0) >= 0.01:
        target_dar = (width * sample_aspect_ratio) / max(1, height)
        return workflow_engine.calc_preserved_sar_dims(width, height, target_dar)
    return get_square_pixel_dimensions(width, height, sample_aspect_ratio)

def get_ratio_lock_filter(
        width:                 int,
        height:                int,
        sample_aspect_ratio:   float,
        selected_target_ratio: str,
        preserve_sar_pixels:   bool = False,
        ) -> str:
    # Keep exact "scale=W:H,setsar=1" when preserve_sar_pixels=False for backward compatibility.
    target_width, target_height = get_target_ratio_dimensions(
        width, height, selected_target_ratio, sample_aspect_ratio, preserve_sar_pixels=preserve_sar_pixels
    )
    if (target_width, target_height) == (width, height): return ""
    if preserve_sar_pixels:
        return f"scale={target_width}:{target_height}:flags=lanczos,setsar=1"
    return f"scale={target_width}:{target_height},setsar=1"

def get_ratio_locked_video_resolution(
        video_path:            str,
        selected_target_ratio: str,
        preserve_sar_pixels:   bool = False,
        ) -> tuple[int, int]:
    video_capture = opencv_VideoCapture(video_path)
    width         = round(video_capture.get(CAP_PROP_FRAME_WIDTH))
    height        = round(video_capture.get(CAP_PROP_FRAME_HEIGHT))
    video_capture.release()
    return get_target_ratio_dimensions(
        width, height, selected_target_ratio, get_video_sample_aspect_ratio(video_path),
        preserve_sar_pixels=preserve_sar_pixels,
    )

def resize_image_to_ratio(
        image:                 numpy_ndarray,
        selected_target_ratio: str,
        preserve_sar_pixels:   bool = False,
        ) -> numpy_ndarray:
    height, width = get_image_resolution(image)
    target_width, target_height = get_target_ratio_dimensions(
        width, height, selected_target_ratio, preserve_sar_pixels=preserve_sar_pixels
    )
    if (target_width, target_height) == (width, height): return image
    interpolation = INTER_CUBIC if preserve_sar_pixels else INTER_AREA
    return opencv_resize(image, (target_width, target_height), interpolation = interpolation)

# Media properties / thumbnail cache --------------------
# Reading media properties and extracting thumbnails are expensive blocking calls
# (OpenCV video open, ffprobe SAR check, full image decode) and the file cards are
# fully re-rendered whenever a file is added or removed. Results are cached per
# file (path + modification time) so re-rendering the list stays responsive.

MEDIA_PROPERTIES_CACHE = FileLRU()
FILE_ICON_CACHE = FileLRU()
PREVIEW_CACHE = FileLRU()
PREVIEW_CACHE_LOCK = Lock()

def get_file_cache_key(file_path: str) -> tuple:
    try:    return file_path, os_path_getmtime(file_path)
    except OSError: return file_path, 0.0

def _drop_stale_cache_entries(cache: dict, file_path: str, cache_key: tuple) -> None:
    if isinstance(cache, FileLRU):
        cache.drop_stale(file_path, cache_key)
        return
    for key in [key for key in cache if key[0] == file_path and key != cache_key]:
        del cache[key]

def read_media_properties(file_path) -> tuple[bool, int, int, int, float]:
    # Dimensions shown follow the Target ratio option (Auto -> SAR-corrected
    # display size, Original -> stored size, forced ratio -> locked dimensions),
    # matching what the pipeline will produce
    target_ratio = app_state.preferences.target_ratio if app_state is not None else target_ratio_list[0]
    if check_if_file_is_video(file_path):
        width, height = get_ratio_locked_video_resolution(file_path, target_ratio)
        cap           = opencv_VideoCapture(file_path)
        num_frames    = int(cap.get(CAP_PROP_FRAME_COUNT))
        frame_rate    = sanitize_fps(cap.get(CAP_PROP_FPS))
        cap.release()
        return True, width, height, num_frames, frame_rate

    height, width = get_image_resolution(image_read(file_path))
    return False, width, height, 0, 0.0

def read_media_properties_cached(file_path) -> tuple[bool, int, int, int, float]:
    # The cache key includes the Target ratio: shown dimensions depend on it
    target_ratio = app_state.preferences.target_ratio if app_state is not None else target_ratio_list[0]
    cache_key = (*get_file_cache_key(file_path), target_ratio)
    _drop_stale_cache_entries(MEDIA_PROPERTIES_CACHE, file_path, cache_key)
    if cache_key not in MEDIA_PROPERTIES_CACHE:
        MEDIA_PROPERTIES_CACHE[cache_key] = read_media_properties(file_path)
    return MEDIA_PROPERTIES_CACHE[cache_key]

def build_file_icon(file_path):
    max_size = 60

    if check_if_file_is_video(file_path):
        video_cap    = opencv_VideoCapture(file_path)
        ret, frame   = video_cap.read()
        video_cap.release()
        if not ret or frame is None:
            return CTkImage(pillow_image_open(find_by_relative_path(f"Assets{os_separator}info_icon.png")), size=(60, 60))
        source_icon = opencv_cvtColor(frame, COLOR_BGR2RGB)
    else:
        source_icon = opencv_cvtColor(image_read(file_path), COLOR_BGR2RGB)

    ratio       = min(max_size / source_icon.shape[0], max_size / source_icon.shape[1])
    new_width   = max(1, int(source_icon.shape[1] * ratio))
    new_height  = max(1, int(source_icon.shape[0] * ratio))
    source_icon = opencv_resize(source_icon,(new_width, new_height))
    ctk_icon    = CTkImage(pillow_image_fromarray(source_icon, mode="RGB"), size = (new_width, new_height))

    return ctk_icon

def get_file_icon_cached(file_path):
    cache_key = get_file_cache_key(file_path)
    _drop_stale_cache_entries(FILE_ICON_CACHE, file_path, cache_key)
    if cache_key not in FILE_ICON_CACHE:
        FILE_ICON_CACHE[cache_key] = build_file_icon(file_path)
    return FILE_ICON_CACHE[cache_key]


def load_media_preview(file_path):
    """Read one source off the UI thread. Return only plain data and PIL pixels."""
    key = get_file_cache_key(file_path)
    with PREVIEW_CACHE_LOCK:
        if key in PREVIEW_CACHE:
            return PREVIEW_CACHE[key]
    is_video = check_if_file_is_video(file_path)
    if is_video:
        cap = opencv_VideoCapture(file_path)
        try:
            width = round(cap.get(CAP_PROP_FRAME_WIDTH))
            height = round(cap.get(CAP_PROP_FRAME_HEIGHT))
            frames = int(cap.get(CAP_PROP_FRAME_COUNT))
            fps = sanitize_fps(cap.get(CAP_PROP_FPS))
            ok, pixels = cap.read()
            if not ok:
                pixels = None
        finally:
            cap.release()
        sar = get_video_sample_aspect_ratio(file_path)
    else:
        pixels = image_read(file_path)
        height, width = pixels.shape[:2]
        frames, fps, sar = 0, 0.0, 1.0
    if width <= 0 or height <= 0:
        raise ValueError("Cannot read media dimensions")
    icon = None
    if pixels is not None:
        scale = min(60 / pixels.shape[1], 60 / pixels.shape[0])
        pixels = opencv_resize(pixels, (max(1, round(pixels.shape[1] * scale)),
                                       max(1, round(pixels.shape[0] * scale))))
        if pixels.dtype != uint8:
            pixels = numpy_clip(pixels / (257 if str(pixels.dtype) == "uint16" else 1), 0, 255).astype(uint8)
        pixels = opencv_cvtColor(pixels, COLOR_GRAY2RGB if pixels.ndim == 2 else COLOR_BGR2RGB)
        icon = pillow_image_fromarray(pixels)
    data = dict(key=key, is_video=is_video, width=width, height=height,
                frames=frames, fps=fps, sar=sar, icon=icon)
    with PREVIEW_CACHE_LOCK:
        PREVIEW_CACHE[key] = data
    return data


def scan_resume_progress(target_directory):
    counts = []
    for name in ("Raw", "Upscale"):
        try:
            with os_scandir(os_path_join(target_directory, name)) as entries:
                counts.append(sum(1 for entry in entries if entry.name.endswith(".jpg")
                                  and (name != "Raw" or entry.name.startswith("frame_"))))
        except OSError:
            return None
    return min(100, int(counts[1] / counts[0] * 100)) if counts[0] else None

def build_video_frame_extraction_command(
        video_path:          str,
        output_pattern:      str,
        video_fps:           float,
        pixel_aspect_filter: str = "",
        pre_clean_filter:    str = "",
        ) -> list[str]:
    # The lossless FFV1 intermediate is decoded in software. Automatic hardware
    # decode can select Vulkan, which cannot feed the CPU fps/MJPEG chain.
    filters = [f for f in (pre_clean_filter, pixel_aspect_filter, f"fps={video_fps}") if f]
    video_filter = ",".join(filters)
    return [
        FFMPEG_EXE_PATH,
        "-y",
        "-loglevel",   "error",
        "-progress",   "pipe:1",
        "-nostats",
        "-threads",    "0",
        "-err_detect", "ignore_err",
        "-i",          video_path,
        "-vf",         video_filter,
        "-an",
        "-qscale:v",   "3",
        output_pattern,
    ]

# Target resolution --------------------

def get_target_resolution_height(selected_target_resolution: str) -> int:
    # Return the target size for a preset ("720p" -> 720), 0 = OFF.
    # The size is matched on the short side: the height for landscape files,
    # the width for portrait ones.
    return RESOLUTION_TARGET_HEIGHTS.get(selected_target_resolution, 0)

def calculate_output_factor_for_target(
        source_width:        int,
        source_height:       int,
        input_resize_factor: float,
        upscale_factor:      int,
        target_size:         int,
        ) -> float:
    # Output scale factor that brings the short side of the frame to the target size
    # (height for landscape files, width for portrait ones):
    # short_side * input% * model_x * output% = target  =>  output% = target / (short_side * input% * model_x)
    source_short_side    = min(source_width, source_height)
    ai_output_short_side = source_short_side * input_resize_factor * upscale_factor
    if ai_output_short_side <= 0 or target_size <= 0: return 1.0
    return target_size / ai_output_short_side

def get_image_resolution(image: numpy_ndarray) -> tuple:
    # Return height x width
    return image.shape[0], image.shape[1] 

def get_image_mode(image: numpy_ndarray) -> str:
    shape = image.shape
    if len(shape) == 2:                      return "Grayscale"
    elif len(shape) == 3 and shape[2] == 3:  return "RGB"
    elif len(shape) == 3 and shape[2] == 4:  return "RGBA"

def resize_with_factor(image: numpy_ndarray, factor: float, interpolation: int) -> numpy_ndarray:
    # Resize by a scale factor, forcing even width/height (required by video encoders).
    height, width = get_image_resolution(image)
    new_width  = int(width  * factor)
    new_height = int(height * factor)
    if new_width  % 2 != 0: new_width  += 1
    if new_height % 2 != 0: new_height += 1
    return opencv_resize(image, (new_width, new_height), interpolation = interpolation)

def resize_with_output_factor(image: numpy_ndarray, output_resize_factor: float) -> numpy_ndarray:
    return resize_with_factor(image, output_resize_factor, INTER_LINEAR)

def convert_to_output_depth(image: numpy_ndarray, file_extension: str) -> numpy_ndarray:
    """Keep 16-bit depth for PNG/TIFF; convert uint16 to 8-bit for JPG/BMP/WebP."""
    if image.dtype != uint16:
        return image
    if file_extension.lower() in (".png", ".tiff", ".tif"):
        return image
    return numpy_clip((image.astype(float32) / 257.0) + 0.5, 0, 255).astype(uint8)

def sharpen_and_save(
        target_path:    str,
        upscaled_image: numpy_ndarray,
        amount:         float,
        file_extension: str = ".jpg"
        ) -> None:
    # Unsharp mask on the AI output only: no original-image pixels are reinjected, so no
    # source noise/compression artifacts can leak back into the result.
    try:
        output_depth = CV_16U if upscaled_image.dtype == uint16 else CV_8U
        blurred = opencv_GaussianBlur(upscaled_image, (0, 0), sigmaX = 1.2)
        result  = opencv_addWeighted(upscaled_image, 1 + amount, blurred, -amount, 0, dtype = output_depth)
        image_write(target_path, result, file_extension)

    except Exception as exception:
        print(f"[{app_name}] AI sharpening failed, saving unsharpened upscaled image: {exception}")
        image_write(target_path, upscaled_image, file_extension)



# Upscale pipeline --------------------

def prevent_sleep() -> None:
    platform_services.prevent_sleep()

def allow_sleep() -> None:
    platform_services.allow_sleep()

def show_completion_notification() -> None:
    platform_services.notify_completion(app_name, "All files completed! :)", LOGO_PNG_PATH)

def check_upscale_steps() -> None:
    # This thread never calls Tk. Terminal events are never discarded.
    while not app_state.status_stop.is_set():
        try:
            actual_step = app_state.process_status_q.get(timeout=0.2)
        except Empty:
            process = app_state.process_upscale_orchestrator
            if process is not None and process.exitcode is not None:
                app_state.ui_events.put(("status", f"{ERROR_STATUS} Worker exited without a final status (code {process.exitcode})"))
                return
            continue
        except (EOFError, OSError):
            return
        if isinstance(actual_step, dict):
            app_state.ui_events.put(("file_completed", actual_step))
            continue
        app_state.ui_events.put(("status", actual_step))
        if actual_step in (CLOSE_APP_STATUS, STOP_STATUS, COMPLETED_STATUS) or ERROR_STATUS in actual_step:
            return
        
def write_process_status(process_status_q: multiprocessing_Queue, step: str) -> None:
    print(step)
    process_status_q.put(str(step))


def handle_ui_event(kind, payload):
    if kind == "file_completed":
        if app_state.active_config is not None:
            key = _completed_video_key(payload["path"], app_state.active_config, payload["source_key"])
            app_state.completed_video_files.add(key)
        return
    if kind == "cleanup_failed":
        app_state.stopping = False
        app_state.info_message.set(f"Cleanup incomplete; press STOP to retry: {payload}")
        return
    if kind == "stopped":
        app_state.process_upscale_orchestrator = None
        app_state.stopping = False
        if app_state.status_thread is not None:
            app_state.status_thread.join(timeout=0)
        allow_sleep()
        if app_state.closing:
            cancel_tk_callbacks(app_state.window)
            app_state.ui_closed = True
            app_state.window.destroy()
            return
        App.place_upscale_button()
        if app_state.file_widget is not None:
            app_state.file_widget.resume_cache.clear()
            for future in app_state.file_widget.pending_resume.values():
                future.cancel()
            app_state.file_widget.pending_resume.clear()
            app_state.file_widget.clear_active_highlight()
        update_file_widget(1, 2, 3)
        if payload == COMPLETED_STATUS:
            app_state.info_message.set("All files completed! :)")
            show_completion_notification()
        elif ERROR_STATUS in payload:
            app_state.info_message.set("Error while upscaling :(")
            show_error_message(payload.replace(ERROR_STATUS, "").strip())
        else:
            app_state.info_message.set("Upscaling stopped")
        return
    if app_state.closing or app_state.stopping:
        return
    if payload == COMPLETED_STATUS or payload == STOP_STATUS or ERROR_STATUS in payload:
        stop_upscale_process(payload)
        return
    app_state.info_message.set(payload)
    try:
        number = int(payload.split('.')[0])
        if app_state.file_widget is not None:
            app_state.file_widget.highlight_active_file(number)
            if 0 < number <= len(app_state.file_widget.file_list):
                path = app_state.file_widget.file_list[number - 1]
                app_state.file_widget.resume_cache.pop(_completed_video_key(path), None)
    except (ValueError, IndexError):
        pass

def poll_realtime_logs() -> None:
    if app_state is None or app_state.process_log_q is None: return
    started = timer()
    for _ in range(50):
        try:
            kind, payload = app_state.ui_events.get_nowait()
        except Empty:
            break
        handle_ui_event(kind, payload)
        if app_state.ui_closed:
            return
        if timer() - started > 0.004:
            break
    updated = False
    for _ in range(80):
        try:
            app_state.log_buffer.append(app_state.process_log_q.get_nowait())
            updated = True
        except Empty:
            break
        if timer() - started > 0.008:
            break

    if updated and app_state.log_window is not None and app_state.log_window.winfo_exists():
        app_state.log_window.render()
    app_state.window.after(100, poll_realtime_logs)

def stop_upscale_process(reason=STOP_STATUS) -> None:
    if app_state.stopping:
        return
    app_state.stopping = True
    app_state.status_stop.set()
    app_state.info_message.set("Closing…" if app_state.closing else "Finalizing…" if reason == COMPLETED_STATUS else "Stopping…")
    process = app_state.process_upscale_orchestrator
    def finish():
        children = []
        try:
            if app_state.closing:
                with PROBE_LOCK:
                    probes = tuple(ACTIVE_PROBES)
                for probe in probes:
                    if probe.poll() is None:
                        probe.kill()
                        probe.wait(timeout=3)
            if process is not None and process.is_alive():
                try:
                    children = psutil_Process(process.pid).children(recursive=True)
                except psutil_NoSuchProcess:
                    pass
            app_state.event_stop_upscale_process.set()
            if process is not None and process.pid is not None:
                process.join(timeout=5)
                if process.is_alive():
                    try:
                        children.extend(psutil_Process(process.pid).children(recursive=True))
                    except psutil_NoSuchProcess:
                        pass
                    process.kill()
                    process.join(timeout=3)
                if process.is_alive():
                    raise RuntimeError("Upscale process has not exited")
            for child in children:
                try:
                    if child.is_running():
                        child.kill()
                        child.wait(timeout=3)
                except psutil_NoSuchProcess:
                    pass
            for queue in (app_state.process_status_q, app_state.video_frames_and_info_q):
                while True:
                    try:
                        queue.get_nowait()
                    except Empty:
                        break
            if app_state.status_thread is not None:
                app_state.status_thread.join(timeout=1)
                if app_state.status_thread.is_alive():
                    raise RuntimeError("Status monitor has not exited")
            if process is not None:
                process.close()
        except Exception as error:
            app_state.ui_events.put(("cleanup_failed", str(error)))
        else:
            app_state.ui_events.put(("stopped", reason))
    Thread(target=finish, name="upscale-cleanup", daemon=True).start()

def stop_button_command() -> None:
    stop_upscale_process()

# ORCHESTRATOR

def upscale_button_command() -> None:
    if app_state.closing or app_state.starting or app_state.stopping or app_state.process_upscale_orchestrator is not None:
        return
    processing_config = build_processing_config()
    if processing_config is None:
        return
    app_state.starting = True
    app_state.info_message.set("Checking output drive…")
    try:
        future = app_state.ui_jobs.submit(check_disk_space, processing_config.selected_output_path, processing_config.selected_file_list)
    except Full:
        app_state.starting = False
        app_state.info_message.set("Preview workers busy; try UPSCALE again")
        return
    def collect():
        if app_state.closing:
            future.cancel()
            app_state.starting = False
            return
        if not future.done():
            app_state.window.after(50, collect)
            return
        app_state.starting = False
        try:
            warning = future.result()
            if warning is not None:
                app_state.info_message.set("Not enough disk space")
                show_disk_space_error_message(warning)
            else:
                start_upscale(processing_config)
        except Exception as error:
            app_state.info_message.set(f"Cannot start: {error}")
            if app_state.process_upscale_orchestrator is not None:
                stop_upscale_process(f"{ERROR_STATUS} {error}")
    app_state.window.after(50, collect)


def start_upscale(processing_config):

    if processing_config is not None:
        app_state.info_message.set("Loading")

        print("=" * 50)
        print("> Starting upscale:")
        print(f"    Files to upscale: {len(processing_config.selected_file_list)}")
        print(f"    Output path: {processing_config.selected_output_path}")
        print(f"    Selected AI model: {processing_config.selected_AI_model}")
        print(f"    Sharpening amount: {processing_config.selected_sharpening_amount}")
        print(f"    AI multithreading: {processing_config.selected_AI_multithreading}")
        print(f"    Selected GPU: {processing_config.selected_gpu}")
        print(f"    Tiles resolution for selected GPU VRAM: {processing_config.tiles_resolution}x{processing_config.tiles_resolution}px")
        print(f"    Selected image output extension: {processing_config.selected_image_extension}")
        print(f"    Selected video output extension: {processing_config.selected_video_extension}")
        encoding = processing_config.selected_encoding
        print(f"    Selected video output codec: {encoding.encoder} ({encoding.codec})")
        print(f"    Encoding quality: {encoding.quality_mode} {encoding.quality_value}")
        print(f"    Encoding preset/tune: {encoding.preset} / {encoding.tune}")
        print(f"    Encoding pixel format: {build_pixel_format(encoding)} | keyframe interval: {encoding.keyframe_interval}")
        print(f"    Encoding audio: {encoding.audio_codec} {encoding.audio_bitrate}kbit ({encoding.audio_channels}) | subtitles: {encoding.keep_subtitles} | faststart: {encoding.faststart}")
        print(f"    Scale filter: {encoding.scale_filter} | Color matrix: {encoding.color_matrix}")
        if encoding.extra_args: print(f"    Encoding extra ffmpeg args: {' '.join(encoding.extra_args)}")
        print(f"    Input resize factor: {int(processing_config.input_resize_factor * 100)}%")
        print(f"    Output resize factor: {int(processing_config.output_resize_factor * 100)}%")
        print(f"    Workflow: {processing_config.selected_workflow} | Stage 2: {processing_config.selected_stage2_model}")
        print(f"    Video pipeline: {processing_config.selected_video_pipeline} | Concurrent tasks: {processing_config.selected_concurrency}")
        print(f"    Save frames: {processing_config.selected_keep_frames}")
        print(f"    Deinterlacing: {processing_config.selected_deinterlace} | Pre-clean: {processing_config.selected_pre_clean}")
        print(f"    Target resolution: {processing_config.selected_target_resolution}")
        print(f"    Target ratio: {processing_config.selected_target_ratio} (preserve SAR: {processing_config.preserve_sar_pixels})")
        print("=" * 50)

        App.place_stop_button()

        app_state.active_config = processing_config
        app_state.completed_video_files.clear()
        app_state.status_stop.clear()
        app_state.event_stop_upscale_process.clear()

        app_state.process_upscale_orchestrator = multiprocessing_Process(
            target = upscale_orchestrator,
            args = (
                app_state.process_status_q,
                app_state.video_frames_and_info_q,
                app_state.event_stop_upscale_process,
                app_state.process_log_q,
                processing_config.selected_file_list,
                processing_config.source_root,
                processing_config.selected_output_path,
                processing_config.selected_AI_model,
                processing_config.selected_AI_multithreading,
                processing_config.input_resize_factor,
                processing_config.output_resize_factor,
                processing_config.selected_gpu,
                processing_config.use_nvidia_deinterlace,
                processing_config.tiles_resolution,
                processing_config.selected_sharpening_amount,
                processing_config.selected_keep_frames,
                processing_config.selected_deinterlace,
                processing_config.selected_target_resolution,
                processing_config.selected_target_ratio,
                processing_config.selected_image_extension,
                processing_config.selected_video_extension,
                processing_config.selected_encoding,
                processing_config.selected_concurrency,
                processing_config.selected_workflow,
                processing_config.selected_stage2_model,
                processing_config.selected_pre_clean,
                processing_config.selected_video_pipeline,
                processing_config.preserve_sar_pixels,
                processing_config.vram_gb,
            )
        )
        prevent_sleep()
        app_state.process_upscale_orchestrator.start()

        app_state.status_thread = Thread(target=check_upscale_steps, name="upscale-status", daemon=True)
        app_state.status_thread.start()

def _run_file_batch(
        process_status_q,
        video_frames_and_info_q,
        event_stop_upscale_process,
        process_log_q,
        file_list:                  list[str],
        first_file_number:          int,
        source_root,
        selected_output_path,
        selected_AI_model,
        selected_AI_multithreading: int,
        input_resize_factor:        float,
        output_resize_factor:       float,
        selected_gpu,
        use_nvidia_deinterlace:     bool,
        tiles_resolution:           int,
        selected_sharpening_amount: float,
        selected_keep_frames:       bool,
        selected_deinterlace:       str,
        selected_target_resolution: str,
        selected_target_ratio:      str,
        selected_image_extension:   str,
        selected_video_extension:   str,
        selected_encoding:          EncodingSettings,
        selected_workflow:          str = "Custom",
        selected_stage2_model:      str = "OFF",
        selected_pre_clean:         str = "OFF",
        selected_video_pipeline:    str = "On disk",
        preserve_sar_pixels:        bool = False,
        vram_gb:                    int = 4,
        ) -> None:
    if video_frames_and_info_q is None:
        # A Manager proxy, not a raw Queue: spawn has no fork inheritance for Pool workers.
        video_frames_and_info_q = multiprocessing_Manager().Queue(maxsize=64)
    configure_realtime_logging(process_log_q)

    effective_model_chain = (
        workflow_engine.format_model_chain([selected_AI_model, selected_stage2_model])
        if selected_stage2_model and selected_stage2_model != "OFF" and "+" not in selected_AI_model
        else selected_AI_model
    )

    try:
        AI_instance_for_images = None

        how_many_files = len(file_list)
        for _index in range(how_many_files):
            if event_stop_upscale_process.is_set(): return

            file_path   = file_list[_index]
            source_key  = get_file_cache_key(file_path)
            file_number = first_file_number + _index

            # One bad file must not abort the rest of the batch.
            try:
                if not os_path_exists(file_path):
                    raise FileNotFoundError(f"File not found (moved, renamed or deleted?): {file_path}")

                if check_if_file_is_video(file_path):
                    if selected_video_pipeline == "In-memory":
                        upscale_video_in_memory(
                            process_status_q           = process_status_q,
                            event_stop_upscale_process = event_stop_upscale_process,
                            video_path                 = file_path,
                            file_number                = file_number,
                            selected_output_path       = selected_output_path,
                            selected_AI_model          = effective_model_chain,
                            selected_sharpening_amount = selected_sharpening_amount,
                            selected_AI_multithreading = selected_AI_multithreading,
                            selected_gpu               = selected_gpu,
                            use_nvidia_deinterlace     = use_nvidia_deinterlace,
                            input_resize_factor        = input_resize_factor,
                            output_resize_factor       = output_resize_factor,
                            tiles_resolution           = tiles_resolution,
                            selected_video_extension   = selected_video_extension,
                            selected_encoding          = selected_encoding,
                            selected_deinterlace       = selected_deinterlace,
                            selected_target_resolution = selected_target_resolution,
                            selected_target_ratio      = selected_target_ratio,
                            source_root                = source_root,
                            selected_workflow          = selected_workflow,
                            selected_pre_clean         = selected_pre_clean,
                            preserve_sar_pixels        = preserve_sar_pixels,
                            vram_gb                    = vram_gb,
                        )
                    else:
                        upscale_video(
                            process_status_q            = process_status_q,
                            video_frames_and_info_q     = video_frames_and_info_q,
                            event_stop_upscale_process  = event_stop_upscale_process,
                            video_path                  = file_path,
                            file_number                 = file_number,
                            selected_output_path        = selected_output_path,
                            selected_AI_model           = effective_model_chain,
                            selected_sharpening_amount  = selected_sharpening_amount,
                            selected_AI_multithreading  = selected_AI_multithreading,
                            selected_gpu                = selected_gpu,
                            use_nvidia_deinterlace      = use_nvidia_deinterlace,
                            input_resize_factor         = input_resize_factor,
                            output_resize_factor        = output_resize_factor,
                            tiles_resolution            = tiles_resolution,
                            selected_video_extension    = selected_video_extension,
                            selected_encoding           = selected_encoding,
                            selected_keep_frames        = selected_keep_frames,
                            selected_deinterlace        = selected_deinterlace,
                            selected_target_resolution  = selected_target_resolution,
                            selected_target_ratio       = selected_target_ratio,
                            source_root                 = source_root,
                            process_log_q               = process_log_q,
                            selected_workflow           = selected_workflow,
                            selected_pre_clean          = selected_pre_clean,
                            preserve_sar_pixels         = preserve_sar_pixels,
                            vram_gb                     = vram_gb,
                        )
                else:
                    if AI_instance_for_images is None:
                        AI_instance_for_images = AI_upscale(
                            effective_model_chain,
                            selected_gpu,
                            input_resize_factor,
                            tiles_resolution,
                            vram_gb = vram_gb,
                        )

                    upscale_image(
                        process_status_q           = process_status_q,
                        image_path                 = file_path,
                        file_number                = file_number,
                        selected_output_path       = selected_output_path,
                        AI_instance                = AI_instance_for_images,
                        selected_AI_model          = effective_model_chain,
                        selected_image_extension   = selected_image_extension,
                        input_resize_factor        = input_resize_factor,
                        output_resize_factor       = output_resize_factor,
                        selected_target_resolution = selected_target_resolution,
                        selected_target_ratio      = selected_target_ratio,
                        selected_sharpening_amount = selected_sharpening_amount,
                        source_root                = source_root,
                        selected_workflow          = selected_workflow,
                        preserve_sar_pixels        = preserve_sar_pixels,
                    )

                if check_if_file_is_video(file_path) and not event_stop_upscale_process.is_set():
                    process_status_q.put(dict(path=file_path, source_key=source_key))

            except Exception as file_error:
                if event_stop_upscale_process.is_set():
                    raise
                write_process_status(process_status_q, f"{ERROR_STATUS} [{file_number}] {os_path_basename(file_path)}: {file_error}")
                print(f"[Batch] file {file_number} failed, continuing: {file_error}", flush=True)
                continue

    except Exception as exception:
        error_message = str(exception)
        write_process_status(process_status_q, f"{ERROR_STATUS} {error_message}")

def upscale_orchestrator(
        process_status_q:           multiprocessing_Queue,
        video_frames_and_info_q:    multiprocessing_Queue,
        event_stop_upscale_process: multiprocessing_Event, # type: ignore
        process_log_q,

        selected_file_list:         list[str],
        source_root:                Optional[str],
        selected_output_path:       str,
        selected_AI_model:          str,
        selected_AI_multithreading: int,
        input_resize_factor:        float,
        output_resize_factor:       float,
        selected_gpu:               str,
        use_nvidia_deinterlace:     bool,
        tiles_resolution:           int,
        selected_sharpening_amount: float,
        selected_keep_frames:       bool,
        selected_deinterlace:       str,
        selected_target_resolution: str,
        selected_target_ratio:      str,
        selected_image_extension:   str,
        selected_video_extension:   str,
        selected_encoding:          EncodingSettings,
        selected_concurrency:       int = 1,
        selected_workflow:          str = "Custom",
        selected_stage2_model:      str = "OFF",
        selected_pre_clean:         str = "OFF",
        selected_video_pipeline:    str = "On disk",
        preserve_sar_pixels:        bool = False,
        vram_gb:                    int = 4,
        ) -> None:
    configure_realtime_logging(process_log_q)

    try:
        tasks = max(1, min(int(selected_concurrency or 1), len(selected_file_list)))

        if tasks <= 1 or len(selected_file_list) <= 1:
            _run_file_batch(
                process_status_q, video_frames_and_info_q, event_stop_upscale_process, process_log_q,
                selected_file_list, 1, source_root, selected_output_path, selected_AI_model,
                selected_AI_multithreading, input_resize_factor, output_resize_factor, selected_gpu,
                use_nvidia_deinterlace, tiles_resolution, selected_sharpening_amount,
                selected_keep_frames, selected_deinterlace, selected_target_resolution,
                selected_target_ratio, selected_image_extension, selected_video_extension,
                selected_encoding, selected_workflow, selected_stage2_model,
                selected_pre_clean, selected_video_pipeline, preserve_sar_pixels, vram_gb,
            )
        else:
            threads_per_task = max(1, int(selected_AI_multithreading) // tasks)
            print(f"[Concurrent] {tasks} tasks x {threads_per_task} threads "
                  f"= {tasks * threads_per_task} workers", flush=True)
            write_process_status(process_status_q,
                                 f"Concurrent: {tasks} tasks x {threads_per_task} threads")

            children = []
            first_file_number = 1
            for chunk in (list(c) for c in numpy_array_split(selected_file_list, tasks)):
                if not chunk:
                    continue
                child = multiprocessing_Process(
                    target = _run_file_batch,
                    args = (
                        process_status_q, None, event_stop_upscale_process, process_log_q,
                        chunk, first_file_number, source_root, selected_output_path,
                        selected_AI_model, threads_per_task, input_resize_factor,
                        output_resize_factor, selected_gpu, use_nvidia_deinterlace,
                        tiles_resolution, selected_sharpening_amount, selected_keep_frames,
                        selected_deinterlace, selected_target_resolution, selected_target_ratio,
                        selected_image_extension, selected_video_extension, selected_encoding,
                        selected_workflow, selected_stage2_model, selected_pre_clean,
                        selected_video_pipeline, preserve_sar_pixels, vram_gb,
                    ),
                )
                child.start()
                children.append(child)
                first_file_number += len(chunk)

            for child in children:
                while child.is_alive() and not event_stop_upscale_process.is_set():
                    child.join(timeout=0.5)
            for child in children:
                if child.is_alive():
                    child.join(timeout=30)
                if child.is_alive():
                    child.terminate()
                    child.join(timeout=10)

        if not event_stop_upscale_process.is_set():
            write_process_status(process_status_q, f"{COMPLETED_STATUS}")

    except Exception as exception:
        error_message = str(exception)
        write_process_status(process_status_q, f"{ERROR_STATUS} {error_message}")

# IMAGES

def upscale_image(
        process_status_q:           multiprocessing_Queue,
        image_path:                 str,
        file_number:                int,
        selected_output_path:       str,
        AI_instance:                AI_upscale,
        selected_AI_model:          str,
        selected_image_extension:   str,
        input_resize_factor:        float,
        output_resize_factor:       float,
        selected_target_resolution: str = "OFF",
        selected_target_ratio:      str = "Auto",
        selected_sharpening_amount: float = 0,
        source_root:                Optional[str] = None,
        selected_workflow:          str = "Custom",
        preserve_sar_pixels:        bool = False,
        ) -> None:

    write_process_status(process_status_q, f"{file_number}. Upscaling image")

    # 1. Read the image file
    starting_image = image_read(image_path)

    # 2. Prepare upscaled image path
    target_size = get_target_resolution_height(selected_target_resolution)
    if target_size > 0:
        ratio_width, ratio_height = get_target_ratio_dimensions(
            starting_image.shape[1],
            starting_image.shape[0],
            selected_target_ratio,
            preserve_sar_pixels = preserve_sar_pixels,
        )
        output_resize_factor = calculate_output_factor_for_target(
            source_width        = ratio_width,
            source_height       = ratio_height,
            input_resize_factor = input_resize_factor,
            upscale_factor      = get_model_upscale_factor(selected_AI_model),
            target_size         = target_size
        )

    # 2b. Apply Target ratio to the image itself
    starting_image = resize_image_to_ratio(
        starting_image,
        selected_target_ratio,
        preserve_sar_pixels = preserve_sar_pixels,
    )

    upscaled_image_path = prepare_output_image_filename(
        image_path,
        selected_output_path,
        selected_AI_model,
        selected_image_extension,
        selected_sharpening_amount,
        source_root,
        selected_target_ratio,
        selected_workflow = selected_workflow,
    )
    os_makedirs(os_path_dirname(upscaled_image_path), exist_ok=True)

    # 3. Upscale the image
    upscaled_image = AI_instance.AI_orchestration(starting_image)

    # 4. Resize the image with output scale, in the bit depth the output format can store
    upscaled_image = resize_with_output_factor(upscaled_image, output_resize_factor)
    upscaled_image = convert_to_output_depth(upscaled_image, selected_image_extension)

    # 5. Sharpen the upscaled image OR save it as-is
    if selected_sharpening_amount > 0:
        sharpen_and_save(
            target_path    = upscaled_image_path,
            upscaled_image = upscaled_image,
            amount         = selected_sharpening_amount,
            file_extension = selected_image_extension
        )
    else:
        image_write(
            file_path      = upscaled_image_path,
            file_data      = upscaled_image,
            file_extension = selected_image_extension
        )

# VIDEOS

# Function executed as process

def upscale_video_frames_async(
        process_log_q,
        video_frames_and_info_q:    multiprocessing_Queue,
        event_stop_upscale_process: multiprocessing_Event, # type: ignore
        video_upscale_task:         VideoUpscaleTask,
        frame_chunk:                list[tuple[str, str]]
        ) -> None:
    configure_realtime_logging(process_log_q)

    process_pid = os_getpid()
    platform_services.set_idle_priority(process_pid)

    opencv_setNumThreads(1)

    AI_instance = AI_upscale(
        selected_AI_model   = video_upscale_task.selected_AI_model,
        selected_gpu        = video_upscale_task.selected_gpu,
        input_resize_factor = video_upscale_task.input_resize_factor,
        tiles_resolution    = video_upscale_task.tiles_resolution,
        vram_gb             = getattr(video_upscale_task, "vram_gb", None),
        pin_video_shape     = True,
    )

    for input_path, output_path in frame_chunk:
        
        if event_stop_upscale_process.is_set():
            print(f"[Upscale process {process_pid}] Terminating early due to stop event")
            break

        start_timer = timer()
                
        # Upscale frame
        starting_frame = image_read(input_path)
        upscaled_frame = AI_instance.AI_orchestration(starting_frame)
        if event_stop_upscale_process.is_set():
            break
        # Keep image pixels in their owning worker; IPC carries only completion data.
        if video_upscale_task.selected_sharpening_amount > 0:
            sharpen_and_save(output_path, upscaled_frame, video_upscale_task.selected_sharpening_amount)
        else:
            image_write(output_path, upscaled_frame, jpeg_quality=90)
        del starting_frame, upscaled_frame

        # Calculate processing time
        end_timer       = timer()
        processing_time = round((end_timer - start_timer), 3)

        # Add things in queue
        success = False
        while not success and not event_stop_upscale_process.is_set():
            try:
                video_frames_and_info_q.put_nowait(
                    {
                        "upscaled_frame_path": output_path,
                        "processing_time":     processing_time
                    }
                )
                success = True
                break
            except Full:
                sleep(0.1)

    if event_stop_upscale_process.is_set():
        print(f"[Upscale process {process_pid}] Terminated")
    else:
        print(f"[Upscale process {process_pid}] finished the job")

# -------------------------------------

def upscale_video(
        process_status_q:           multiprocessing_Queue,
        process_log_q,
        video_frames_and_info_q:    multiprocessing_Queue,
        event_stop_upscale_process: multiprocessing_Event, # type: ignore
        video_path:                 str,
        file_number:                int,
        selected_output_path:       str,
        selected_AI_model:          str,
        selected_sharpening_amount: float,
        selected_AI_multithreading: int,
        selected_gpu:               str,
        use_nvidia_deinterlace:     bool,
        input_resize_factor:        float,
        output_resize_factor:       float,
        tiles_resolution:           int,
        selected_video_extension:   str,
        selected_encoding:          EncodingSettings,
        selected_keep_frames:       bool,
        selected_deinterlace:       str,
        source_root:                Optional[str],
        selected_target_resolution: str = "OFF",
        selected_target_ratio:      str = "Auto",
        selected_workflow:          str = "Custom",
        selected_pre_clean:         str = "OFF",
        preserve_sar_pixels:        bool = False,
        vram_gb:                    Optional[int] = None,
        ) -> None:
    
    # Internal functions

    def create_dir(name_dir: str) -> None:
        
        if os_path_exists(name_dir):     remove_directory(name_dir)
        if not os_path_exists(name_dir): os_makedirs(name_dir, mode=0o777)

        if sys.platform == "win32":
            try:
                win32_SetFileAttributes(name_dir, win32_FILE_ATTRIBUTE_NOT_CONTENT_INDEXED)
            except Exception as e:
                print(f"[create_dir] Error setting NOT_CONTENT_INDEXED attribute: {e}")

            desktop_ini = os_path_join(name_dir, "desktop.ini")
            try:
                with open(desktop_ini, "w", encoding="utf-8") as f: f.write("[.ShellClassInfo]\nNoIndexing=1\n")
            except Exception as e:
                print(f"[create_dir] Error creating desktop.ini: {e}")

            try:
                win32_SetFileAttributes(name_dir,    win32_FILE_ATTRIBUTE_SYSTEM)
                win32_SetFileAttributes(desktop_ini, win32_FILE_ATTRIBUTE_HIDDEN)
            except Exception as e:
                print(f"[create_dir] Error setting folder/ini attributes: {e}")

    def get_frames_for_resume(raw_frames_directory: str, upscaled_frames_directory: str) -> list[str]:

        if not os_path_exists(raw_frames_directory) or not os_path_exists(upscaled_frames_directory):
            return []

        upscaled_frames = [f for f in os_listdir(upscaled_frames_directory) if f.endswith(".jpg")]
        if not upscaled_frames:
            return []

        return natsorted([
            os_path_join(raw_frames_directory, f)
            for f in os_listdir(raw_frames_directory)
            if f.endswith(".jpg") and f.startswith("frame_")
        ])

    def deinterlace_video(
            process_status_q:           multiprocessing_Queue,
            event_stop_upscale_process: multiprocessing_Event, # type: ignore
            file_number:                int,
            source_video_path:          str,
            deinterlaced_video_path:    str,
            deinterlace_filter:         str,
            use_cuda:                   bool,
            ) -> Optional[str]:
        video_capture       = opencv_VideoCapture(source_video_path)
        video_frames_number = int(video_capture.get(CAP_PROP_FRAME_COUNT))
        video_capture.release()

        deinterlacing_process = None
        try:
            deinterlacing_process = run_ffmpeg_with_progress(
                command          = build_deinterlaced_video_command(
                    source_video_path,
                    deinterlaced_video_path,
                    deinterlace_filter,
                    use_cuda = use_cuda,
                ),
                frame_counter    = [0],
                total_frames     = video_frames_number,
                status_prefix    = f"{file_number}. Deinterlacing video",
                process_status_q = process_status_q,
                event_stop       = event_stop_upscale_process,
                startupinfo      = get_subprocess_startupinfo(),
                idle_priority    = True,
            )
            if deinterlacing_process is None:
                return None
            if deinterlacing_process.returncode != 0 or not os_path_exists(deinterlaced_video_path):
                ffmpeg_errors = "\n".join(getattr(deinterlacing_process, "ffmpeg_errors", []))
                error_detail = f": {ffmpeg_errors}" if ffmpeg_errors else ""
                raise RuntimeError(f"ffmpeg exited with code {deinterlacing_process.returncode}{error_detail}")
        except Exception as e:
            delete_file(deinterlaced_video_path)
            write_process_status(process_status_q, f"{ERROR_STATUS} Deinterlacing failed: {e}")
            if deinterlacing_process: deinterlacing_process.kill()
            return None

        print(f"[Deinterlace] Created lossless intermediate: {deinterlaced_video_path}")
        return deinterlaced_video_path

    def extract_video_frames(
            process_status_q:           multiprocessing_Queue,
            event_stop_upscale_process: multiprocessing_Event, # type: ignore
            file_number:                int,
            raw_frames_directory:       str,
            video_path:                 str,
            selected_target_ratio:      str = "Auto",
            selected_pre_clean:         str = "OFF",
            preserve_sar_pixels:        bool = False,
            ) -> list[str]:

        extracted_frame_count = [0]

        # 1. Get total number of frames and fps
        video_capture       = opencv_VideoCapture(video_path)
        video_frames_number = int(video_capture.get(CAP_PROP_FRAME_COUNT))
        video_fps           = sanitize_fps(video_capture.get(CAP_PROP_FPS))
        video_width         = round(video_capture.get(CAP_PROP_FRAME_WIDTH))
        video_height        = round(video_capture.get(CAP_PROP_FRAME_HEIGHT))
        video_capture.release()

        # 1b. Aspect-ratio correction + optional MPEG pre-clean during extraction
        pixel_aspect_filter = get_ratio_lock_filter(
            video_width, video_height, get_video_sample_aspect_ratio(video_path),
            selected_target_ratio, preserve_sar_pixels=preserve_sar_pixels,
        )
        if pixel_aspect_filter:
            print(f"[Resolution] Aspect ratio correction: {pixel_aspect_filter}")
        pre_clean_filter = get_pre_clean_filter(selected_pre_clean)
        if pre_clean_filter:
            print(f"[Pre-clean] Applying filter: {pre_clean_filter}")

        # 2. Create directory to extract frames
        os_makedirs(raw_frames_directory, mode=0o777, exist_ok=True)

        # 3. Extract frames
        output_pattern = os_path_join(raw_frames_directory, "frame_%03d.jpg")
        extraction_command = build_video_frame_extraction_command(
            video_path,
            output_pattern,
            video_fps,
            pixel_aspect_filter,
            pre_clean_filter,
        )

        # 4. Execute FFMPEG command
        startupinfo = get_subprocess_startupinfo()

        ffmpeg_process = None
        try:
            ffmpeg_process = run_ffmpeg_with_progress(
                command          = extraction_command,
                frame_counter    = extracted_frame_count,
                total_frames     = video_frames_number,
                status_prefix    = f"{file_number}. Extracting video frames",
                process_status_q = process_status_q,
                event_stop       = event_stop_upscale_process,
                startupinfo      = startupinfo,
                idle_priority    = True,
            )
            if ffmpeg_process is None:
                return []

        except Exception as e:
            write_process_status(process_status_q, f"{ERROR_STATUS} Frame extraction failed: {e}")
            if ffmpeg_process: ffmpeg_process.kill()
            return []

        # 5. Get extracted frames paths and return
        extracted_files = [
            os_path_join(raw_frames_directory, f)
            for f in natsorted(os_listdir(raw_frames_directory))
            if f.endswith(".jpg") and f.startswith("frame_")
        ]

        return extracted_files

    def calculate_time_to_complete_video(time_for_frame: float, remaining_frames: int) -> str:
        
        remaining_time = time_for_frame * remaining_frames

        hours_left   = remaining_time // 3600
        minutes_left = (remaining_time % 3600) // 60
        seconds_left = round((remaining_time % 3600) % 60)

        time_left = ""

        if int(hours_left) > 0: 
            time_left = f"{int(hours_left):02d}h"
        
        if int(minutes_left) > 0: 
            time_left = f"{time_left}{int(minutes_left):02d}m"

        if seconds_left > 0: 
            time_left = f"{time_left}{seconds_left:02d}s"

        return time_left        

    def update_video_process_status(
            process_status_q:        multiprocessing_Queue, 
            file_number:             int,
            upscaled_count:          int,
            extracted_frames_number: int,
            average_processing_time: float
            ) -> None:

        frames_left = extracted_frames_number - upscaled_count
        time_left   = calculate_time_to_complete_video(average_processing_time, frames_left)

        if time_left != "":
            percent = int((upscaled_count / extracted_frames_number) * 100)
            write_process_status(process_status_q, f"{file_number}. Upscaling video {percent}% ({time_left})")

    def manage_upscaled_frames_save_on_disk(
            process_status_q:                multiprocessing_Queue,
            video_frames_and_info_q:         multiprocessing_Queue,
            event_stop_upscale_process:      multiprocessing_Event, # type: ignore
            event_stop_upscaled_save_thread: multiprocessing_Event, # type: ignore
            file_number:                     int,
            video_upscale_task:              VideoUpscaleTask,
            ) -> None:

        # Workers have already saved each frame successfully before publishing it.
        current_upscaled_count = video_upscale_task.upscaled_frames_counter
        processing_times_list  = []
        last_update_time       = timer()
        try:
            while not event_stop_upscale_process.is_set():
                try:
                    item = video_frames_and_info_q.get(timeout=0.1)
                except Empty:
                    if event_stop_upscaled_save_thread.is_set():
                        break
                    continue
                current_upscaled_count += 1
                processing_times_list.append(item["processing_time"] / video_upscale_task.optimal_threads_number)
                if timer() - last_update_time >= 3.0:
                    last_update_time = timer()
                    update_video_process_status(process_status_q, file_number, current_upscaled_count,
                                                video_upscale_task.extracted_frames_number, numpy_mean(processing_times_list))
                    processing_times_list.clear()
        except Exception as error:
            video_upscale_task.progress_error = error
            event_stop_upscale_process.set()

    def upscale_video_frames(
            process_status_q:           multiprocessing_Queue,
            video_frames_and_info_q:    multiprocessing_Queue,
            event_stop_upscale_process: multiprocessing_Event, # type: ignore
            file_number:                int,
            video_upscale_task:         VideoUpscaleTask
            ) -> None:

        if event_stop_upscale_process.is_set():
            return
        event_stop_upscaled_save_thread = multiprocessing_Event()
        
        if not video_upscale_task.frames_paths_to_upscale: # 2. NO frames to upscale - set event save thread to close and exit
            write_process_status(process_status_q, f"{file_number}. All frames already upscaled!")
            event_stop_upscaled_save_thread.set()
            return
        else: # 3. If there are frames to upscale - start thread to save upscaled frames on disk
            save_thread = Thread(
                target = manage_upscaled_frames_save_on_disk,
                args = (
                    process_status_q, 
                    video_frames_and_info_q, 
                    event_stop_upscale_process,
                    event_stop_upscaled_save_thread,
                    file_number, 
                    video_upscale_task
                )
            )
            save_thread.start()
            
            # 4. Start upscale process
            write_process_status(process_status_q, f"{file_number}. Upscaling video ({video_upscale_task.optimal_threads_number} threads)")
            try:
                with multiprocessing_Pool(video_upscale_task.optimal_threads_number) as pool:
                    pool.starmap(
                        upscale_video_frames_async,
                        zip(
                            repeat(process_log_q),
                            repeat(video_frames_and_info_q),
                            repeat(event_stop_upscale_process),
                            repeat(video_upscale_task),
                            video_upscale_task.frames_chunks_list,
                        )
                    )
            finally:
                event_stop_upscaled_save_thread.set()
                save_thread.join(timeout=30)

            # 5. Signal save thread and wait for it to finish
            write_process_status(process_status_q, f"{file_number}. Finalizing upscaling")
            if save_thread.is_alive():
                raise RuntimeError("Frame completion monitor did not finish")
            if getattr(video_upscale_task, "progress_error", None) is not None:
                raise RuntimeError(f"Frame completion monitor failed: {video_upscale_task.progress_error}")

    def encode_frames_to_video(
            process_status_q:   multiprocessing_Queue,
            video_upscale_task: VideoUpscaleTask,
            frame_paths:        list[str],
            output_path:        str,
            include_audio:      bool = True,
            status_label:       Optional[str] = None,
            ) -> bool:

        encoded_frame_count = [0]
        label = status_label or f"{file_number}. Encoding upscaled video"
        output_dir = os_path_dirname(os_path_abspath(output_path))
        if output_dir:
            os_makedirs(output_dir, exist_ok=True)

        txt_path = f"{os_path_splitext(output_path)[0]}.txt"
        delete_file(txt_path)

        with os_fdopen(os_open(txt_path, os_O_WRONLY | os_O_CREAT | os_O_TRUNC, 0o777), 'w', encoding="utf-8") as txt:
            for frame_path in frame_paths:
                if not os_path_exists(frame_path):
                    raise RuntimeError(f"Cannot encode: saved frame missing: {frame_path}")
                safe_path = os_path_abspath(frame_path).replace("\\", "/").replace("'", "'\\''")
                txt.write(f"file '{safe_path}' \n")

        encoding_settings = video_upscale_task.selected_encoding
        default_codec = ENCODER_PROFILES[DEFAULT_ENCODER].codec
        codecs_to_try = [video_upscale_task.effective_codec]
        if video_upscale_task.effective_codec != default_codec:
            codecs_to_try.append(default_codec)

        total_frames = len(frame_paths)
        startupinfo = get_subprocess_startupinfo()
        subtitle_args = (
            get_subtitle_arguments(get_subtitle_streams(FFMPEG_EXE_PATH, video_upscale_task.video_path), output_path)
            if include_audio and encoding_settings.keep_subtitles
            else []
        )
        out_ext = os_path_splitext(output_path)[1].lower()

        for idx, current_codec in enumerate(codecs_to_try):
            encoder_label = encoding_settings.encoder if current_codec == video_upscale_task.effective_codec else DEFAULT_ENCODER
            print(f"[FFMPEG] upscaled video encoding with ({current_codec})")
            encoded_frame_count[0] = 0
            ffmpeg_process = None

            try:
                audio_inputs = ["-i", str(video_upscale_task.video_path)] if include_audio else []
                stream_maps  = ["-map", "0:v:0"] + (["-map", "1:a?", *subtitle_args] if include_audio else [])
                audio_args   = build_audio_encoder_args(encoding_settings) if include_audio else ["-an"]

                encoding_command = [
                    str(FFMPEG_EXE_PATH),
                    "-y",
                    "-loglevel",    "error",
                    "-progress",    "pipe:1",
                    "-nostats",
                    "-f",           "concat",
                    "-safe",        "0",
                    "-r",           str(video_upscale_task.video_fps),
                    "-i",           str(txt_path),
                    *audio_inputs,
                    *stream_maps,
                    *build_video_encoder_args(encoding_settings, encoder_label),
                    *build_container_tag_args(current_codec, out_ext),
                    *audio_args,
                    "-g",           str(build_keyframe_interval(encoding_settings, video_upscale_task.video_fps)),
                    "-vf",          build_video_scale_vf(video_upscale_task.target_width, video_upscale_task.target_height, encoding_settings, encoder_label),
                    "-color_range", "tv",
                    *build_color_metadata_args(encoding_settings),
                    *build_movflags_args(encoding_settings, out_ext),
                    *encoding_settings.extra_args,
                    str(output_path),
                ]

                ffmpeg_process = run_ffmpeg_with_progress(
                    command          = encoding_command,
                    frame_counter    = encoded_frame_count,
                    total_frames     = total_frames,
                    status_prefix    = label,
                    process_status_q = process_status_q,
                    event_stop       = event_stop_upscale_process,
                    startupinfo      = startupinfo,
                    idle_priority    = True,
                )
                if ffmpeg_process is None:
                    return False

                if ffmpeg_process.returncode != 0:
                    raise RuntimeError(f"ffmpeg exited with code {ffmpeg_process.returncode}")

                delete_file(txt_path)
                print(f"[FFMPEG] encoding completed with ({current_codec})")
                return True

            except Exception as e:
                _errors = getattr(ffmpeg_process, "ffmpeg_errors", None) if ffmpeg_process else None
                if _errors:
                    print(f"[FFMPEG] {current_codec} stderr:", flush=True)
                    for _line in _errors:
                        print(f"    {_line}", flush=True)
                if ffmpeg_process:
                    stop_ffmpeg_process(ffmpeg_process)
                if idx + 1 < len(codecs_to_try):
                    write_process_status(process_status_q, f"{label} (x264 fallback)")
                    delete_file(output_path)
                    continue
                error_detail = f" ({'; '.join(list(_errors)[-3:])})" if _errors else ""
                raise RuntimeError(f"Video encoding failed with all codecs: {e}{error_detail}")
        return False

    def encode_upscaled_video(process_status_q: multiprocessing_Queue, video_upscale_task: VideoUpscaleTask) -> None:
        encode_frames_to_video(
            process_status_q,
            video_upscale_task,
            video_upscale_task.upscaled_frame_paths,
            video_upscale_task.video_output_path,
            include_audio = True,
        )

    def concat_video_chunks(
            process_status_q:   multiprocessing_Queue,
            video_upscale_task: VideoUpscaleTask,
            chunk_paths:        list[str],
            ) -> None:
        concat_txt = os_path_join(video_upscale_task.chunks_directory, "chunks.txt")
        with os_fdopen(os_open(concat_txt, os_O_WRONLY | os_O_CREAT | os_O_TRUNC, 0o777), "w", encoding="utf-8") as txt:
            for chunk_path in chunk_paths:
                safe_path = os_path_abspath(chunk_path).replace("\\", "/").replace("'", "'\\''")
                txt.write(f"file '{safe_path}' \n")

        encoding_settings = video_upscale_task.selected_encoding
        subtitle_args = (
            get_subtitle_arguments(get_subtitle_streams(FFMPEG_EXE_PATH, video_upscale_task.video_path), video_upscale_task.video_output_path)
            if encoding_settings.keep_subtitles
            else []
        )
        audio_attempts = [encoding_settings]
        if encoding_settings.audio_codec == "Copy":
            from dataclasses import replace as dataclass_replace
            audio_attempts.append(dataclass_replace(encoding_settings, audio_codec="AAC", audio_bitrate=192))

        startupinfo = get_subprocess_startupinfo()
        for idx, cur_settings in enumerate(audio_attempts):
            cmd = [
                str(FFMPEG_EXE_PATH), "-y", "-loglevel", "error", "-progress", "pipe:1", "-nostats",
                "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-i", str(video_upscale_task.video_path),
                "-map", "0:v:0", "-map", "1:a?",
                *subtitle_args,
                "-c:v", "copy",
                *build_container_tag_args(video_upscale_task.effective_codec, video_upscale_task.selected_video_extension),
                *build_audio_encoder_args(cur_settings),
                *build_color_metadata_args(encoding_settings),
                *build_movflags_args(encoding_settings, video_upscale_task.selected_video_extension),
                str(video_upscale_task.video_output_path),
            ]
            proc = run_ffmpeg_with_progress(
                command          = cmd,
                frame_counter    = [0],
                total_frames     = video_upscale_task.extracted_frames_number,
                status_prefix    = f"{file_number}. Muxing video chunks",
                process_status_q = process_status_q,
                event_stop       = event_stop_upscale_process,
                startupinfo      = startupinfo,
                idle_priority    = True,
            )
            if proc is None:
                return
            if proc.returncode == 0:
                delete_file(concat_txt)
                return
            if idx + 1 == len(audio_attempts):
                errors = "\n".join(getattr(proc, "ffmpeg_errors", []))
                raise RuntimeError(f"Chunk muxing failed: {errors}")

    def upscale_video_chunked(
            process_status_q:           multiprocessing_Queue,
            video_frames_and_info_q:    multiprocessing_Queue,
            event_stop_upscale_process: multiprocessing_Event, # type: ignore
            file_number:                int,
            video_upscale_task:         VideoUpscaleTask,
            ) -> bool:
        os_makedirs(video_upscale_task.chunks_directory, mode=0o777, exist_ok=True)
        total_frames = video_upscale_task.extracted_frames_number
        total_chunks = (total_frames + CHUNK_SIZE_FRAMES - 1) // CHUNK_SIZE_FRAMES
        chunk_paths: list[str] = []

        for chunk_idx in range(total_chunks):
            if event_stop_upscale_process.is_set():
                return False
            start_i = chunk_idx * CHUNK_SIZE_FRAMES
            end_i = min(total_frames, start_i + CHUNK_SIZE_FRAMES)
            chunk_path = os_path_join(video_upscale_task.chunks_directory, f"chunk_{chunk_idx:04d}.mkv")
            chunk_paths.append(chunk_path)

            if os_path_exists(chunk_path) and os_path_getsize_safe(chunk_path) > 0:
                print(f"[Chunk] Skipping already completed chunk {chunk_idx + 1}/{total_chunks}: {chunk_path}")
                continue

            raw_slice = video_upscale_task.extracted_frames_paths[start_i:end_i]
            up_slice = video_upscale_task.upscaled_frame_paths[start_i:end_i]
            missing = [(i, o) for i, o in zip(raw_slice, up_slice) if not os_path_exists(o)]
            video_upscale_task.frames_paths_to_upscale = missing
            video_upscale_task.frames_chunks_list = [
                list(c) for c in numpy_array_split(missing, video_upscale_task.optimal_threads_number)
            ] if missing else []
            video_upscale_task.upscaled_frames_counter = start_i + (len(raw_slice) - len(missing))

            write_process_status(process_status_q, f"{file_number}. Upscaling chunk {chunk_idx + 1}/{total_chunks}")
            upscale_video_frames(
                process_status_q           = process_status_q,
                video_frames_and_info_q    = video_frames_and_info_q,
                event_stop_upscale_process = event_stop_upscale_process,
                file_number                = file_number,
                video_upscale_task         = video_upscale_task,
            )
            if event_stop_upscale_process.is_set():
                return False

            ok = encode_frames_to_video(
                process_status_q,
                video_upscale_task,
                up_slice,
                chunk_path,
                include_audio = False,
                status_label  = f"{file_number}. Encoding chunk {chunk_idx + 1}/{total_chunks}",
            )
            if not ok:
                return False
            # Reclaim 4K upscaled frame disk space immediately after each chunk encodes.
            for up_path in up_slice:
                delete_file(up_path)

        concat_video_chunks(process_status_q, video_upscale_task, chunk_paths)
        return not event_stop_upscale_process.is_set()



    # Main function

    # 1. Preparation
    target_size = get_target_resolution_height(selected_target_resolution)
    if target_size > 0:
        source_width, source_height = get_ratio_locked_video_resolution(
            video_path, selected_target_ratio, preserve_sar_pixels=preserve_sar_pixels
        )
        output_resize_factor = calculate_output_factor_for_target(
            source_width        = source_width,
            source_height       = source_height,
            input_resize_factor = input_resize_factor,
            upscale_factor      = get_model_upscale_factor(selected_AI_model),
            target_size         = target_size
        )
        print(f"[Target resolution] {selected_target_resolution} - output factor recalculated to {round(output_resize_factor * 100)}%")

    video_upscale_task = VideoUpscaleTask(
        video_path                  = video_path,
        selected_output_path        = selected_output_path,
        selected_AI_model           = selected_AI_model,
        selected_AI_multithreading  = selected_AI_multithreading,
        selected_gpu                = selected_gpu,
        tiles_resolution            = tiles_resolution,
        input_resize_factor         = input_resize_factor,
        output_resize_factor        = output_resize_factor,
        selected_sharpening_amount  = selected_sharpening_amount,
        selected_video_extension    = selected_video_extension,
        selected_encoding           = selected_encoding,
        selected_deinterlace        = selected_deinterlace,
        selected_target_ratio       = selected_target_ratio,
        source_root                 = source_root,
        selected_workflow           = selected_workflow,
        selected_pre_clean          = selected_pre_clean,
        preserve_sar_pixels         = preserve_sar_pixels,
        vram_gb                     = vram_gb,
    )

    extracted_frames_paths = get_frames_for_resume(
        video_upscale_task.raw_frames_directory,
        video_upscale_task.upscaled_frames_directory,
    )

    extraction_seconds = 0.0
    if extracted_frames_paths:
        deinterlaced_video_path = os_path_join(video_upscale_task.target_directory, "Deinterlaced.mkv")
        if os_path_exists(deinterlaced_video_path):
            video_upscale_task.video_fps = get_video_fps(deinterlaced_video_path)
        write_process_status(process_status_q, f"{file_number}. Resume video upscaling")
    else:
        create_dir(video_upscale_task.target_directory)
        os_makedirs(video_upscale_task.upscaled_frames_directory, mode=0o777, exist_ok=True)

        deinterlace_filter, use_cuda_deinterlace = resolve_deinterlace_pipeline(
            selected_deinterlace,
            video_path,
            use_nvidia = use_nvidia_deinterlace,
        )
        frame_source_path  = get_video_frame_source(
            video_path,
            video_upscale_task.target_directory,
            deinterlace_filter,
        )
        if frame_source_path != video_path:
            write_process_status(process_status_q, f"{file_number}. Deinterlacing video")
            frame_source_path = deinterlace_video(
                process_status_q           = process_status_q,
                event_stop_upscale_process = event_stop_upscale_process,
                file_number                = file_number,
                source_video_path          = video_path,
                deinterlaced_video_path    = frame_source_path,
                deinterlace_filter         = deinterlace_filter,
                use_cuda                   = use_cuda_deinterlace,
            )
            if frame_source_path is None: return

        video_upscale_task.video_fps = get_video_fps(frame_source_path)
        write_process_status(process_status_q, f"{file_number}. Extracting video frames")
        extraction_start = timer()
        extracted_frames_paths = extract_video_frames(
            process_status_q           = process_status_q,
            event_stop_upscale_process = event_stop_upscale_process,
            file_number                = file_number,
            raw_frames_directory       = video_upscale_task.raw_frames_directory,
            video_path                 = frame_source_path,
            selected_target_ratio      = selected_target_ratio,
            selected_pre_clean         = selected_pre_clean,
            preserve_sar_pixels        = preserve_sar_pixels,
        )
        extraction_seconds = timer() - extraction_start

    if not extracted_frames_paths: return

    video_upscale_task._complete_init(extracted_frames_paths)
    video_upscale_task.encode_time_estimate = extraction_seconds

    # 2. Upscaling + encoding (chunked when keep_frames=False and video > CHUNK_SIZE_FRAMES)
    if not selected_keep_frames and video_upscale_task.extracted_frames_number > CHUNK_SIZE_FRAMES:
        completed = upscale_video_chunked(
            process_status_q           = process_status_q,
            video_frames_and_info_q    = video_frames_and_info_q,
            event_stop_upscale_process = event_stop_upscale_process,
            file_number                = file_number,
            video_upscale_task         = video_upscale_task,
        )
        if not completed: return
    else:
        write_process_status(process_status_q, f"{file_number}. Upscaling video")
        upscale_video_frames(
            process_status_q           = process_status_q,
            video_frames_and_info_q    = video_frames_and_info_q,
            event_stop_upscale_process = event_stop_upscale_process,
            file_number                = file_number,
            video_upscale_task         = video_upscale_task
        )

        # 3. Video encoding
        if event_stop_upscale_process.is_set(): return
        write_process_status(process_status_q, f"{file_number}. Encoding upscaled video")
        encode_upscaled_video(process_status_q, video_upscale_task)


    # 4. Delete frames folder
    if selected_keep_frames == False:
        write_process_status(process_status_q, f"{file_number}. Removing video frames")
        if os_path_exists(video_upscale_task.target_directory): remove_directory(video_upscale_task.target_directory)


def os_path_getsize_safe(path: str) -> int:
    from os.path import getsize
    try:
        return getsize(path)
    except OSError:
        return 0


IN_MEMORY_FINALIZE_WORKERS = 2
IN_MEMORY_STATUS_INTERVAL  = 2.0
IN_MEMORY_RECENT_SAMPLES   = 5

def upscale_video_in_memory(
        process_status_q:           Optional[Any],
        event_stop_upscale_process: Optional[Any],
        video_path:                 str,
        file_number:                int,
        selected_output_path:       str,
        selected_AI_model:          str,
        selected_sharpening_amount: float,
        selected_AI_multithreading: int,
        selected_gpu:               str,
        use_nvidia_deinterlace:     bool,
        input_resize_factor:        float,
        output_resize_factor:       float,
        tiles_resolution:           int,
        selected_video_extension:   str,
        selected_encoding:          EncodingSettings,
        selected_deinterlace:       str = "OFF",
        selected_target_resolution: str = "OFF",
        selected_target_ratio:      str = "Auto",
        source_root:                Optional[str] = None,
        selected_workflow:          str = "Custom",
        selected_pre_clean:         str = "OFF",
        preserve_sar_pixels:        bool = False,
        vram_gb:                    Optional[int] = None,
        ) -> Optional[str]:
    """Upscale and encode a video in RAM/VRAM without writing individual frames to disk."""

    class InMemoryVideoEncoderError(RuntimeError):
        pass

    def stop_requested() -> bool:
        return event_stop_upscale_process is not None and event_stop_upscale_process.is_set()

    def finalize_frame(upscaled_frame: numpy_ndarray) -> numpy_ndarray:
        upscaled_frame = resize_with_output_factor(upscaled_frame, output_resize_factor)
        if upscaled_frame.dtype != uint8:
            if upscaled_frame.dtype == uint16:
                upscaled_frame = convert_to_output_depth(upscaled_frame, ".jpg")
            else:
                raise TypeError(f"Expected uint8 upscaled frame, got {upscaled_frame.dtype}")

        if upscaled_frame.ndim == 2:
            upscaled_frame = numpy_repeat(upscaled_frame[:, :, None], 3, axis=2)
        elif upscaled_frame.ndim == 3 and upscaled_frame.shape[2] == 4:
            upscaled_frame = upscaled_frame[:, :, :3]
        elif upscaled_frame.ndim != 3 or upscaled_frame.shape[2] != 3:
            raise ValueError(f"Unsupported upscaled frame shape: {upscaled_frame.shape}")

        if selected_sharpening_amount > 0:
            blurred = opencv_GaussianBlur(upscaled_frame, (0, 0), sigmaX=1.2)
            upscaled_frame = opencv_addWeighted(
                upscaled_frame,
                1 + selected_sharpening_amount,
                blurred,
                -selected_sharpening_amount,
                0,
                dtype=CV_8U,
            )

        return numpy_ascontiguousarray(upscaled_frame)

    def read_frames_opencv(video_capture: Any) -> Iterator[numpy_ndarray]:
        while not stop_requested():
            has_frame, frame = video_capture.read()
            if not has_frame:
                return
            yield frame

    def read_frames_ffmpeg(
            dec_width:       int,
            dec_height:      int,
            combined_filter: str,
            use_cuda_decode: bool,
            holder:          list[Optional[subprocess_Popen]],
            ) -> Iterator[numpy_ndarray]:
        cmd = [str(FFMPEG_EXE_PATH), "-nostdin", "-loglevel", "error", "-threads", "0"]
        if use_cuda_decode:
            cmd.extend(["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"])
        cmd.extend(["-i", video_path, "-vf", combined_filter, "-an", "-f", "rawvideo", "-pix_fmt", "bgr24", "pipe:1"])
        dec_proc = subprocess_Popen(
            cmd,
            stdin       = subprocess_DEVNULL,
            stdout      = subprocess_PIPE,
            stderr      = subprocess_PIPE,
            startupinfo = get_subprocess_startupinfo(),
        )
        holder.append(dec_proc)
        err_lines = deque(maxlen=20)
        err_thread = Thread(target=collect_ffmpeg_errors, args=(dec_proc.stderr, err_lines), daemon=True)
        err_thread.start()
        frame_bytes = dec_width * dec_height * 3
        try:
            while not stop_requested():
                chunk = dec_proc.stdout.read(frame_bytes)
                if not chunk or len(chunk) < frame_bytes:
                    break
                yield numpy_frombuffer(chunk, dtype=uint8).reshape((dec_height, dec_width, 3)).copy()
            ret = dec_proc.wait(timeout=15) if dec_proc.poll() is None else dec_proc.returncode
            if ret not in (0, None) and not stop_requested():
                detail = "; ".join(list(err_lines)[-4:])
                raise RuntimeError(f"FFmpeg decode pipe failed (exit code {ret}): {detail}")
        finally:
            stop_ffmpeg_process(dec_proc)
            err_thread.join(timeout=5)
            if dec_proc.stdout is not None:
                dec_proc.stdout.close()
            if dec_proc.stderr is not None:
                dec_proc.stderr.close()

    def build_encoding_command(codec: str, encoder_label: str, frame_width: int, frame_height: int, output_path: str) -> list[str]:
        out_ext = os_path_splitext(output_path)[1].lower()
        subtitle_args = (
            get_subtitle_arguments(get_subtitle_streams(FFMPEG_EXE_PATH, video_path), output_path)
            if selected_encoding.keep_subtitles
            else []
        )
        return [
            str(FFMPEG_EXE_PATH),
            "-y",
            "-loglevel",    "error",
            "-f",           "rawvideo",
            "-pix_fmt",     "bgr24",
            "-s:v",         f"{frame_width}x{frame_height}",
            "-r",           str(effective_fps),
            "-i",           "pipe:0",
            "-i",           video_path,
            "-map",         "0:v:0",
            "-map",         "1:a?",
            *subtitle_args,
            *build_video_encoder_args(selected_encoding, encoder_label),
            *build_container_tag_args(codec, out_ext),
            *build_audio_encoder_args(selected_encoding),
            "-g",           str(build_keyframe_interval(selected_encoding, effective_fps)),
            "-vf",          build_video_scale_vf(frame_width, frame_height, selected_encoding, encoder_label),
            "-color_range", "tv",
            *build_color_metadata_args(selected_encoding),
            *build_movflags_args(selected_encoding, out_ext),
            *selected_encoding.extra_args,
            output_path,
        ]

    def update_in_memory_progress(processed_frames: int, total_frames: int, recent_samples: deque) -> None:
        if process_status_q is None or total_frames <= 0:
            return
        percent = min(int(processed_frames * 100 / total_frames), 100)
        status = f"{file_number}. Upscaling video {percent}%"
        (oldest_time, oldest_frames), (newest_time, _) = recent_samples[0], recent_samples[-1]
        if processed_frames > oldest_frames and newest_time > oldest_time:
            time_per_frame = (newest_time - oldest_time) / (processed_frames - oldest_frames)
            remaining_s = round(time_per_frame * max(total_frames - processed_frames, 0))
            hrs, rem = divmod(remaining_s, 3600)
            mins, secs = divmod(rem, 60)
            eta = (f"{hrs:02d}h" if hrs else "") + (f"{mins:02d}m" if mins else "") + (f"{secs:02d}s" if secs else "")
            if eta:
                status += f" ({eta})"
        write_process_status(process_status_q, status)

    # 1. Inspect source geometry, target resolution & input filters
    cap = opencv_VideoCapture(video_path)
    src_width    = round(cap.get(CAP_PROP_FRAME_WIDTH))
    src_height   = round(cap.get(CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(CAP_PROP_FRAME_COUNT))
    src_fps      = sanitize_fps(cap.get(CAP_PROP_FPS))
    cap.release()

    sar = get_video_sample_aspect_ratio(video_path)
    dec_width, dec_height = get_target_ratio_dimensions(
        src_width, src_height, selected_target_ratio, sar, preserve_sar_pixels=preserve_sar_pixels
    )
    target_size = get_target_resolution_height(selected_target_resolution)
    if target_size > 0:
        output_resize_factor = calculate_output_factor_for_target(
            source_width        = dec_width,
            source_height       = dec_height,
            input_resize_factor = input_resize_factor,
            upscale_factor      = get_model_upscale_factor(selected_AI_model),
            target_size         = target_size,
        )

    deinterlace_filter, use_cuda_deinterlace = resolve_deinterlace_pipeline(
        selected_deinterlace,
        video_path,
        use_nvidia = use_nvidia_deinterlace,
    )
    pre_clean_filter    = get_pre_clean_filter(selected_pre_clean)
    pixel_aspect_filter = get_ratio_lock_filter(
        src_width, src_height, sar, selected_target_ratio, preserve_sar_pixels=preserve_sar_pixels
    )

    filter_parts = []
    if deinterlace_filter:
        filter_parts.append(f"{deinterlace_filter},hwdownload,format=nv12" if use_cuda_deinterlace else deinterlace_filter)
    if pre_clean_filter:
        filter_parts.append(pre_clean_filter)
    if pixel_aspect_filter:
        filter_parts.append(pixel_aspect_filter)
    combined_input_filter = ",".join(filter_parts)

    effective_fps = src_fps
    if deinterlace_filter and "decimate" in deinterlace_filter and src_fps > 26.0:
        effective_fps = src_fps * 4.0 / 5.0
        total_frames  = max(1, round(total_frames * 0.8))

    video_upscale_task = VideoUpscaleTask(
        video_path                 = video_path,
        selected_output_path       = selected_output_path,
        selected_AI_model          = selected_AI_model,
        selected_AI_multithreading = selected_AI_multithreading,
        selected_gpu               = selected_gpu,
        tiles_resolution           = tiles_resolution,
        input_resize_factor        = input_resize_factor,
        output_resize_factor       = output_resize_factor,
        selected_sharpening_amount = selected_sharpening_amount,
        selected_video_extension   = selected_video_extension,
        selected_encoding          = selected_encoding,
        selected_deinterlace       = selected_deinterlace,
        selected_target_ratio      = selected_target_ratio,
        source_root                = source_root,
        selected_workflow          = selected_workflow,
        selected_pre_clean         = selected_pre_clean,
        preserve_sar_pixels        = preserve_sar_pixels,
        vram_gb                    = vram_gb,
    )
    video_upscale_task.video_fps = effective_fps
    video_upscale_task.AI_input_height, video_upscale_task.AI_input_width = video_upscale_task._calculate_input_resolution(
        dec_height, dec_width, input_resize_factor
    )
    workers_number = video_upscale_task._calculate_optimal_threads_number(tiles_resolution, selected_AI_multithreading)
    target_h, target_w = video_upscale_task._calculate_output_resolution(
        video_upscale_task.AI_input_height, video_upscale_task.AI_input_width,
        video_upscale_task.upscale_factor, output_resize_factor,
    )
    frame_bytes_est = max(1, target_h * target_w * 3)
    mem_budget = psutil_virtual_memory().available // 4 // frame_bytes_est
    max_frames_in_flight = max(workers_number + 2, min(workers_number * 2 + IN_MEMORY_FINALIZE_WORKERS + 2, mem_budget))

    AI_instance_arguments = {
        "selected_AI_model":   selected_AI_model,
        "selected_gpu":        selected_gpu,
        "input_resize_factor": input_resize_factor,
        "tiles_resolution":    tiles_resolution,
        "vram_gb":             vram_gb,
        "pin_video_shape":     True,
    }

    output_directory = os_path_dirname(video_upscale_task.video_output_path)
    if output_directory and not os_path_exists(output_directory):
        os_makedirs(output_directory, mode=0o777, exist_ok=True)
    output_stem, output_extension = os_path_splitext(video_upscale_task.video_output_path)
    temporary_output_path = f"{output_stem}.{os_getpid()}.partial{output_extension}"

    use_ffmpeg_decode = bool(combined_input_filter and platform_services.binary_available(FFMPEG_EXE_PATH))

    def encode_video_pass(codec: str, encoder_label: str) -> Optional[int]:
        decoder_holder: list[Optional[subprocess_Popen]] = []
        video_capture = None
        if use_ffmpeg_decode:
            frame_items = read_frames_ffmpeg(dec_width, dec_height, combined_input_filter, use_cuda_deinterlace, decoder_holder)
        else:
            video_capture = opencv_VideoCapture(video_path)
            if not video_capture.isOpened():
                video_capture.release()
                raise RuntimeError(f"Could not open video: {video_path}")
            frame_items = read_frames_opencv(video_capture)

        upscaled_frames = process_in_order(
            stages        = [AI_workers, [finalize_frame] * IN_MEMORY_FINALIZE_WORKERS],
            items         = frame_items,
            max_in_flight = max_frames_in_flight,
            should_stop   = stop_requested,
        )

        ffmpeg_process = None
        error_thread   = None
        error_lines    = deque(maxlen=20)

        def raise_encoder_error(message: str, cause: Optional[Exception] = None) -> None:
            return_code = ffmpeg_process.wait()
            error_thread.join(timeout=5)
            details = "\n".join(error_lines)
            full_msg = f"{message} (exit code {return_code})" + (f":\n{details}" if details else "")
            raise InMemoryVideoEncoderError(full_msg) from cause

        try:
            first_frame = next(upscaled_frames, None)
            if first_frame is None:
                if stop_requested():
                    return None
                raise RuntimeError(f"Could not decode the first video frame: {video_path}")

            frame_height, frame_width = get_image_resolution(first_frame)
            ffmpeg_process = subprocess_Popen(
                build_encoding_command(codec, encoder_label, frame_width, frame_height, temporary_output_path),
                stdin       = subprocess_PIPE,
                stdout      = subprocess_DEVNULL,
                stderr      = subprocess_PIPE,
                startupinfo = get_subprocess_startupinfo(),
            )
            error_thread = Thread(target=collect_ffmpeg_errors, args=(ffmpeg_process.stderr, error_lines), daemon=True)
            error_thread.start()
            ffmpeg_stdin = ffmpeg_process.stdin
            if ffmpeg_stdin is None:
                raise RuntimeError("FFmpeg stdin pipe was not created")

            processed_frames = 0
            last_status_time = timer()
            recent_samples   = deque(maxlen=IN_MEMORY_RECENT_SAMPLES)
            for upscaled_frame in chain([first_frame], upscaled_frames):
                if stop_requested():
                    break
                if upscaled_frame.shape[:2] != (frame_height, frame_width):
                    raise ValueError("Video frame dimensions changed during processing")
                try:
                    ffmpeg_stdin.write(upscaled_frame.tobytes())
                except OSError as exc:
                    raise_encoder_error(f"FFmpeg encoder {codec} stopped while receiving frames", exc)
                processed_frames += 1
                now = timer()
                if process_status_q is not None and now - last_status_time >= IN_MEMORY_STATUS_INTERVAL:
                    last_status_time = now
                    recent_samples.append((now, processed_frames))
                    update_in_memory_progress(processed_frames, total_frames, recent_samples)

            if stop_requested():
                stop_ffmpeg_process(ffmpeg_process)
                return None

            try:
                ffmpeg_stdin.close()
            except OSError as exc:
                raise_encoder_error(f"FFmpeg encoder {codec} stopped while closing stdin", exc)
            if ffmpeg_process.wait() != 0:
                raise_encoder_error(f"FFmpeg encoder {codec} failed")
            return processed_frames
        finally:
            upscaled_frames.close()
            for dp in decoder_holder:
                stop_ffmpeg_process(dp)
            if video_capture is not None:
                video_capture.release()
            if ffmpeg_process is not None:
                if ffmpeg_process.stdin is not None and not ffmpeg_process.stdin.closed:
                    try: ffmpeg_process.stdin.close()
                    except OSError: pass
                stop_ffmpeg_process(ffmpeg_process)
            if error_thread is not None:
                error_thread.join(timeout=5)

    AI_worker_processes: list[WorkerProcess] = []
    try:
        if workers_number == 1:
            AI_workers = [AI_upscale(**AI_instance_arguments).AI_orchestration]
        else:
            AI_worker_processes = [WorkerProcess(AI_upscale, AI_instance_arguments) for _ in range(workers_number)]
            AI_workers = AI_worker_processes

        default_codec = ENCODER_PROFILES[DEFAULT_ENCODER].codec
        codecs_to_try = [(video_upscale_task.effective_codec, selected_encoding.encoder)]
        if video_upscale_task.effective_codec != default_codec:
            codecs_to_try.append((default_codec, DEFAULT_ENCODER))

        for codec_index, (codec, encoder_label) in enumerate(codecs_to_try):
            if process_status_q is not None:
                write_process_status(process_status_q, f"{file_number}. Upscaling video in memory")
            try:
                processed_frames = encode_video_pass(codec, encoder_label)
            except InMemoryVideoEncoderError:
                if codec_index == len(codecs_to_try) - 1:
                    raise
                delete_file(temporary_output_path)
                if process_status_q is not None:
                    write_process_status(process_status_q, f"{file_number}. Video encoder fallback to x264")
                continue

            if processed_frames is None:
                return None
            if processed_frames == 0:
                raise RuntimeError(f"No frames were processed from: {video_path}")

            os_replace(temporary_output_path, video_upscale_task.video_output_path)
            if process_status_q is not None:
                write_process_status(process_status_q, f"{file_number}. In-memory video upscale completed")
            return video_upscale_task.video_output_path

        raise RuntimeError("Video encoding failed with all available codecs")
    finally:
        for worker in AI_worker_processes:
            worker.close()
        delete_file(temporary_output_path)



# GUI widgets -----------------------

def lerp_hex(color_a: str, color_b: str, t: float) -> str:
    # Linear interpolation between two #RRGGBB colours; t in [0, 1].
    a = (int(color_a[1:3], 16), int(color_a[3:5], 16), int(color_a[5:7], 16))
    b = (int(color_b[1:3], 16), int(color_b[3:5], 16), int(color_b[5:7], 16))
    r, g, blue = (round(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return f"#{r:02X}{g:02X}{blue:02X}"


class MessageBox(CTkToplevel):

    def __init__(
            self,
            messageType: str,
            title: str,
            subtitle: str,
            default_value: str,
            option_list: list,
            ) -> None:

        super().__init__()

        self.configure(fg_color = background_color)

        self._messageType = messageType
        self._title       = title        
        self._subtitle    = subtitle
        self._default_value = default_value
        self._option_list   = option_list
        self._ctkwidgets_index = 0

        self.title('')
        self.lift()                          # lift window on top
        self.attributes("-topmost", True)    # stay on top
        self.protocol("WM_DELETE_WINDOW", self._on_closing)
        self.after(10, self._create_widgets)  # create widgets with slight delay, to avoid white flickering of background
        self.resizable(False, False)
        self.grab_set()                       # make other windows not clickable

    def _ok_event(self, event = None) -> None:
        self.grab_release()
        self.destroy()

    def _on_closing(self) -> None:
        self.grab_release()
        self.destroy()

    def createEmptyLabel(self) -> CTkLabel:
        return CTkLabel(
            master   = self,
            fg_color = "transparent",
            width    = 500,
            height   = 17,
            text     = ''
        )

    def placeInfoMessageTitleSubtitle(self) -> None:

        spacingLabel1 = self.createEmptyLabel()
        spacingLabel2 = self.createEmptyLabel()

        if self._messageType == "info":
            title_subtitle_text_color = UI_ACCENT_COLOR
        elif self._messageType == "error":
            title_subtitle_text_color = "#FF5C5C"

        titleLabel = CTkLabel(
            master     = self,
            width      = 500,
            anchor     = 'w',
            justify    = "left",
            fg_color   = "transparent",
            text_color = title_subtitle_text_color,
            font       = bold22,
            text       = self._title
            )
        
        if self._default_value != None:
            defaultLabel = CTkLabel(
                master     = self,
                width      = 500,
                anchor     = 'w',
                justify    = "left",
                fg_color   = "transparent",
                text_color = CARD_MUTED_COLOR,
                font       = bold17,
                text       = f"Default: {self._default_value}"
                )
        
        subtitleLabel = CTkLabel(
            master     = self,
            width      = 500,
            anchor     = 'w',
            justify    = "left",
            fg_color   = "transparent",
            text_color = CARD_VALUE_COLOR,
            font       = bold14,
            text       = self._subtitle
            )
        
        spacingLabel1.grid(row = self._ctkwidgets_index, column = 0, columnspan = 2, padx = 0, pady = 0, sticky = "ew")
        
        self._ctkwidgets_index += 1
        titleLabel.grid(row = self._ctkwidgets_index, column = 0, columnspan = 2, padx = 25, pady = 0, sticky = "ew")
        
        if self._default_value != None:
            self._ctkwidgets_index += 1
            defaultLabel.grid(row = self._ctkwidgets_index, column = 0, columnspan = 2, padx = 25, pady = 0, sticky = "ew")
        
        self._ctkwidgets_index += 1
        subtitleLabel.grid(row = self._ctkwidgets_index, column = 0, columnspan = 2, padx = 25, pady = 0, sticky = "ew")
        
        self._ctkwidgets_index += 1
        spacingLabel2.grid(row = self._ctkwidgets_index, column = 0, columnspan = 2, padx = 0, pady = 0, sticky = "ew")

    def placeInfoMessageOptionsText(self) -> None:
        
        for option_text in self._option_list:
            optionLabel = CTkLabel(
                master        = self,
                width         = 600,
                height        = 45,
                anchor        = 'w',
                justify       = "left",
                text_color    = CARD_VALUE_COLOR,
                fg_color      = CARD_BACKGROUND_COLOR,
                bg_color      = "transparent",
                font          = bold13,
                text          = option_text,
                corner_radius = 10,
            )
            
            self._ctkwidgets_index += 1
            optionLabel.grid(row = self._ctkwidgets_index, column = 0, columnspan = 2, padx = 25, pady = 4, sticky = "ew")

        spacingLabel3 = self.createEmptyLabel()

        self._ctkwidgets_index += 1
        spacingLabel3.grid(row = self._ctkwidgets_index, column = 0, columnspan = 2, padx = 0, pady = 0, sticky = "ew")

    def _copy_log_to_clipboard(self, copy_button: CTkButton) -> None:
        self.clipboard_clear()
        self.clipboard_append("\n".join(self._option_list))
        self.update()
        copy_button.configure(text = "Copied!")

    def placeInfoMessageOkButton(self) -> None:
        
        self._ctkwidgets_index += 1

        button_row = CTkFrame(self, fg_color = "transparent")
        button_row.grid(row = self._ctkwidgets_index, column = 0, columnspan = 2, padx = (10, 20), pady = (10, 20), sticky = "e")

        if self._messageType == "error":
            copy_button = CTkButton(
                master  = button_row,
                text    = 'Copy log',
                width   = 125,
                font          = bold11,
                border_width  = 2,
                corner_radius = UI_CORNER_RADIUS,
                fg_color      = CARD_BACKGROUND_COLOR,
                hover_color   = widget_background_color,
                text_color    = "#E0E0E0",
                border_color  = UI_ACCENT_COLOR
            )
            copy_button.configure(command = lambda: self._copy_log_to_clipboard(copy_button))
            copy_button.pack(side = "left", padx = (0, 10))

        ok_button = CTkButton(
            master  = button_row,
            command = self._ok_event,
            text    = 'OK',
            width   = 125,
            font          = bold11,
            border_width  = 2,
            corner_radius = UI_CORNER_RADIUS,
            fg_color      = CARD_BACKGROUND_COLOR,
            hover_color   = widget_background_color,
            text_color    = "#E0E0E0",
            border_color  = UI_ACCENT_COLOR
        )
        ok_button.pack(side = "left")

    def _create_widgets(self) -> None:

        self.grid_columnconfigure((0, 1), weight=1)
        self.rowconfigure(0, weight=1)

        self.placeInfoMessageTitleSubtitle()
        self.placeInfoMessageOptionsText()
        self.placeInfoMessageOkButton()

class RealtimeLogWindow(CTkToplevel):
    def __init__(self) -> None:
        super().__init__(master=app_state.window)
        self.title("Realtime Logs")
        self.geometry("760x520")
        self.minsize(560, 360)
        self.configure(fg_color=background_color)
        self.protocol("WM_DELETE_WINDOW", self._close)

        controls = CTkFrame(self, fg_color="transparent")
        controls.pack(fill="x", padx=16, pady=(16, 8))

        CTkLabel(
            controls,
            text="Realtime Logs",
            text_color=UI_ACCENT_COLOR,
            font=bold18,
        ).pack(side="left")

        self.limit_menu = CTkOptionMenu(
            controls,
            values=[str(limit) for limit in LOG_LIMIT_OPTIONS],
            command=self._set_limit,
            width=90,
            font=bold11,
            dropdown_font=bold12,
            fg_color=CARD_BACKGROUND_COLOR,
            button_color=CARD_BACKGROUND_COLOR,
            button_hover_color=widget_background_color,
        )
        self.limit_menu.set(str(app_state.log_buffer.limit))
        self.limit_menu.pack(side="right")

        CTkLabel(
            controls,
            text="Lines",
            text_color=CARD_MUTED_COLOR,
            font=bold12,
        ).pack(side="right", padx=(0, 8))

        copy_button = CTkButton(
            controls,
            text="Copy",
            command=lambda: self._copy(copy_button),
            width=70,
            font=bold11,
            fg_color=CARD_BACKGROUND_COLOR,
            hover_color=widget_background_color,
            border_width=1,
            border_color=UI_ACCENT_COLOR,
        )
        copy_button.pack(side="right", padx=(0, 8))

        CTkButton(
            controls,
            text="Clear",
            command=self._clear,
            width=70,
            font=bold11,
            fg_color=CARD_BACKGROUND_COLOR,
            hover_color=widget_background_color,
            border_width=1,
            border_color=UI_ACCENT_COLOR,
        ).pack(side="right", padx=(0, 8))

        self.textbox = CTkTextbox(
            self,
            font=bold11,
            fg_color="#000000",
            text_color=text_color,
            border_width=1,
            border_color=CARD_BORDER_COLOR,
            corner_radius=UI_CORNER_RADIUS,
            wrap="word",
        )
        self.textbox.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.render()
        self.lift()

    def _clear(self) -> None:
        app_state.log_buffer.clear()
        self.render()

    def _close(self) -> None:
        app_state.log_window = None
        self.destroy()

    def _copy(self, copy_button: CTkButton) -> None:
        self.clipboard_clear()
        self.clipboard_append("\n".join(app_state.log_buffer.entries()))
        self.update()
        copy_button.configure(text="Copied!")

    def _set_limit(self, selected_limit: str) -> None:
        app_state.log_buffer.set_limit(int(selected_limit))
        self.render()

    def render(self) -> None:
        buffer = app_state.log_buffer
        entries = buffer.entries()
        start = buffer.next_index - len(entries)
        previous_end = getattr(self, "_rendered_end", start)
        previous_start = getattr(self, "_rendered_start", start)
        following = self.textbox.yview()[1] >= 0.999
        self.textbox.configure(state="normal")
        if previous_end < start or previous_end > buffer.next_index or not entries:
            self.textbox.delete("1.0", "end")
            previous_end = start
        elif start > previous_start:
            self.textbox.delete("1.0", f"{start - previous_start + 1}.0")
        new_entries = entries[max(0, previous_end - start):]
        if new_entries:
            self.textbox.insert("end", "\n".join(new_entries) + "\n")
        self._rendered_start, self._rendered_end = start, buffer.next_index
        if following:
            self.textbox.see("end")
        self.textbox.configure(state=DISABLED)

def show_realtime_logs() -> None:
    if app_state.log_window is not None and app_state.log_window.winfo_exists():
        app_state.log_window.lift()
        app_state.log_window.focus_force()
        return
    app_state.log_window = RealtimeLogWindow()

class FileWidget(CTkScrollableFrame):
    RENDER_BATCH_SIZE = 2
    CARD_HEIGHT = 240
    WINDOW_SIZE = 16
    # X11 cannot allocate pixmaps taller than 32767 px (27564 on some drivers),
    # so above this budget the spacers switch to proportional scrolling.
    MAX_SCROLL_TRAVEL = 32000


    def __init__(
            self, 
            master,
            selected_file_list,
            upscale_factor       = 1,
            input_resize_factor  = 0,
            output_resize_factor = 0,
            **kwargs
            ) -> None:
        
        super().__init__(master, **kwargs)
        self.grid_columnconfigure(0, weight = 1)

        self.file_list            = selected_file_list
        self.upscale_factor       = upscale_factor
        self.input_resize_factor  = input_resize_factor
        self.output_resize_factor = output_resize_factor

        self.index_row = 1
        self.ui_components = []
        self._render_generation = 0
        self.media_data = {}
        self.pending_media = {}
        self.pending_resume = {}
        self.resume_cache = {}
        self._active_path = None
        self._poll_timer = None
        self._render_timer = None
        self._visible_start = 0
        self._visible_paths = []
        self._top_spacer = CTkFrame(self, height=1, fg_color="transparent")
        self._bottom_spacer = CTkFrame(self, height=1, fg_color="transparent")

        self._create_widgets()
        self._poll_timer = self.after(40, self._poll_background)

    def _destroy_(self) -> None:
        if app_state is not None and (app_state.starting or app_state.process_upscale_orchestrator is not None):
            return
        self._render_generation += 1
        self.file_list = []
        if app_state is not None:
            app_state.file_widget = None
            app_state.selected_file_list = []
            app_state.source_root = None
        self.destroy()
        App.place_loadFile_section()

    def destroy(self):
        self._render_generation += 1
        if self._poll_timer is not None:
            self.after_cancel(self._poll_timer)
            self._poll_timer = None
        if self._render_timer is not None:
            self.after_cancel(self._render_timer)
            self._render_timer = None
        for future in (*self.pending_media.values(), *self.pending_resume.values()):
            future.cancel()
        self.pending_media.clear()
        self.pending_resume.clear()
        self.media_data.clear()
        super().destroy()

    def _create_widgets(self) -> None:
        self.add_clean_button()
        self._sync_visible_cards(force=True)

    def _sync_visible_cards(self, force=False):
        # Isolate CTkScrollableFrame's canvas access here. Only a small window of
        # fixed-height cards exists, regardless of the number of selected files.
        scale  = self._get_widget_scaling()
        offset = max(0, self._parent_canvas.canvasy(0) / scale - 40)
        last_start      = max(0, len(self.file_list) - self.WINDOW_SIZE)
        emulated_height = len(self.file_list) * self.CARD_HEIGHT
        max_logical_travel = max(self.WINDOW_SIZE * self.CARD_HEIGHT + 2, int(self.MAX_SCROLL_TRAVEL / max(1.0, scale)) - 2)
        proportional       = emulated_height > max_logical_travel

        if proportional:
            view_first, view_last = self._parent_canvas.yview()
            span     = min(0.999, max(view_last - view_first, 0.0))
            position = min(1.0, max(0.0, view_first / (1.0 - span)))
            travel   = max_logical_travel - self.WINDOW_SIZE * self.CARD_HEIGHT - 2
            start    = round(position * last_start)
            top      = round(position * travel)
            bottom   = travel - top
        else:
            start  = max(0, min(last_start, int(offset // self.CARD_HEIGHT) - 3))
            top    = start * self.CARD_HEIGHT
            bottom = max(0, len(self.file_list) - start - self.WINDOW_SIZE) * self.CARD_HEIGHT

        paths = self.file_list[start:start + self.WINDOW_SIZE]
        if not force and paths == self._visible_paths:
            return
        self._visible_start = start
        self._visible_paths = paths
        for index in range(self.WINDOW_SIZE):
            self.grid_rowconfigure(index + 2, minsize=round(self.CARD_HEIGHT * scale) if index < len(paths) else 0)
        self._render_generation += 1
        for item in list(self.ui_components):
            if item["file_path"] not in paths:
                item["card"].destroy()
                self.ui_components.remove(item)
        for path in list(self.pending_media):
            if path not in paths and self.pending_media[path].done():
                self.pending_media.pop(path)
        self._top_spacer.configure(height=max(1, top))
        self._top_spacer.grid(row=1, column=0, columnspan=3, sticky="ew")
        if top == 0:
            self._top_spacer.grid_remove()
        self._bottom_spacer.configure(height=max(1, bottom))
        self._bottom_spacer.grid(row=self.WINDOW_SIZE + 2, column=0, columnspan=3, sticky="ew")
        if bottom == 0:
            self._bottom_spacer.grid_remove()
        for item in self.ui_components:
            item["card"].grid_configure(row=paths.index(item["file_path"]) + 2)
        self._render_cards()

    def _render_cards(self) -> None:
        if getattr(self, "_render_timer", None) is not None:
            self.after_cancel(self._render_timer)
        self._render_generation = getattr(self, "_render_generation", 0) + 1
        render_generation = self._render_generation
        existing = {item["file_path"] for item in self.ui_components}
        wanted = getattr(self, "_visible_paths", self.file_list)
        file_paths = iter([path for path in wanted if path not in existing])

        def render_next_batch() -> None:
            self._render_timer = None
            if render_generation != self._render_generation:
                return

            for _ in range(FileWidget.RENDER_BATCH_SIZE):
                try:
                    file_path = next(file_paths)
                except StopIteration:
                    return

                if file_path not in self.file_list:
                    continue
                item = self._create_file_card(file_path)
                if item is not None:
                    self.ui_components.append(item)
                    if hasattr(self, "_visible_paths"):
                        item["card"].grid_configure(row=self._visible_paths.index(file_path) + 2)

            self._render_timer = self.after_idle(render_next_batch)

        render_next_batch()

    def _remove_file(self, file_path: str) -> None:
        if app_state is not None and (app_state.starting or app_state.process_upscale_orchestrator is not None): return
        if file_path not in self.file_list: return

        self.file_list.remove(file_path)
        if not self.file_list:
            self._destroy_()
            return

        for item in list(self.ui_components):
            if item["file_path"] == file_path:
                item["card"].destroy()
                self.ui_components.remove(item)
        self.media_data.pop(file_path, None)
        future = self.pending_media.pop(file_path, None)
        if future is not None:
            future.cancel()
        self._sync_visible_cards(force=True)
        update_output_scale_for_target_resolution()

    def _create_file_card(self, file_path) -> Optional[dict]:
        is_video = check_if_file_is_video(file_path)

        # Card container
        card = CTkFrame(self, height=self.CARD_HEIGHT - 12, fg_color = CARD_BACKGROUND_COLOR, corner_radius = 12, border_width = 2, border_color = CARD_ACCENT_COLOR if file_path == self._active_path else CARD_BORDER_COLOR)
        card.grid_propagate(False)
        card.grid(row = self.index_row, column = 0, columnspan = 3, padx = 6, pady = (3, 9), sticky = "ew")
        card.grid_columnconfigure(1, weight = 1)

        # Thumbnail
        thumbnail = CTkLabel(card, text = "…", width=60, height=60)
        thumbnail.grid(row = 0, column = 0, padx = (12, 14), pady = 12, sticky = "n")

        # Remove-file button
        remove_button = CTkButton(card, command = lambda: self._remove_file(file_path), text = "X", width = 24, height = 24, font = bold11, fg_color = "transparent", hover_color = "#8C3B3B", border_width = 2, border_color = MESSAGE_ERROR_COLOR, text_color = MESSAGE_ERROR_COLOR, corner_radius = UI_CORNER_RADIUS)
        remove_button.grid(row = 0, column = 2, padx = (0, 8), pady = 12, sticky = "n")
        remove_button.bind("<Enter>", lambda e: remove_button.configure(text_color="#FFFFFF"), add="+")
        remove_button.bind("<Leave>", lambda e: remove_button.configure(text_color=MESSAGE_ERROR_COLOR), add="+")

        # Text content column
        content = CTkFrame(card, fg_color = "transparent")
        content.grid(row = 0, column = 1, sticky = "ew", padx = (0, 14), pady = 11)
        content.grid_columnconfigure(0, weight = 1)

        content_row = 0

        # File name
        name_label = CTkLabel(content, text = os_path_basename(file_path), font = bold14, text_color = CARD_TITLE_COLOR, anchor = "w", justify = "left")
        name_label.grid(row = content_row, column = 0, sticky = "ew")
        content_row += 1

        # Source meta line (duration / resolution / fps for videos, resolution for images)
        meta_label = CTkLabel(content, text = "Loading preview…", font = bold12, text_color = CARD_MUTED_COLOR, anchor = "w")
        meta_label.grid(row = content_row, column = 0, sticky = "ew", pady = (2, 0))
        content_row += 1

        section = CTkFrame(content, fg_color="transparent")
        section.grid(row=content_row, column=0, sticky="ew")
        section.grid_columnconfigure(0, weight=1)
        resume_label = CTkLabel(section, text="Checking resume…" if is_video else "", font=bold12,
                                text_color=RESUME_ACCENT_COLOR, anchor="w", height=20)
        resume_label.grid(row=0, column=0, sticky="ew")
        bar = CTkProgressBar(section, height=8, progress_color=RESUME_ACCENT_COLOR)
        bar.set(0)
        bar.grid(row=1, column=0, sticky="ew", pady=(3, 6))
        if not is_video:
            bar.grid_remove()
            resume_label.grid_remove()
        table = self._create_pipeline_table(section, self._compute_pipeline_rows(0, 0))
        table.grid(row=2, column=0, sticky="ew")
        pipeline = table.cells
        retry = CTkButton(section, text="Retry preview", height=24,
                         command=lambda: self._retry_preview(file_path))
        retry.grid(row=4, column=0, sticky="w")
        retry.grid_remove()

        self.index_row += 1
        return dict(card=card, content=content, is_video=is_video, file_path=file_path,
                    width=0, height=0, thumbnail=thumbnail, meta_label=meta_label,
                    resume_label=resume_label, pipeline=pipeline, retry=retry,
                    resume_bar=bar, loaded=False, error=False, resume_key=None)

    def _retry_preview(self, path):
        self.media_data.pop(path, None)
        for item in self.ui_components:
            if item["file_path"] == path:
                item.update(loaded=False, error=False)
                item["retry"].grid_remove()
                item["meta_label"].configure(text="Loading preview…")

    def _poll_background(self):
        if app_state.closing:
            return
        self._sync_visible_cards()
        for key, future in list(self.pending_resume.items()):
            if future.done():
                del self.pending_resume[key]
                try:
                    self.resume_cache[key] = future.result()
                except Exception:
                    self.resume_cache[key] = None
        while len(self.resume_cache) > 256:
            self.resume_cache.pop(next(iter(self.resume_cache)))
        for path, future in list(self.pending_media.items()):
            if path not in self._visible_paths and future.done():
                del self.pending_media[path]
        started = timer()
        for item in list(self.ui_components):
            path = item["file_path"]
            future = self.pending_media.get(path)
            if future is not None and future.done():
                del self.pending_media[path]
                try:
                    data = future.result()
                    self.media_data[path] = {key: value for key, value in data.items() if key != "icon"}
                    if data["icon"] is not None:
                        icon = CTkImage(data["icon"], size=data["icon"].size)
                        item["thumbnail"].configure(image=icon, text="")
                    else:
                        item["thumbnail"].configure(text="No preview")
                    item["loaded"] = True
                    self._update_item(item)
                    if self.file_list and path == self.file_list[0]:
                        update_output_scale_for_target_resolution()
                except Exception as error:
                    item["error"] = True
                    item["meta_label"].configure(text=f"Preview unavailable: {str(error)[:90]}")
                    item["retry"].grid()
            if not item["loaded"] and not item["error"] and path not in self.pending_media and len(self.pending_media) < 2:
                try:
                    self.pending_media[path] = app_state.ui_jobs.submit(load_media_preview, path)
                except Full:
                    pass
            if item["loaded"] and item["is_video"]:
                key = self._resume_key(path)
                if item["resume_key"] != key:
                    item["resume_key"] = key
                    item["resume_label"].configure(text="Checking resume…")
                if key in app_state.completed_video_files:
                    percent = 100
                elif key in self.resume_cache:
                    percent = self.resume_cache[key]
                else:
                    future = self.pending_resume.get(key)
                    if future is not None and future.done():
                        del self.pending_resume[key]
                        try:
                            self.resume_cache[key] = future.result()
                        except Exception:
                            self.resume_cache[key] = None
                    elif future is None and len(self.pending_resume) < 2:
                        try:
                            self.pending_resume[key] = app_state.ui_jobs.submit(scan_resume_progress, key[-1])
                        except Full:
                            pass
                    percent = self.resume_cache.get(key)
                    if key not in self.resume_cache:
                        continue
                text = f"Completed {percent}%" if percent is not None else "No saved frames"
                if item["resume_label"].cget("text") != text:
                    item["resume_label"].configure(text=text)
                    item["resume_bar"].set((percent or 0) / 100)
            if timer() - started > 0.006:
                break
        self._poll_timer = self.after(40, self._poll_background)

    def _resume_key(self, path):
        return _completed_video_key(path)

    def _update_item(self, item):
        data = self.media_data.get(item["file_path"])
        if data is None:
            return
        width, height = get_target_ratio_dimensions(data["width"], data["height"],
                                                   app_state.preferences.target_ratio, data["sar"])
        item.update(width=width, height=height)
        text = self._format_source_meta(data["is_video"], width, height, data["frames"], data["fps"])
        if item["meta_label"].cget("text") != text:
            item["meta_label"].configure(text=text)
        for widgets, row in zip(item["pipeline"], self._compute_pipeline_rows(width, height)):
            for widget, text in zip(widgets, row[:3]):
                if widget.cget("text") != text:
                    widget.configure(text=text)

    def add_clean_button(self) -> None:

        button = CTkButton(
            master        = self, 
            command       = self._destroy_,
            text          = "CLEAN",
            image         = clear_icon,
            width         = 90, 
            height        = 28,
            font          = bold11,
            border_width  = 2,
            corner_radius = UI_CORNER_RADIUS,
            fg_color      = "#282828",
            text_color    = "#E0E0E0",
            border_color  = UI_ACCENT_COLOR
        )
        
        button.grid(row = 0, column=2, pady=(7, 7), padx = (0, 7))
        



    def _format_source_meta(self, is_video, width, height, num_frames, frame_rate) -> str:
        if not is_video:
            return f"{width}×{height}"
        duration = num_frames / frame_rate if frame_rate else 0
        minutes, seconds = divmod(round(duration), 60)
        return f"{minutes}m {seconds}s  |  {width}×{height}  |  {round(frame_rate, 1)} fps"

    def _compute_pipeline_rows(self, width, height) -> list[tuple]:
        input_width   = int(width  * (self.input_resize_factor  / 100))
        input_height  = int(height * (self.input_resize_factor  / 100))
        ai_width      = int(input_width  * self.upscale_factor)
        ai_height     = int(input_height * self.upscale_factor)
        output_factor = self.output_resize_factor / 100
        target = get_target_resolution_height(app_state.preferences.target_resolution) if app_state is not None else 0
        if target > 0 and width > 0 and height > 0 and self.input_resize_factor > 0 and self.upscale_factor > 0:
            output_factor = calculate_output_factor_for_target(width, height, self.input_resize_factor / 100, self.upscale_factor, target)
        output_width  = round(ai_width * output_factor)
        output_height = round(ai_height * output_factor)

        # (label, detail, resolution, is_ai)
        return [
            ("Input",  f"{self.input_resize_factor}%",  f"{input_width}×{input_height}",   False),
            ("AI",     f"x{self.upscale_factor}",       f"{ai_width}×{ai_height}",         True),
            ("Output", f"{output_factor * 100:g}%", f"{output_width}×{output_height}", False),
        ]

    def _create_pipeline_table(self, parent, pipeline_rows) -> CTkFrame:
        table = CTkFrame(parent, fg_color = "transparent")
        table.cells = []
        table.grid_columnconfigure(0, minsize = 96)   # label
        table.grid_columnconfigure(1, minsize = 96)   # detail (same width as label -> equal spacing)
        table.grid_columnconfigure(2, weight = 1)     # resolution (fills remaining space)

        for row_index, (label, detail, resolution, is_ai) in enumerate(pipeline_rows):
            label_color  = CARD_ACCENT_COLOR if is_ai else CARD_MUTED_COLOR
            detail_color = CARD_ACCENT_COLOR if is_ai else CARD_FAINT_COLOR
            value_color  = CARD_ACCENT_COLOR if is_ai else CARD_VALUE_COLOR
            cells = []
            for column, (text, color) in enumerate(((label, label_color), (detail, detail_color), (resolution, value_color))):
                cell = CTkLabel(table, text=text, font=bold12, text_color=color, anchor="w", height=20)
                cell.grid(row=row_index, column=column, sticky="w", pady=0)
                cells.append(cell)
            table.cells.append(tuple(cells))

        return table


    # EXTERNAL FUNCTIONS

    def refresh_pipeline(self) -> None:
        for item in self.ui_components:
            self._update_item(item)
    
    def get_selected_file_list(self) -> list: 
        return self.file_list 

    def highlight_active_file(self, file_number: int) -> None:
        path = self.file_list[file_number - 1] if 0 < file_number <= len(self.file_list) else None
        if self._active_path == path:
            return
        previous = self._active_path
        self._active_path = path
        for item in self.ui_components:
            if item["file_path"] in (previous, path):
                item["card"].configure(border_color=CARD_ACCENT_COLOR if item["file_path"] == path else CARD_BORDER_COLOR)

    def clear_active_highlight(self) -> None:
        self._active_path = None
        for item in self.ui_components:
            if item["card"].winfo_exists(): item["card"].configure(border_color = CARD_BORDER_COLOR)

    def set_upscale_factor(self, upscale_factor) -> None:
        self.upscale_factor = upscale_factor

    def set_input_resize_factor(self, input_resize_factor) -> None:
        self.input_resize_factor = input_resize_factor

    def set_output_resize_factor(self, output_resize_factor) -> None:
        self.output_resize_factor = output_resize_factor
 
# GUI state & validation -----------------

def get_values_for_file_widget() -> tuple:
    # Upscale factor
    upscale_factor = get_upscale_factor()

    # Input resolution %
    try:
        input_resize_factor = int(float(str(app_state.selected_input_resize_factor.get())))
    except Exception:
        input_resize_factor = 0

    # Output resolution %
    try:
        output_resize_factor = int(float(str(app_state.selected_output_resize_factor.get())))
    except Exception:
        output_resize_factor = 0

    return upscale_factor, input_resize_factor, output_resize_factor

def update_file_widget(a, b, c) -> None:
    if app_state is None or app_state.closing:
        return
    if app_state.refresh_timer is not None:
        app_state.window.after_cancel(app_state.refresh_timer)
    app_state.refresh_timer = app_state.window.after(180, _refresh_file_widget)


def _refresh_file_widget():
    app_state.refresh_timer = None
    file_widget = None if app_state is None else app_state.file_widget
    if file_widget is None:
        return
        
    upscale_factor, input_resize_factor, output_resize_factor = get_values_for_file_widget()

    file_widget.set_upscale_factor(upscale_factor)
    file_widget.set_input_resize_factor(input_resize_factor)
    file_widget.set_output_resize_factor(output_resize_factor)
    file_widget.refresh_pipeline()

def get_current_ai_model() -> str:
    return app_state.preferences.ai_model

def get_current_effective_model_chain() -> str:
    preferences = app_state.preferences
    wf_choice = getattr(preferences, "workflow", "Custom")
    try:
        preset = workflow_engine.get_workflow_preset(wf_choice)
    except KeyError:
        preset = None
    if preset is not None and preset.id != "custom":
        stages = workflow_engine.resolve_preset_stages(preset, DISCOVERED_MODELS)
        if stages:
            return workflow_engine.format_model_chain(stages)
    stage1 = preferences.ai_model
    stage2 = getattr(preferences, "stage2_model", "OFF")
    if stage2 and stage2 != "OFF" and stage2 != MENU_LIST_SEPARATOR[0]:
        return workflow_engine.format_model_chain([stage1, stage2])
    return stage1

def get_current_ai_multithreading() -> int:
    if app_state.preferences.ai_multithreading == "OFF":
        return 1
    return int(app_state.preferences.ai_multithreading.split()[0])

def get_current_concurrency() -> int:
    choice = getattr(app_state.preferences, "concurrency", "OFF")
    if not choice or choice == "OFF":
        return 1
    try:
        return max(1, int(choice.split()[0]))
    except (ValueError, IndexError):
        return 1

def get_current_sharpening_amount() -> float:
    return {
        "OFF": 0,
        "Low": 0.3,
        "High": 0.5,
    }.get(app_state.preferences.sharpening, 0)

def get_first_file_source_dimensions() -> Optional[tuple[int, int]]:
    # Width x height of the first selected file, used to preview the auto-computed
    # Output scale %. Videos report the display resolution (SAR-corrected); the
    # Target ratio option is applied on top, matching the real pipeline.
    if app_state is None or not app_state.selected_file_list: return None

    file_path = app_state.selected_file_list[0]
    widget = app_state.file_widget
    data = widget.media_data.get(file_path) if widget is not None else None
    if data is None:
        return None
    return get_target_ratio_dimensions(data["width"], data["height"], app_state.preferences.target_ratio, data["sar"])

def update_output_scale_for_target_resolution(a = None, b = None, c = None) -> None:
    # Recompute the Output scale % textbox when a target resolution preset is active.
    # Trace-compatible signature (a, b, c) so it can be attached to StringVar traces.
    if app_state is None or app_state.selected_output_resize_factor is None: return
    update_file_widget(1, 2, 3)

    target_height = get_target_resolution_height(app_state.preferences.target_resolution)
    if target_height <= 0: return   # OFF -> keep the manual value

    upscale_factor = get_upscale_factor()
    if upscale_factor <= 0: return   # no AI model selected

    source_dimensions = get_first_file_source_dimensions()
    if not source_dimensions: return
    source_width, source_height = get_target_ratio_dimensions(
        source_dimensions[0],
        source_dimensions[1],
        app_state.preferences.target_ratio,
    )

    try:
        input_resize_factor = int(float(str(app_state.selected_input_resize_factor.get()))) / 100
    except Exception:
        return
    if input_resize_factor <= 0: return

    output_resize_factor = calculate_output_factor_for_target(
        source_width        = source_width,
        source_height       = source_height,
        input_resize_factor = input_resize_factor,
        upscale_factor      = upscale_factor,
        target_size         = target_height
    )

    value = str(round(output_resize_factor * 100))
    if app_state.selected_output_resize_factor.get() != value:
        app_state.selected_output_resize_factor.set(value)

def encoding_settings_from_ui(strict: bool = False) -> EncodingSettings:
    # Read the Convert tab (plus the encoder chosen in the Upscale tab).
    # Non-strict callers fall back safely when variables are absent or invalid.
    preferences = app_state.preferences
    profile     = encoder_profile(preferences.video_codec)
    mode        = preferences.codec_quality_mode if preferences.codec_quality_mode in profile.quality_modes else profile.quality_mode
    low, high   = BITRATE_RANGE if mode == "Bitrate" else profile.quality_range

    def read_number(variable, fallback, label: str) -> int:
        text  = str(variable.get()).strip() if variable is not None else str(fallback)
        value = parse_int_setting(text, None)
        if value is None:
            if strict: raise ValueError(f"{label} must be a number")
            return parse_int_setting(fallback, 0)
        return value

    quality = read_number(getattr(app_state, "selected_quality_value", None), preferences.codec_quality_value, "Quality value")
    if strict and not low <= quality <= high:
        raise ValueError(f"{mode} quality must be between {low} and {high}")

    audio_bitrate = read_number(getattr(app_state, "selected_audio_bitrate", None), preferences.audio_bitrate, "Audio bitrate")
    if strict and audio_bitrate <= 0:
        raise ValueError("Audio bitrate must be a value > 0")

    keyframe_var = getattr(app_state, "selected_keyframe_interval", None)
    keyframe_text = preferences.keyframe_interval
    if keyframe_var is not None:
        keyframe_text = str(keyframe_var.get()).strip()
    if keyframe_text.lower() != "auto":
        keyframe = parse_int_setting(keyframe_text, None)
        if keyframe is None or keyframe <= 0:
            if strict: raise ValueError("Keyframe interval must be Auto or a frame count > 0")
            keyframe_text = "Auto"

    extra_var = getattr(app_state, "selected_extra_args", None)
    extra_text = preferences.extra_args
    if extra_var is not None:
        extra_text = str(extra_var.get())
    extra_args = ()
    if extra_text.strip():
        try:   extra_args = tuple(shlex.split(extra_text))
        except ValueError as error:
            if strict: raise ValueError(f"Extra ffmpeg args are not valid: {error}")
            extra_args = ()

    return EncodingSettings(
        encoder           = preferences.video_codec if preferences.video_codec in ENCODER_PROFILES else DEFAULT_ENCODER,
        quality_mode      = mode,
        quality_value     = quality,
        preset            = preferences.codec_preset,
        tune              = preferences.codec_tune,
        pixel_format      = preferences.pixel_format,
        keyframe_interval = keyframe_text,
        audio_codec       = preferences.audio_codec,
        audio_bitrate     = audio_bitrate,
        faststart         = bool(preferences.faststart),
        extra_args        = extra_args,
        scale_filter      = getattr(preferences, "scale_filter", "Auto"),
        color_matrix      = getattr(preferences, "color_matrix", "Auto"),
        audio_channels    = getattr(preferences, "audio_channels", "Original"),
        keep_subtitles    = bool(getattr(preferences, "keep_subtitles", True)),
    )

def build_encoding_settings() -> Optional[EncodingSettings]:
    try:
        return encoding_settings_from_ui(strict = True)
    except ValueError as error:
        app_state.info_message.set(str(error))
        return None

def sync_convert_widgets() -> None:
    # Re-render the encoder-dependent Convert controls after the Upscale encoder or Workflow changed.
    if app_state is None: return
    preferences = app_state.preferences
    normalize_encoding_preferences(preferences)
    profile = encoder_profile(preferences.video_codec)
    widgets = getattr(App, "_convert_widgets", None) or {}

    def set_menu(key: str, values, current: str) -> None:
        menu = widgets.get(key)
        if menu is None or not menu.winfo_exists(): return
        menu.configure(values = list(values))
        menu.set(current)

    set_menu("quality_mode",   profile.quality_modes,            preferences.codec_quality_mode)
    set_menu("preset",         profile.presets,                  preferences.codec_preset)
    set_menu("tune",           tune_list + list(profile.tunes),  preferences.codec_tune)
    set_menu("pixel_format",   pixel_format_list,                preferences.pixel_format)
    set_menu("scale_filter",   scale_filter_list,                getattr(preferences, "scale_filter", "Auto"))
    set_menu("color_matrix",   color_matrix_list,                getattr(preferences, "color_matrix", "Auto"))
    set_menu("audio_codec",    audio_codec_list,                 preferences.audio_codec)
    set_menu("audio_channels", audio_channels_list,              getattr(preferences, "audio_channels", "Original"))
    set_menu("subtitles",      subtitles_list,                   "Copy" if getattr(preferences, "keep_subtitles", True) else "OFF")
    set_menu("faststart",      faststart_list,                   "ON" if preferences.faststart else "OFF")

    for attr, value in (
        ("selected_quality_value",     preferences.codec_quality_value),
        ("selected_keyframe_interval", preferences.keyframe_interval),
        ("selected_audio_bitrate",     preferences.audio_bitrate),
        ("selected_extra_args",        preferences.extra_args),
    ):
        var = getattr(app_state, attr, None)
        if var is not None and var.get() != str(value):
            var.set(str(value))

    enc_info = getattr(app_state, "convert_encoder_info", None)
    if enc_info is not None:
        if preferences.video_codec in ENCODER_PROFILES:
            enc_info.set(profile.codec)
        else:
            enc_info.set("Select a codec")
    container_info = getattr(app_state, "convert_container_info", None)
    if container_info is not None:
        container_info.set(preferences.video_extension)

def _completed_video_key(video_path: str, config=None, source_key=None) -> tuple:
    data = app_state.file_widget.media_data.get(video_path, {}) if app_state.file_widget is not None else {}
    if config is None:
        model, sharpening = get_current_effective_model_chain(), get_current_sharpening_amount()
        workflow = getattr(app_state.preferences, "workflow", "Custom")
        pre_clean = getattr(app_state.preferences, "pre_clean", "OFF")
        try:
            input_factor = float(app_state.selected_input_resize_factor.get()) / 100
            output_factor = float(app_state.selected_output_resize_factor.get()) / 100
        except ValueError:
            input_factor, output_factor = 0, 0
        ratio, target = app_state.preferences.target_ratio, app_state.preferences.target_resolution
        deinterlace = app_state.preferences.deinterlace
        encoding, extension = encoding_settings_from_ui().signature(), app_state.preferences.video_extension
        output_path, source_root = app_state.selected_output_path.get(), app_state.source_root
    else:
        model, sharpening = config.selected_AI_model, config.selected_sharpening_amount
        workflow = getattr(config, "selected_workflow", "Custom")
        pre_clean = getattr(config, "selected_pre_clean", "OFF")
        input_factor, output_factor = config.input_resize_factor, config.output_resize_factor
        ratio, target = config.selected_target_ratio, config.selected_target_resolution
        deinterlace = config.selected_deinterlace
        encoding, extension = config.selected_encoding.signature(), config.selected_video_extension
        output_path, source_root = config.selected_output_path, config.source_root
    directory = _build_output_path_base(video_path, output_path, source_root)
    directory += _build_name_suffix(model, sharpening, ratio, selected_workflow=workflow)
    if get_target_resolution_height(target) > 0:
        output_factor = None
    return (
        source_key if source_key is not None else data.get("key", (video_path, None)),
        model, sharpening, input_factor, output_factor, ratio, target, deinterlace, pre_clean,
        encoding, extension, directory,
    )

def build_processing_config() -> Optional[ProcessingConfig]:
    # Selected files 
    try:
        selected_file_list = app_state.file_widget.get_selected_file_list()
    except Exception:
        app_state.info_message.set("Please select a file")
        return None

    if len(selected_file_list) <= 0:
        app_state.info_message.set("Please select a file")
        return None

    app_state.selected_file_list = selected_file_list


    # AI model / workflow chain
    selected_AI_model = get_current_effective_model_chain()
    if selected_AI_model == MENU_LIST_SEPARATOR[0]:
        app_state.info_message.set("Please select the AI model")
        return None


    # Input resize factor
    try:
        input_resize_factor = int(float(str(app_state.selected_input_resize_factor.get())))
    except Exception:
        app_state.info_message.set("Input resolution % must be a number")
        return None

    if input_resize_factor > 0: input_resize_factor = input_resize_factor/100
    else:
        app_state.info_message.set("Input resolution % must be a value > 0")
        return None


    # Output resize factor
    try:
        output_resize_factor = int(float(str(app_state.selected_output_resize_factor.get())))
    except Exception:
        app_state.info_message.set("Output resolution % must be a number")
        return None

    if output_resize_factor > 0: output_resize_factor = output_resize_factor/100
    else:
        app_state.info_message.set("Output resolution % must be a value > 0")
        return None


    # VRAM limiter -> tiles resolution
    try:
        vram_limiter_gb = int(float(str(app_state.selected_VRAM_limiter.get())))
    except Exception:
        app_state.info_message.set("GPU VRAM value must be a number")
        return None

    if vram_limiter_gb <= 0:
        app_state.info_message.set("GPU VRAM value must be a value > 0")
        return None

    first_stage = workflow_engine.parse_model_chain(selected_AI_model)[0]
    vram_multiplier  = VRAM_model_usage.get(first_stage, 1)
    tiles_resolution = max(256, int(vram_multiplier * vram_limiter_gb * 100))

    # Convert tab: encoding settings bound to the encoder chosen in the Upscale tab
    if app_state.preferences.video_codec not in ENCODER_PROFILES:
        app_state.info_message.set("Please select the video codec")
        return None

    selected_encoding = build_encoding_settings()
    if selected_encoding is None:
        return None

    has_video = any(check_if_file_is_video(f) for f in selected_file_list)
    if has_video:
        if missing_ffmpeg():
            app_state.info_message.set("FFmpeg not found")
            show_error_message(MISSING_FFMPEG_MESSAGE)
            return None
        audio_problem = validate_audio_container(app_state.preferences.video_extension, selected_encoding.audio_codec)
        if audio_problem is not None:
            app_state.info_message.set(audio_problem)
            return None

    sync_encoding_preferences_from_ui()

    selected_gpu = GPU.find(app_state.preferences.gpu)
    use_nvidia_deint = (
        CUDA_DEINTERLACE_SUPPORTED
        and selected_gpu is not None
        and selected_gpu.vendor_id == GPU.VENDOR_NVIDIA
    )
    workflow_label = getattr(app_state.preferences, "workflow", "Custom")
    try:
        workflow_id = workflow_engine.get_workflow_preset(workflow_label).id
    except KeyError:
        workflow_id = "custom"

    return ProcessingConfig(
        selected_file_list         = list(selected_file_list),
        source_root                = app_state.source_root,
        selected_output_path       = app_state.selected_output_path.get(),
        selected_AI_model          = selected_AI_model,
        selected_AI_multithreading = get_current_ai_multithreading(),
        input_resize_factor        = input_resize_factor,
        output_resize_factor       = output_resize_factor,
        selected_gpu               = GPU.device_id_for(app_state.preferences.gpu),
        use_nvidia_deinterlace     = use_nvidia_deint,
        tiles_resolution           = tiles_resolution,
        selected_sharpening_amount = get_current_sharpening_amount(),
        selected_keep_frames       = app_state.preferences.keep_frames,
        selected_deinterlace       = app_state.preferences.deinterlace,
        selected_target_resolution = app_state.preferences.target_resolution,
        selected_target_ratio      = app_state.preferences.target_ratio,
        selected_image_extension   = app_state.preferences.image_extension,
        selected_video_extension   = app_state.preferences.video_extension,
        selected_encoding          = selected_encoding,
        selected_concurrency       = get_current_concurrency(),
        selected_workflow          = workflow_id,
        selected_stage2_model      = getattr(app_state.preferences, "stage2_model", "OFF"),
        selected_pre_clean         = getattr(app_state.preferences, "pre_clean", "OFF"),
        selected_video_pipeline    = getattr(app_state.preferences, "video_pipeline", "On disk"),
        preserve_sar_pixels        = bool(getattr(app_state.preferences, "preserve_sar_pixels", False)),
        vram_gb                    = vram_limiter_gb,
    )

def missing_runtime_dependencies() -> list[str]:
    missing = []
    if not platform_services.binary_available(FFMPEG_EXE_PATH):
        missing.append("ffmpeg")
    if not platform_services.binary_available(FFPROBE_EXE_PATH):
        missing.append("ffprobe")
    return missing

MISSING_FFMPEG_MESSAGE = (
    "FFmpeg is not installed (or not in Assets/ / PATH).\n"
    "Video upscaling needs both ffmpeg and ffprobe.\n"
    "  Ubuntu / Debian:  sudo apt install ffmpeg\n"
    "  Windows:          place ffmpeg.exe and ffprobe.exe in Assets/"
)

def missing_ffmpeg() -> bool:
    return bool(missing_runtime_dependencies())

def report_missing_dependencies() -> None:
    missing = missing_runtime_dependencies()
    if missing:
        print(f"[{app_name}] Missing runtime tools: {', '.join(missing)}")
        if app_state is not None and app_state.info_message is not None:
            app_state.info_message.set(f"Missing: {', '.join(missing)}")

def show_error_message(exception: str) -> None:
    messageBox_title    = "Upscale error"
    messageBox_subtitle = "Please report the error on Github or Telegram"
    messageBox_text     = f"\n {str(exception)} \n"

    MessageBox(
        messageType   = "error",
        title         = messageBox_title,
        subtitle      = messageBox_subtitle,
        default_value = None,
        option_list   = [messageBox_text]
    )

def show_disk_space_error_message(warning: str) -> None:
    messageBox_title    = "Not enough disk space"
    messageBox_subtitle = "Free up some space on the output drive and try again"
    messageBox_text     = f"\n {warning} \n"

    MessageBox(
        messageType   = "error",
        title         = messageBox_title,
        subtitle      = messageBox_subtitle,
        default_value = None,
        option_list   = [messageBox_text]
    )

def check_disk_space(output_path: str, selected_file_list: list[str]) -> Optional[str]:
    # Images are tiny; only videos (extracted frames + re-encode) can meaningfully fill a disk.
    video_file_list = [f for f in selected_file_list if check_if_file_is_video(f)]
    if not video_file_list: return None

    # No output folder selected -> output is saved next to each source file.
    if output_path == OUTPUT_PATH_CODED:
        check_path = os_path_dirname(video_file_list[0])
    else:
        check_path = output_path if os_path_exists(output_path) else os_path_dirname(output_path)
    if not check_path or not os_path_exists(check_path): return None

    try:
        free_gb = shutil_disk_usage(check_path).free / (1024 ** 3)
    except Exception:
        return None

    if free_gb < MIN_FREE_DISK_SPACE_GB:
        return f"Not enough free disk space on the output drive ({free_gb:.1f} GB free, at least {MIN_FREE_DISK_SPACE_GB} GB recommended)"

    return None

def get_upscale_factor() -> int:
    selected_AI_model = get_current_effective_model_chain()
    if selected_AI_model == MENU_LIST_SEPARATOR[0]: return 0
    return get_model_upscale_factor(selected_AI_model)

def test_workflow_button_command() -> None:
    if app_state.closing or app_state.starting or app_state.stopping or app_state.testing_workflow or app_state.process_upscale_orchestrator is not None:
        return
    if not app_state.selected_file_list:
        app_state.info_message.set("Select a video first")
        return
    first_file = app_state.selected_file_list[0]
    if not check_if_file_is_video(first_file):
        app_state.info_message.set("TEST requires a video file")
        return
    if missing_ffmpeg():
        show_error_message(MISSING_FFMPEG_MESSAGE)
        return

    out_base = app_state.selected_output_path.get()
    if out_base == OUTPUT_PATH_CODED:
        out_base = os_path_dirname(first_file)
    stem = os_path_splitext(os_path_basename(first_file))[0]
    test_dir = os_path_join(out_base, f"WorkflowTest_{stem}")

    try:
        vram_gb = max(1, int(float(str(app_state.selected_VRAM_limiter.get()))))
    except Exception:
        vram_gb = 6
    gpu_id = GPU.device_id_for(app_state.preferences.gpu)

    wf_choice = getattr(app_state.preferences, "workflow", "Custom")
    try:
        preset = workflow_engine.get_workflow_preset(wf_choice)
    except KeyError:
        preset = workflow_engine.get_workflow_preset("custom")
    test_ids = None if preset.id == "custom" else [preset.id]

    app_state.testing_workflow = True
    app_state.info_message.set("Testing workflows…")

    def worker():
        try:
            report = workflow_engine.run_workflow_comparison_test(
                input_path=first_file,
                output_dir=test_dir,
                workflow_ids=test_ids,
                start_sec="auto",
                duration_sec=3.0,
                encode_clips=True,
                gpu_device_id=gpu_id,
                vram_gb=vram_gb,
                progress_cb=lambda msg: app_state.window.after(0, lambda m=msg: app_state.info_message.set(m[:42])) if not app_state.closing else None,
            )
            rec = report.get("recommended_workflow", "")
            msg = f"Test done: {rec}" if rec else "Test completed"
            print(f"[TEST] Report saved: {report.get('markdown_report', test_dir)}")
            if not app_state.closing:
                app_state.window.after(0, lambda: (
                    app_state.info_message.set(msg),
                    open_info_messagebox(
                        "Workflow Test Complete",
                        f"Recommended preset: {rec}",
                        [
                            f"Fastest: {report.get('fastest_workflow', '')}",
                            f"Markdown report:\n{report.get('markdown_report', test_dir)}",
                            f"Comparison images saved in:\n{test_dir}",
                        ],
                    ),
                ))
        except Exception as exc:
            print(f"[TEST] Failed: {exc}")
            if not app_state.closing:
                app_state.window.after(0, lambda e=exc: (
                    app_state.info_message.set("Workflow test error"),
                    show_error_message(f"Workflow test failed: {e}"),
                ))
        finally:
            app_state.testing_workflow = False

    Thread(target=worker, name="workflow-test", daemon=True).start()

# GUI widget factories ------------------

def place_option_background(row: float) -> None:
    background = App.create_option_background()
    App.place_in_tab(background, relx = 0.75, rely = row, relwidth = 0.48, anchor = "center")

# GUI callbacks ----------------------

def apply_app_zoom(zoom: float) -> None:
    set_window_scaling(zoom)
    set_widget_scaling(zoom)

def load_selected_files(selected_file_list: list[str], source_root: Optional[str] = None) -> None:
    if app_state.closing or app_state.starting or app_state.process_upscale_orchestrator is not None:
        return
    if not selected_file_list:
        app_state.info_message.set("Not supported files :(")
        return

    upscale_factor, input_resize_factor, output_resize_factor = get_values_for_file_widget()

    selected_file_list = list(dict.fromkeys(selected_file_list))
    if app_state.file_widget is not None:
        app_state.file_widget.destroy()
    for widget in getattr(App, "_load_widgets", []):
        widget.place_forget()
    app_state.selected_file_list = selected_file_list
    app_state.source_root        = source_root
    app_state.file_widget = FileWidget(
        master               = App.get_app_window(), 
        selected_file_list   = selected_file_list,
        upscale_factor       = upscale_factor,
        input_resize_factor  = input_resize_factor,
        output_resize_factor = output_resize_factor,
        fg_color             = background_color, 
        bg_color             = background_color
    )
    app_state.file_widget.place(relx = 0.0, rely = LEFT_PANEL_TOP, relwidth = 0.5, relheight = LEFT_PANEL_HEIGHT)
    update_output_scale_for_target_resolution()
    app_state.info_message.set("Ready")

def open_files_action():
    app_state.info_message.set("Selecting files")

    uploaded_files_list = list(filedialog.askopenfilenames())
    if not uploaded_files_list:
        app_state.info_message.set("Ready")
        return
    supported_files_list = [file for file in uploaded_files_list if is_supported_file(file)]
    print(f"> Uploaded files: {len(uploaded_files_list)} => Supported files: {len(supported_files_list)}")
    load_selected_files(supported_files_list)

def open_folder_action():
    if app_state.folder_future is not None and not app_state.folder_future.done():
        app_state.folder_cancel.set()
        app_state.folder_future.cancel()
        app_state.folder_future = None
        app_state.info_message.set("Folder scan cancelled")
        return
    app_state.info_message.set("Selecting folder")
    source_root = filedialog.askdirectory()
    if not source_root:
        app_state.info_message.set("Ready")
        return

    if app_state.folder_cancel is not None:
        app_state.folder_cancel.set()
    cancel = Event()
    app_state.folder_cancel = cancel
    app_state.info_message.set("Scanning folder… SELECT FOLDER again to cancel")
    try:
        app_state.folder_future = app_state.ui_jobs.submit(discover_supported_files, source_root, cancel)
    except Full:
        app_state.info_message.set("Preview workers busy; try selecting the folder again")
        return
    future = app_state.folder_future
    def collect():
        if app_state.closing or cancel.is_set():
            return
        if not future.done():
            app_state.window.after(80, collect)
            return
        try:
            load_selected_files(future.result(), source_root)
        except Exception as error:
            app_state.info_message.set(f"Cannot read folder: {error}")
        app_state.folder_future = None
    app_state.window.after(80, collect)

def open_output_path_action():
    asked_selected_output_path = filedialog.askdirectory()
    if asked_selected_output_path == "":
        app_state.selected_output_path.set(OUTPUT_PATH_CODED)
        app_state.preferences.output_path = OUTPUT_PATH_CODED
    else:
        app_state.selected_output_path.set(asked_selected_output_path)
        app_state.preferences.output_path = asked_selected_output_path

    update_file_widget(1, 2, 3)

def apply_auto_vram_for_gpu(selected_gpu: str, fallback: Optional[str] = None) -> None:
    detected_vram = GPU.vram_for(selected_gpu)
    if   detected_vram is not None: value = str(detected_vram)
    elif fallback      is not None: value = fallback
    else:                           return

    app_state.selected_VRAM_limiter.set(value)
    app_state.preferences.vram_limiter = value

def apply_auto_codec_for_gpu(selected_gpu: str) -> None:
    codec = GPU.codec_for(selected_gpu)
    if codec is None or codec not in video_codec_list:
        return

    app_state.preferences.video_codec = codec
    if app_state.selected_video_codec is not None:
        app_state.selected_video_codec.set(codec)

def open_info_messagebox(title: str, subtitle: str, option_list: list) -> None:
    MessageBox(
        messageType   = "info",
        title         = title,
        subtitle      = subtitle,
        default_value = None,
        option_list   = option_list
    )



# App lifecycle ----------------------

def sync_encoding_preferences_from_ui() -> None:
    # Mirror the Convert-tab text boxes into the preferences, so the saved JSON and
    # the completion keys describe exactly what the last run used.
    preferences = app_state.preferences
    for attr, attribute in (
        ("selected_quality_value",     "codec_quality_value"),
        ("selected_keyframe_interval", "keyframe_interval"),
        ("selected_audio_bitrate",     "audio_bitrate"),
        ("selected_extra_args",        "extra_args"),
    ):
        variable = getattr(app_state, attr, None)
        if variable is not None: setattr(preferences, attribute, str(variable.get()).strip())

def save_user_choices_in_json() -> None:
    app_state.preferences.output_path = app_state.selected_output_path.get()
    app_state.preferences.input_resize_factor = str(app_state.selected_input_resize_factor.get())
    app_state.preferences.output_resize_factor = str(app_state.selected_output_resize_factor.get())
    app_state.preferences.vram_limiter = str(app_state.selected_VRAM_limiter.get())
    sync_encoding_preferences_from_ui()

    user_preference = {
        "default_app_zoom":             app_state.preferences.app_zoom,
        "default_workflow":             app_state.preferences.workflow,
        "default_AI_model":             app_state.preferences.ai_model,
        "default_stage2_model":         app_state.preferences.stage2_model,
        "default_AI_multithreading":    app_state.preferences.ai_multithreading,
        "default_concurrency":          app_state.preferences.concurrency,
        "default_gpu":                  app_state.preferences.gpu,
        "default_keep_frames":          "ON" if app_state.preferences.keep_frames else "OFF",
        "default_video_pipeline":       app_state.preferences.video_pipeline,
        "default_deinterlace":          app_state.preferences.deinterlace,
        "default_pre_clean":            app_state.preferences.pre_clean,
        "default_target_resolution":    app_state.preferences.target_resolution,
        "default_target_ratio":         app_state.preferences.target_ratio,
        "default_preserve_sar_pixels":  "ON" if app_state.preferences.preserve_sar_pixels else "OFF",
        "default_image_extension":      app_state.preferences.image_extension,
        "default_video_extension":      app_state.preferences.video_extension,
        "default_video_codec":          app_state.preferences.video_codec,
        "default_sharpening":           app_state.preferences.sharpening,
        "default_output_path":          app_state.preferences.output_path,
        "default_input_resize_factor":  app_state.preferences.input_resize_factor,
        "default_output_resize_factor": app_state.preferences.output_resize_factor,
        "default_VRAM_limiter":         app_state.preferences.vram_limiter,
        "default_codec_quality_mode":   app_state.preferences.codec_quality_mode,
        "default_codec_quality_value":  app_state.preferences.codec_quality_value,
        "default_codec_preset":         app_state.preferences.codec_preset,
        "default_codec_tune":           app_state.preferences.codec_tune,
        "default_pixel_format":         app_state.preferences.pixel_format,
        "default_keyframe_interval":    app_state.preferences.keyframe_interval,
        "default_audio_codec":          app_state.preferences.audio_codec,
        "default_audio_bitrate":        app_state.preferences.audio_bitrate,
        "default_faststart":            "ON" if app_state.preferences.faststart else "OFF",
        "default_extra_args":           app_state.preferences.extra_args,
        "default_scale_filter":         app_state.preferences.scale_filter,
        "default_color_matrix":         app_state.preferences.color_matrix,
        "default_audio_channels":       app_state.preferences.audio_channels,
        "default_keep_subtitles":       "ON" if app_state.preferences.keep_subtitles else "OFF",
    }
    user_preference_json = json_dumps(user_preference)
    with atomic_destination(USER_PREFERENCE_PATH) as temporary:
        with open(temporary, "w", encoding="utf-8") as preference_file:
            preference_file.write(user_preference_json)

def load_user_preferences() -> UserPreferences:
    if os_path_exists(USER_PREFERENCE_PATH):
        try:
            with open(USER_PREFERENCE_PATH, "r", encoding="utf-8") as json_file:
                json_data = json_load(json_file)
            print(f"[{app_name}] Preference file exist")
        except Exception as e:
            print(f"[{app_name}] Preference file is corrupted ({e}), using default coded value")
            return UserPreferences()

        def pick(key: str, allowed: list[str], default: str) -> str:
            value = json_data.get(key, default)
            return value if value in allowed and value != MENU_LIST_SEPARATOR[0] else default

        return UserPreferences(
            app_zoom             = pick("default_app_zoom",          zoom_option_list,       "100%"),
            workflow             = pick("default_workflow",          workflow_preset_list,   workflow_preset_list[0]),
            ai_model             = pick("default_AI_model",          AI_models_list,         AI_models_list[0]),
            stage2_model         = pick("default_stage2_model",      stage2_models_list,     "OFF"),
            ai_multithreading    = pick("default_AI_multithreading", AI_multithreading_list, AI_multithreading_list[0]),
            concurrency          = pick("default_concurrency",       concurrency_list,       concurrency_list[0]),
            gpu                  = json_data.get("default_gpu", gpus_list[0]),
            keep_frames          = json_data.get("default_keep_frames", keep_frames_list[1]) == "ON",
            video_pipeline       = pick("default_video_pipeline",    video_pipeline_list,    video_pipeline_list[0]),
            deinterlace          = pick("default_deinterlace",       deinterlace_list,       deinterlace_list[0]),
            pre_clean            = pick("default_pre_clean",         pre_clean_list,         pre_clean_list[0]),
            target_resolution    = pick("default_target_resolution", resolution_size_list,   resolution_size_list[0]),
            target_ratio         = pick("default_target_ratio",      target_ratio_list,      target_ratio_list[0]),
            preserve_sar_pixels  = json_data.get("default_preserve_sar_pixels", "OFF") == "ON",
            image_extension      = pick("default_image_extension",   image_extension_list,   image_extension_list[0]),
            video_extension      = pick("default_video_extension",   video_extension_list,   video_extension_list[0]),
            video_codec          = pick("default_video_codec",       video_codec_list,       video_codec_list[0]),
            sharpening           = pick("default_sharpening",        sharpening_list,        sharpening_list[1]),
            output_path          = json_data.get("default_output_path",          OUTPUT_PATH_CODED),
            input_resize_factor  = str(json_data.get("default_input_resize_factor",  "50")),
            output_resize_factor = str(json_data.get("default_output_resize_factor", "100")),
            vram_limiter         = str(json_data.get("default_VRAM_limiter",         "4")),
            codec_quality_mode   = json_data.get("default_codec_quality_mode",   UserPreferences.codec_quality_mode),
            codec_quality_value  = str(json_data.get("default_codec_quality_value", UserPreferences.codec_quality_value)),
            codec_preset         = json_data.get("default_codec_preset",         UserPreferences.codec_preset),
            codec_tune           = json_data.get("default_codec_tune",           UserPreferences.codec_tune),
            pixel_format         = pick("default_pixel_format",      pixel_format_list,      UserPreferences.pixel_format),
            keyframe_interval    = str(json_data.get("default_keyframe_interval", UserPreferences.keyframe_interval)),
            audio_codec          = pick("default_audio_codec",       audio_codec_list,       UserPreferences.audio_codec),
            audio_bitrate        = str(json_data.get("default_audio_bitrate",    UserPreferences.audio_bitrate)),
            faststart            = json_data.get("default_faststart", "ON") == "ON",
            extra_args           = str(json_data.get("default_extra_args", "")),
            scale_filter         = pick("default_scale_filter",      scale_filter_list,      UserPreferences.scale_filter),
            color_matrix         = pick("default_color_matrix",      color_matrix_list,      UserPreferences.color_matrix),
            audio_channels       = pick("default_audio_channels",    audio_channels_list,    UserPreferences.audio_channels),
            keep_subtitles       = json_data.get("default_keep_subtitles", "ON") == "ON",
        )

    print(f"[{app_name}] Preference file does not exist, using default coded value")
    return UserPreferences()

def cancel_tk_callbacks(window):
    # Cancel callbacks before Tcl commands are deleted (including toolkit timers).
    for callback in window.tk.splitlist(window.tk.call("after", "info")):
        # Cancel the timer only. Its owning widget still owns the Tcl command
        # and will delete it during destroy; using root.after_cancel here would
        # delete another widget's command twice.
        window.tk.call("after", "cancel", callback)


def on_app_close() -> None:
    if app_state.closing:
        if not app_state.stopping:
            stop_upscale_process(CLOSE_APP_STATUS)
        return
    try:
        save_user_choices_in_json()
    except OSError as error:
        print(f"Cannot save preferences: {error}")
    app_state.closing = True
    if app_state.refresh_timer is not None:
        app_state.window.after_cancel(app_state.refresh_timer)
        app_state.refresh_timer = None
    if app_state.folder_cancel is not None:
        app_state.folder_cancel.set()
    app_state.ui_jobs.close()
    stop_upscale_process(CLOSE_APP_STATUS)

class App():

    # Tabs -------------------------------------------------
    TAB_UPSCALE = "upscale"
    TAB_CONVERT = "convert"

    tab_widgets:      dict = {}
    tab_buttons:      dict = {}
    active_tab:       Optional[str] = None
    _building_tab:    Optional[str] = None
    _convert_widgets: dict = {}

    # Init -------------------------------------------------

    def __init__(self, window) -> None:
        self.toplevel_window = None
        window.protocol("WM_DELETE_WINDOW", on_app_close)

        window.title(get_AI_engine_info())
        window.geometry("1000x675")
        window.resizable(False, False)
        platform_services.apply_window_icon(window, LOGO_ICO_PATH, LOGO_PNG_PATH)

        App.tab_widgets, App.tab_buttons, App._convert_widgets = {}, {}, {}
        App.active_tab, App._building_tab = None, None

        self.place_loadFile_section()
        self.place_app_name()
        self.place_tab_bar()
        self.place_app_zoom_and_links()

        App._building_tab = App.TAB_UPSCALE
        self.place_workflow_menu()
        self.place_AI_menu()
        self.place_stage2_sharpen_menus()
        self.place_AI_multithreading_menu()
        self.place_input_output_resolution_textboxs()
        self.place_gpu_gpuVRAM_menus()
        self.place_image_video_output_menus()
        self.place_video_codec_pipeline_menus()
        self.place_deinterlace_menu()
        self.place_target_resolution_menu()
        self.place_keep_frames_sar_menus()
        self.place_output_path_textbox()

        App._building_tab = App.TAB_CONVERT
        self.place_convert_encoder_menu()
        self.place_convert_quality_menus()
        self.place_convert_preset_menus()
        self.place_convert_pixel_format_menus()
        self.place_convert_filter_menus()
        self.place_convert_audio_menus()
        self.place_convert_audio_channels_menus()
        self.place_convert_container_menus()
        self.place_convert_extra_args_textbox()

        App._building_tab = None
        self.place_message_label()
        self.place_test_button()
        self.place_upscale_button()
        sync_convert_widgets()
        App.show_tab(App.TAB_UPSCALE)

    # Widget placement (place_*) ---------------------------

    @staticmethod
    def place_at(widget, relx: float, rely: float) -> None:
        App.place_in_tab(widget, relx = relx, rely = rely, anchor = "center")

    @staticmethod
    def place_in_tab(widget, **options) -> None:
        widget.place(**options)
        if App._building_tab is None:
            return
        App.tab_widgets.setdefault(App._building_tab, []).append((widget, dict(options)))

    @staticmethod
    def show_tab(tab: str) -> None:
        if tab == App.active_tab:
            return
        App.active_tab = tab
        for name, entries in App.tab_widgets.items():
            for widget, options in entries:
                if not widget.winfo_exists():
                    continue
                if name == tab:
                    widget.place(**options)
                else:
                    widget.place_forget()
        for name, button in App.tab_buttons.items():
            active = name == tab
            if not button.winfo_exists():
                continue
            button.configure(
                fg_color     = widget_background_color if active else "transparent",
                border_color = UI_ACCENT_COLOR         if active else CARD_BORDER_COLOR,
                text_color   = CARD_TITLE_COLOR        if active else CARD_MUTED_COLOR,
            )

    @staticmethod
    def place_loadFile_section() -> None:
        existing = getattr(App, "_load_widgets", None)
        if existing:
            background, input_file_text, input_files_button, input_folder_button = existing
            background.place(relx = 0.0, rely = LEFT_PANEL_TOP, relwidth = 0.5, relheight = LEFT_PANEL_HEIGHT)
            App.place_at(input_file_text, 0.25, 0.4)
            App.place_at(input_files_button, 0.25, 0.5)
            App.place_at(input_folder_button, 0.25, 0.56)
            return
        background = App.create_panel_background()

        text_drop = (
            " SUPPORTED FILES \n\n "
            "IMAGES - jpg jpeg png webp bmp tif tiff \n "
            "VIDEOS - mp4 webm mkv flv gif m4v avi mov mpg mpeg vob qt 3gp "
        )

        input_file_text = CTkLabel(
            master     = App.get_app_window(),
            text       = text_drop,
            fg_color   = background_color,
            bg_color   = background_color,
            text_color = CARD_MUTED_COLOR,
            width      = 420,
            height     = 150,
            font       = bold13,
            anchor     = "center"
        )

        input_files_button = CTkButton(
            master        = App.get_app_window(),
            command       = open_files_action,
            text          = "SELECT FILES",
            width         = 140,
            height        = 30,
            font          = bold12,
            border_width  = 2,
            corner_radius = UI_CORNER_RADIUS,
            fg_color      = "#282828",
            text_color    = "#E0E0E0",
            border_color  = UI_ACCENT_COLOR
        )
        input_folder_button = CTkButton(
            master        = App.get_app_window(),
            command       = open_folder_action,
            text          = "SELECT FOLDER",
            width         = 140,
            height        = 30,
            font          = bold12,
            border_width  = 2,
            corner_radius = UI_CORNER_RADIUS,
            fg_color      = "#282828",
            text_color    = "#E0E0E0",
            border_color  = UI_ACCENT_COLOR
        )

        background.place(relx = 0.0, rely = LEFT_PANEL_TOP, relwidth = 0.5, relheight = LEFT_PANEL_HEIGHT)
        App.place_at(input_file_text, 0.25, 0.4)
        App.place_at(input_files_button, 0.25, 0.5)
        App.place_at(input_folder_button, 0.25, 0.56)
        App._load_widgets = (background, input_file_text, input_files_button, input_folder_button)

    @staticmethod
    def place_app_name() -> None:
        background = App.create_panel_background()
        app_name_label = CTkLabel(
            master     = App.get_app_window(),
            text       = app_name + " " + version,
            fg_color   = background_color,
            bg_color   = background_color,
            text_color = app_name_color,
            font       = bold18,
            anchor     = "w"
        )
        background.place(relx = 0.5, rely = 0.0, relwidth = 0.5, relheight = 1.0)
        App.place_in_tab(app_name_label, relx = 0.02, rely = ROW_HEADER, anchor = "w")

    @staticmethod
    def place_tab_bar() -> None:
        def create_tab_button(tab: str, text: str) -> CTkButton:
            button = CTkButton(
                master        = App.get_app_window(),
                command       = lambda: App.show_tab(tab),
                text          = text,
                width         = 92,
                height        = 26,
                font          = bold12,
                border_width  = 2,
                corner_radius = UI_CORNER_RADIUS,
                fg_color      = "transparent",
                text_color    = CARD_MUTED_COLOR,
                border_color  = CARD_BORDER_COLOR,
            )
            App.tab_buttons[tab] = button
            return button

        upscale_tab = create_tab_button(App.TAB_UPSCALE, "UPSCALE")
        convert_tab = create_tab_button(App.TAB_CONVERT, "CONVERT")

        App.place_at(upscale_tab, COL_TAB_UPSCALE, ROW_HEADER)
        App.place_at(convert_tab, COL_TAB_CONVERT, ROW_HEADER)

    @staticmethod
    def place_app_zoom_and_links() -> None:
        label_app_zoom = CTkLabel(
            master     = App.get_app_window(),
            text       = "Zoom",
            width      = 42,
            height     = 22,
            fg_color   = "transparent",
            bg_color   = background_color,
            text_color = CARD_TITLE_COLOR,
            font       = bold12,
            anchor     = "e"
        )
        zoom_option_menu = App.create_option_menu(
            command       = App.select_app_zoom,
            values        = zoom_option_list,
            default_value = app_state.preferences.app_zoom,
            width         = 66
        )
        App.place_at(label_app_zoom,   0.736, ROW_HEADER)
        App.place_at(zoom_option_menu, 0.802, ROW_HEADER)

        def opentelegram() -> None: open_browser(telegramme, new=1)
        def opengithub()   -> None: open_browser(githubme, new=1)

        telegram_button = App.create_link_button(command = opentelegram, icon = logo_telegram)
        git_button      = App.create_link_button(command = opengithub, icon = logo_git)
        log_button      = App.create_link_button(command = show_realtime_logs, icon = log_icon)
        App.place_at(telegram_button, 0.875, ROW_HEADER)
        App.place_at(git_button,      0.913, ROW_HEADER)
        App.place_at(log_button,      0.951, ROW_HEADER)

    # Upscale tab placement --------------------------------

    @staticmethod
    def place_workflow_menu() -> None:
        def open_info_workflow():
            option_list = [
                f"\n {preset.label} [{preset.id}]\n  - {preset.description}"
                for preset in workflow_engine.WORKFLOW_PRESETS
            ]
            open_info_messagebox(
                "Workflow",
                "Select a multi-stage restoration preset (or Custom to configure manually)",
                option_list,
            )

        row = ROW_WORKFLOW
        place_option_background(row)
        info_button = App.create_info_button(open_info_workflow, "Workflow")
        menu_width  = App.menu_width_for_texts(workflow_preset_list, 175, 225)
        option_menu = App.create_option_menu(
            App.select_workflow_from_menu,
            workflow_preset_list,
            app_state.preferences.workflow,
            width    = menu_width,
            variable = getattr(app_state, "selected_workflow_var", None),
        )
        App.place_single_row(row, option_menu, left_info = info_button)

    @staticmethod
    def place_AI_menu() -> None:
        def open_info_AI_model():
            option_list = [
                "\n"
                "TinySRx4 (Experimental Diffusion 4x)\n"
                " - Requires tinysr_vae_encoder_fp16, tinysr_transformer_int8 & tinysr_vae_decoder_fp16\n",

                "\n"
                "Anime Restoration Models (Auto-discovered from AI-onnx/)\n"
                " - 1x: BroadcastToStudiox1, AniSD_DB_SPANx1 (MPEG-2 deblock/deband)\n"
                " - 2x: AniSD_AC_SPANx2, AniSD_DC_SPANx2, AniSD_SPANx2, AniSD_AC_RPLKSRx2\n"
                " - 2x: Fallin_CUGAN_Softx2 (smooth cel lines), Ani4Kv2_Compactx2 (HD->4K finisher)\n"
                " - 4x: RealESRGAN_Anime6Bx4 (RRDB-6B detailed painted backgrounds)\n",

                "\n"
                "General Models\n"
                " - LVAx2, RealESR_Gx4, RealESR_Ax4, BSRGANx2, BSRGANx4, RealESRGANx4, MSharpx4, IRCNN_Mx1/Lx1\n"
                " - Drop any additional .onnx file in AI-onnx/ to add it automatically\n",
            ]
            open_info_messagebox("AI model", "Select the Stage 1 AI model (auto-discovered from AI-onnx/)", option_list)

        row = ROW_AI_MODEL
        place_option_background(row)
        info_button = App.create_info_button(open_info_AI_model, "AI model")
        menu_width  = App.menu_width_for_texts(AI_models_list, 175, 225)
        option_menu = App.create_option_menu(
            App.select_AI_from_menu,
            AI_models_list,
            app_state.preferences.ai_model,
            width    = menu_width,
            variable = getattr(app_state, "selected_ai_model_var", None),
        )
        App.place_single_row(row, option_menu, left_info = info_button)

    @staticmethod
    def place_stage2_sharpen_menus() -> None:
        def open_info_stage2():
            option_list = [
                " Optional Stage 2 AI model executed in RAM immediately after Stage 1.",
                " No temporary .jpg files are written between stages.",
                " Example: AniSD_AC_SPANx2 (Stage 1) + Ani4Kv2_Compactx2 (Stage 2) = 4x clean cel upscale.",
            ]
            open_info_messagebox("Stage 2", "Chain a second AI model directly in memory", option_list)

        def open_info_AI_sharpening():
            option_list = [
                " Sharpening applies an unsharp mask to the AI result only.",
                "\n SHARPENING OPTIONS\n"
                "  - [OFF] No sharpening (recommended for cel-anime restoration)\n"
                "  - [Low] Light sharpening\n"
                "  - [High] Stronger sharpening\n",
            ]
            open_info_messagebox("Sharpen", "Sharpen the AI output to fine-tune detail", option_list)

        row = ROW_STAGE2_SHARPEN
        place_option_background(row)
        stage2_info  = App.create_info_button(open_info_stage2, "Stage 2")
        stage2_width = 132
        stage2_menu  = App.create_option_menu(
            App.select_stage2_from_menu,
            stage2_models_list,
            app_state.preferences.stage2_model,
            width    = stage2_width,
            variable = getattr(app_state, "selected_stage2_var", None),
        )
        sharpen_info  = App.create_info_button(open_info_AI_sharpening, "Sharpen")
        sharpen_width = 82
        sharpen_menu  = App.create_option_menu(
            App.select_sharpening_from_menu,
            sharpening_list,
            app_state.preferences.sharpening,
            width    = sharpen_width,
            variable = getattr(app_state, "selected_sharpening_var", None),
        )
        App.place_row(
            row,
            "Stage 2", stage2_menu, stage2_width + 2,
            "Sharpen", sharpen_menu, sharpen_width + 2,
            left_info = stage2_info, right_info = sharpen_info,
        )

    @staticmethod
    def place_AI_multithreading_menu() -> None:
        def open_info_AI_multithreading():
            option_list = [
                " Process multiple video frames in parallel to speed up upscaling.",
                "\n OPTIONS: OFF, 2 / 4 / 6 / 8 threads.\n"
                "  - Higher thread counts increase CPU, GPU, and RAM usage.\n"
                "  - If the chosen count exceeds GPU capacity, an optimal value is picked automatically.\n",
            ]
            open_info_messagebox("Threads", "Parallel frame workers budget", option_list)

        def open_info_concurrent():
            option_list = [
                " How many files are processed simultaneously.",
                " Threads per task = Threads / tasks, keeping total VRAM usage roughly constant.",
                " While one file encodes, another keeps upscaling on the GPU.",
            ]
            open_info_messagebox("Concurrent", "Process several files at the same time", option_list)

        row = ROW_AI_MULTITHREADING
        place_option_background(row)
        info_button = App.create_info_button(open_info_AI_multithreading, "Threads")
        option_menu = App.create_option_menu(App.select_AI_multithreading_from_menu, AI_multithreading_list, app_state.preferences.ai_multithreading, width = 112)
        concurrent_info = App.create_info_button(open_info_concurrent, "Concurrent")
        concurrent_menu = App.create_option_menu(App.select_concurrency_from_menu, concurrency_list, app_state.preferences.concurrency, width = 98)
        App.place_row(
            row,
            "Threads", option_menu, 114,
            "Concurrent", concurrent_menu, 100,
            left_info = info_button, right_info = concurrent_info,
        )

    @staticmethod
    def place_input_output_resolution_textboxs() -> None:
        def open_info_input_resolution():
            option_list = [
                " Controls the resolution fed to the AI (10% - 200%).",
                " Uses INTER_AREA when downscaling (<100%) and INTER_LINEAR when enlarging (>100%).",
            ]
            open_info_messagebox("Input scale %", "Lower is faster, higher is sharper", option_list)

        def open_info_output_resolution():
            option_list = [
                " Controls the final output resolution after AI upscaling (10% - 200%).",
                " 100% keeps the exact resolution produced by the AI model(s).",
            ]
            open_info_messagebox("Output scale %", "Final output scale after AI", option_list)

        row = ROW_RESOLUTION
        place_option_background(row)
        input_info   = App.create_info_button(open_info_input_resolution, "Input scale %")
        input_entry  = App.create_text_box(App.get_input_resize_factor_var(), width = little_textbox_width)
        output_info  = App.create_info_button(open_info_output_resolution, "Output scale %")
        output_entry = App.create_text_box(App.get_output_resize_factor_var(), width = little_textbox_width)
        App.place_row(
            row,
            "Input scale %", input_entry, little_textbox_width + 2,
            "Output scale %", output_entry, little_textbox_width + 2,
            left_info = input_info, right_info = output_info,
        )

    @staticmethod
    def place_gpu_gpuVRAM_menus() -> None:
        def open_info_gpu():
            option_list = [
                " Auto-detected GPUs (DirectML on Windows, CUDA on Linux, CPU fallback).",
            ]
            open_info_messagebox("GPU", "Select which GPU to use for AI inference", option_list)

        def open_info_vram_limiter():
            option_list = [
                " Auto-detected dedicated VRAM (GB). Controls tile size to prevent OOM errors.",
                " Lower this value manually for integrated GPUs (e.g. 2 GB).",
            ]
            open_info_messagebox("GPU VRAM (GB)", "Match your GPU available VRAM", option_list)

        row = ROW_GPU
        place_option_background(row)
        gpu_menu_list = GPU.menu_list()
        if app_state.preferences.gpu not in gpu_menu_list:
            app_state.preferences.gpu = GPU.default()
        gpu_info       = App.create_info_button(open_info_gpu, "GPU")
        gpu_menu_width = App.menu_width_for_texts(gpu_menu_list, little_menu_width, 150)
        gpu_menu       = App.create_option_menu(App.select_gpu_from_menu, gpu_menu_list, app_state.preferences.gpu, width = gpu_menu_width)
        vram_info      = App.create_info_button(open_info_vram_limiter, "GPU VRAM (GB)")
        vram_entry     = App.create_text_box(App.get_vram_limiter_var(), width = little_textbox_width)
        App.place_row(
            row,
            "GPU", gpu_menu, gpu_menu_width + 2,
            "GPU VRAM (GB)", vram_entry, little_textbox_width + 2,
            left_info = gpu_info, right_info = vram_info,
        )

    @staticmethod
    def place_image_video_output_menus() -> None:
        def open_info_image_output():
            option_list = [
                " PNG / TIFF preserve full 16-bit depth when source is 16-bit.",
                " JPG / BMP save as 8-bit.",
            ]
            open_info_messagebox("Image ext.", "Output format for upscaled images", option_list)

        def open_info_video_extension():
            option_list = [
                " MP4 / MOV support faststart, text subtitles and hvc1 tagging for HEVC.",
                " MKV supports all audio codecs and subtitle tracks (recommended for archiving).",
            ]
            open_info_messagebox("Video ext.", "Container format for upscaled videos", option_list)

        row = ROW_OUTPUT_FORMAT
        place_option_background(row)
        image_info = App.create_info_button(open_info_image_output, "Image ext.")
        image_menu = App.create_option_menu(App.select_image_extension_from_menu, image_extension_list, app_state.preferences.image_extension, width = little_menu_width)
        video_info = App.create_info_button(open_info_video_extension, "Video ext.")
        video_menu = App.create_option_menu(App.select_video_extension_from_menu, video_extension_list, app_state.preferences.video_extension, width = little_menu_width)
        App.place_row(
            row,
            "Image ext.", image_menu, little_menu_width + 2,
            "Video ext.", video_menu, little_menu_width + 2,
            left_info = image_info, right_info = video_info,
        )

    @staticmethod
    def place_video_codec_pipeline_menus() -> None:
        def open_info_video_codec():
            option_list = [
                " Only encoders supported by the active FFmpeg build are shown.",
                " Detailed CRF / CQ / QP / ICQ / preset / audio / subtitle options live in the CONVERT tab.",
            ]
            open_info_messagebox("Video codec", "Encoder for upscaled videos", option_list)

        def open_info_pipeline():
            option_list = [
                "\n [On disk]\n  - Writes extracted frames to disk; supports STOP & RESUME.\n"
                "  - Uses disk-safe 1500-frame chunked encoding when Keep frames is OFF.",
                "\n [In-memory]\n  - Streams frames in RAM/VRAM directly into FFmpeg (faster, no JPEG loss, saves SSD).\n"
                "  - Cannot resume mid-video if stopped.",
            ]
            open_info_messagebox("Pipeline", "Choose On disk or In-memory video processing", option_list)

        row = ROW_CODEC_PIPELINE
        place_option_background(row)
        codec_info  = App.create_info_button(open_info_video_codec, "Video codec")
        codec_width = App.menu_width_for_texts(video_codec_list, little_menu_width, 138)
        codec_menu  = App.create_option_menu(App.select_video_codec_from_menu, video_codec_list, app_state.preferences.video_codec, width = codec_width, variable = App.get_video_codec_var())
        pipe_info   = App.create_info_button(open_info_pipeline, "Pipeline")
        pipe_menu   = App.create_option_menu(App.select_video_pipeline_from_menu, video_pipeline_list, app_state.preferences.video_pipeline, width = 104, variable = getattr(app_state, "selected_pipeline_var", None))
        App.place_row(
            row,
            "Video codec", codec_menu, codec_width + 2,
            "Pipeline", pipe_menu, 106,
            left_info = codec_info, right_info = pipe_info,
        )

    @staticmethod
    def place_deinterlace_menu() -> None:
        def open_info_deinterlace():
            option_list = [
                " [Auto] Detects interlacing and applies Bwdif (or CUDA Bwdif when available).",
                " [IVTC] Inverse telecine for film/anime DVD sources.",
                " [Yadif / Bwdif / W3fdif / ESTdif] Manual deinterlacers.",
            ]
            open_info_messagebox("Deinterlace", "Fix combing artifacts before AI upscaling", option_list)

        def open_info_pre_clean():
            option_list = [
                " [OFF] No pre-cleaning.",
                " [MPEG Light] Weak deblock filter (or hqdn3d fallback).",
                " [MPEG Cel] Weak deblock + gentle temporal atadenoise for vintage cel anime.",
            ]
            open_info_messagebox("Pre-clean", "Soften MPEG-2 blocks before AI", option_list)

        row = ROW_DEINTERLACE
        place_option_background(row)
        deint_info = App.create_info_button(open_info_deinterlace, "Deinterlace")
        deint_menu = App.create_option_menu(App.select_deinterlace_from_menu, deinterlace_list, app_state.preferences.deinterlace, width = 96, variable = getattr(app_state, "selected_deinterlace_var", None))
        pre_info   = App.create_info_button(open_info_pre_clean, "Pre-clean")
        pre_menu   = App.create_option_menu(App.select_pre_clean_from_menu, pre_clean_list, app_state.preferences.pre_clean, width = 104, variable = getattr(app_state, "selected_pre_clean_var", None))
        App.place_row(
            row,
            "Deinterlace", deint_menu, 98,
            "Pre-clean", pre_menu, 106,
            left_info = deint_info, right_info = pre_info,
        )

    @staticmethod
    def place_target_resolution_menu() -> None:
        def open_info_target_resolution():
            option_list = [
                " Automatically computes Output scale % so the short side matches 720p / 1080p / 2K / 4K.",
            ]
            open_info_messagebox("Target res.", "Target short-side output resolution", option_list)

        def open_info_target_ratio():
            option_list = [
                " [Auto] Apply source SAR correction.",
                " [Original] Keep stored pixels as-is.",
                " [1:1 / 4:3 / 16:9 / 21:9] Force aspect ratio.",
            ]
            open_info_messagebox("Target ratio", "Lock or override the output aspect ratio", option_list)

        row = ROW_TARGET_RESOLUTION
        place_option_background(row)
        target_info = App.create_info_button(open_info_target_resolution, "Target res.")
        target_menu = App.create_option_menu(App.select_target_resolution_from_menu, resolution_size_list, app_state.preferences.target_resolution, width = 96, variable = getattr(app_state, "selected_target_res_var", None))
        ratio_info  = App.create_info_button(open_info_target_ratio, "Target ratio")
        ratio_menu  = App.create_option_menu(App.select_target_ratio_from_menu, target_ratio_list, app_state.preferences.target_ratio, width = 104, variable = getattr(app_state, "selected_target_ratio_var", None))
        App.place_row(
            row,
            "Target res.", target_menu, 98,
            "Target ratio", ratio_menu, 106,
            left_info = target_info, right_info = ratio_info,
        )

    @staticmethod
    def place_keep_frames_sar_menus() -> None:
        def open_info_keep_frames():
            option_list = [
                " [ON] Keep extracted/upscaled frame folders after encoding.",
                " [OFF] Delete frame folders after encoding (enables disk-safe chunked 4K mode on disk).",
            ]
            open_info_messagebox("Keep frames", "Keep or remove video work folders", option_list)

        def open_info_sar():
            option_list = [
                " [Standard] Conventional SAR resize (e.g. 720x480 4:3 -> 640x480).",
                " [Preserve] Non-destructive scale-UP of short side so no pixels are discarded (e.g. 352x240 4:3 -> 352x264).",
            ]
            open_info_messagebox("SAR pixels", "Choose how non-square pixels are corrected", option_list)

        row = ROW_FRAMES_SAR
        place_option_background(row)
        frames_info = App.create_info_button(open_info_keep_frames, "Keep frames")
        frames_menu = App.create_option_menu(App.select_save_frame_from_menu, keep_frames_list, "ON" if app_state.preferences.keep_frames else "OFF", width = 88, variable = getattr(app_state, "selected_keep_frames_var", None))
        sar_info    = App.create_info_button(open_info_sar, "SAR pixels")
        sar_menu    = App.create_option_menu(App.select_sar_mode_from_menu, sar_mode_list, "Preserve" if app_state.preferences.preserve_sar_pixels else "Standard", width = 104, variable = getattr(app_state, "selected_sar_mode_var", None))
        App.place_row(
            row,
            "Keep frames", frames_menu, 90,
            "SAR pixels", sar_menu, 106,
            left_info = frames_info, right_info = sar_info,
        )

    @staticmethod
    def place_output_path_textbox() -> None:
        def open_info_output_path():
            option_list = [
                " Default saves next to the input files; click SELECT to choose a folder.",
            ]
            open_info_messagebox("Output path", "Choose where upscaled files are saved", option_list)

        background    = App.create_option_background()
        info_button   = App.create_info_button(open_info_output_path, "Output path")
        option_menu   = App.create_text_box(App.get_output_path_var(), width = 236, state = DISABLED)
        active_button = App.create_active_button(
            command = open_output_path_action,
            text    = "SELECT",
            icon    = None,
            width   = 60,
            height  = 26
        )

        App.place_in_tab(background, relx = 0.75, rely = ROW_OUTPUT_PATH, relwidth = 0.48, anchor = "center")
        App.place_single_row(ROW_OUTPUT_PATH, option_menu, left_info = info_button)
        App.place_left(
            active_button,
            COL_INFO_L * APP_DESIGN_WIDTH - ROW_INFO_MIN_WIDTH / 2 + ROW_LABEL_OFFSET
            + bold13.measure("Output path") + ROW_GAP,
            ROW_OUTPUT_PATH,
        )

    # Convert tab placement --------------------------------

    @staticmethod
    def place_convert_encoder_menu() -> None:
        def open_info_encoder():
            option_list = [
                " Driven by Video codec and Video ext. in the UPSCALE tab.",
                " Hardware encoder failures automatically fall back to libx264.",
            ]
            open_info_messagebox("Encoder", "Active FFmpeg encoder and container", option_list)

        row = ROW_ENCODER
        place_option_background(row)
        enc_info      = App.create_info_button(open_info_encoder, "Encoder")
        enc_box       = App.create_text_box(App.get_convert_encoder_info_var(), width = 128, state = DISABLED)
        container_inf = App.create_info_button(open_info_encoder, "Container")
        container_box = App.create_text_box(App.get_convert_container_info_var(), width = 76, state = DISABLED)
        App.place_row(
            row,
            "Encoder", enc_box, 128,
            "Container", container_box, 76,
            left_info = enc_info, right_info = container_inf,
        )

    @staticmethod
    def place_convert_quality_menus() -> None:
        def open_info_quality_mode():
            option_list = [
                " CRF (x264/x265), CQ (NVENC), QP (AMF), ICQ (QSV), or fixed Bitrate (kbit/s).",
            ]
            open_info_messagebox("Quality mode", "Rate control mode", option_list)

        def open_info_quality_value():
            option_list = [
                " Lower CRF/CQ/QP/ICQ = higher quality & larger file. Bitrate range: 100 - 200000 kbit/s.",
            ]
            open_info_messagebox("Quality value", "Target value for the selected mode", option_list)

        row = ROW_ENCODING_QUALITY
        place_option_background(row)
        profile = encoder_profile(app_state.preferences.video_codec)
        mode_info = App.create_info_button(open_info_quality_mode, "Quality mode")
        mode_menu = App.create_option_menu(
            command       = App.select_quality_mode_from_menu,
            values        = list(profile.quality_modes),
            default_value = app_state.preferences.codec_quality_mode,
            width         = little_menu_width,
            variable      = getattr(app_state, "selected_quality_mode_var", None),
        )
        val_info = App.create_info_button(open_info_quality_value, "Quality value")
        val_box  = App.create_text_box(App.get_quality_value_var(), width = little_textbox_width)
        App.place_row(
            row,
            "Quality mode", mode_menu, little_menu_width + 2,
            "Quality value", val_box, little_textbox_width + 2,
            left_info = mode_info, right_info = val_info,
        )
        App._convert_widgets["quality_mode"] = mode_menu.option_menu

    @staticmethod
    def place_convert_preset_menus() -> None:
        def open_info_preset():
            profile = encoder_profile(app_state.preferences.video_codec)
            open_info_messagebox("Preset", "Encoder speed / quality preset", [f"Values for {profile.codec}: {', '.join(profile.presets)}"])

        def open_info_tune():
            open_info_messagebox("Tune", "Optional content hint", ["Supports film, animation, grain, hq, etc. depending on encoder."])

        row = ROW_ENCODING_PRESET
        place_option_background(row)
        profile = encoder_profile(app_state.preferences.video_codec)
        preset_info = App.create_info_button(open_info_preset, "Preset")
        preset_menu = App.create_option_menu(
            command       = App.select_preset_from_menu,
            values        = list(profile.presets),
            default_value = app_state.preferences.codec_preset,
            width         = little_menu_width,
            variable      = getattr(app_state, "selected_preset_var", None),
        )
        tune_info = App.create_info_button(open_info_tune, "Tune")
        tune_menu = App.create_option_menu(
            command       = App.select_tune_from_menu,
            values        = tune_list + list(profile.tunes),
            default_value = app_state.preferences.codec_tune,
            width         = little_menu_width,
            variable      = getattr(app_state, "selected_tune_var", None),
        )
        App.place_row(
            row,
            "Preset", preset_menu, little_menu_width + 2,
            "Tune", tune_menu, little_menu_width + 2,
            left_info = preset_info, right_info = tune_info,
        )
        App._convert_widgets["preset"] = preset_menu.option_menu
        App._convert_widgets["tune"]   = tune_menu.option_menu

    @staticmethod
    def place_convert_pixel_format_menus() -> None:
        def open_info_pixel_format():
            open_info_messagebox("Pixel format", "Output chroma & bit-depth", ["Auto (yuv420p), yuv420p, yuv422p, yuv444p, nv12, p010le (NVENC 10-bit), yuv420p10le (x265 10-bit)."])

        def open_info_keyframe():
            open_info_messagebox("Keyframe int.", "GOP size in frames", ["Auto = 1 keyframe per second based on video FPS."])

        row = ROW_ENCODING_FORMAT
        place_option_background(row)
        fmt_info = App.create_info_button(open_info_pixel_format, "Pixel format")
        fmt_menu = App.create_option_menu(
            command       = App.select_pixel_format_from_menu,
            values        = pixel_format_list,
            default_value = app_state.preferences.pixel_format,
            width         = 112,
            variable      = getattr(app_state, "selected_pixel_format_var", None),
        )
        kf_info = App.create_info_button(open_info_keyframe, "Keyframe int.")
        kf_box  = App.create_text_box(App.get_keyframe_interval_var(), width = little_textbox_width)
        App.place_row(
            row,
            "Pixel format", fmt_menu, 114,
            "Keyframe int.", kf_box, little_textbox_width + 2,
            left_info = fmt_info, right_info = kf_info,
        )
        App._convert_widgets["pixel_format"] = fmt_menu.option_menu

    @staticmethod
    def place_convert_filter_menus() -> None:
        def open_info_scale_filter():
            open_info_messagebox("Scale filter", "FFmpeg rescaling kernel", ["Auto (FFmpeg default), Bicubic, or Lanczos (sharpest for 4K down/upscaling)."])

        def open_info_color_matrix():
            open_info_messagebox("Color matrix", "BT.601 -> BT.709 color conversion", ["Use BT.709 when restoring SD DVD/VCD sources to HD/4K so colors stay accurate."])

        row = ROW_ENCODING_FILTER
        place_option_background(row)
        scale_info = App.create_info_button(open_info_scale_filter, "Scale filter")
        scale_menu = App.create_option_menu(
            command       = App.select_scale_filter_from_menu,
            values        = scale_filter_list,
            default_value = app_state.preferences.scale_filter,
            width         = little_menu_width,
            variable      = getattr(app_state, "selected_scale_filter_var", None),
        )
        color_info = App.create_info_button(open_info_color_matrix, "Color matrix")
        color_menu = App.create_option_menu(
            command       = App.select_color_matrix_from_menu,
            values        = color_matrix_list,
            default_value = app_state.preferences.color_matrix,
            width         = little_menu_width,
            variable      = getattr(app_state, "selected_color_matrix_var", None),
        )
        App.place_row(
            row,
            "Scale filter", scale_menu, little_menu_width + 2,
            "Color matrix", color_menu, little_menu_width + 2,
            left_info = scale_info, right_info = color_info,
        )
        App._convert_widgets["scale_filter"] = scale_menu.option_menu
        App._convert_widgets["color_matrix"] = color_menu.option_menu

    @staticmethod
    def place_convert_audio_menus() -> None:
        def open_info_audio_codec():
            open_info_messagebox("Audio codec", "Output audio track codec", ["Copy keeps original audio; AAC/MP3/Opus/FLAC/AC3/PCM re-encode; None drops audio."])

        def open_info_audio_bitrate():
            open_info_messagebox("Audio bitrate", "Bitrate in kbit/s", ["Used when re-encoding lossy audio (e.g. 192 for stereo AAC)."])

        row = ROW_ENCODING_AUDIO
        place_option_background(row)
        codec_info = App.create_info_button(open_info_audio_codec, "Audio codec")
        codec_menu = App.create_option_menu(
            command       = App.select_audio_codec_from_menu,
            values        = audio_codec_list,
            default_value = app_state.preferences.audio_codec,
            width         = little_menu_width,
            variable      = getattr(app_state, "selected_audio_codec_var", None),
        )
        br_info = App.create_info_button(open_info_audio_bitrate, "Audio bitrate")
        br_box  = App.create_text_box(App.get_audio_bitrate_var(), width = little_textbox_width)
        App.place_row(
            row,
            "Audio codec", codec_menu, little_menu_width + 2,
            "Audio bitrate", br_box, little_textbox_width + 2,
            left_info = codec_info, right_info = br_info,
        )
        App._convert_widgets["audio_codec"] = codec_menu.option_menu

    @staticmethod
    def place_convert_audio_channels_menus() -> None:
        def open_info_audio_channels():
            open_info_messagebox("Audio chan.", "Dual-mono channel extraction", ["Useful for VCD/DVD dual-language tracks (e.g. Thai on Left, Japanese on Right)."])

        def open_info_subtitles():
            open_info_messagebox("Subtitles", "Preserve source subtitle tracks", ["MKV copies all tracks (mov_text -> srt); MP4/MOV convert supported text subtitles to mov_text."])

        row = ROW_ENCODING_AUDIO_CH
        place_option_background(row)
        ch_info = App.create_info_button(open_info_audio_channels, "Audio chan.")
        ch_menu = App.create_option_menu(
            command       = App.select_audio_channels_from_menu,
            values        = audio_channels_list,
            default_value = app_state.preferences.audio_channels,
            width         = 110,
            variable      = getattr(app_state, "selected_audio_channels_var", None),
        )
        sub_info = App.create_info_button(open_info_subtitles, "Subtitles")
        sub_menu = App.create_option_menu(
            command       = App.select_subtitles_from_menu,
            values        = subtitles_list,
            default_value = "Copy" if app_state.preferences.keep_subtitles else "OFF",
            width         = little_menu_width,
            variable      = getattr(app_state, "selected_subtitles_var", None),
        )
        App.place_row(
            row,
            "Audio chan.", ch_menu, 112,
            "Subtitles", sub_menu, little_menu_width + 2,
            left_info = ch_info, right_info = sub_info,
        )
        App._convert_widgets["audio_channels"] = ch_menu.option_menu
        App._convert_widgets["subtitles"]      = sub_menu.option_menu

    @staticmethod
    def place_convert_container_menus() -> None:
        def open_info_faststart():
            open_info_messagebox("Faststart", "Web-optimised mp4 / mov output", ["Moves the mp4/mov index to the start of the file for instant streaming."])

        row = ROW_ENCODING_CONTAINER
        place_option_background(row)
        fs_info = App.create_info_button(open_info_faststart, "Faststart")
        fs_menu = App.create_option_menu(
            command       = App.select_faststart_from_menu,
            values        = faststart_list,
            default_value = "ON" if app_state.preferences.faststart else "OFF",
            width         = 140,
            variable      = getattr(app_state, "selected_faststart_var", None),
        )
        App.place_single_row(row, fs_menu, left_info = fs_info)
        App._convert_widgets["faststart"] = fs_menu.option_menu

    @staticmethod
    def place_convert_extra_args_textbox() -> None:
        def open_info_extra_args():
            open_info_messagebox(
                "Extra args",
                "Custom ffmpeg options appended before output path",
                ["Examples: -x264-params keyint=250:min-keyint=25  |  -maxrate 60000k -bufsize 120000k"],
            )

        row = ROW_ENCODING_EXTRA
        place_option_background(row)
        info_button = App.create_info_button(open_info_extra_args, "Extra args")
        args_box    = App.create_text_box(App.get_extra_args_var(), width = 260)
        App.place_single_row(row, args_box, left_info = info_button)

    @staticmethod
    def place_message_label() -> None:
        message_label = CTkLabel(
            master        = App.get_app_window(),
            textvariable  = App.get_info_message_var(),
            height        = 25,
            width         = 242,
            font          = bold11,
            bg_color      = background_color,
            fg_color      = UI_ACCENT_COLOR,
            text_color    = "#0A0A0A",
            anchor        = "center",
            corner_radius = UI_CORNER_RADIUS
        )

        triangle_dimension = 14
        zero = 0
        triangle_pointer = CTkCanvas(
            App.get_app_window(),
            width   = triangle_dimension,
            height  = triangle_dimension,
            bg      = background_color,
            highlightthickness = 0
        )
        triangle_item = triangle_pointer.create_polygon(
            triangle_dimension, zero,
            zero,               (triangle_dimension/2),
            triangle_dimension, triangle_dimension,
            fill = UI_ACCENT_COLOR
        )
        App.place_at(triangle_pointer, 0.722, ROW_ACTIONS)
        App.place_at(message_label,    0.852, ROW_ACTIONS)

        App._message_label         = message_label
        App._message_triangle      = triangle_pointer
        App._message_triangle_item = triangle_item
        App._message_color         = UI_ACCENT_COLOR
        App.get_info_message_var().trace_add("write", App._refresh_message_color)

    @staticmethod
    def _refresh_message_color(*_args) -> None:
        label = getattr(App, "_message_label", None)
        if label is None or not label.winfo_exists(): return

        message = App.get_info_message_var().get().lower()
        if   "error" in message:     target = MESSAGE_ERROR_COLOR
        elif "completed" in message: target = MESSAGE_SUCCESS_COLOR
        elif "stopped" in message:   target = MESSAGE_WARNING_COLOR
        else:                        target = UI_ACCENT_COLOR

        App._animate_message_color(target)

    @staticmethod
    def _set_message_color(color) -> None:
        label = getattr(App, "_message_label", None)
        if label is not None and label.winfo_exists():
            label.configure(fg_color = color)
        triangle = getattr(App, "_message_triangle", None)
        item     = getattr(App, "_message_triangle_item", None)
        if triangle is not None and triangle.winfo_exists() and item is not None:
            triangle.itemconfig(item, fill = color)
        App._message_color = color

    @staticmethod
    def _animate_message_color(target) -> None:
        start = getattr(App, "_message_color", UI_ACCENT_COLOR)
        if start == target:
            App._set_message_color(target)
            return

        App._message_color_token = getattr(App, "_message_color_token", 0) + 1
        token  = App._message_color_token
        window = App.get_app_window()
        steps  = 10

        def run(step) -> None:
            if token != getattr(App, "_message_color_token", 0): return
            label = getattr(App, "_message_label", None)
            if label is None or not label.winfo_exists(): return
            App._set_message_color(lerp_hex(start, target, min(1.0, step / steps)))
            if step >= steps:
                App._set_message_color(target)
                return
            window.after(24, lambda: run(step + 1))

        run(1)

    @staticmethod
    def place_test_button() -> None:
        existing = getattr(App, "_test_button", None)
        if existing is not None:
            try:
                if existing.master is App.get_app_window() and existing.winfo_exists():
                    return
            except Exception:
                pass
        test_button = App.create_active_button(
            command      = test_workflow_button_command,
            text         = "TEST",
            icon         = None,
            width        = 60,
            height       = 28,
            border_color = CARD_BORDER_COLOR,
        )
        App.place_at(test_button, 0.548, ROW_ACTIONS)
        App._test_button = test_button

    @staticmethod
    def place_stop_button() -> None:
        existing = getattr(App, "_action_button", None)
        if existing is not None and existing.winfo_exists():
            existing.configure(command=stop_button_command, text="STOP", image=stop_icon, border_color="#EC1D1D")
            return
        stop_button = App.create_active_button(
            command      = stop_button_command,
            text         = "STOP",
            icon         = stop_icon,
            width        = 118,
            height       = 28,
            border_color = "#EC1D1D"
        )
        App.place_at(stop_button, 0.648, ROW_ACTIONS)
        App._action_button = stop_button

    @staticmethod
    def place_upscale_button() -> None:
        existing = getattr(App, "_action_button", None)
        if existing is not None and existing.winfo_exists():
            existing.configure(command=upscale_button_command, text="UPSCALE", image=upscale_icon, border_color=UI_ACCENT_COLOR)
            return
        upscale_button = App.create_active_button(
            command = upscale_button_command,
            text    = "UPSCALE",
            icon    = upscale_icon,
            width   = 118,
            height  = 28
        )
        App.place_at(upscale_button, 0.648, ROW_ACTIONS)
        App._action_button = upscale_button


    # Menu callbacks (select_*) ----------------------------

    @staticmethod
    def select_app_zoom(selected_option: str) -> None:
        app_state.preferences.app_zoom = selected_option
        apply_app_zoom(float(selected_option.replace("%", "")) / 100)

    @staticmethod
    def select_workflow_from_menu(selected_option: str) -> None:
        app_state.preferences.workflow = selected_option
        try:
            preset = workflow_engine.get_workflow_preset(selected_option)
        except KeyError:
            return
        if preset.id == "custom":
            app_state.preferences.preserve_sar_pixels = False
            if getattr(app_state, "selected_sar_mode_var", None) is not None:
                app_state.selected_sar_mode_var.set("Standard")
            update_output_scale_for_target_resolution()
            update_file_widget(1, 2, 3)
            return

        stages = workflow_engine.resolve_preset_stages(preset, DISCOVERED_MODELS)
        first_model = stages[0] if stages else app_state.preferences.ai_model
        second_model = stages[1] if len(stages) == 2 else "OFF"

        preferences = app_state.preferences
        preferences.ai_model            = first_model
        preferences.stage2_model        = second_model
        preferences.pre_clean           = preset.pre_clean
        preferences.deinterlace         = preset.deinterlace
        preferences.target_resolution   = preset.target_resolution
        preferences.target_ratio        = preset.target_ratio
        preferences.sharpening          = preset.sharpening
        preferences.preserve_sar_pixels = preset.preserve_sar_pixels
        preferences.keep_frames         = preset.keep_frames
        preferences.input_resize_factor = str(preset.input_scale_percent)

        enc = encoding_settings_for_preset(
            preferences.video_codec,
            encode_quality = preset.encode_quality,
            audio_mode     = preset.audio_mode,
            color_bt709    = preset.color_bt709,
            keep_subtitles = getattr(preferences, "keep_subtitles", True),
        )
        preferences.codec_quality_mode  = enc.quality_mode
        preferences.codec_quality_value = str(enc.quality_value)
        preferences.codec_preset        = enc.preset
        preferences.codec_tune          = enc.tune
        preferences.pixel_format        = enc.pixel_format
        preferences.audio_codec         = enc.audio_codec
        preferences.audio_bitrate       = str(enc.audio_bitrate)
        preferences.scale_filter        = enc.scale_filter
        preferences.color_matrix        = enc.color_matrix
        preferences.audio_channels      = enc.audio_channels

        for attr, val in (
            ("selected_ai_model_var",     first_model),
            ("selected_stage2_var",       second_model),
            ("selected_pre_clean_var",    preset.pre_clean),
            ("selected_deinterlace_var",  preset.deinterlace),
            ("selected_target_res_var",   preset.target_resolution),
            ("selected_target_ratio_var", preset.target_ratio),
            ("selected_sharpening_var",   preset.sharpening),
            ("selected_keep_frames_var",  "ON" if preset.keep_frames else "OFF"),
            ("selected_sar_mode_var",     "Preserve" if preset.preserve_sar_pixels else "Standard"),
            ("selected_input_resize_factor", str(preset.input_scale_percent)),
        ):
            var = getattr(app_state, attr, None)
            if var is not None:
                var.set(val)

        sync_convert_widgets()
        update_output_scale_for_target_resolution()
        update_file_widget(1, 2, 3)

    @staticmethod
    def select_AI_from_menu(selected_option: str) -> None:
        if selected_option == MENU_LIST_SEPARATOR[0]:
            return
        app_state.preferences.workflow = "Custom"
        if getattr(app_state, "selected_workflow_var", None) is not None:
            app_state.selected_workflow_var.set("Custom")
        app_state.preferences.ai_model = selected_option
        update_output_scale_for_target_resolution()
        update_file_widget(1, 2, 3)

    @staticmethod
    def select_stage2_from_menu(selected_option: str) -> None:
        if selected_option == MENU_LIST_SEPARATOR[0]:
            return
        app_state.preferences.workflow = "Custom"
        if getattr(app_state, "selected_workflow_var", None) is not None:
            app_state.selected_workflow_var.set("Custom")
        app_state.preferences.stage2_model = selected_option
        update_output_scale_for_target_resolution()
        update_file_widget(1, 2, 3)

    @staticmethod
    def select_pre_clean_from_menu(selected_option: str) -> None:
        app_state.preferences.pre_clean = selected_option

    @staticmethod
    def select_AI_multithreading_from_menu(selected_option: str) -> None:
        app_state.preferences.ai_multithreading = selected_option

    @staticmethod
    def select_concurrency_from_menu(selected_option: str) -> None:
        app_state.preferences.concurrency = selected_option

    @staticmethod
    def select_sharpening_from_menu(selected_option: str) -> None:
        app_state.preferences.sharpening = selected_option
        update_file_widget(1, 2, 3)

    @staticmethod
    def select_gpu_from_menu(selected_option: str) -> None:
        app_state.preferences.gpu = selected_option
        apply_auto_vram_for_gpu(selected_option)
        apply_auto_codec_for_gpu(selected_option)
        sync_convert_widgets()

    @staticmethod
    def select_save_frame_from_menu(selected_option: str):
        app_state.preferences.keep_frames = selected_option == "ON"

    @staticmethod
    def select_video_pipeline_from_menu(selected_option: str) -> None:
        app_state.preferences.video_pipeline = selected_option

    @staticmethod
    def select_sar_mode_from_menu(selected_option: str) -> None:
        app_state.preferences.preserve_sar_pixels = selected_option == "Preserve"
        update_file_widget(1, 2, 3)
        update_output_scale_for_target_resolution()

    @staticmethod
    def select_deinterlace_from_menu(selected_option: str) -> None:
        app_state.preferences.deinterlace = selected_option

    @staticmethod
    def select_target_resolution_from_menu(selected_option: str) -> None:
        app_state.preferences.target_resolution = selected_option
        update_output_scale_for_target_resolution()

    @staticmethod
    def select_target_ratio_from_menu(selected_option: str) -> None:
        app_state.preferences.target_ratio = selected_option
        update_file_widget(1, 2, 3)
        update_output_scale_for_target_resolution()

    @staticmethod
    def select_image_extension_from_menu(selected_option: str) -> None:
        app_state.preferences.image_extension = selected_option

    @staticmethod
    def select_video_extension_from_menu(selected_option: str) -> None:
        app_state.preferences.video_extension = selected_option
        sync_convert_widgets()

    @staticmethod
    def select_video_codec_from_menu(selected_option: str) -> None:
        app_state.preferences.video_codec = selected_option
        sync_convert_widgets()

    # Convert tab callbacks

    @staticmethod
    def select_quality_mode_from_menu(selected_option: str) -> None:
        app_state.preferences.codec_quality_mode = selected_option
        profile   = encoder_profile(app_state.preferences.video_codec)
        low, high = BITRATE_RANGE if selected_option == "Bitrate" else profile.quality_range
        current   = parse_int_setting(app_state.selected_quality_value.get(), None)
        if current is None or not low <= current <= high:
            default = 50000 if selected_option == "Bitrate" else profile.default_quality
            app_state.selected_quality_value.set(str(default))
            app_state.preferences.codec_quality_value = str(default)

    @staticmethod
    def select_preset_from_menu(selected_option: str) -> None:
        app_state.preferences.codec_preset = selected_option

    @staticmethod
    def select_tune_from_menu(selected_option: str) -> None:
        app_state.preferences.codec_tune = selected_option

    @staticmethod
    def select_pixel_format_from_menu(selected_option: str) -> None:
        app_state.preferences.pixel_format = selected_option

    @staticmethod
    def select_scale_filter_from_menu(selected_option: str) -> None:
        app_state.preferences.scale_filter = selected_option

    @staticmethod
    def select_color_matrix_from_menu(selected_option: str) -> None:
        app_state.preferences.color_matrix = selected_option

    @staticmethod
    def select_audio_codec_from_menu(selected_option: str) -> None:
        app_state.preferences.audio_codec = selected_option

    @staticmethod
    def select_audio_channels_from_menu(selected_option: str) -> None:
        app_state.preferences.audio_channels = selected_option

    @staticmethod
    def select_subtitles_from_menu(selected_option: str) -> None:
        app_state.preferences.keep_subtitles = selected_option == "Copy"

    @staticmethod
    def select_faststart_from_menu(selected_option: str) -> None:
        app_state.preferences.faststart = selected_option == "ON"

    # Widget factories (create_*) --------------------------

    @staticmethod
    def create_option_background() -> CTkFrame:
        return CTkFrame(
            master        = App.get_app_window(),
            bg_color      = background_color,
            fg_color      = CARD_BACKGROUND_COLOR,
            height        = 38,
            corner_radius = 12,
            border_width  = 1,
            border_color  = CARD_BORDER_COLOR
        )

    @staticmethod
    def create_panel_background() -> CTkFrame:
        return CTkFrame(
            master        = App.get_app_window(),
            fg_color      = background_color,
            corner_radius = 0,
            border_width  = 0
        )

    @staticmethod
    def create_info_button(command: Callable, text: str, width: int = ROW_INFO_MIN_WIDTH) -> CTkFrame:
        label_width = max(width - ROW_LABEL_OFFSET, bold13.measure(text) + 8)
        frame_width = ROW_LABEL_OFFSET + label_width

        frame = CTkFrame(
            master   = App.get_app_window(),
            fg_color = CARD_BACKGROUND_COLOR,
            width    = frame_width,
            height   = 25
        )

        button = CTkButton(
            master        = frame,
            command       = command,
            font          = bold14,
            text          = "?",
            border_width  = 0,
            fg_color      = CARD_BACKGROUND_COLOR,
            hover_color   = CARD_BACKGROUND_COLOR,
            text_color    = CARD_MUTED_COLOR,
            width         = 20,
            height        = 20,
            corner_radius = UI_CORNER_RADIUS
        )
        button.bind("<Enter>", lambda e: button.configure(text_color = UI_ACCENT_COLOR))
        button.bind("<Leave>", lambda e: button.configure(text_color = CARD_MUTED_COLOR))
        button.grid(row=0, column=0, padx=(0, 7), pady=0, sticky="w")

        label = CTkLabel(
            master     = frame,
            text       = text,
            width      = label_width,
            height     = 22,
            fg_color   = "transparent",
            bg_color   = CARD_BACKGROUND_COLOR,
            text_color = CARD_VALUE_COLOR,
            font       = bold13,
            anchor     = "w"
        )
        label.grid(row=0, column=1, pady=0, sticky="w")

        frame.grid_propagate(False)
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(1, weight=1)

        return frame

    @staticmethod
    def menu_width_for_texts(values: list, minimum: int, maximum: int) -> int:
        widest = max((bold11.measure(str(value)) for value in values), default = 0)
        return max(minimum, min(maximum, widest + 34))

    @staticmethod
    def place_left(widget, left_edge: float, row: float) -> None:
        App.place_in_tab(widget, relx = left_edge / APP_DESIGN_WIDTH, rely = row, anchor = "w")

    @staticmethod
    def place_row(row: float, left_label: str, left_widget, left_width: int,
                  right_label: Optional[str] = None, right_widget = None,
                  right_width: int = 0, left_info = None, right_info = None) -> None:
        width = APP_DESIGN_WIDTH

        left_text_start = COL_INFO_L * width - ROW_INFO_MIN_WIDTH / 2 + ROW_LABEL_OFFSET
        left_text_end   = left_text_start + bold13.measure(left_label)

        if right_label is not None:
            right_text_end   = width - ROW_PANEL_RIGHT_MARGIN - right_width - ROW_GAP
            right_text_start = right_text_end - bold13.measure(right_label)
            left_limit       = right_text_start - (ROW_LABEL_OFFSET if right_info is not None else 0) - ROW_GAP
        else:
            right_text_end   = width - ROW_PANEL_RIGHT_MARGIN - right_width
            left_limit       = width - ROW_PANEL_RIGHT_MARGIN

        if left_info is not None:
            App.place_left(left_info, left_text_start - ROW_LABEL_OFFSET, row)

        left_value_start = left_text_end + ROW_GAP
        available        = int(left_limit - left_value_start)
        if available < left_width > 0:
            App.resize_value_widget(left_widget, max(ROW_MIN_VALUE_WIDTH, available))
        App.place_left(left_widget, left_value_start, row)

        if right_label is not None:
            if right_info is not None:
                App.place_left(right_info, right_text_start - ROW_LABEL_OFFSET, row)
            App.place_left(right_widget, right_text_end + ROW_GAP, row)

    @staticmethod
    def resize_value_widget(widget, width: int) -> None:
        inner = getattr(widget, "option_menu", None)
        if inner is not None:
            inner.configure(width = width)
            widget.configure(width = width + 2)
            return
        widget.configure(width = width)
        master = widget.master
        if master is not None and isinstance(master, CTkFrame):
            master.configure(width = width + 2)

    @staticmethod
    def place_single_row(row: float, left_widget, left_info = None) -> None:
        if left_info is not None:
            App.place_left(left_info, COL_INFO_L * APP_DESIGN_WIDTH - ROW_INFO_MIN_WIDTH / 2, row)
        App.place_in_tab(left_widget, relx = 1.0, x = -ROW_PANEL_RIGHT_MARGIN, rely = row, anchor = "e")

    @staticmethod
    def create_option_menu(
            command:       Callable,
            values:        list,
            default_value: str,
            border_color:  str = UI_BORDER_COLOR,
            border_width:  int = 1,
            width:         int = 159,
            height:        int = 26,
            variable:      Optional[StringVar] = None
        ) -> CTkFrame:

        total_width  = (width + 2 * border_width)
        total_height = (height + 2 * border_width)

        frame = CTkFrame(
            master        = App.get_app_window(),
            fg_color      = background_color,
            width         = total_width,
            height        = total_height,
            border_width  = 0,
            corner_radius = UI_CORNER_RADIUS,
        )

        option_menu = CTkOptionMenu(
            master             = frame,
            command            = command,
            values             = values,
            variable           = variable,
            width              = width,
            height             = height,
            corner_radius      = UI_CORNER_RADIUS,
            dropdown_font      = bold12,
            font               = bold11,
            anchor             = "center",
            text_color         = text_color,
            fg_color           = background_color,
            button_color       = background_color,
            button_hover_color = background_color,
            dropdown_fg_color  = background_color
        )

        option_menu.place(x = (total_width - width) / 2, y = (total_height - height) / 2)
        option_menu.set(default_value)
        frame.option_menu = option_menu
        return frame

    @staticmethod
    def create_text_box(
            textvariable: StringVar,
            width:        int,
            height:       int = 26,
            state:        str = "normal"
        ) -> CTkEntry:

        return CTkEntry(
            master        = App.get_app_window(),
            textvariable  = textvariable,
            corner_radius = UI_CORNER_RADIUS,
            width         = width,
            height        = height,
            font          = bold11,
            justify       = "center",
            text_color    = text_color,
            fg_color      = "#000000",
            border_width  = 2,
            border_color  = UI_BORDER_COLOR,
            state         = state,
        )

    @staticmethod
    def create_active_button(
            command:      Callable,
            text:         str,
            icon:         CTkImage,
            width:        int = 140,
            height:       int = 30,
            border_color: str = UI_ACCENT_COLOR
        ) -> CTkButton:

        button = CTkButton(
            master        = App.get_app_window(),
            text          = text,
            image         = icon,
            width         = width,
            height        = height,
            font          = bold11,
            border_width  = 2,
            corner_radius = UI_CORNER_RADIUS,
            fg_color      = "#282828",
            text_color    = "#E0E0E0",
            border_color  = border_color
        )

        def _press_feedback() -> None:
            if button.winfo_exists():
                button.configure(fg_color = "#1E1E1E")
                button.after(120, lambda: button.winfo_exists() and button.configure(fg_color = "#282828"))
            command()

        button.configure(command = _press_feedback)
        return button

    @staticmethod
    def create_link_button(command: Callable, icon: CTkImage) -> CTkButton:
        button = CTkButton(
            master        = App.get_app_window(),
            command       = command,
            image         = icon,
            width         = 30,
            height        = 30,
            border_width  = 2,
            corner_radius = UI_CORNER_RADIUS,
            bg_color      = background_color,
            fg_color      = CARD_BACKGROUND_COLOR,
            hover_color   = widget_background_color,
            text_color    = text_color,
            border_color  = CARD_BORDER_COLOR,
            anchor        = "center",
            text          = "",
            font          = bold11
        )
        button.bind("<Enter>", lambda e: button.configure(border_color = UI_ACCENT_COLOR))
        button.bind("<Leave>", lambda e: button.configure(border_color = CARD_BORDER_COLOR))
        return button

    # State accessors (get_*) ------------------------------

    @staticmethod
    def get_app_window() -> CTk:
        return app_state.window

    @staticmethod
    def get_info_message_var() -> StringVar:
        return app_state.info_message

    @staticmethod
    def get_output_path_var() -> StringVar:
        return app_state.selected_output_path

    @staticmethod
    def get_input_resize_factor_var() -> StringVar:
        return app_state.selected_input_resize_factor

    @staticmethod
    def get_output_resize_factor_var() -> StringVar:
        return app_state.selected_output_resize_factor

    @staticmethod
    def get_vram_limiter_var() -> StringVar:
        return app_state.selected_VRAM_limiter

    @staticmethod
    def get_video_codec_var() -> StringVar:
        return app_state.selected_video_codec

    @staticmethod
    def get_quality_value_var() -> StringVar:
        return app_state.selected_quality_value

    @staticmethod
    def get_keyframe_interval_var() -> StringVar:
        return app_state.selected_keyframe_interval

    @staticmethod
    def get_audio_bitrate_var() -> StringVar:
        return app_state.selected_audio_bitrate

    @staticmethod
    def get_extra_args_var() -> StringVar:
        return app_state.selected_extra_args

    @staticmethod
    def get_convert_encoder_info_var() -> StringVar:
        return app_state.convert_encoder_info

    @staticmethod
    def get_convert_container_info_var() -> StringVar:
        return app_state.convert_container_info



# Main functions ---------------------------

if __name__ == "__main__":
    multiprocessing_freeze_support()

    # Headless CLI dispatch for Linux GPU VPS / Windows automation / AI agent orchestration.
    _cli_commands = {"--cli", "probe", "test", "run", "list-workflows", "list-models", "download-models"}
    _invoked_name = os_path_splitext(os_path_basename(sys.argv[0]))[0].lower()
    if _invoked_name in {"qs-cli", "qs_cli"}:
        import qs_cli
        _cli_argv = sys.argv[2:] if (len(sys.argv) > 1 and sys.argv[1] == "--cli") else sys.argv[1:]
        raise SystemExit(qs_cli.main(_cli_argv))
    if len(sys.argv) > 1 and sys.argv[1] in _cli_commands:
        import qs_cli
        _cli_argv = sys.argv[2:] if sys.argv[1] == "--cli" else sys.argv[1:]
        raise SystemExit(qs_cli.main(_cli_argv))

    if not GUI_AVAILABLE:
        raise SystemExit(
            "tkinter/customtkinter is not installed. Run in headless CLI mode instead:\n"
            "  python QualityScaler.py probe <video> --json\n"
            "  python QualityScaler.py test <video> --output <dir> --json\n"
            "  python QualityScaler.py run <video> --output <dir> --workflow cel_anime_4k"
        )

    # Linux defaults to fork, which would hand CUDA-enabled workers a copy of the GUI process.
    if sys.platform != "win32":
        multiprocessing_set_start_method("spawn", force = True)

    multiprocessing_manager = multiprocessing_Manager()
    process_log_q           = multiprocessing_manager.Queue(maxsize=LOG_QUEUE_MAXSIZE)
    configure_realtime_logging(process_log_q)

    preferences = load_user_preferences()
    app_state = AppState(preferences = preferences)
    app_state.ui_jobs = BackgroundJobs()

    set_appearance_mode("Dark")
    set_default_color_theme("dark-blue")
    apply_app_zoom(float(preferences.app_zoom.replace("%", "")) / 100)

    queue_maxsize = 64

    process_status_q           = multiprocessing_manager.Queue()
    video_frames_and_info_q    = multiprocessing_manager.Queue(maxsize=queue_maxsize)
    event_stop_upscale_process = multiprocessing_manager.Event()

    app_state.window                       = CTk()
    app_state.info_message                 = StringVar()
    app_state.selected_output_path         = StringVar()
    app_state.selected_input_resize_factor = StringVar()
    app_state.selected_output_resize_factor = StringVar()
    app_state.selected_VRAM_limiter        = StringVar()
    app_state.selected_video_codec         = StringVar()
    app_state.selected_quality_value       = StringVar()
    app_state.selected_keyframe_interval   = StringVar()
    app_state.selected_audio_bitrate       = StringVar()
    app_state.selected_extra_args          = StringVar()
    app_state.convert_encoder_info         = StringVar()
    app_state.convert_container_info       = StringVar()
    app_state.selected_workflow_var        = StringVar(value=preferences.workflow)
    app_state.selected_ai_model_var        = StringVar(value=preferences.ai_model)
    app_state.selected_stage2_var          = StringVar(value=preferences.stage2_model)
    app_state.selected_sharpening_var      = StringVar(value=preferences.sharpening)
    app_state.selected_deinterlace_var     = StringVar(value=preferences.deinterlace)
    app_state.selected_pre_clean_var       = StringVar(value=preferences.pre_clean)
    app_state.selected_target_res_var      = StringVar(value=preferences.target_resolution)
    app_state.selected_target_ratio_var    = StringVar(value=preferences.target_ratio)
    app_state.selected_keep_frames_var     = StringVar(value="ON" if preferences.keep_frames else "OFF")
    app_state.selected_pipeline_var        = StringVar(value=preferences.video_pipeline)
    app_state.selected_sar_mode_var        = StringVar(value="Preserve" if preferences.preserve_sar_pixels else "Standard")
    app_state.selected_quality_mode_var    = StringVar(value=preferences.codec_quality_mode)
    app_state.selected_preset_var          = StringVar(value=preferences.codec_preset)
    app_state.selected_tune_var            = StringVar(value=preferences.codec_tune)
    app_state.selected_pixel_format_var    = StringVar(value=preferences.pixel_format)
    app_state.selected_scale_filter_var    = StringVar(value=preferences.scale_filter)
    app_state.selected_color_matrix_var    = StringVar(value=preferences.color_matrix)
    app_state.selected_audio_codec_var     = StringVar(value=preferences.audio_codec)
    app_state.selected_audio_channels_var  = StringVar(value=preferences.audio_channels)
    app_state.selected_subtitles_var       = StringVar(value="Copy" if preferences.keep_subtitles else "OFF")
    app_state.selected_faststart_var       = StringVar(value="ON" if preferences.faststart else "OFF")
    app_state.process_status_q             = process_status_q
    app_state.process_log_q                = process_log_q
    app_state.video_frames_and_info_q      = video_frames_and_info_q
    app_state.event_stop_upscale_process   = event_stop_upscale_process

    GPU.detect()
    if GPU.detected:
        print(f"[{app_name}] Detected GPUs:")
        for gpu in GPU.detected:
            print(f"    - GPU {gpu.device_id + 1}: {gpu.name} ({gpu.vram_gb} GB VRAM)")
    else:
        print(f"[{app_name}] GPU detection unavailable, using saved value")

    if preferences.gpu not in GPU.menu_list(): preferences.gpu = GPU.default()
    if preferences.video_codec not in video_codec_list: preferences.video_codec = video_codec_list[0]

    app_state.selected_input_resize_factor.set(preferences.input_resize_factor)
    app_state.selected_output_resize_factor.set(preferences.output_resize_factor)
    apply_auto_vram_for_gpu(preferences.gpu, fallback = preferences.vram_limiter)
    apply_auto_codec_for_gpu(preferences.gpu)
    normalize_encoding_preferences(preferences)
    app_state.selected_video_codec.set(preferences.video_codec)
    app_state.selected_quality_value.set(preferences.codec_quality_value)
    app_state.selected_keyframe_interval.set(preferences.keyframe_interval)
    app_state.selected_audio_bitrate.set(preferences.audio_bitrate)
    app_state.selected_extra_args.set(preferences.extra_args)
    app_state.selected_output_path.set(preferences.output_path)
    app_state.selected_file_list = []

    app_state.info_message.set("Hi :)")
    app_state.selected_input_resize_factor.trace_add('write', update_output_scale_for_target_resolution)
    app_state.selected_output_resize_factor.trace_add('write', update_file_widget)

    font   = platform_services.ui_font_family()
    bold8  = CTkFont(family = font, size = 8, weight = "bold")
    bold9  = CTkFont(family = font, size = 9, weight = "bold")
    bold10 = CTkFont(family = font, size = 10, weight = "bold")
    bold11 = CTkFont(family = font, size = 11, weight = "bold")
    bold12 = CTkFont(family = font, size = 12, weight = "bold")
    bold13 = CTkFont(family = font, size = 13, weight = "bold")
    bold14 = CTkFont(family = font, size = 14, weight = "bold")
    bold16 = CTkFont(family = font, size = 16, weight = "bold")
    bold17 = CTkFont(family = font, size = 17, weight = "bold")
    bold18 = CTkFont(family = font, size = 18, weight = "bold")
    bold19 = CTkFont(family = font, size = 19, weight = "bold")
    bold20 = CTkFont(family = font, size = 20, weight = "bold")
    bold21 = CTkFont(family = font, size = 21, weight = "bold")
    bold22 = CTkFont(family = font, size = 22, weight = "bold")
    bold23 = CTkFont(family = font, size = 23, weight = "bold")
    bold24 = CTkFont(family = font, size = 24, weight = "bold")

    logo_git      = CTkImage(pillow_image_open(find_by_relative_path(f"Assets{os_separator}github_logo.png")),    size=(18, 18))
    logo_telegram = CTkImage(pillow_image_open(find_by_relative_path(f"Assets{os_separator}telegram_logo.png")),  size=(16, 16))
    log_icon      = CTkImage(pillow_image_open(find_by_relative_path(f"Assets{os_separator}log-file.png")),        size=(18, 18))
    stop_icon     = CTkImage(pillow_image_open(find_by_relative_path(f"Assets{os_separator}stop_icon.png")),      size=(15, 15))
    upscale_icon  = CTkImage(pillow_image_open(find_by_relative_path(f"Assets{os_separator}upscale_icon.png")),   size=(15, 15))
    clear_icon    = CTkImage(pillow_image_open(find_by_relative_path(f"Assets{os_separator}clear_icon.png")),     size=(15, 15))
    info_icon     = CTkImage(pillow_image_open(find_by_relative_path(f"Assets{os_separator}info_icon.png")),      size=(18, 18))

    app = App(app_state.window)
    report_missing_dependencies()
    app_state.window.after(100, poll_realtime_logs)
    app_state.window.update()
    app_state.window.mainloop()
