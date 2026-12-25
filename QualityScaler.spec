# -*- mode: python ; coding: utf-8 -*-

# PyInstaller --onedir spec for QualityScaler on Windows and Linux.
# Build with:  pyinstaller --noconfirm --clean QualityScaler.spec
# Output:
#   Windows: dist/QualityScaler/QualityScaler.exe (GUI) + qs-cli.exe (console CLI)
#   Linux:   dist/QualityScaler/QualityScaler (GUI/CLI) + qs-cli (wrapper) + install.sh

import os
import shutil
import sys

from PyInstaller.utils.hooks import collect_data_files

is_win = sys.platform == 'win32'
is_linux = sys.platform.startswith('linux')

# Keep AI-onnx/ and Assets/ outside _internal/ so users can add custom .onnx
# models (or TinySRx4) directly and launch instantaneously without unpacking.
datas = collect_data_files('customtkinter')

# PIL loads its Tk bridge lazily through a string import, so the frozen build
# has to be told about it explicitly (Pillow + PyInstaller, both platforms).
hiddenimports = [
    'PIL._tkinter_finder',
    'quality_scaler_platform',
    'quality_scaler_runtime',
    'quality_scaler_workflows',
    'qs_cli',
    'tools',
    'tools.download_anime_models',
]

# Trigger _pyinstaller_hooks_contrib's official NVIDIA CUDA collection hooks
# (and symlink suppression) when bundling onnxruntime-gpu on Linux.
if is_linux:
    hiddenimports += [
        'nvidia.cublas',
        'nvidia.cuda_runtime',
        'nvidia.cudnn',
        'nvidia.cufft',
        'nvidia.curand',
    ]

icon = ['Assets/logo.ico'] if is_win and os.path.isfile('Assets/logo.ico') else []

a = Analysis(
    ['QualityScaler.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe_gui = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='QualityScaler',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=(not is_win),
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon,
)

collect_items = [exe_gui]

if is_win:
    exe_cli = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name='qs-cli',
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=True,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=icon,
    )
    collect_items.append(exe_cli)

coll = COLLECT(
    *collect_items,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='QualityScaler',
)


def _stage_external_dir(src_dir, dst_dir, exclude_names=()):
    if not os.path.isdir(src_dir):
        return
    excluded = set(exclude_names) | {'__pycache__'}
    os.makedirs(dst_dir, exist_ok=True)
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = [d for d in dirs if d not in excluded]
        rel = os.path.relpath(root, src_dir)
        target_root = dst_dir if rel == '.' else os.path.join(dst_dir, rel)
        os.makedirs(target_root, exist_ok=True)
        for filename in files:
            if filename in excluded or filename.endswith(('.pyc', '.pyo')):
                continue
            src_path = os.path.join(root, filename)
            dst_path = os.path.join(target_root, filename)
            shutil.copy2(src_path, dst_path)
            if is_linux and filename in ('ffmpeg', 'ffprobe'):
                os.chmod(dst_path, 0o755)


bundle_root = coll.name

# Stage editable model directory and runtime assets next to the executable.
# Skip unused ffplay binaries to save ~216 MB per release archive.
_stage_external_dir('AI-onnx', os.path.join(bundle_root, 'AI-onnx'))
_stage_external_dir(
    'Assets',
    os.path.join(bundle_root, 'Assets'),
    exclude_names=('ffplay.exe', 'ffplay'),
)

for doc_name in ('LICENSE', 'LICENSE.txt', 'THIRD_PARTY_NOTICES.txt', 'README.md'):
    if os.path.isfile(doc_name):
        shutil.copy2(doc_name, os.path.join(bundle_root, doc_name))

if is_linux:
    for script_name in ('qs-cli', 'install.sh', 'uninstall.sh'):
        src_script = os.path.join('packaging', 'linux', script_name)
        if os.path.isfile(src_script):
            dst_script = os.path.join(bundle_root, script_name)
            shutil.copy2(src_script, dst_script)
            os.chmod(dst_script, 0o755)
