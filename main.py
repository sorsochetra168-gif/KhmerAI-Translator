


import os
import sys
import threading
import io
import re
import math

# Ensure Working Directory is always script folder when executed from IDE Run button
try:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
except Exception:
    pass

# 1. Enforce UTF-8 encoding across Windows Python runtime & child processes
os.environ["PYTHONIOENCODING"] = "utf-8"
os.environ["PYTHONUTF8"] = "1"

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

if sys.stdout is not None and hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
if sys.stderr is not None and hasattr(sys.stderr, 'reconfigure'):
    try:
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass


# 2. Prevent OpenMP runtime conflict crash (0xC0000409) and configure threading
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["CT2_CUDA_ALLOCATOR"] = "cub_caching"
os.environ["OMP_NUM_THREADS"] = "4"
os.environ["OMP_WAIT_POLICY"] = "PASSIVE"
os.environ["KMP_BLOCKTIME"] = "0"
os.environ["KMP_INIT_AT_FORK"] = "FALSE"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

# Win32 OS-level environment injection (ensures dynamic DLLs like libiomp5md.dll see them immediately)
if sys.platform == "win32":
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.SetEnvironmentVariableW("KMP_DUPLICATE_LIB_OK", "TRUE")
        kernel32.SetEnvironmentVariableW("OMP_NUM_THREADS", "4")
        kernel32.SetEnvironmentVariableW("CT2_CUDA_ALLOCATOR", "cub_caching")
        kernel32.SetEnvironmentVariableW("PYTHONIOENCODING", "utf-8")
        kernel32.SetEnvironmentVariableW("PYTHONUTF8", "1")
        kernel32.SetEnvironmentVariableW("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
        kernel32.SetEnvironmentVariableW("TOKENIZERS_PARALLELISM", "false")
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    except Exception:
        pass

    # Fix invalid C-runtime file descriptors 1 and 2 in PyInstaller noconsole mode
    # (Prevents ucrtbase.dll from fast-failing with 0xC0000409 on std::cerr / printf)
    try:
        nul_fd = os.open("NUL", os.O_WRONLY)
        for target_fd in (1, 2):
            try:
                os.fstat(target_fd)
            except Exception:
                try:
                    os.dup2(nul_fd, target_fd)
                except Exception:
                    pass
        os.close(nul_fd)
    except Exception:
        pass

import time
import json
import traceback
import webbrowser
import subprocess

# Prevent flashing black console windows on Windows when third-party libraries run subprocesses
if sys.platform == "win32":
    _original_popen = subprocess.Popen
    class _HiddenPopen(_original_popen):
        def __init__(self, *args, **kwargs):
            if "startupinfo" not in kwargs:
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                kwargs["startupinfo"] = startupinfo
            super().__init__(*args, **kwargs)
    subprocess.Popen = _HiddenPopen

from pathlib import Path
from typing import List, Dict, Optional, Tuple

def get_app_dir() -> str:
    """Returns persistent directory for user configuration and licenses."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))

_BUILT_IN_VERSION = "1.4.0"

def _parse_ver_tuple(v: str):
    return [int(x) for x in re.findall(r'\d+', str(v or ""))]

def _get_active_patch_version(built_in_v: str) -> str:
    """Returns effective version considering _patches/_patch_meta.json if newer."""
    try:
        meta_path = os.path.join(get_app_dir(), "_patches", "_patch_meta.json")
        if os.path.isfile(meta_path):
            with open(meta_path, "r", encoding="utf-8") as mf:
                meta = json.load(mf)
            pv = str(meta.get("version", "")).strip()
            if pv and _parse_ver_tuple(pv) > _parse_ver_tuple(built_in_v):
                return pv
    except Exception:
        pass
    return built_in_v

def _init_hot_patch_loader() -> Optional[str]:
    """
    Prepends <app_dir>/_patches to sys.path so single-file updates (.py)
    override frozen modules inside the EXE without re-downloading the full package.
    Automatically cleans stale patches if a newer full EXE was installed.
    """
    app_dir = get_app_dir()
    patches_dir = os.path.join(app_dir, "_patches")
    if not os.path.isdir(patches_dir):
        return None
    meta_file = os.path.join(patches_dir, "_patch_meta.json")
    try:
        if os.path.isfile(meta_file):
            with open(meta_file, "r", encoding="utf-8") as mf:
                meta = json.load(mf)
            patch_v = str(meta.get("version", "")).strip()
            if patch_v and _parse_ver_tuple(_BUILT_IN_VERSION) >= _parse_ver_tuple(patch_v):
                import shutil as _shutil
                _shutil.rmtree(patches_dir, ignore_errors=True)
                return None
    except Exception:
        pass
    if patches_dir not in sys.path:
        sys.path.insert(0, patches_dir)
    return patches_dir

_ACTIVE_PATCHES_DIR = _init_hot_patch_loader()
if (
    _ACTIVE_PATCHES_DIR
    and __name__ == "__main__"
    and os.environ.get("_KHMERAI_PATCH_ACTIVE") != "1"
):
    _patched_main = os.path.join(_ACTIVE_PATCHES_DIR, "main.py")
    if os.path.isfile(_patched_main) and os.path.abspath(__file__) != os.path.abspath(_patched_main):
        try:
            import multiprocessing as _mp
            _mp.freeze_support()
            with open(_patched_main, "r", encoding="utf-8") as _pf:
                _patch_src = _pf.read()
            compile(_patch_src, _patched_main, "exec")
            os.environ["_KHMERAI_PATCH_ACTIVE"] = "1"
            import runpy as _runpy
            _runpy.run_path(_patched_main, run_name="__main__")
            sys.exit(0)
        except SystemExit:
            raise
        except Exception:
            try:
                os.replace(_patched_main, _patched_main + ".broken")
            except Exception:
                pass

def _get_appdata_dir() -> str:
    app_data = os.environ.get("APPDATA") or os.path.expanduser("~")
    dir_path = os.path.join(app_data, "KhmerAIDubbingStudio")
    os.makedirs(dir_path, exist_ok=True)
    return dir_path

CONFIG_FILE = os.path.join(_get_appdata_dir(), "config.json")

# Try to migrate legacy config.json
_legacy_config = os.path.join(get_app_dir(), "config.json")
if not os.path.exists(CONFIG_FILE) and os.path.exists(_legacy_config):
    try:
        import shutil
        shutil.copy2(_legacy_config, CONFIG_FILE)
    except:
        pass

def get_bundle_dir() -> str:
    """Returns directory containing bundled read-only assets."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))

# Global Exception Handler - guarantees all errors are logged and displayed instead of silent death
_in_log_step = False

def _log_step(step: str):
    global _in_log_step
    if _in_log_step:
        return
    _in_log_step = True
    try:
        log_path = os.path.join(get_app_dir(), "startup_trace.log")
        # Keep log file bounded to max 512KB to prevent memory/disk bloat
        if os.path.isfile(log_path) and os.path.getsize(log_path) > 512 * 1024:
            try:
                with open(log_path, "r", encoding="utf-8", errors="replace") as rf:
                    tail_lines = rf.readlines()[-500:]
                with open(log_path, "w", encoding="utf-8", errors="replace") as wf:
                    wf.writelines(tail_lines)
            except Exception:
                pass
        with open(log_path, "a", encoding="utf-8", errors="replace") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {step}\n")
            f.flush()
    except Exception:
        pass
    finally:
        _in_log_step = False

_log_step("=== APP PROCESS START ===")

# Native crash faulthandler (intercepts C-level SIGSEGV/SIGABRT and logs stack trace)
try:
    import faulthandler
    _native_crash_f = open(os.path.join(get_app_dir(), "native_crash.log"), "a", encoding="utf-8", errors="replace")
    faulthandler.enable(_native_crash_f)
except Exception:
    pass

def _global_exception_handler(exc_type, exc_value, exc_traceback):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return

    err_text = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    _log_step(f"CRASH OCCURRED:\n{err_text}")
    try:
        log_path = os.path.join(get_app_dir(), "error_log.txt")
        with open(log_path, "a", encoding="utf-8", errors="replace") as f:
            f.write(f"\n==================== CRASH REPORT [{time.strftime('%Y-%m-%d %H:%M:%S')}] ====================\n")
            f.write(err_text)
            f.write("=================================================================================\n")
    except Exception:
        pass

    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(
            0,
            f"កម្មវិធីបានជួបប្រទះបញ្ហាមិនរំពឹងទុក (Application Error):\n\n{exc_value}\n\nសូមពិនិត្យមើលឯកសារ 'error_log.txt' នៅក្នុងថតកម្មវិធីសម្រាប់ព័ត៌មានលម្អិត។",
            "VideoSubtitleAI - Error",
            0x10 | 0x10000  # MB_ICONERROR | MB_SETFOREGROUND
        )
    except Exception:
        pass

sys.excepthook = _global_exception_handler

# Thread exception hook to ensure exceptions in worker threads are also caught and logged
def _thread_exception_handler(args):
    err_text = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
    _log_step(f"THREAD EXCEPTION in {getattr(args.thread, 'name', 'WorkerThread')}:\n{err_text}")
    try:
        log_path = os.path.join(get_app_dir(), "error_log.txt")
        with open(log_path, "a", encoding="utf-8", errors="replace") as f:
            f.write(f"\n==================== THREAD EXCEPTION [{time.strftime('%Y-%m-%d %H:%M:%S')}] ====================\n")
            f.write(err_text)
            f.write("=================================================================================\n")
    except Exception:
        pass

threading.excepthook = _thread_exception_handler

# Complete, standard-compliant safe stream redirection for GUI / frozen modes
class _SafeLogStream:
    encoding = "utf-8"
    errors = "replace"

    def write(self, text):
        try:
            if isinstance(text, bytes):
                text = text.decode("utf-8", errors="replace")
            if text and not text.isspace():
                log_path = os.path.join(get_app_dir(), "startup_trace.log")
                with open(log_path, "a", encoding="utf-8", errors="replace") as f:
                    f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] [STREAM] {text.strip()}\n")
                    f.flush()
        except Exception:
            pass

    def flush(self):
        pass

    def isatty(self):
        return False

    def fileno(self):
        return -1

    def readable(self):
        return False

    def writable(self):
        return True

    def seekable(self):
        return False

if sys.stdout is None:
    sys.stdout = _SafeLogStream()
else:
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

if sys.stderr is None:
    sys.stderr = _SafeLogStream()
else:
    try:
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

def _find_qt_plugins_dir() -> Optional[str]:
    bundle = get_bundle_dir()
    candidates = [
        os.path.join(bundle, "PyQt6", "Qt6", "plugins"),
        os.path.join(bundle, "PyQt6", "plugins"),
        os.path.join(bundle, "PyQt6", "Qt", "plugins"),
        os.path.join(bundle, "qt6_plugins"),
        os.path.join(bundle, "plugins"),
        os.path.join(os.path.dirname(bundle), "PyQt6", "Qt6", "plugins"),
        os.path.join(os.path.dirname(bundle), "plugins"),
    ]
    for c in candidates:
        if os.path.isdir(os.path.join(c, "platforms")):
            return c
    return None

_log_step("Step 1: Setting up Qt plugin path...")
qt_plugin_path = _find_qt_plugins_dir()
if qt_plugin_path:
    os.environ["QT_PLUGIN_PATH"] = qt_plugin_path
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = os.path.join(qt_plugin_path, "platforms")
    _log_step(f"Step 1: Qt plugin path set to {qt_plugin_path}")
else:
    _log_step("Step 1: Using default Qt plugin discovery")

_log_step("Step 2: Checking certifi...")
try:
    import certifi
    ca_path = certifi.where()
    if ca_path and os.path.exists(ca_path):
        os.environ["SSL_CERT_FILE"] = ca_path
        os.environ["REQUESTS_CA_BUNDLE"] = ca_path
        os.environ["GRPC_DEFAULT_SSL_ROOTS_FILE_PATH"] = ca_path
except Exception as e:
    _log_step(f"Step 2: certifi note: {e}")

def _ensure_qt_dlls_ready():
    """Registers bundled PyQt6 DLL directories and pre-loads Qt6Core/Gui/Widgets explicitly."""
    if sys.platform != "win32":
        return
    bundle = get_bundle_dir()
    app_dir = get_app_dir()
    candidate_dirs = [
        os.path.join(bundle, "PyQt6", "Qt6", "bin"),
        os.path.join(bundle, "PyQt6"),
        bundle,
        app_dir,
    ]
    # Also check site-packages PyQt6\Qt6\bin when running unfrozen
    if not getattr(sys, "frozen", False):
        try:
            import importlib.util
            spec = importlib.util.find_spec("PyQt6")
            if spec and spec.submodule_search_locations:
                pq_root = list(spec.submodule_search_locations)[0]
                candidate_dirs.insert(0, pq_root)
                candidate_dirs.insert(0, os.path.join(pq_root, "Qt6", "bin"))
        except Exception:
            pass

    existing_dirs = []
    for d in candidate_dirs:
        if d and os.path.isdir(d) and d not in existing_dirs:
            existing_dirs.append(d)
            if hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(d)
                except Exception:
                    pass
    if existing_dirs:
        os.environ["PATH"] = os.pathsep.join(existing_dirs) + os.pathsep + os.environ.get("PATH", "")

    # Pre-load VC++ runtime from _internal first (newest build), then Qt6 DLLs from bundled Qt6\bin
    try:
        import ctypes
        vc_dir = bundle if os.path.isdir(bundle) else app_dir
        for vc_name in ("msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "msvcp140_atomic_wait.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
            vc_p = os.path.join(vc_dir, vc_name)
            if os.path.isfile(vc_p):
                try:
                    ctypes.WinDLL(vc_p)
                except Exception:
                    pass
        qt_bin = existing_dirs[0] if existing_dirs else ""
        for dll_name in ("Qt6Core.dll", "Qt6Gui.dll", "Qt6Widgets.dll"):
            dll_p = os.path.join(qt_bin, dll_name)
            if os.path.isfile(dll_p):
                try:
                    ctypes.WinDLL(dll_p)
                except Exception:
                    pass
    except Exception:
        pass


def _diagnose_qt_dll_failure(orig_err: Exception):
    """Logs detailed per-DLL probe results to error_log.txt and shows actionable guidance."""
    bundle = get_bundle_dir()
    qt_bin = os.path.join(bundle, "PyQt6", "Qt6", "bin")
    probe_lines = [f"bundle={bundle}", f"qt_bin_exists={os.path.isdir(qt_bin)}"]
    missing_hints = []
    try:
        import ctypes
        checks = [
            ("VCRUNTIME140.dll", os.path.join(qt_bin, "VCRUNTIME140.dll") if os.path.isdir(qt_bin) else "VCRUNTIME140.dll"),
            ("VCRUNTIME140_1.dll", os.path.join(qt_bin, "VCRUNTIME140_1.dll") if os.path.isdir(qt_bin) else "VCRUNTIME140_1.dll"),
            ("MSVCP140.dll", os.path.join(qt_bin, "MSVCP140.dll") if os.path.isdir(qt_bin) else "MSVCP140.dll"),
            ("icuuc.dll", "icuuc.dll"),
            ("d3d12.dll", "d3d12.dll"),
            ("Qt6Core.dll", os.path.join(qt_bin, "Qt6Core.dll")),
            ("Qt6Gui.dll", os.path.join(qt_bin, "Qt6Gui.dll")),
            ("Qt6Widgets.dll", os.path.join(qt_bin, "Qt6Widgets.dll")),
            ("QtWidgets.pyd", os.path.join(bundle, "PyQt6", "QtWidgets.pyd")),
        ]
        for label, target in checks:
            if os.sep in target and not os.path.isfile(target):
                probe_lines.append(f"  MISSING_FILE: {target}")
                missing_hints.append(f"• បាត់ File: {label}")
                continue
            try:
                ctypes.WinDLL(target)
                probe_lines.append(f"  OK: {label}")
            except Exception as de:
                probe_lines.append(f"  FAIL: {label} ({target}) -> {de}")
                missing_hints.append(f"• មិនអាចដំណើរការ {label}: {de}")
    except Exception as pe:
        probe_lines.append(f"  probe_err: {pe}")

    diag_str = "\n".join(probe_lines)
    _log_step(f"Qt DLL Diagnostic:\n{diag_str}")
    try:
        with open(os.path.join(get_app_dir(), "error_log.txt"), "a", encoding="utf-8", errors="replace") as ef:
            ef.write(f"\n[Qt DLL Diagnostic]\n{diag_str}\n")
    except Exception:
        pass
    hint_block = "\n".join(missing_hints[:5]) if missing_hints else f"• {orig_err}"
    raise ImportError(
        f"{orig_err}\n\n🔍 លទ្ធផលត្រួតពិនិត្យ DLL:\n{hint_block}\n\n"
        "💡 ដំណោះស្រាយ:\n"
        "1. ពន្លា File .zip ចូល Folder ថ្មីស្អាត (កុំពន្លាជាន់ Folder ចាស់)\n"
        "2. ដំឡើង Visual C++ Redistributable (x64): https://aka.ms/vs/17/release/vc_redist.x64.exe\n"
        "3. បិទ ឬ Allow ក្នុង Windows Defender ប្រសិនបើវាលុប DLL"
    ) from orig_err


_log_step("Step 3: Importing PyQt6.QtWidgets...")
_ensure_qt_dlls_ready()
try:
    from PyQt6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
        QLabel, QPushButton, QFileDialog, QComboBox, QProgressBar,
        QTableWidget, QTableWidgetItem, QHeaderView, QCheckBox,
        QMessageBox, QFrame, QSplitter, QLineEdit, QDialog, QProgressDialog,
        QTextEdit, QSlider, QSizePolicy, QSpacerItem, QTabWidget, QScrollArea
    )
except ImportError as _qt_err:
    _diagnose_qt_dll_failure(_qt_err)
_log_step("Step 4: Importing PyQt6.QtCore and QtGui...")
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QEvent, QObject, QTimer, QRect, QRectF, QPointF
from PyQt6.QtGui import QFont, QFontDatabase, QDragEnterEvent, QDropEvent, QColor, QIcon, QPixmap, QKeySequence, QPainter, QPen, QBrush, QImage, QLinearGradient

_log_step("Step 5: Importing qdarktheme...")
import qdarktheme

_log_step("Step 6: Importing ffmpeg_helper...")
import ffmpeg_helper

_log_step("Step 7: Importing sub_extractor...")
from sub_extractor import SubtitleExtractor

_log_step("Step 8: Importing srt_exporter...")
import srt_exporter

_log_step("Step 9: Importing license_manager...")
import license_manager
_log_step("Step 10: All top-level imports succeeded!")

def get_asset_path(filename: str) -> str:
    """Locates an asset file, prioritizing patched/app assets over bundled read-only assets."""
    candidates = [
        os.path.join(get_app_dir(), "_patches", "assets", filename),
        os.path.join(get_app_dir(), "assets", filename),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", filename),
        os.path.join(get_bundle_dir(), "assets", filename),
    ]
    for c in candidates:
        if os.path.exists(c):
            return os.path.abspath(c)
    return candidates[0]

CONFIG_FILE = os.path.join(get_app_dir(), "config.json")

def load_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_config(cfg: dict):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception:
        pass
    try:
        appdata_cfg = os.path.join(_get_appdata_dir(), "config.json")
        if appdata_cfg != CONFIG_FILE:
            with open(appdata_cfg, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception:
        pass

TRANSLATION_PROMPT_HEADER = """សូមជួយបកប្រែឯកសារ SRT ខាងក្រោមនេះជាភាសាខ្មែរ ដោយត្រូវគោរពតាមលក្ខខណ្ឌដាច់ខាតខាងក្រោម៖

១. រក្សាទុកលេខរៀង (Index) និងម៉ោងពេល (Timestamps) ឱ្យបានត្រឹមត្រូវ ១០០% ដូចដើម។
២. ចំនួនប្លុក (Total Blocks) ត្រូវតែស្មើគ្នាបេះបិទ ជាមួយឯកសារដើម (ហាមលុប ហាមបញ្ចូលគ្នា និងហាមកាត់បំបែកជាដាច់ខាត)។
៣. ទ្រង់ទ្រាយ (Format Rules)៖

រក្សាទម្រង់លេខរៀងនៅជួរទី១

ម៉ោងពេលនៅជួរទី២

អត្ថបទបកប្រែនៅជួរទី៣

ទុកបន្ទាត់ទទេ (Blank line) រវាងប្លុកនីមួយៗដូចដើម។

ចំណាំ៖ មុននឹងផ្ញើចម្លើយមកវិញ សូមរាប់ចំនួនលេខរៀងចុងក្រោយ ឱ្យស្របនឹងលេខរៀងចុងក្រោយនៃឯកសារដើមជាមុនសិន។

នេះជាទិន្នន័យ SRT ដើម៖"""

# Worker Thread for background extraction & translation
class TablePasteEventFilter(QObject):
    def __init__(self, main_window):
        super().__init__(main_window)
        self.main_window = main_window

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.KeyPress:
            if event.matches(QKeySequence.StandardKey.Paste):
                clipboard = QApplication.clipboard()
                text = clipboard.text()
                if text and "-->" in text:
                    if self.main_window.import_translated_srt(text):
                        QMessageBox.information(self.main_window, "ជោគជ័យ", "បាននាំចូល Subtitle ពី Clipboard រួចរាល់!")
                        return True
            elif event.matches(QKeySequence.StandardKey.Copy):
                selected_ranges = self.main_window.table.selectedRanges()
                if not selected_ranges:
                    return super().eventFilter(obj, event)
                
                selected_rows = set()
                for r in selected_ranges:
                    for row in range(r.topRow(), r.bottomRow() + 1):
                        selected_rows.add(row)
                
                selected_rows = sorted(list(selected_rows))
                
                if not selected_rows:
                    return super().eventFilter(obj, event)

                segments = []
                for row in selected_rows:
                    idx = self.main_window.table.item(row, 0).text() if self.main_window.table.item(row, 0) else str(row + 1)
                    start_str = self.main_window.table.item(row, 1).text() if self.main_window.table.item(row, 1) else "00:00:00,000"
                    end_str = self.main_window.table.item(row, 2).text() if self.main_window.table.item(row, 2) else "00:00:00,000"
                    orig_text = self.main_window.table.item(row, 4).text() if self.main_window.table.item(row, 4) else ""
                    km_text = self.main_window.table.item(row, 5).text() if self.main_window.table.item(row, 5) else ""
                    
                    orig_text = orig_text.strip()
                    km_text = km_text.strip()
                    text_out = orig_text if orig_text else km_text

                    segment_str = f"{idx}\n{start_str} --> {end_str}\n{text_out}\n"
                    segments.append(segment_str)
                    
                clipboard_text = f"{TRANSLATION_PROMPT_HEADER}\n\n" + "\n".join(segments).strip()
                QApplication.clipboard().setText(clipboard_text)
                return True
        return super().eventFilter(obj, event)

class WorkerThread(QThread):
    progress_signal = pyqtSignal(str, float)
    segment_signal = pyqtSignal(dict)
    finished_signal = pyqtSignal(list)
    error_signal = pyqtSignal(str)

    def __init__(
        self,
        video_path: str,
        model_size: str,
        target_lang: str,
        translation_engine: str = "gemini",
        gemini_api_key: Optional[str] = None,
        groq_api_key: Optional[str] = None,
        voice_key: str = "auto_gender"
    ):
        super().__init__()
        self.video_path = video_path
        self.model_size = model_size
        self.target_lang = target_lang
        self.translation_engine = translation_engine
        self.gemini_api_key = gemini_api_key
        self.groq_api_key = groq_api_key
        self.voice_key = voice_key
        self.extractor = None

    def run(self):
        try:
            _log_step(f"[WorkerThread] Starting extraction & translation for: {self.video_path}")
            self.extractor = SubtitleExtractor(
                model_size=self.model_size,
                device="cpu",
                compute_type="int8",
                voice_key=self.voice_key
            )

            def on_progress(status_text: str, progress_fraction: float):
                try:
                    self.progress_signal.emit(status_text, progress_fraction)
                except Exception:
                    pass

            def on_segment(seg_dict: dict):
                try:
                    self.segment_signal.emit(seg_dict)
                except Exception:
                    pass

            results = self.extractor.process_video(
                video_path=self.video_path,
                target_lang=self.target_lang,
                translation_engine=self.translation_engine,
                gemini_api_key=self.gemini_api_key,
                groq_api_key=self.groq_api_key,
                progress_callback=on_progress,
                segment_callback=on_segment
            )

            if not self.extractor.is_cancelled:
                _log_step(f"[WorkerThread] Completed successfully with {len(results)} segments.")
                self.finished_signal.emit(results)
        except BaseException as e:
            err_tb = traceback.format_exc()
            _log_step(f"[WorkerThread CRASH/ERROR]\n{err_tb}")
            try:
                log_path = os.path.join(get_app_dir(), "error_log.txt")
                with open(log_path, "a", encoding="utf-8", errors="replace") as f:
                    f.write(f"\n[WorkerThread CRASH {time.strftime('%Y-%m-%d %H:%M:%S')}]\n{err_tb}\n")
            except Exception:
                pass
            self.error_signal.emit(str(e))
        finally:
            if hasattr(self, 'extractor') and self.extractor:
                try:
                    self.extractor.cleanup()
                except Exception:
                    pass
                self.extractor = None
            import gc
            gc.collect()

    def cancel(self):
        if hasattr(self, 'extractor') and self.extractor:
            self.extractor.cancel()


class TTSWorkerThread(QThread):
    progress_signal = pyqtSignal(str, float)
    finished_signal = pyqtSignal(str)
    error_signal = pyqtSignal(str)

    def __init__(self, segments: list, output_path: str, voice_key: str, rate: str, sync_offset: float = 0.0):
        super().__init__()
        self.segments = segments
        self.output_path = output_path
        self.voice_key = voice_key
        self.rate = rate
        self.sync_offset = sync_offset
        self.reader = None

    def run(self):
        try:
            _log_step(f"[TTSWorkerThread] Starting TTS synthesis for {len(self.segments)} segments...")
            from tts_reader import KhmerTTSReader
            self.reader = KhmerTTSReader(voice_key=self.voice_key, rate=self.rate)

            def on_progress(text: str, pct: float):
                try:
                    self.progress_signal.emit(text, pct)
                except Exception:
                    pass

            out = self.reader.generate_synchronized_audio(
                segments=self.segments,
                output_audio_path=self.output_path,
                sync_offset=self.sync_offset,
                progress_callback=on_progress
            )

            if not self.reader.is_cancelled:
                _log_step(f"[TTSWorkerThread] Completed successfully: {out}")
                self.finished_signal.emit(out)
        except BaseException as e:
            err_tb = traceback.format_exc()
            _log_step(f"[TTSWorkerThread CRASH/ERROR]\n{err_tb}")
            try:
                log_path = os.path.join(get_app_dir(), "error_log.txt")
                with open(log_path, "a", encoding="utf-8", errors="replace") as f:
                    f.write(f"\n[TTSWorkerThread CRASH {time.strftime('%Y-%m-%d %H:%M:%S')}]\n{err_tb}\n")
            except Exception:
                pass
            self.error_signal.emit(str(e))
        finally:
            import gc
            gc.collect()

    def cancel(self):
        if self.reader:
            self.reader.cancel()
        self.reader = None
        import gc
        gc.collect()


class VideoMergeWorkerThread(QThread):
    finished_signal = pyqtSignal(str)
    error_signal = pyqtSignal(str)

    def __init__(
        self,
        video_path: str,
        audio_path: str,
        output_video_path: str,
        orig_volume: float = 0.15,
        voice_volume: float = 1.00,
        orig_audio_vocal_remover: bool = False,
        bgm_path: Optional[str] = None,
        bgm_volume: float = 0.15,
        blur_sub_enabled: bool = False,
        blur_sub_x: float = 0.04,
        blur_sub_y: float = 0.82,
        blur_sub_w: float = 0.92,
        blur_sub_h: float = 0.14,
        blur_sub_strength: int = 18,
        blur_sub_tint: bool = True,
        subtitle_path: Optional[str] = None,
        logo_path: Optional[str] = None,
        logo_x: float = 0.85,
        logo_y: float = 0.05,
        logo_scale: float = 0.15,
        logo_w: Optional[float] = None,
        logo_h: Optional[float] = None,
        logo_opacity: float = 0.85,
        video_watermark_path: Optional[str] = None,
        video_wm_x: float = 0.05,
        video_wm_y: float = 0.05,
        video_wm_scale: float = 0.15,
        video_wm_w: Optional[float] = None,
        video_wm_h: Optional[float] = None,
        video_wm_opacity: float = 0.85,
        video_wm_loop: bool = True,
        loop_main_video: bool = False
    ):
        super().__init__()
        self.video_path = video_path
        self.audio_path = audio_path
        self.output_video_path = output_video_path
        self.orig_volume = orig_volume
        self.voice_volume = voice_volume
        self.orig_audio_vocal_remover = orig_audio_vocal_remover
        self.bgm_path = bgm_path
        self.bgm_volume = bgm_volume
        self.blur_sub_enabled = blur_sub_enabled
        self.blur_sub_x = blur_sub_x
        self.blur_sub_y = blur_sub_y
        self.blur_sub_w = blur_sub_w
        self.blur_sub_h = blur_sub_h
        self.blur_sub_strength = blur_sub_strength
        self.blur_sub_tint = blur_sub_tint
        self.subtitle_path = subtitle_path
        self.logo_path = logo_path
        self.logo_x = logo_x
        self.logo_y = logo_y
        self.logo_scale = logo_scale
        self.logo_w = logo_w
        self.logo_h = logo_h
        self.logo_opacity = logo_opacity
        self.video_watermark_path = video_watermark_path
        self.video_wm_x = video_wm_x
        self.video_wm_y = video_wm_y
        self.video_wm_scale = video_wm_scale
        self.video_wm_w = video_wm_w
        self.video_wm_h = video_wm_h
        self.video_wm_opacity = video_wm_opacity
        self.video_wm_loop = video_wm_loop
        self.loop_main_video = loop_main_video

    def run(self):
        try:
            _log_step(f"[VideoMergeWorkerThread] Merging {self.audio_path} into {self.video_path} (Subtitle: {self.subtitle_path}, Blur: {self.blur_sub_enabled}, VocalRemover: {self.orig_audio_vocal_remover}, BGM: {self.bgm_path}, Logo: {self.logo_path}, VideoWM: {self.video_watermark_path})...")
            out = ffmpeg_helper.merge_audio_into_video(
                video_path=self.video_path,
                audio_path=self.audio_path,
                output_video_path=self.output_video_path,
                orig_audio_volume=self.orig_volume,
                voice_volume=self.voice_volume,
                orig_audio_vocal_remover=self.orig_audio_vocal_remover,
                bgm_path=self.bgm_path,
                bgm_volume=self.bgm_volume,
                blur_sub_enabled=self.blur_sub_enabled,
                blur_sub_x=self.blur_sub_x,
                blur_sub_y=self.blur_sub_y,
                blur_sub_w=self.blur_sub_w,
                blur_sub_h=self.blur_sub_h,
                blur_sub_strength=self.blur_sub_strength,
                blur_sub_tint=self.blur_sub_tint,
                subtitle_path=self.subtitle_path,
                logo_path=self.logo_path,
                logo_x=self.logo_x,
                logo_y=self.logo_y,
                logo_scale=self.logo_scale,
                logo_opacity=self.logo_opacity,
                logo_w=self.logo_w,
                logo_h=self.logo_h,
                video_watermark_path=self.video_watermark_path,
                video_wm_x=self.video_wm_x,
                video_wm_y=self.video_wm_y,
                video_wm_scale=self.video_wm_scale,
                video_wm_opacity=self.video_wm_opacity,
                video_wm_w=self.video_wm_w,
                video_wm_h=self.video_wm_h,
                video_wm_loop=self.video_wm_loop,
                loop_main_video=self.loop_main_video
            )
            _log_step(f"[VideoMergeWorkerThread] Completed successfully: {out}")
            self.finished_signal.emit(out)
        except BaseException as e:
            err_tb = traceback.format_exc()
            _log_step(f"[VideoMergeWorkerThread CRASH/ERROR]\n{err_tb}")
            try:
                log_path = os.path.join(get_app_dir(), "error_log.txt")
                with open(log_path, "a", encoding="utf-8", errors="replace") as f:
                    f.write(f"\n[VideoMergeWorkerThread CRASH {time.strftime('%Y-%m-%d %H:%M:%S')}]\n{err_tb}\n")
            except Exception:
                pass
            self.error_signal.emit(str(e))
        finally:
            import gc
            gc.collect()


# ==============================================================================
# Interactive Dual Watermark Preview Canvas with Mouse Drag & Drop
# (Supports Image Logo and Video Watermark simultaneously with 2 separate selection boxes)
# ==============================================================================
class LogoPreviewCanvas(QWidget):
    logo_position_changed = pyqtSignal(float, float)      # rel_x, rel_y (0.0 to 1.0)
    video_wm_position_changed = pyqtSignal(float, float)  # rel_x, rel_y (0.0 to 1.0)
    logo_scale_changed = pyqtSignal(float)                # scale 0.02 to 0.95
    video_wm_scale_changed = pyqtSignal(float)            # scale 0.02 to 0.95
    logo_rect_changed = pyqtSignal(float, float, float, float)      # x, y, w, h
    video_wm_rect_changed = pyqtSignal(float, float, float, float)  # x, y, w, h
    target_selected = pyqtSignal(str)                     # "logo" or "video_wm"
    logo_double_clicked = pyqtSignal()
    video_wm_double_clicked = pyqtSignal()

    # Hit test constants for 8-point handle manipulation & free resizing (តូច ធំ វែង ខ្លី)
    HIT_NONE = 0
    HIT_MOVE = 1
    HIT_TL = 2
    HIT_TR = 3
    HIT_BL = 4
    HIT_BR = 5
    HIT_TOP = 6
    HIT_BOTTOM = 7
    HIT_LEFT = 8
    HIT_RIGHT = 9

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 160)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)

        self.background_pixmap: Optional[QPixmap] = None

        # 1. Image Logo state (Box 1)
        self.logo_pixmap: Optional[QPixmap] = None
        self.logo_x: float = 0.82
        self.logo_y: float = 0.05
        self.logo_w: float = 0.16
        self.logo_h: float = 0.12
        self.logo_scale: float = 0.16
        self.logo_opacity: float = 0.85
        self.logo_enabled: bool = False
        self.logo_rect: QRectF = QRectF()

        # 2. Video Watermark state (Box 2)
        self.video_wm_pixmap: Optional[QPixmap] = None
        self.video_wm_x: float = 0.05
        self.video_wm_y: float = 0.05
        self.video_wm_w: float = 0.20
        self.video_wm_h: float = 0.15
        self.video_wm_scale: float = 0.20
        self.video_wm_opacity: float = 0.85
        self.video_wm_enabled: bool = False
        self.video_wm_rect: QRectF = QRectF()

        # Selection & Dragging state
        self.active_target: str = "video_wm"  # default to video_wm
        self.active_hit: int = self.HIT_NONE
        self.drag_start_pos: QPointF = QPointF()
        self.initial_x: float = 0.0
        self.initial_y: float = 0.0
        self.initial_w: float = 0.0
        self.initial_h: float = 0.0

    def set_background_image(self, img_or_video_path: Optional[str]):
        if img_or_video_path and os.path.isfile(img_or_video_path):
            qimg = QImage(img_or_video_path)
            if not qimg.isNull():
                self.background_pixmap = QPixmap.fromImage(qimg)
            else:
                # Video file: extract preview snapshot
                import tempfile
                tmp_dir = os.path.join(tempfile.gettempdir(), "KhmerAIDubbingStudio_previews")
                try:
                    os.makedirs(tmp_dir, exist_ok=True)
                except Exception:
                    pass
                tmp_frame = os.path.join(tmp_dir, f"bg_{abs(hash(img_or_video_path))}.jpg")
                extracted = ffmpeg_helper.extract_video_frame(img_or_video_path, timestamp_sec=0.5, output_jpg_path=tmp_frame)
                if extracted and os.path.isfile(extracted) and os.path.getsize(extracted) > 0:
                    loaded = QImage(extracted)
                    self.background_pixmap = QPixmap.fromImage(loaded) if not loaded.isNull() else QPixmap(extracted)
                else:
                    try:
                        import cv2
                        cap = cv2.VideoCapture(img_or_video_path)
                        cap.set(cv2.CAP_PROP_POS_MSEC, 500)
                        ret, frame = cap.read()
                        if not ret or frame is None or frame.size == 0:
                            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                            ret, frame = cap.read()
                        cap.release()
                        if ret and frame is not None and frame.size > 0:
                            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                            import numpy as np
                            if not rgb.flags['C_CONTIGUOUS']:
                                rgb = np.ascontiguousarray(rgb)
                            h, w, ch = rgb.shape
                            loaded = QImage(bytes(rgb.data), w, h, ch * w, QImage.Format.Format_RGB888)
                            self.background_pixmap = QPixmap.fromImage(loaded)
                        else:
                            self.background_pixmap = None
                    except Exception:
                        self.background_pixmap = None
        else:
            self.background_pixmap = None
        self.update()

    def set_logo_image(self, logo_path: Optional[str]):
        if logo_path and os.path.isfile(logo_path):
            qimg = QImage(logo_path)
            self.logo_pixmap = QPixmap.fromImage(qimg) if not qimg.isNull() else QPixmap(logo_path)
        else:
            self.logo_pixmap = None
        self.update()

    def set_video_watermark_file(self, video_wm_path: Optional[str]):
        if video_wm_path and os.path.isfile(video_wm_path):
            # 1. If it's directly an image (PNG, JPG, GIF, WEBP)
            qimg = QImage(video_wm_path)
            if not qimg.isNull():
                self.video_wm_pixmap = QPixmap.fromImage(qimg)
                self.update()
                return

            # 2. Extract frame using ffmpeg_helper with fallback
            import tempfile
            tmp_dir = os.path.join(tempfile.gettempdir(), "KhmerAIDubbingStudio_previews")
            try:
                os.makedirs(tmp_dir, exist_ok=True)
            except Exception:
                pass
            tmp_frame = os.path.join(tmp_dir, f"vwm_{abs(hash(video_wm_path))}.jpg")
            extracted = ffmpeg_helper.extract_video_frame(video_wm_path, timestamp_sec=0.0, output_jpg_path=tmp_frame)
            if extracted and os.path.isfile(extracted) and os.path.getsize(extracted) > 0:
                loaded = QImage(extracted)
                if not loaded.isNull():
                    self.video_wm_pixmap = QPixmap.fromImage(loaded)
                else:
                    self.video_wm_pixmap = QPixmap(extracted)
            else:
                # 3. Direct OpenCV fallback in memory
                try:
                    import cv2
                    cap = cv2.VideoCapture(video_wm_path)
                    ret, frame = cap.read()
                    cap.release()
                    if ret and frame is not None and frame.size > 0:
                        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        import numpy as np
                        if not rgb.flags['C_CONTIGUOUS']:
                            rgb = np.ascontiguousarray(rgb)
                        h, w, ch = rgb.shape
                        loaded = QImage(bytes(rgb.data), w, h, ch * w, QImage.Format.Format_RGB888)
                        self.video_wm_pixmap = QPixmap.fromImage(loaded)
                    else:
                        self.video_wm_pixmap = None
                except Exception:
                    self.video_wm_pixmap = None
        else:
            self.video_wm_pixmap = None
        self.update()

    def set_logo_enabled(self, enabled: bool):
        self.logo_enabled = enabled
        self.update()

    def set_video_wm_enabled(self, enabled: bool):
        self.video_wm_enabled = enabled
        self.update()

    def set_active_target(self, target: str):
        if target in ("logo", "video_wm") and self.active_target != target:
            self.active_target = target
            self.update()

    def set_logo_opacity(self, opacity: float):
        self.logo_opacity = max(0.05, min(1.0, float(opacity)))
        self.update()

    def set_logo_scale(self, scale: float):
        self.logo_scale = max(0.02, min(1.00, float(scale)))
        self.logo_w = self.logo_scale
        self.update()

    def set_logo_position(self, rx: float, ry: float):
        self.logo_x = max(0.0, min(1.00, float(rx)))
        self.logo_y = max(0.0, min(1.00, float(ry)))
        self.update()

    def set_logo_dimensions(self, rw: float, rh: float):
        self.logo_w = max(0.02, min(1.00, float(rw)))
        self.logo_h = max(0.02, min(1.00, float(rh)))
        self.logo_scale = self.logo_w
        self.update()

    def set_video_wm_opacity(self, opacity: float):
        self.video_wm_opacity = max(0.05, min(1.0, float(opacity)))
        self.update()

    def set_video_wm_scale(self, scale: float):
        self.video_wm_scale = max(0.02, min(1.00, float(scale)))
        self.video_wm_w = self.video_wm_scale
        self.update()

    def set_video_wm_position(self, rx: float, ry: float):
        self.video_wm_x = max(0.0, min(1.00, float(rx)))
        self.video_wm_y = max(0.0, min(1.00, float(ry)))
        self.update()

    def set_video_wm_dimensions(self, rw: float, rh: float):
        self.video_wm_w = max(0.02, min(1.00, float(rw)))
        self.video_wm_h = max(0.02, min(1.00, float(rh)))
        self.video_wm_scale = self.video_wm_w
        self.update()

    def _get_frame_rect(self) -> QRectF:
        w = self.width()
        h = self.height()
        target_aspect = 16.0 / 9.0
        if self.background_pixmap and not self.background_pixmap.isNull():
            target_aspect = max(0.2, self.background_pixmap.width() / max(1.0, self.background_pixmap.height()))

        current_aspect = w / max(1.0, h)
        if current_aspect > target_aspect:
            frame_h = h - 28
            frame_w = frame_h * target_aspect
        else:
            frame_w = w - 28
            frame_h = frame_w / target_aspect

        frame_x = (w - frame_w) / 2.0
        frame_y = (h - frame_h) / 2.0
        return QRectF(frame_x, frame_y, frame_w, frame_h)

    def _calc_item_rect(self, frame_rect: QRectF, pixmap: Optional[QPixmap], rel_x: float, rel_y: float, rel_w: float, rel_h: float, fallback_scale: float) -> QRectF:
        eff_w = max(0.02, min(1.0, rel_w if rel_w > 0.01 else fallback_scale))
        lw = frame_rect.width() * eff_w
        if rel_h > 0.01:
            lh = frame_rect.height() * max(0.02, min(1.0, rel_h))
        else:
            if pixmap and not pixmap.isNull():
                lh = lw * (pixmap.height() / max(1.0, pixmap.width()))
            else:
                lh = lw * 0.65

        max_x = max(0.0, frame_rect.width() - lw)
        max_y = max(0.0, frame_rect.height() - lh)
        offset_x = max(0.0, min(max_x, frame_rect.width() * max(0.0, min(1.0, rel_x))))
        offset_y = max(0.0, min(max_y, frame_rect.height() * max(0.0, min(1.0, rel_y))))

        lx = frame_rect.x() + offset_x
        ly = frame_rect.y() + offset_y
        return QRectF(lx, ly, lw, lh)

    def _get_hit(self, pos: QPointF, rect: QRectF) -> int:
        if not rect.isValid() or rect.width() <= 0 or rect.height() <= 0:
            return self.HIT_NONE

        tol = 10.0  # tolerance in pixels for handles and edges

        # 1. Check Corners first (highest priority for diagonal resizing)
        if (pos - rect.topLeft()).manhattanLength() <= tol * 1.6:
            return self.HIT_TL
        if (pos - rect.topRight()).manhattanLength() <= tol * 1.6:
            return self.HIT_TR
        if (pos - rect.bottomLeft()).manhattanLength() <= tol * 1.6:
            return self.HIT_BL
        if (pos - rect.bottomRight()).manhattanLength() <= tol * 1.6:
            return self.HIT_BR

        # 2. Check Edges (for independent width & height: វែង ខ្លី តូច ធំ)
        if abs(pos.y() - rect.top()) <= tol and (rect.left() - tol <= pos.x() <= rect.right() + tol):
            return self.HIT_TOP
        if abs(pos.y() - rect.bottom()) <= tol and (rect.left() - tol <= pos.x() <= rect.right() + tol):
            return self.HIT_BOTTOM
        if abs(pos.x() - rect.left()) <= tol and (rect.top() - tol <= pos.y() <= rect.bottom() + tol):
            return self.HIT_LEFT
        if abs(pos.x() - rect.right()) <= tol and (rect.top() - tol <= pos.y() <= rect.bottom() + tol):
            return self.HIT_RIGHT

        # 3. Check Inside Box (for moving)
        if rect.contains(pos):
            return self.HIT_MOVE

        return self.HIT_NONE

    def _cursor_for_hit(self, hit: int) -> Qt.CursorShape:
        if hit in (self.HIT_TL, self.HIT_BR):
            return Qt.CursorShape.SizeFDiagCursor
        elif hit in (self.HIT_TR, self.HIT_BL):
            return Qt.CursorShape.SizeBDiagCursor
        elif hit in (self.HIT_TOP, self.HIT_BOTTOM):
            return Qt.CursorShape.SizeVerCursor
        elif hit in (self.HIT_LEFT, self.HIT_RIGHT):
            return Qt.CursorShape.SizeHorCursor
        elif hit == self.HIT_MOVE:
            return Qt.CursorShape.SizeAllCursor
        return Qt.CursorShape.ArrowCursor

    def _draw_handles(self, painter: QPainter, rect: QRectF, color: QColor):
        # 1. Corner Handles (8x8 white squares with colored border)
        handle_size = 8.0
        painter.setPen(QPen(color, 1.6))
        painter.setBrush(QBrush(QColor("#FFFFFF")))
        for pt in [rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()]:
            h_rect = QRectF(pt.x() - handle_size / 2, pt.y() - handle_size / 2, handle_size, handle_size)
            painter.drawRect(h_rect)

        # 2. Edge Midpoint Pill Handles (for independent width/height stretching: តូច ធំ វែង ខ្លី)
        painter.setBrush(QBrush(color))
        painter.setPen(QPen(QColor("#FFFFFF"), 1.0))
        # Top and Bottom midpoint handles (horizontal pills)
        top_mid = QPointF(rect.center().x(), rect.top())
        bot_mid = QPointF(rect.center().x(), rect.bottom())
        painter.drawRoundedRect(QRectF(top_mid.x() - 10, top_mid.y() - 3.5, 20, 7), 2.5, 2.5)
        painter.drawRoundedRect(QRectF(bot_mid.x() - 10, bot_mid.y() - 3.5, 20, 7), 2.5, 2.5)
        # Left and Right midpoint handles (vertical pills)
        left_mid = QPointF(rect.left(), rect.center().y())
        right_mid = QPointF(rect.right(), rect.center().y())
        painter.drawRoundedRect(QRectF(left_mid.x() - 3.5, left_mid.y() - 10, 7, 20), 2.5, 2.5)
        painter.drawRoundedRect(QRectF(right_mid.x() - 3.5, right_mid.y() - 10, 7, 20), 2.5, 2.5)

    def _draw_box_badge(self, painter: QPainter, rect: QRectF, text: str, bg_color: QColor, is_active: bool):
        badge_h = 22
        badge_w = 175 if "Video" in text else 155
        bx = max(self._get_frame_rect().x(), min(self._get_frame_rect().right() - badge_w, rect.x()))
        by = rect.y() - badge_h - 4
        if by < self._get_frame_rect().y():
            by = rect.y() + 4

        badge_rect = QRectF(bx, by, badge_w, badge_h)
        painter.setPen(Qt.PenStyle.NoPen)
        color_fill = QColor(bg_color)
        color_fill.setAlpha(245 if is_active else 175)
        painter.setBrush(QBrush(color_fill))
        painter.drawRoundedRect(badge_rect, 4.0, 4.0)

        painter.setPen(QColor("#FFFFFF"))
        font = painter.font()
        font.setPointSize(9)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, text)

    def paintEvent(self, event):
        try:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

            frame_rect = self._get_frame_rect()
            self.logo_rect = self._calc_item_rect(frame_rect, self.logo_pixmap, self.logo_x, self.logo_y, self.logo_w, self.logo_h, self.logo_scale)
            self.video_wm_rect = self._calc_item_rect(frame_rect, self.video_wm_pixmap, self.video_wm_x, self.video_wm_y, self.video_wm_w, self.video_wm_h, self.video_wm_scale)

            # Fallback height initialization only if unset
            if frame_rect.height() > 0:
                if self.logo_h <= 0.01:
                    self.logo_h = self.logo_rect.height() / frame_rect.height()
                if self.video_wm_h <= 0.01:
                    self.video_wm_h = self.video_wm_rect.height() / frame_rect.height()

            # 1. Dark widget background
            painter.fillRect(self.rect(), QColor("#090D16"))

            # 2. Draw Video Frame or Canvas background
            if self.background_pixmap and not self.background_pixmap.isNull():
                painter.drawPixmap(frame_rect.toRect(), self.background_pixmap)
            else:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#131B2E"))
                painter.drawRoundedRect(frame_rect, 8.0, 8.0)

                painter.setPen(QPen(QColor("#38BDF8"), 1, Qt.PenStyle.DashLine))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(frame_rect.adjusted(2, 2, -2, -2), 6.0, 6.0)

                painter.setPen(QColor("#94A3B8"))
                font = painter.font()
                font.setPointSize(11)
                font.setBold(True)
                painter.setFont(font)
                painter.drawText(frame_rect, Qt.AlignmentFlag.AlignCenter,
                                 "🎬 ផ្ទាំងបង្ហាញវីដេអូ Preview រួមគ្នា\n\n🟢 ប្រអប់ជ្រើសរើសទី ១៖ Logo រូបភាព\n🌸 ប្រអប់ជ្រើសរើសទី ២៖ Video Watermark\n(អាចចុច និង អូសជ្រុង/គែមទាំង ៨ ដើម្បីពង្រីក-បង្រួម តូច ធំ វែង ខ្លី)")

            # Outer Frame Border
            painter.setPen(QPen(QColor("#334155"), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(frame_rect, 4.0, 4.0)

            # 3. Top Floating Instruction Helper Banner
            hint_text = "💡 ចុចអូសកណ្តាលដើម្បីរុញ | អូសជ្រុង ឬគែមទាំង ៨ ដើម្បីសារ៉េ តូច ធំ វែង ខ្លី តាមចិត្ត"
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(15, 23, 42, 190))
            hint_w = min(560.0, max(220.0, frame_rect.width() - 16.0))
            hint_rect = QRectF(frame_rect.x() + 8, frame_rect.y() + 8, hint_w, 24.0)
            painter.drawRoundedRect(hint_rect, 4.0, 4.0)
            painter.setPen(QColor("#38BDF8"))
            hf = painter.font()
            hf.setPointSize(9)
            hf.setBold(True)
            painter.setFont(hf)
            painter.drawText(hint_rect, Qt.AlignmentFlag.AlignCenter, hint_text)

            # ======================================================================
            # DRAW SELECTION BOX 2: VIDEO WATERMARK (Pink / Fuchsia Theme)
            # ======================================================================
            if self.video_wm_enabled:
                vwm_active = (self.active_target == "video_wm")
                if self.video_wm_pixmap and not self.video_wm_pixmap.isNull():
                    painter.setOpacity(self.video_wm_opacity)
                    painter.drawPixmap(self.video_wm_rect.toRect(), self.video_wm_pixmap)
                    painter.setOpacity(1.0)
                else:
                    # Placeholder box
                    fill_col = QColor(236, 72, 153, 45 if vwm_active else 25)
                    painter.fillRect(self.video_wm_rect, fill_col)
                    painter.setPen(QColor("#F472B6"))
                    ph_font = painter.font()
                    ph_font.setPointSize(9)
                    ph_font.setBold(True)
                    painter.setFont(ph_font)
                    painter.drawText(self.video_wm_rect, Qt.AlignmentFlag.AlignCenter, "🎥 Video Watermark\n(អូសជ្រុង/គែម)")

                # Video Watermark Bounding Box
                vwm_pen = QPen(QColor("#EC4899"), 2.5 if vwm_active else 1.5, Qt.PenStyle.SolidLine if vwm_active else Qt.PenStyle.DashLine)
                painter.setPen(vwm_pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(self.video_wm_rect)
                if vwm_active:
                    self._draw_handles(painter, self.video_wm_rect, QColor("#EC4899"))
                badge_vwm = f"🎥 Video [{int(self.video_wm_w*100)}% × {int(self.video_wm_h*100)}%]"
                self._draw_box_badge(painter, self.video_wm_rect, badge_vwm, QColor("#DB2777"), vwm_active)

            # ======================================================================
            # DRAW SELECTION BOX 1: IMAGE LOGO (Emerald / Cyan Theme)
            # ======================================================================
            if self.logo_enabled:
                logo_active = (self.active_target == "logo")
                if self.logo_pixmap and not self.logo_pixmap.isNull():
                    painter.setOpacity(self.logo_opacity)
                    painter.drawPixmap(self.logo_rect.toRect(), self.logo_pixmap)
                    painter.setOpacity(1.0)
                else:
                    # Placeholder box
                    fill_col = QColor(16, 185, 129, 45 if logo_active else 25)
                    painter.fillRect(self.logo_rect, fill_col)
                    painter.setPen(QColor("#34D399"))
                    ph_font = painter.font()
                    ph_font.setPointSize(9)
                    ph_font.setBold(True)
                    painter.setFont(ph_font)
                    painter.drawText(self.logo_rect, Qt.AlignmentFlag.AlignCenter, "🖼️ Image Logo\n(អូសជ្រុង/គែម)")

                # Image Logo Bounding Box
                logo_pen = QPen(QColor("#10B981"), 2.5 if logo_active else 1.5, Qt.PenStyle.SolidLine if logo_active else Qt.PenStyle.DashLine)
                painter.setPen(logo_pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(self.logo_rect)
                if logo_active:
                    self._draw_handles(painter, self.logo_rect, QColor("#10B981"))
                badge_logo = f"🖼️ Logo [{int(self.logo_w*100)}% × {int(self.logo_h*100)}%]"
                self._draw_box_badge(painter, self.logo_rect, badge_logo, QColor("#059669"), logo_active)
        except Exception:
            pass

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()

            # 1. Check if active target's handles or body were clicked
            hit_active = self.HIT_NONE
            if self.active_target == "video_wm" and self.video_wm_enabled:
                hit_active = self._get_hit(pos, self.video_wm_rect)
            elif self.active_target == "logo" and self.logo_enabled:
                hit_active = self._get_hit(pos, self.logo_rect)

            if hit_active != self.HIT_NONE:
                self.active_hit = hit_active
            else:
                # 2. Check if clicked on the other target
                if self.active_target == "video_wm" and self.logo_enabled:
                    hit_other = self._get_hit(pos, self.logo_rect)
                    if hit_other != self.HIT_NONE:
                        self.active_target = "logo"
                        self.active_hit = hit_other
                        self.target_selected.emit("logo")
                    else:
                        self.active_hit = self.HIT_NONE
                elif self.active_target == "logo" and self.video_wm_enabled:
                    hit_other = self._get_hit(pos, self.video_wm_rect)
                    if hit_other != self.HIT_NONE:
                        self.active_target = "video_wm"
                        self.active_hit = hit_other
                        self.target_selected.emit("video_wm")
                    else:
                        self.active_hit = self.HIT_NONE
                else:
                    self.active_hit = self.HIT_NONE

            if self.active_hit != self.HIT_NONE:
                self.drag_start_pos = pos
                if self.active_target == "video_wm":
                    self.initial_x = self.video_wm_x
                    self.initial_y = self.video_wm_y
                    self.initial_w = self.video_wm_w
                    self.initial_h = self.video_wm_h
                else:
                    self.initial_x = self.logo_x
                    self.initial_y = self.logo_y
                    self.initial_w = self.logo_w
                    self.initial_h = self.logo_h

                self.setCursor(self._cursor_for_hit(self.active_hit))
                self.update()

    def mouseMoveEvent(self, event):
        pos = event.position()
        frame_rect = self._get_frame_rect()

        if (event.buttons() & Qt.MouseButton.LeftButton) and self.active_hit != self.HIT_NONE:
            fw = max(1.0, frame_rect.width())
            fh = max(1.0, frame_rect.height())
            dx = (pos.x() - self.drag_start_pos.x()) / fw
            dy = (pos.y() - self.drag_start_pos.y()) / fh

            new_x = self.initial_x
            new_y = self.initial_y
            new_w = self.initial_w
            new_h = self.initial_h

            if self.active_hit == self.HIT_MOVE:
                new_x = max(0.0, min(1.0 - self.initial_w, self.initial_x + dx))
                new_y = max(0.0, min(1.0 - self.initial_h, self.initial_y + dy))

            elif self.active_hit == self.HIT_BOTTOM:
                # Resize height downwards (វែង / ខ្លី)
                new_h = max(0.02, min(1.0 - self.initial_y, self.initial_h + dy))

            elif self.active_hit == self.HIT_TOP:
                # Resize height upwards
                new_y = max(0.0, min(self.initial_y + self.initial_h - 0.02, self.initial_y + dy))
                new_h = (self.initial_y + self.initial_h) - new_y

            elif self.active_hit == self.HIT_RIGHT:
                # Resize width to right (តូច / ធំ)
                new_w = max(0.02, min(1.0 - self.initial_x, self.initial_w + dx))

            elif self.active_hit == self.HIT_LEFT:
                # Resize width to left
                new_x = max(0.0, min(self.initial_x + self.initial_w - 0.02, self.initial_x + dx))
                new_w = (self.initial_x + self.initial_w) - new_x

            elif self.active_hit == self.HIT_BR:
                # Corner Bottom-Right: both width and height
                new_w = max(0.02, min(1.0 - self.initial_x, self.initial_w + dx))
                new_h = max(0.02, min(1.0 - self.initial_y, self.initial_h + dy))

            elif self.active_hit == self.HIT_BL:
                # Corner Bottom-Left: width from left, height from bottom
                new_x = max(0.0, min(self.initial_x + self.initial_w - 0.02, self.initial_x + dx))
                new_w = (self.initial_x + self.initial_w) - new_x
                new_h = max(0.02, min(1.0 - self.initial_y, self.initial_h + dy))

            elif self.active_hit == self.HIT_TR:
                # Corner Top-Right: width from right, height from top
                new_w = max(0.02, min(1.0 - self.initial_x, self.initial_w + dx))
                new_y = max(0.0, min(self.initial_y + self.initial_h - 0.02, self.initial_y + dy))
                new_h = (self.initial_y + self.initial_h) - new_y

            elif self.active_hit == self.HIT_TL:
                # Corner Top-Left: width from left, height from top
                new_x = max(0.0, min(self.initial_x + self.initial_w - 0.02, self.initial_x + dx))
                new_w = (self.initial_x + self.initial_w) - new_x
                new_y = max(0.0, min(self.initial_y + self.initial_h - 0.02, self.initial_y + dy))
                new_h = (self.initial_y + self.initial_h) - new_y

            if self.active_target == "video_wm":
                self.video_wm_x = new_x
                self.video_wm_y = new_y
                self.video_wm_w = new_w
                self.video_wm_h = new_h
                self.video_wm_scale = new_w
                self.video_wm_rect_changed.emit(new_x, new_y, new_w, new_h)
                self.video_wm_position_changed.emit(new_x, new_y)
                self.video_wm_scale_changed.emit(new_w)
            else:
                self.logo_x = new_x
                self.logo_y = new_y
                self.logo_w = new_w
                self.logo_h = new_h
                self.logo_scale = new_w
                self.logo_rect_changed.emit(new_x, new_y, new_w, new_h)
                self.logo_position_changed.emit(new_x, new_y)
                self.logo_scale_changed.emit(new_w)

            self.update()
        else:
            # Hover cursor update
            hit = self.HIT_NONE
            if self.active_target == "video_wm" and self.video_wm_enabled:
                hit = self._get_hit(pos, self.video_wm_rect)
            elif self.active_target == "logo" and self.logo_enabled:
                hit = self._get_hit(pos, self.logo_rect)

            if hit == self.HIT_NONE:
                if self.active_target != "logo" and self.logo_enabled:
                    hit = self._get_hit(pos, self.logo_rect)
                elif self.active_target != "video_wm" and self.video_wm_enabled:
                    hit = self._get_hit(pos, self.video_wm_rect)

            self.setCursor(self._cursor_for_hit(hit))

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.active_hit = self.HIT_NONE
            pos = event.position()
            hit = self.HIT_NONE
            if self.active_target == "video_wm" and self.video_wm_enabled:
                hit = self._get_hit(pos, self.video_wm_rect)
            elif self.active_target == "logo" and self.logo_enabled:
                hit = self._get_hit(pos, self.logo_rect)
            self.setCursor(self._cursor_for_hit(hit))
            self.update()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            if self.logo_enabled and self.logo_rect.contains(pos):
                self.active_target = "logo"
                self.target_selected.emit("logo")
                self.logo_double_clicked.emit()
            elif self.video_wm_enabled and self.video_wm_rect.contains(pos):
                self.active_target = "video_wm"
                self.target_selected.emit("video_wm")
                self.video_wm_double_clicked.emit()

    def wheelEvent(self, event):
        pos = event.position()
        delta = event.angleDelta().y()
        change = 0.02 if delta > 0 else -0.02

        target = self.active_target
        if self.logo_enabled and self.logo_rect.contains(pos):
            target = "logo"
        elif self.video_wm_enabled and self.video_wm_rect.contains(pos):
            target = "video_wm"

        if target == "logo" and self.logo_enabled:
            aspect = self.logo_w / max(0.01, self.logo_h)
            new_w = max(0.02, min(1.00, self.logo_w + change))
            new_h = max(0.02, min(1.00, new_w / max(0.1, aspect)))
            self.logo_w = new_w
            self.logo_h = new_h
            self.logo_scale = new_w
            self.logo_rect_changed.emit(self.logo_x, self.logo_y, self.logo_w, self.logo_h)
            self.logo_scale_changed.emit(self.logo_scale)
            self.update()
            event.accept()
        elif target == "video_wm" and self.video_wm_enabled:
            aspect = self.video_wm_w / max(0.01, self.video_wm_h)
            new_w = max(0.02, min(1.00, self.video_wm_w + change))
            new_h = max(0.02, min(1.00, new_w / max(0.1, aspect)))
            self.video_wm_w = new_w
            self.video_wm_h = new_h
            self.video_wm_scale = new_w
            self.video_wm_rect_changed.emit(self.video_wm_x, self.video_wm_y, self.video_wm_w, self.video_wm_h)
            self.video_wm_scale_changed.emit(self.video_wm_scale)
            self.update()
            event.accept()
        else:
            super().wheelEvent(event)


# ==============================================================================
# Dual Watermark Settings Dialog (Image Logo + Video Watermark)
# ==============================================================================
class LogoSettingsDialog(QDialog):
    def __init__(self, parent=None, current_video_path=None):
        super().__init__(parent)
        self.setWindowTitle("🎨 កំណត់ទីតាំង Logo & Video Watermark លើផ្ទាំង Preview តែមួយ")
        self.resize(960, 780)
        self.setModal(True)
        self.current_video_path = current_video_path

        cfg = load_config()
        # 1. Image Logo config
        self.logo_enabled = cfg.get("logo_enabled", False)
        self.logo_path = cfg.get("logo_path", "")
        self.logo_x = float(cfg.get("logo_x", 0.82))
        self.logo_y = float(cfg.get("logo_y", 0.05))
        self.logo_scale = float(cfg.get("logo_scale", 0.16))
        self.logo_opacity = float(cfg.get("logo_opacity", 0.85))
        self.logo_w = float(cfg.get("logo_w", self.logo_scale))
        self.logo_h = float(cfg.get("logo_h", 0.12))

        # 2. Video Watermark config
        self.video_wm_enabled = cfg.get("video_wm_enabled", False)
        self.video_wm_path = cfg.get("video_wm_path", "")
        self.video_wm_x = float(cfg.get("video_wm_x", 0.0))
        self.video_wm_y = float(cfg.get("video_wm_y", 0.0))
        self.video_wm_scale = float(cfg.get("video_wm_scale", 0.50))
        self.video_wm_opacity = float(cfg.get("video_wm_opacity", 1.0))
        self.video_wm_loop = cfg.get("video_wm_loop", True)
        self.video_wm_w = float(cfg.get("video_wm_w", self.video_wm_scale if self.video_wm_scale > 0.01 else 0.50))
        self.video_wm_h = float(cfg.get("video_wm_h", 1.0))

        self.init_ui()
        self.load_initial_data()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(14, 12, 14, 12)
        main_layout.setSpacing(8)

        # Header bar
        header_frame = QFrame()
        header_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1E293B, stop:1 #0F172A);
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 4px;
            }
        """)
        h_layout = QHBoxLayout(header_frame)
        h_layout.setContentsMargins(10, 6, 10, 6)

        title_lbl = QLabel("🎨 ប្រអប់ជ្រើសរើស Logo រូបភាព និង Video Watermark (ដាក់បានទាំងពីរ)")
        title_lbl.setStyleSheet("font-size: 13px; font-weight: bold; color: #38BDF8;")

        guide_label = QLabel("💡 អូស mouse លើជ្រុង ឬគែមទាំង ៨ ដើម្បីសារ៉េ តូច ធំ វែង ខ្លី | អូសកណ្តាលដើម្បីរុញទីតាំង")
        guide_label.setStyleSheet("color: #94A3B8; font-size: 11px;")

        h_layout.addWidget(title_lbl)
        h_layout.addStretch()
        h_layout.addWidget(guide_label)
        main_layout.addWidget(header_frame)

        # Video File Selection Row
        video_frame = QFrame()
        video_frame.setStyleSheet("background: rgba(15, 23, 42, 0.6); border: 1px solid #1E293B; border-radius: 6px;")
        v_layout = QHBoxLayout(video_frame)
        v_layout.setContentsMargins(8, 4, 8, 4)
        v_layout.setSpacing(8)

        v_label = QLabel("🎬 វីដេអូ Preview:")
        v_label.setStyleSheet("font-size: 11px; font-weight: bold; color: #F59E0B;")
        self.video_path_input = QLineEdit()
        self.video_path_input.setPlaceholderText("ជ្រើសរើសវីដេអូ MP4, MKV, MOV... ដើម្បីបង្ហាញគំរូក្នុងផ្ទាំង Preview ខាងក្រោម")
        self.video_path_input.setText(self.current_video_path or "")
        self.video_path_input.setStyleSheet("padding: 4px; border: 1px solid #475569; border-radius: 4px; font-size: 11px; background: #0F172A; color: white;")
        self.video_path_input.textChanged.connect(self._on_video_path_changed)

        self.browse_video_btn = QPushButton("🎬 ជ្រើសរើសវីដេអូ")
        self.browse_video_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_video_btn.setStyleSheet("""
            QPushButton {
                background: #D97706; color: white; font-weight: bold;
                padding: 4px 12px; border-radius: 4px; border: none; font-size: 11px;
            }
            QPushButton:hover { background: #B45309; }
        """)
        self.browse_video_btn.clicked.connect(self._browse_video)

        v_layout.addWidget(v_label)
        v_layout.addWidget(self.video_path_input, 1)
        v_layout.addWidget(self.browse_video_btn)
        main_layout.addWidget(video_frame)

        # ======================================================================
        # TWO SEPARATE SELECTION BOXES (SIDE-BY-SIDE CARDS)
        # ======================================================================
        two_boxes_layout = QHBoxLayout()
        two_boxes_layout.setSpacing(10)

        # ----------------------------------------------------------------------
        # BOX 1: IMAGE LOGO CARD (Green / Emerald)
        # ----------------------------------------------------------------------
        self.box1 = QFrame()
        self.box1.setObjectName("box1")
        b1_layout = QVBoxLayout(self.box1)
        b1_layout.setContentsMargins(8, 6, 8, 6)
        b1_layout.setSpacing(5)

        b1_head = QHBoxLayout()
        self.logo_enable_check = QCheckBox("🖼️ ប្រអប់ទី ១៖ Logo រូបភាព (Image)")
        self.logo_enable_check.setChecked(self.logo_enabled)
        self.logo_enable_check.setStyleSheet("font-size: 12px; font-weight: bold; color: #10B981;")
        self.logo_enable_check.toggled.connect(self._on_logo_enable_toggled)

        self.b1_active_badge = QLabel("● កំពុងជ្រើស")
        self.b1_active_badge.setStyleSheet("color: #10B981; font-weight: bold; font-size: 10px;")

        self.logo_coord_label = QLabel(f"📍 X:{int(self.logo_x*100)}% Y:{int(self.logo_y*100)}%")
        self.logo_coord_label.setStyleSheet("color: #94A3B8; font-size: 10px; font-family: monospace;")

        b1_head.addWidget(self.logo_enable_check)
        b1_head.addStretch()
        b1_head.addWidget(self.b1_active_badge)
        b1_head.addSpacing(4)
        b1_head.addWidget(self.logo_coord_label)
        b1_layout.addLayout(b1_head)

        # Box 1 file input
        b1_file = QHBoxLayout()
        self.logo_path_input = QLineEdit()
        self.logo_path_input.setPlaceholderText("ជ្រើសរើស file រូបភាព (PNG, JPG, WEBP)...")
        self.logo_path_input.setText(self.logo_path)
        self.logo_path_input.setStyleSheet("padding: 3px 6px; border: 1px solid #475569; border-radius: 4px; font-size: 11px; background: #0F172A; color: white;")
        self.logo_path_input.textChanged.connect(self._on_logo_path_changed)

        self.browse_logo_btn = QPushButton("📁 រើស Logo")
        self.browse_logo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_logo_btn.setStyleSheet("""
            QPushButton {
                background: #10B981; color: white; font-weight: bold;
                padding: 4px 10px; border-radius: 4px; font-size: 11px; border: none;
            }
            QPushButton:hover { background: #059669; }
        """)
        self.browse_logo_btn.clicked.connect(self._browse_image_logo)

        self.clear_logo_btn = QPushButton("✕ លុប")
        self.clear_logo_btn.setToolTip("លុបរូបភាព Logo ចេញ និងបិទវា")
        self.clear_logo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_logo_btn.setStyleSheet("""
            QPushButton {
                background: #7F1D1D; color: #FCA5A5; font-weight: bold;
                padding: 4px 8px; border-radius: 4px; font-size: 11px; border: 1px solid #EF4444;
            }
            QPushButton:hover { background: #DC2626; color: white; }
        """)
        self.clear_logo_btn.clicked.connect(self._clear_image_logo)

        b1_file.addWidget(self.logo_path_input, 1)
        b1_file.addWidget(self.browse_logo_btn)
        b1_file.addWidget(self.clear_logo_btn)
        b1_layout.addLayout(b1_file)

        # Box 1 sliders (Opacity + Width/Height + Position X/Y)
        b1_sliders = QVBoxLayout()
        b1_sliders.setSpacing(4)

        b1_s_row1 = QHBoxLayout()
        op_lbl1 = QLabel("💧 ភាពដិត:")
        op_lbl1.setStyleSheet("font-size: 10px; color: #CBD5E1;")
        self.logo_op_slider = QSlider(Qt.Orientation.Horizontal)
        self.logo_op_slider.setRange(10, 100)
        self.logo_op_slider.setValue(int(self.logo_opacity * 100))
        self.logo_op_slider.valueChanged.connect(self._on_logo_op_changed)
        self.logo_op_val = QLabel(f"{int(self.logo_opacity * 100)}%")
        self.logo_op_val.setStyleSheet("font-size: 10px; font-weight: bold; color: #10B981;")
        b1_s_row1.addWidget(op_lbl1)
        b1_s_row1.addWidget(self.logo_op_slider, 1)
        b1_s_row1.addWidget(self.logo_op_val)
        b1_sliders.addLayout(b1_s_row1)

        b1_s_row2 = QHBoxLayout()
        w_lbl1 = QLabel("↔ ទទឹង:")
        w_lbl1.setStyleSheet("font-size: 10px; color: #CBD5E1;")
        self.logo_w_slider = QSlider(Qt.Orientation.Horizontal)
        self.logo_w_slider.setRange(2, 100)
        self.logo_w_slider.setValue(int(self.logo_w * 100))
        self.logo_w_slider.valueChanged.connect(self._on_logo_w_changed)
        self.logo_w_val = QLabel(f"{int(self.logo_w * 100)}%")
        self.logo_w_val.setStyleSheet("font-size: 10px; font-weight: bold; color: #34D399;")

        h_lbl1 = QLabel("↕ កម្ពស់:")
        h_lbl1.setStyleSheet("font-size: 10px; color: #CBD5E1;")
        self.logo_h_slider = QSlider(Qt.Orientation.Horizontal)
        self.logo_h_slider.setRange(2, 100)
        self.logo_h_slider.setValue(int(self.logo_h * 100))
        self.logo_h_slider.valueChanged.connect(self._on_logo_h_changed)
        self.logo_h_val = QLabel(f"{int(self.logo_h * 100)}%")
        self.logo_h_val.setStyleSheet("font-size: 10px; font-weight: bold; color: #38BDF8;")

        b1_s_row2.addWidget(w_lbl1)
        b1_s_row2.addWidget(self.logo_w_slider, 1)
        b1_s_row2.addWidget(self.logo_w_val)
        b1_s_row2.addSpacing(6)
        b1_s_row2.addWidget(h_lbl1)
        b1_s_row2.addWidget(self.logo_h_slider, 1)
        b1_s_row2.addWidget(self.logo_h_val)
        b1_sliders.addLayout(b1_s_row2)

        # Row 3: Position X & Y sliders for Logo
        b1_s_row3 = QHBoxLayout()
        x_lbl1 = QLabel("📍 X (ឆ្វេង/ស្តាំ):")
        x_lbl1.setStyleSheet("font-size: 10px; color: #CBD5E1;")
        self.logo_x_slider = QSlider(Qt.Orientation.Horizontal)
        self.logo_x_slider.setRange(0, 100)
        self.logo_x_slider.setValue(int(self.logo_x * 100))
        self.logo_x_slider.valueChanged.connect(self._on_logo_x_changed)
        self.logo_x_val = QLabel(f"{int(self.logo_x * 100)}%")
        self.logo_x_val.setStyleSheet("font-size: 10px; font-weight: bold; color: #FBBF24;")

        y_lbl1 = QLabel("📍 Y (លើ/ក្រោម):")
        y_lbl1.setStyleSheet("font-size: 10px; color: #CBD5E1;")
        self.logo_y_slider = QSlider(Qt.Orientation.Horizontal)
        self.logo_y_slider.setRange(0, 100)
        self.logo_y_slider.setValue(int(self.logo_y * 100))
        self.logo_y_slider.valueChanged.connect(self._on_logo_y_changed)
        self.logo_y_val = QLabel(f"{int(self.logo_y * 100)}%")
        self.logo_y_val.setStyleSheet("font-size: 10px; font-weight: bold; color: #FBBF24;")

        b1_s_row3.addWidget(x_lbl1)
        b1_s_row3.addWidget(self.logo_x_slider, 1)
        b1_s_row3.addWidget(self.logo_x_val)
        b1_s_row3.addSpacing(6)
        b1_s_row3.addWidget(y_lbl1)
        b1_s_row3.addWidget(self.logo_y_slider, 1)
        b1_s_row3.addWidget(self.logo_y_val)
        b1_sliders.addLayout(b1_s_row3)
        b1_layout.addLayout(b1_sliders)

        # Box 1 Quick Presets
        b1_preset_layout = QHBoxLayout()
        b1_preset_layout.setSpacing(4)
        b1_p_lbl = QLabel("គំរូ:")
        b1_p_lbl.setStyleSheet("font-size: 10px; color: #94A3B8;")
        b1_preset_layout.addWidget(b1_p_lbl)

        btn_style_b1 = """
            QPushButton {
                background: #1E293B; color: #34D399; font-size: 10px; font-weight: bold;
                padding: 2px 6px; border-radius: 4px; border: 1px solid #334155;
            }
            QPushButton:hover { background: #064E3B; color: white; border-color: #10B981; }
        """
        b1_btn_tr = QPushButton("↗️ ស្តាំលើ")
        b1_btn_tr.setStyleSheet(btn_style_b1)
        b1_btn_tr.setCursor(Qt.CursorShape.PointingHandCursor)
        b1_btn_tr.clicked.connect(self._set_logo_preset_top_right)
        b1_preset_layout.addWidget(b1_btn_tr)

        b1_btn_tl = QPushButton("↖️ ឆ្វេងលើ")
        b1_btn_tl.setStyleSheet(btn_style_b1)
        b1_btn_tl.setCursor(Qt.CursorShape.PointingHandCursor)
        b1_btn_tl.clicked.connect(self._set_logo_preset_top_left)
        b1_preset_layout.addWidget(b1_btn_tl)

        b1_btn_br = QPushButton("↘️ ស្តាំក្រោម")
        b1_btn_br.setStyleSheet(btn_style_b1)
        b1_btn_br.setCursor(Qt.CursorShape.PointingHandCursor)
        b1_btn_br.clicked.connect(self._set_logo_preset_bot_right)
        b1_preset_layout.addWidget(b1_btn_br)

        b1_btn_full = QPushButton("📺 ពេញ 100%")
        b1_btn_full.setStyleSheet(btn_style_b1)
        b1_btn_full.setCursor(Qt.CursorShape.PointingHandCursor)
        b1_btn_full.clicked.connect(self._set_logo_preset_full)
        b1_preset_layout.addWidget(b1_btn_full)

        b1_preset_layout.addStretch()
        b1_layout.addLayout(b1_preset_layout)
        self.b1_quick_btns = [b1_btn_tr, b1_btn_tl, b1_btn_br, b1_btn_full]

        # Box 1 Select button
        self.select_b1_btn = QPushButton("🎯 ជ្រើសរើសប្រអប់ Logo (ចុចដើម្បីសារ៉េលើ Preview)")
        self.select_b1_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.select_b1_btn.setStyleSheet("""
            QPushButton {
                background: #064E3B; color: #6EE7B7; border: 1px solid #10B981;
                border-radius: 4px; font-size: 10px; font-weight: bold; padding: 3px;
            }
            QPushButton:hover { background: #047857; color: white; }
        """)
        self.select_b1_btn.clicked.connect(lambda: self._select_target_from_ui("logo"))
        b1_layout.addWidget(self.select_b1_btn)

        two_boxes_layout.addWidget(self.box1, 1)

        # ----------------------------------------------------------------------
        # BOX 2: VIDEO WATERMARK CARD (Pink / Fuchsia)
        # ----------------------------------------------------------------------
        self.box2 = QFrame()
        self.box2.setObjectName("box2")
        b2_layout = QVBoxLayout(self.box2)
        b2_layout.setContentsMargins(8, 6, 8, 6)
        b2_layout.setSpacing(5)

        b2_head = QHBoxLayout()
        self.video_wm_enable_check = QCheckBox("🎥 ប្រអប់ទី ២៖ Video Watermark (វីដេអូ/GIF)")
        self.video_wm_enable_check.setChecked(self.video_wm_enabled)
        self.video_wm_enable_check.setStyleSheet("font-size: 12px; font-weight: bold; color: #F472B6;")
        self.video_wm_enable_check.toggled.connect(self._on_video_wm_enable_toggled)

        self.b2_active_badge = QLabel("○ ចុចជ្រើស")
        self.b2_active_badge.setStyleSheet("color: #64748B; font-size: 10px;")

        self.video_wm_coord_label = QLabel(f"📍 X:{int(self.video_wm_x*100)}% Y:{int(self.video_wm_y*100)}%")
        self.video_wm_coord_label.setStyleSheet("color: #94A3B8; font-size: 10px; font-family: monospace;")

        b2_head.addWidget(self.video_wm_enable_check)
        b2_head.addStretch()
        b2_head.addWidget(self.b2_active_badge)
        b2_head.addSpacing(4)
        b2_head.addWidget(self.video_wm_coord_label)
        b2_layout.addLayout(b2_head)

        # Box 2 file input
        b2_file = QHBoxLayout()
        self.video_wm_path_input = QLineEdit()
        self.video_wm_path_input.setPlaceholderText("ជ្រើសរើស file វីដេអូ ឬ GIF (MP4, MOV, WEBM, GIF)...")
        self.video_wm_path_input.setText(self.video_wm_path)
        self.video_wm_path_input.setStyleSheet("padding: 3px 6px; border: 1px solid #475569; border-radius: 4px; font-size: 11px; background: #0F172A; color: white;")
        self.video_wm_path_input.textChanged.connect(self._on_video_wm_path_changed)

        self.browse_video_wm_btn = QPushButton("📁 រើស Video")
        self.browse_video_wm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_video_wm_btn.setStyleSheet("""
            QPushButton {
                background: #DB2777; color: white; font-weight: bold;
                padding: 4px 10px; border-radius: 4px; font-size: 11px; border: none;
            }
            QPushButton:hover { background: #BE185D; }
        """)
        self.browse_video_wm_btn.clicked.connect(self._browse_video_watermark)

        self.clear_video_wm_btn = QPushButton("✕ លុប")
        self.clear_video_wm_btn.setToolTip("លុប Video Watermark ចេញ និងបិទវា")
        self.clear_video_wm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_video_wm_btn.setStyleSheet("""
            QPushButton {
                background: #7F1D1D; color: #FCA5A5; font-weight: bold;
                padding: 4px 8px; border-radius: 4px; font-size: 11px; border: 1px solid #EF4444;
            }
            QPushButton:hover { background: #DC2626; color: white; }
        """)
        self.clear_video_wm_btn.clicked.connect(self._clear_video_watermark)

        b2_file.addWidget(self.video_wm_path_input, 1)
        b2_file.addWidget(self.browse_video_wm_btn)
        b2_file.addWidget(self.clear_video_wm_btn)
        b2_layout.addLayout(b2_file)

        # Box 2 sliders (Opacity + Width/Height + Position X/Y)
        b2_sliders = QVBoxLayout()
        b2_sliders.setSpacing(4)

        b2_s_row1 = QHBoxLayout()
        op_lbl2 = QLabel("💧 ភាពដិត:")
        op_lbl2.setStyleSheet("font-size: 10px; color: #CBD5E1;")
        self.vwm_op_slider = QSlider(Qt.Orientation.Horizontal)
        self.vwm_op_slider.setRange(10, 100)
        self.vwm_op_slider.setValue(int(self.video_wm_opacity * 100))
        self.vwm_op_slider.valueChanged.connect(self._on_vwm_op_changed)
        self.vwm_op_val = QLabel(f"{int(self.video_wm_opacity * 100)}%")
        self.vwm_op_val.setStyleSheet("font-size: 10px; font-weight: bold; color: #10B981;")
        b2_s_row1.addWidget(op_lbl2)
        b2_s_row1.addWidget(self.vwm_op_slider, 1)
        b2_s_row1.addWidget(self.vwm_op_val)
        b2_sliders.addLayout(b2_s_row1)

        b2_s_row2 = QHBoxLayout()
        w_lbl2 = QLabel("↔ ទទឹង (តូច/ធំ):")
        w_lbl2.setStyleSheet("font-size: 10px; color: #CBD5E1;")
        self.vwm_w_slider = QSlider(Qt.Orientation.Horizontal)
        self.vwm_w_slider.setRange(2, 100)
        self.vwm_w_slider.setValue(int(self.video_wm_w * 100))
        self.vwm_w_slider.valueChanged.connect(self._on_vwm_w_changed)
        self.vwm_w_val = QLabel(f"{int(self.video_wm_w * 100)}%")
        self.vwm_w_val.setStyleSheet("font-size: 10px; font-weight: bold; color: #F472B6;")

        h_lbl2 = QLabel("↕ កម្ពស់ (វែង/ខ្លី):")
        h_lbl2.setStyleSheet("font-size: 10px; color: #CBD5E1;")
        self.vwm_h_slider = QSlider(Qt.Orientation.Horizontal)
        self.vwm_h_slider.setRange(2, 100)
        self.vwm_h_slider.setValue(int(self.video_wm_h * 100))
        self.vwm_h_slider.valueChanged.connect(self._on_vwm_h_changed)
        self.vwm_h_val = QLabel(f"{int(self.video_wm_h * 100)}%")
        self.vwm_h_val.setStyleSheet("font-size: 10px; font-weight: bold; color: #38BDF8;")

        b2_s_row2.addWidget(w_lbl2)
        b2_s_row2.addWidget(self.vwm_w_slider, 1)
        b2_s_row2.addWidget(self.vwm_w_val)
        b2_s_row2.addSpacing(6)
        b2_s_row2.addWidget(h_lbl2)
        b2_s_row2.addWidget(self.vwm_h_slider, 1)
        b2_s_row2.addWidget(self.vwm_h_val)
        b2_sliders.addLayout(b2_s_row2)

        # Row 3: Position X & Y sliders for Video Watermark (ឆ្វេង / ស្តាំ & លើ / ក្រោម)
        b2_s_row3 = QHBoxLayout()
        x_lbl2 = QLabel("📍 X (ឆ្វេង/ស្តាំ):")
        x_lbl2.setStyleSheet("font-size: 10px; color: #CBD5E1;")
        self.vwm_x_slider = QSlider(Qt.Orientation.Horizontal)
        self.vwm_x_slider.setRange(0, 100)
        self.vwm_x_slider.setValue(int(self.video_wm_x * 100))
        self.vwm_x_slider.valueChanged.connect(self._on_vwm_x_changed)
        self.vwm_x_val = QLabel(f"{int(self.video_wm_x * 100)}%")
        self.vwm_x_val.setStyleSheet("font-size: 10px; font-weight: bold; color: #F472B6;")

        y_lbl2 = QLabel("📍 Y (លើ/ក្រោម):")
        y_lbl2.setStyleSheet("font-size: 10px; color: #CBD5E1;")
        self.vwm_y_slider = QSlider(Qt.Orientation.Horizontal)
        self.vwm_y_slider.setRange(0, 100)
        self.vwm_y_slider.setValue(int(self.video_wm_y * 100))
        self.vwm_y_slider.valueChanged.connect(self._on_vwm_y_changed)
        self.vwm_y_val = QLabel(f"{int(self.video_wm_y * 100)}%")
        self.vwm_y_val.setStyleSheet("font-size: 10px; font-weight: bold; color: #38BDF8;")

        b2_s_row3.addWidget(x_lbl2)
        b2_s_row3.addWidget(self.vwm_x_slider, 1)
        b2_s_row3.addWidget(self.vwm_x_val)
        b2_s_row3.addSpacing(6)
        b2_s_row3.addWidget(y_lbl2)
        b2_s_row3.addWidget(self.vwm_y_slider, 1)
        b2_s_row3.addWidget(self.vwm_y_val)
        b2_sliders.addLayout(b2_s_row3)
        b2_layout.addLayout(b2_sliders)

        # Row 4: ONE-CLICK QUICK LAYOUT BUTTONS for Video Watermark
        b2_preset_layout = QHBoxLayout()
        b2_preset_layout.setSpacing(4)
        b2_p_lbl = QLabel("គំរូរហ័ស:")
        b2_p_lbl.setStyleSheet("font-size: 10px; font-weight: bold; color: #CBD5E1;")
        b2_preset_layout.addWidget(b2_p_lbl)

        btn_style_b2 = """
            QPushButton {
                background: #1E293B; color: #F472B6; font-size: 10px; font-weight: bold;
                padding: 2px 6px; border-radius: 4px; border: 1px solid #334155;
            }
            QPushButton:hover { background: #831843; color: white; border-color: #EC4899; }
        """
        vwm_btn_full = QPushButton("📺 ពេញ 100%")
        vwm_btn_full.setStyleSheet(btn_style_b2)
        vwm_btn_full.setToolTip("កំណត់ Video Watermark ឱ្យពេញអេក្រង់ទាំងមូល (Full Screen 100%)")
        vwm_btn_full.setCursor(Qt.CursorShape.PointingHandCursor)
        vwm_btn_full.clicked.connect(self._set_vwm_preset_full)
        b2_preset_layout.addWidget(vwm_btn_full)

        vwm_btn_left = QPushButton("◀️ ពាក់កណ្តាលឆ្វេង")
        vwm_btn_left.setStyleSheet(btn_style_b2)
        vwm_btn_left.setToolTip("កំណត់ Video Watermark នៅពាក់កណ្តាលចំហៀងខាងឆ្វេង (Left Half 50%)")
        vwm_btn_left.setCursor(Qt.CursorShape.PointingHandCursor)
        vwm_btn_left.clicked.connect(self._set_vwm_preset_left_half)
        b2_preset_layout.addWidget(vwm_btn_left)

        vwm_btn_right = QPushButton("▶️ ពាក់កណ្តាលស្តាំ")
        vwm_btn_right.setStyleSheet(btn_style_b2)
        vwm_btn_right.setToolTip("កំណត់ Video Watermark នៅពាក់កណ្តាលចំហៀងខាងស្តាំ (Right Half 50%)")
        vwm_btn_right.setCursor(Qt.CursorShape.PointingHandCursor)
        vwm_btn_right.clicked.connect(self._set_vwm_preset_right_half)
        b2_preset_layout.addWidget(vwm_btn_right)

        vwm_btn_top = QPushButton("🔼 លើ 50%")
        vwm_btn_top.setStyleSheet(btn_style_b2)
        vwm_btn_top.setToolTip("កំណត់ Video Watermark នៅពាក់កណ្តាលខាងលើ (Top Half 50%)")
        vwm_btn_top.setCursor(Qt.CursorShape.PointingHandCursor)
        vwm_btn_top.clicked.connect(self._set_vwm_preset_top_half)
        b2_preset_layout.addWidget(vwm_btn_top)

        vwm_btn_bot = QPushButton("🔽 ក្រោម 50%")
        vwm_btn_bot.setStyleSheet(btn_style_b2)
        vwm_btn_bot.setToolTip("កំណត់ Video Watermark នៅពាក់កណ្តាលខាងក្រោម (Bottom Half 50%)")
        vwm_btn_bot.setCursor(Qt.CursorShape.PointingHandCursor)
        vwm_btn_bot.clicked.connect(self._set_vwm_preset_bot_half)
        b2_preset_layout.addWidget(vwm_btn_bot)

        b2_preset_layout.addStretch()
        b2_layout.addLayout(b2_preset_layout)
        self.b2_quick_btns = [vwm_btn_full, vwm_btn_left, vwm_btn_right, vwm_btn_top, vwm_btn_bot]

        # Box 2 Loop Checkbox
        b2_loop_layout = QHBoxLayout()
        self.video_wm_loop_check = QCheckBox("🔁 Loop Video (ដំណើរការស្មើរវីដេអូដើម)")
        self.video_wm_loop_check.setChecked(self.video_wm_loop)
        self.video_wm_loop_check.setStyleSheet("font-size: 11px; font-weight: bold; color: #F472B6;")
        self.video_wm_loop_check.toggled.connect(self._on_video_wm_loop_toggled)

        b2_loop_hint = QLabel("សារឡើងវិញរហូតចប់វីដេអូ")
        b2_loop_hint.setStyleSheet("font-size: 10px; color: #94A3B8;")

        b2_loop_layout.addWidget(self.video_wm_loop_check)
        b2_loop_layout.addStretch()
        b2_loop_layout.addWidget(b2_loop_hint)
        b2_layout.addLayout(b2_loop_layout)

        # Box 2 Select button
        self.select_b2_btn = QPushButton("🎯 ជ្រើសរើសប្រអប់ Video Watermark (ចុចដើម្បីសារ៉េលើ Preview)")
        self.select_b2_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.select_b2_btn.setStyleSheet("""
            QPushButton {
                background: #500724; color: #F9A8D4; border: 1px solid #EC4899;
                border-radius: 4px; font-size: 10px; font-weight: bold; padding: 3px;
            }
            QPushButton:hover { background: #831843; color: white; }
        """)
        self.select_b2_btn.clicked.connect(lambda: self._select_target_from_ui("video_wm"))
        b2_layout.addWidget(self.select_b2_btn)

        two_boxes_layout.addWidget(self.box2, 1)
        main_layout.addLayout(two_boxes_layout)

        # ======================================================================
        # SHARED PREVIEW CANVAS (Shows both selection boxes simultaneously)
        # ======================================================================
        self.canvas = LogoPreviewCanvas(self)
        self.canvas.logo_position_changed.connect(self._on_canvas_logo_pos_changed)
        self.canvas.video_wm_position_changed.connect(self._on_canvas_vwm_pos_changed)
        self.canvas.logo_rect_changed.connect(self._on_canvas_logo_rect_changed)
        self.canvas.video_wm_rect_changed.connect(self._on_canvas_vwm_rect_changed)
        self.canvas.logo_scale_changed.connect(self._on_canvas_logo_scale_changed)
        self.canvas.video_wm_scale_changed.connect(self._on_canvas_vwm_scale_changed)
        self.canvas.target_selected.connect(self._on_target_selected_from_canvas)
        self.canvas.logo_double_clicked.connect(self._browse_image_logo)
        self.canvas.video_wm_double_clicked.connect(self._browse_video_watermark)
        main_layout.addWidget(self.canvas, 1)

        # Initial styling highlight
        self._update_box_highlights("logo")

        # Preset Buttons Row
        preset_frame = QFrame()
        preset_frame.setStyleSheet("background: #111827; border: 1px solid #1F2937; border-radius: 6px;")
        p_layout = QHBoxLayout(preset_frame)
        p_layout.setContentsMargins(8, 4, 8, 4)
        p_layout.setSpacing(6)

        p_lbl = QLabel("🎯 ទីតាំងគំរូរហ័ស:")
        p_lbl.setStyleSheet("font-size: 10px; font-weight: bold; color: #E2E8F0;")
        p_layout.addWidget(p_lbl)

        quick_btn_full = QPushButton("📺 Video ពេញ 100% (Full)")
        quick_btn_full.setStyleSheet("background: #1E293B; color: #F472B6; font-size: 10px; padding: 3px 8px; border-radius: 4px; border: 1px solid #334155;")
        quick_btn_full.setCursor(Qt.CursorShape.PointingHandCursor)
        quick_btn_full.clicked.connect(self._set_vwm_preset_full)
        p_layout.addWidget(quick_btn_full)

        quick_btn_rhalf = QPushButton("▶️ Video ពាក់កណ្តាលស្តាំ 50%")
        quick_btn_rhalf.setStyleSheet("background: #1E293B; color: #38BDF8; font-size: 10px; padding: 3px 8px; border-radius: 4px; border: 1px solid #334155;")
        quick_btn_rhalf.setCursor(Qt.CursorShape.PointingHandCursor)
        quick_btn_rhalf.clicked.connect(self._set_vwm_preset_right_half)
        p_layout.addWidget(quick_btn_rhalf)

        quick_btn_lhalf = QPushButton("◀️ Video ពាក់កណ្តាលឆ្វេង 50%")
        quick_btn_lhalf.setStyleSheet("background: #1E293B; color: #A78BFA; font-size: 10px; padding: 3px 8px; border-radius: 4px; border: 1px solid #334155;")
        quick_btn_lhalf.setCursor(Qt.CursorShape.PointingHandCursor)
        quick_btn_lhalf.clicked.connect(self._set_vwm_preset_left_half)
        p_layout.addWidget(quick_btn_lhalf)

        quick_btn1 = QPushButton("🖼️ Logo ស្តាំលើ + 🎥 Video ឆ្វេងលើ")
        quick_btn1.setStyleSheet("background: #1E293B; color: #10B981; font-size: 10px; padding: 3px 8px; border-radius: 4px; border: 1px solid #334155;")
        quick_btn1.setCursor(Qt.CursorShape.PointingHandCursor)
        quick_btn1.clicked.connect(self._apply_preset_dual_top)
        p_layout.addWidget(quick_btn1)

        p_layout.addStretch()

        reset_btn = QPushButton("🔄 កំណត់ដើមវិញ")
        reset_btn.setStyleSheet("background: #1E293B; color: #94A3B8; font-size: 10px; padding: 3px 8px; border-radius: 4px; border: 1px solid #334155;")
        reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_btn.clicked.connect(self._apply_preset_dual_top)
        p_layout.addWidget(reset_btn)

        main_layout.addWidget(preset_frame)

        # Dialog Footer Buttons
        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)

        self.disable_all_btn = QPushButton("🚫 បិទទាំងពីរ (Disable All)")
        self.disable_all_btn.setToolTip("បិទដំណើរការទាំង Logo និង Video Watermark មិនឱ្យបង្ហាញ ឬបញ្ចូលក្នុងវីដេអូឡើយ")
        self.disable_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.disable_all_btn.setStyleSheet("""
            QPushButton {
                background: #7F1D1D; color: #FCA5A5; font-size: 11px; font-weight: bold;
                padding: 7px 14px; border-radius: 6px; border: 1px solid #EF4444;
            }
            QPushButton:hover { background: #DC2626; color: white; }
        """)
        self.disable_all_btn.clicked.connect(self._disable_all_watermarks)

        self.clear_all_btn = QPushButton("🧹 សម្អាត File ទាំងពីរ")
        self.clear_all_btn.setToolTip("លុប File Logo និង Video ចេញទាំងស្រុង")
        self.clear_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_all_btn.setStyleSheet("""
            QPushButton {
                background: #1E293B; color: #E2E8F0; font-size: 11px; font-weight: bold;
                padding: 7px 14px; border-radius: 6px; border: 1px solid #475569;
            }
            QPushButton:hover { background: #334155; color: white; }
        """)
        self.clear_all_btn.clicked.connect(self._clear_all_watermarks)

        self.save_btn = QPushButton("💾 រក្សាទុកការកំណត់ទាំងពីរ (Save All Settings)")
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10B981, stop:1 #059669);
                color: white; font-weight: bold; font-size: 12px;
                padding: 7px 24px; border-radius: 6px; border: none;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #34D399, stop:1 #10B981);
            }
        """)
        self.save_btn.clicked.connect(self._save_and_close)

        self.close_btn = QPushButton("បោះបង់ (Cancel)")
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.setStyleSheet("""
            QPushButton {
                background: #334155; color: #CBD5E1; font-size: 12px;
                padding: 7px 18px; border-radius: 6px; border: none;
            }
            QPushButton:hover { background: #475569; color: white; }
        """)
        self.close_btn.clicked.connect(self.reject)

        btn_box.addWidget(self.disable_all_btn)
        btn_box.addWidget(self.clear_all_btn)
        btn_box.addStretch()
        btn_box.addWidget(self.close_btn)
        btn_box.addWidget(self.save_btn)
        main_layout.addLayout(btn_box)

    def _update_box_highlights(self, active_target: str):
        if active_target == "logo":
            self.box1.setStyleSheet("""
                QFrame#box1 {
                    background: rgba(16, 185, 129, 0.12);
                    border: 2px solid #10B981;
                    border-radius: 8px;
                }
            """)
            self.box2.setStyleSheet("""
                QFrame#box2 {
                    background: rgba(30, 41, 59, 0.45);
                    border: 1px solid #334155;
                    border-radius: 8px;
                }
            """)
            self.b1_active_badge.setText("● កំពុងជ្រើស")
            self.b1_active_badge.setStyleSheet("color: #10B981; font-weight: bold; font-size: 10px;")
            self.b2_active_badge.setText("○ ចុចជ្រើស")
            self.b2_active_badge.setStyleSheet("color: #64748B; font-size: 10px;")
        else:
            self.box1.setStyleSheet("""
                QFrame#box1 {
                    background: rgba(30, 41, 59, 0.45);
                    border: 1px solid #334155;
                    border-radius: 8px;
                }
            """)
            self.box2.setStyleSheet("""
                QFrame#box2 {
                    background: rgba(236, 72, 153, 0.12);
                    border: 2px solid #EC4899;
                    border-radius: 8px;
                }
            """)
            self.b1_active_badge.setText("○ ចុចជ្រើស")
            self.b1_active_badge.setStyleSheet("color: #64748B; font-size: 10px;")
            self.b2_active_badge.setText("● កំពុងជ្រើស")
            self.b2_active_badge.setStyleSheet("color: #EC4899; font-weight: bold; font-size: 10px;")

    def _select_target_from_ui(self, target: str):
        self.canvas.set_active_target(target)
        self._update_box_highlights(target)

    def _on_target_selected_from_canvas(self, target: str):
        self._update_box_highlights(target)

    def _sync_logo_ui(self):
        val_x = max(0, min(100, int(round(self.logo_x * 100))))
        val_y = max(0, min(100, int(round(self.logo_y * 100))))
        val_w = max(2, min(100, int(round(self.logo_w * 100))))
        val_h = max(2, min(100, int(round(self.logo_h * 100))))

        self.logo_coord_label.setText(f"📍 X:{val_x}% Y:{val_y}% | 📐 W:{val_w}% H:{val_h}%")

        if hasattr(self, 'logo_x_slider'):
            self.logo_x_slider.blockSignals(True)
            self.logo_x_slider.setValue(val_x)
            self.logo_x_slider.blockSignals(False)
            self.logo_x_val.setText(f"{val_x}%")

        if hasattr(self, 'logo_y_slider'):
            self.logo_y_slider.blockSignals(True)
            self.logo_y_slider.setValue(val_y)
            self.logo_y_slider.blockSignals(False)
            self.logo_y_val.setText(f"{val_y}%")

        if hasattr(self, 'logo_w_slider'):
            self.logo_w_slider.blockSignals(True)
            self.logo_w_slider.setValue(val_w)
            self.logo_w_slider.blockSignals(False)
            self.logo_w_val.setText(f"{val_w}%")

        if hasattr(self, 'logo_h_slider'):
            self.logo_h_slider.blockSignals(True)
            self.logo_h_slider.setValue(val_h)
            self.logo_h_slider.blockSignals(False)
            self.logo_h_val.setText(f"{val_h}%")

    def _sync_vwm_ui(self):
        val_x = max(0, min(100, int(round(self.video_wm_x * 100))))
        val_y = max(0, min(100, int(round(self.video_wm_y * 100))))
        val_w = max(2, min(100, int(round(self.video_wm_w * 100))))
        val_h = max(2, min(100, int(round(self.video_wm_h * 100))))

        self.video_wm_coord_label.setText(f"📍 X:{val_x}% Y:{val_y}% | 📐 W:{val_w}% H:{val_h}%")

        if hasattr(self, 'vwm_x_slider'):
            self.vwm_x_slider.blockSignals(True)
            self.vwm_x_slider.setValue(val_x)
            self.vwm_x_slider.blockSignals(False)
            self.vwm_x_val.setText(f"{val_x}%")

        if hasattr(self, 'vwm_y_slider'):
            self.vwm_y_slider.blockSignals(True)
            self.vwm_y_slider.setValue(val_y)
            self.vwm_y_slider.blockSignals(False)
            self.vwm_y_val.setText(f"{val_y}%")

        if hasattr(self, 'vwm_w_slider'):
            self.vwm_w_slider.blockSignals(True)
            self.vwm_w_slider.setValue(val_w)
            self.vwm_w_slider.blockSignals(False)
            self.vwm_w_val.setText(f"{val_w}%")

        if hasattr(self, 'vwm_h_slider'):
            self.vwm_h_slider.blockSignals(True)
            self.vwm_h_slider.setValue(val_h)
            self.vwm_h_slider.blockSignals(False)
            self.vwm_h_val.setText(f"{val_h}%")

    def load_initial_data(self):
        # Extract a preview video frame if video is present
        if self.current_video_path and os.path.isfile(self.current_video_path):
            self.canvas.set_background_image(self.current_video_path)
        else:
            self.canvas.set_background_image(None)

        # 1. Init Image Logo
        self.canvas.set_logo_enabled(self.logo_enabled)
        self.canvas.set_logo_position(self.logo_x, self.logo_y)
        self.canvas.set_logo_dimensions(self.logo_w, self.logo_h)
        self.canvas.set_logo_scale(self.logo_scale)
        self.canvas.set_logo_opacity(self.logo_opacity)
        if self.logo_path and os.path.isfile(self.logo_path):
            self.canvas.set_logo_image(self.logo_path)
        self._sync_logo_ui()

        # 2. Init Video Watermark
        self.canvas.set_video_wm_enabled(self.video_wm_enabled)
        self.canvas.set_video_wm_position(self.video_wm_x, self.video_wm_y)
        self.canvas.set_video_wm_dimensions(self.video_wm_w, self.video_wm_h)
        self.canvas.set_video_wm_scale(self.video_wm_scale)
        self.canvas.set_video_wm_opacity(self.video_wm_opacity)
        if self.video_wm_path and os.path.isfile(self.video_wm_path):
            self.canvas.set_video_watermark_file(self.video_wm_path)
        self._sync_vwm_ui()

        self._update_box_enable_visuals()

    def _clear_image_logo(self):
        self.logo_path = ""
        self.logo_path_input.setText("")
        self.logo_enable_check.setChecked(False)
        self.canvas.set_logo_image(None)
        self.canvas.set_logo_enabled(False)
        self._update_box_enable_visuals()

    def _clear_video_watermark(self):
        self.video_wm_path = ""
        self.video_wm_path_input.setText("")
        self.video_wm_enable_check.setChecked(False)
        self.canvas.set_video_watermark_file(None)
        self.canvas.set_video_wm_enabled(False)
        self._update_box_enable_visuals()

    def _disable_all_watermarks(self):
        self.logo_enable_check.setChecked(False)
        self.video_wm_enable_check.setChecked(False)
        self.canvas.set_logo_enabled(False)
        self.canvas.set_video_wm_enabled(False)
        self._update_box_enable_visuals()

    def _clear_all_watermarks(self):
        self._clear_image_logo()
        self._clear_video_watermark()

    def _update_box_enable_visuals(self):
        is_logo_on = self.logo_enable_check.isChecked()
        self.b1_active_badge.setText("● បើកដំណើរការ" if is_logo_on else "❌ បានបិទ")
        self.b1_active_badge.setStyleSheet("color: #10B981; font-weight: bold; font-size: 10px;" if is_logo_on else "color: #EF4444; font-weight: bold; font-size: 10px;")
        self.logo_path_input.setEnabled(is_logo_on)
        self.logo_op_slider.setEnabled(is_logo_on)
        self.logo_w_slider.setEnabled(is_logo_on)
        self.logo_h_slider.setEnabled(is_logo_on)
        if hasattr(self, 'logo_x_slider'):
            self.logo_x_slider.setEnabled(is_logo_on)
        if hasattr(self, 'logo_y_slider'):
            self.logo_y_slider.setEnabled(is_logo_on)
        self.select_b1_btn.setEnabled(is_logo_on)
        for btn in getattr(self, 'b1_quick_btns', []):
            btn.setEnabled(is_logo_on)

        is_vwm_on = self.video_wm_enable_check.isChecked()
        self.b2_active_badge.setText("● បើកដំណើរការ" if is_vwm_on else "❌ បានបិទ")
        self.b2_active_badge.setStyleSheet("color: #F472B6; font-weight: bold; font-size: 10px;" if is_vwm_on else "color: #EF4444; font-weight: bold; font-size: 10px;")
        self.video_wm_path_input.setEnabled(is_vwm_on)
        self.vwm_op_slider.setEnabled(is_vwm_on)
        self.vwm_w_slider.setEnabled(is_vwm_on)
        self.vwm_h_slider.setEnabled(is_vwm_on)
        if hasattr(self, 'vwm_x_slider'):
            self.vwm_x_slider.setEnabled(is_vwm_on)
        if hasattr(self, 'vwm_y_slider'):
            self.vwm_y_slider.setEnabled(is_vwm_on)
        self.select_b2_btn.setEnabled(is_vwm_on)
        if hasattr(self, 'video_wm_loop_check'):
            self.video_wm_loop_check.setEnabled(is_vwm_on)
        for btn in getattr(self, 'b2_quick_btns', []):
            btn.setEnabled(is_vwm_on)

    def _browse_video(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "ជ្រើសរើសវីដេអូសម្រាប់បង្ហាញ Preview",
            "",
            "Video Files (*.mp4 *.mkv *.avi *.mov *.wmv *.flv *.webm *.m4v *.ts);;All Files (*.*)"
        )
        if file_path:
            self.video_path_input.setText(file_path)

    def _on_video_path_changed(self, text: str):
        v_path = text.strip()
        if v_path and os.path.isfile(v_path):
            self.current_video_path = v_path
            if self.parent() and hasattr(self.parent(), "on_files_selected"):
                try:
                    self.parent().on_files_selected([v_path])
                except Exception:
                    pass
            self.canvas.set_background_image(v_path)
        else:
            self.canvas.set_background_image(None)

    def _browse_image_logo(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "ជ្រើសរើសរូបភាព Logo (PNG, JPG)",
            "",
            "Images (*.png *.jpg *.jpeg *.webp *.bmp);;All Files (*.*)"
        )
        if file_path:
            self.logo_path_input.setText(file_path)
            self.logo_enable_check.setChecked(True)
            self._select_target_from_ui("logo")
            self._update_box_enable_visuals()

    def _on_logo_path_changed(self, text: str):
        self.logo_path = text.strip()
        self.canvas.set_logo_image(self.logo_path)

    def _on_logo_enable_toggled(self, checked: bool):
        self.logo_enabled = checked
        self.canvas.set_logo_enabled(checked)
        if checked and not self.logo_path:
            self._browse_image_logo()
        self._update_box_enable_visuals()

    def _on_logo_op_changed(self, val: int):
        self.logo_opacity = val / 100.0
        self.logo_op_val.setText(f"{val}%")
        self.canvas.set_logo_opacity(self.logo_opacity)

    def _on_logo_x_changed(self, val: int):
        self.logo_x = val / 100.0
        if self.logo_x + self.logo_w > 1.0:
            self.logo_w = max(0.02, 1.0 - self.logo_x)
        self.canvas.set_logo_position(self.logo_x, self.logo_y)
        self.canvas.set_logo_dimensions(self.logo_w, self.logo_h)
        self._sync_logo_ui()

    def _on_logo_y_changed(self, val: int):
        self.logo_y = val / 100.0
        if self.logo_y + self.logo_h > 1.0:
            self.logo_h = max(0.02, 1.0 - self.logo_y)
        self.canvas.set_logo_position(self.logo_x, self.logo_y)
        self.canvas.set_logo_dimensions(self.logo_w, self.logo_h)
        self._sync_logo_ui()

    def _on_logo_w_changed(self, val: int):
        self.logo_w = val / 100.0
        self.logo_scale = self.logo_w
        if self.logo_x + self.logo_w > 1.0:
            self.logo_x = max(0.0, 1.0 - self.logo_w)
        self.canvas.set_logo_position(self.logo_x, self.logo_y)
        self.canvas.set_logo_dimensions(self.logo_w, self.logo_h)
        self._sync_logo_ui()

    def _on_logo_h_changed(self, val: int):
        self.logo_h = val / 100.0
        if self.logo_y + self.logo_h > 1.0:
            self.logo_y = max(0.0, 1.0 - self.logo_h)
        self.canvas.set_logo_position(self.logo_x, self.logo_y)
        self.canvas.set_logo_dimensions(self.logo_w, self.logo_h)
        self._sync_logo_ui()

    def _on_canvas_logo_scale_changed(self, scale: float):
        self.logo_scale = scale
        self.logo_w = scale
        self._sync_logo_ui()

    def _browse_video_watermark(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "ជ្រើសរើស Video Watermark (MP4, MOV, GIF)",
            "",
            "Videos & Animations (*.mp4 *.mov *.webm *.gif *.avi *.mkv *.m4v *.wmv *.flv *.ts);;All Files (*.*)"
        )
        if file_path:
            self.video_wm_path_input.setText(file_path)
            self.video_wm_enable_check.setChecked(True)
            self._select_target_from_ui("video_wm")
            self._update_box_enable_visuals()

    def _on_video_wm_path_changed(self, text: str):
        self.video_wm_path = text.strip()
        self.canvas.set_video_watermark_file(self.video_wm_path)

    def _on_video_wm_enable_toggled(self, checked: bool):
        self.video_wm_enabled = checked
        self.canvas.set_video_wm_enabled(checked)
        if checked and not self.video_wm_path:
            self._browse_video_watermark()
        self._update_box_enable_visuals()

    def _on_video_wm_loop_toggled(self, checked: bool):
        self.video_wm_loop = checked

    def _on_vwm_op_changed(self, val: int):
        self.video_wm_opacity = val / 100.0
        self.vwm_op_val.setText(f"{val}%")
        self.canvas.set_video_wm_opacity(self.video_wm_opacity)

    def _on_vwm_x_changed(self, val: int):
        self.video_wm_x = val / 100.0
        if self.video_wm_x + self.video_wm_w > 1.0:
            self.video_wm_w = max(0.02, 1.0 - self.video_wm_x)
        self.canvas.set_video_wm_position(self.video_wm_x, self.video_wm_y)
        self.canvas.set_video_wm_dimensions(self.video_wm_w, self.video_wm_h)
        self._sync_vwm_ui()

    def _on_vwm_y_changed(self, val: int):
        self.video_wm_y = val / 100.0
        if self.video_wm_y + self.video_wm_h > 1.0:
            self.video_wm_h = max(0.02, 1.0 - self.video_wm_y)
        self.canvas.set_video_wm_position(self.video_wm_x, self.video_wm_y)
        self.canvas.set_video_wm_dimensions(self.video_wm_w, self.video_wm_h)
        self._sync_vwm_ui()

    def _on_vwm_w_changed(self, val: int):
        self.video_wm_w = val / 100.0
        self.video_wm_scale = self.video_wm_w
        if self.video_wm_x + self.video_wm_w > 1.0:
            self.video_wm_x = max(0.0, 1.0 - self.video_wm_w)
        self.canvas.set_video_wm_position(self.video_wm_x, self.video_wm_y)
        self.canvas.set_video_wm_dimensions(self.video_wm_w, self.video_wm_h)
        self._sync_vwm_ui()

    def _on_vwm_h_changed(self, val: int):
        self.video_wm_h = val / 100.0
        if self.video_wm_y + self.video_wm_h > 1.0:
            self.video_wm_y = max(0.0, 1.0 - self.video_wm_h)
        self.canvas.set_video_wm_position(self.video_wm_x, self.video_wm_y)
        self.canvas.set_video_wm_dimensions(self.video_wm_w, self.video_wm_h)
        self._sync_vwm_ui()

    def _on_canvas_vwm_scale_changed(self, scale: float):
        self.video_wm_scale = scale
        self.video_wm_w = scale
        self._sync_vwm_ui()

    def _on_canvas_logo_rect_changed(self, rx: float, ry: float, rw: float, rh: float):
        self.logo_x = rx
        self.logo_y = ry
        self.logo_w = rw
        self.logo_h = rh
        self.logo_scale = rw
        self._sync_logo_ui()

    def _on_canvas_vwm_rect_changed(self, rx: float, ry: float, rw: float, rh: float):
        self.video_wm_x = rx
        self.video_wm_y = ry
        self.video_wm_w = rw
        self.video_wm_h = rh
        self.video_wm_scale = rw
        self._sync_vwm_ui()

    def _on_canvas_logo_pos_changed(self, rx: float, ry: float):
        self.logo_x = rx
        self.logo_y = ry
        self._sync_logo_ui()

    def _on_canvas_vwm_pos_changed(self, rx: float, ry: float):
        self.video_wm_x = rx
        self.video_wm_y = ry
        self._sync_vwm_ui()

    def _set_logo_preset_top_right(self):
        self.logo_x = 0.82
        self.logo_y = 0.05
        self.logo_w = 0.16
        self.logo_h = 0.12
        self.canvas.set_logo_position(self.logo_x, self.logo_y)
        self.canvas.set_logo_dimensions(self.logo_w, self.logo_h)
        self._sync_logo_ui()

    def _set_logo_preset_top_left(self):
        self.logo_x = 0.05
        self.logo_y = 0.05
        self.logo_w = 0.16
        self.logo_h = 0.12
        self.canvas.set_logo_position(self.logo_x, self.logo_y)
        self.canvas.set_logo_dimensions(self.logo_w, self.logo_h)
        self._sync_logo_ui()

    def _set_logo_preset_bot_right(self):
        self.logo_x = 0.82
        self.logo_y = 0.83
        self.logo_w = 0.16
        self.logo_h = 0.12
        self.canvas.set_logo_position(self.logo_x, self.logo_y)
        self.canvas.set_logo_dimensions(self.logo_w, self.logo_h)
        self._sync_logo_ui()

    def _set_logo_preset_full(self):
        self.logo_x = 0.0
        self.logo_y = 0.0
        self.logo_w = 1.0
        self.logo_h = 1.0
        self.canvas.set_logo_position(self.logo_x, self.logo_y)
        self.canvas.set_logo_dimensions(self.logo_w, self.logo_h)
        self._sync_logo_ui()

    def _set_vwm_preset_full(self):
        self.video_wm_x = 0.0
        self.video_wm_y = 0.0
        self.video_wm_w = 1.0
        self.video_wm_h = 1.0
        self.canvas.set_video_wm_position(self.video_wm_x, self.video_wm_y)
        self.canvas.set_video_wm_dimensions(self.video_wm_w, self.video_wm_h)
        self._sync_vwm_ui()

    def _set_vwm_preset_left_half(self):
        self.video_wm_x = 0.0
        self.video_wm_y = 0.0
        self.video_wm_w = 0.50
        self.video_wm_h = 1.0
        self.canvas.set_video_wm_position(self.video_wm_x, self.video_wm_y)
        self.canvas.set_video_wm_dimensions(self.video_wm_w, self.video_wm_h)
        self._sync_vwm_ui()

    def _set_vwm_preset_right_half(self):
        self.video_wm_x = 0.50
        self.video_wm_y = 0.0
        self.video_wm_w = 0.50
        self.video_wm_h = 1.0
        self.canvas.set_video_wm_position(self.video_wm_x, self.video_wm_y)
        self.canvas.set_video_wm_dimensions(self.video_wm_w, self.video_wm_h)
        self._sync_vwm_ui()

    def _set_vwm_preset_top_half(self):
        self.video_wm_x = 0.0
        self.video_wm_y = 0.0
        self.video_wm_w = 1.0
        self.video_wm_h = 0.50
        self.canvas.set_video_wm_position(self.video_wm_x, self.video_wm_y)
        self.canvas.set_video_wm_dimensions(self.video_wm_w, self.video_wm_h)
        self._sync_vwm_ui()

    def _set_vwm_preset_bot_half(self):
        self.video_wm_x = 0.0
        self.video_wm_y = 0.50
        self.video_wm_w = 1.0
        self.video_wm_h = 0.50
        self.canvas.set_video_wm_position(self.video_wm_x, self.video_wm_y)
        self.canvas.set_video_wm_dimensions(self.video_wm_w, self.video_wm_h)
        self._sync_vwm_ui()

    def _apply_preset_dual_top(self):
        self.logo_x = 0.80
        self.logo_y = 0.05
        self.logo_w = 0.16
        self.logo_h = 0.12
        self.canvas.set_logo_position(self.logo_x, self.logo_y)
        self.canvas.set_logo_dimensions(self.logo_w, self.logo_h)
        self._sync_logo_ui()

        self.video_wm_x = 0.05
        self.video_wm_y = 0.05
        self.video_wm_w = 0.20
        self.video_wm_h = 0.15
        self.canvas.set_video_wm_position(self.video_wm_x, self.video_wm_y)
        self.canvas.set_video_wm_dimensions(self.video_wm_w, self.video_wm_h)
        self._sync_vwm_ui()

    def _apply_preset_dual_corners(self):
        self.logo_x = 0.80
        self.logo_y = 0.05
        self.logo_w = 0.16
        self.logo_h = 0.12
        self.canvas.set_logo_position(self.logo_x, self.logo_y)
        self.canvas.set_logo_dimensions(self.logo_w, self.logo_h)
        self._sync_logo_ui()

        self.video_wm_x = 0.75
        self.video_wm_y = 0.75
        self.video_wm_w = 0.20
        self.video_wm_h = 0.15
        self.canvas.set_video_wm_position(self.video_wm_x, self.video_wm_y)
        self.canvas.set_video_wm_dimensions(self.video_wm_w, self.video_wm_h)
        self._sync_vwm_ui()

    def _apply_preset_cross_corners(self):
        self.logo_x = 0.05
        self.logo_y = 0.05
        self.logo_w = 0.16
        self.logo_h = 0.12
        self.canvas.set_logo_position(self.logo_x, self.logo_y)
        self.canvas.set_logo_dimensions(self.logo_w, self.logo_h)
        self._sync_logo_ui()

        self.video_wm_x = 0.75
        self.video_wm_y = 0.75
        self.video_wm_w = 0.20
        self.video_wm_h = 0.15
        self.canvas.set_video_wm_position(self.video_wm_x, self.video_wm_y)
        self.canvas.set_video_wm_dimensions(self.video_wm_w, self.video_wm_h)
        self._sync_vwm_ui()

    def _save_and_close(self):
        cfg = load_config()
        # Save Logo
        cfg["logo_enabled"] = self.logo_enable_check.isChecked()
        cfg["logo_path"] = self.logo_path
        cfg["logo_x"] = round(self.logo_x, 4)
        cfg["logo_y"] = round(self.logo_y, 4)
        cfg["logo_scale"] = round(self.logo_scale, 4)
        cfg["logo_opacity"] = round(self.logo_opacity, 4)
        cfg["logo_w"] = round(self.logo_w, 4)
        cfg["logo_h"] = round(self.logo_h, 4)

        # Save Video Watermark
        cfg["video_wm_enabled"] = self.video_wm_enable_check.isChecked()
        cfg["video_wm_path"] = self.video_wm_path
        cfg["video_wm_x"] = round(self.video_wm_x, 4)
        cfg["video_wm_y"] = round(self.video_wm_y, 4)
        cfg["video_wm_scale"] = round(self.video_wm_scale, 4)
        cfg["video_wm_opacity"] = round(self.video_wm_opacity, 4)
        cfg["video_wm_loop"] = self.video_wm_loop_check.isChecked()
        cfg["video_wm_w"] = round(self.video_wm_w, 4)
        cfg["video_wm_h"] = round(self.video_wm_h, 4)
        cfg["burn_logo"] = bool(self.logo_enable_check.isChecked() or self.video_wm_enable_check.isChecked())

        save_config(cfg)
        self.accept()

# ==============================================================================
# Subtitle Typography & Styling Dialog
# ==============================================================================
# ==============================================================================
# INTERACTIVE LIVE MOTION & VIDEO PREVIEW CANVAS (30 FPS)
# ==============================================================================

class MotionPreviewCanvas(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.time_sec: float = 0.0
        self.is_playing: bool = True
        self.background_pixmap: Optional[QPixmap] = None
        self.video_label_text: str = "🎞️ គំរូវីដេអូ 16:9 (Stage Preview)"
        self.setMinimumHeight(165)
        self.setMaximumHeight(210)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        # Style & Motion state
        self.font_name: str = "Khmer OS Battambang"
        self.sub_mode: str = "khmer"
        self.preset_key: str = "cinema_white"
        self.sub_anim: str = "pop_bounce"
        self.sub_pos: int = 2
        self.sub_size_scale: float = 1.0
        self.sub_margin_scale: float = 1.0
        self.sub_bold: bool = True
        self.sub_blur: int = 0

        self.banner_enabled: bool = False
        self.banner_text: str = ""
        self.banner_anim: str = "bounce_dvd"
        self.banner_pos: str = "top_center"
        self.banner_style: str = "gold"
        self.banner_blur: int = 0
        self.banner_opacity: float = 1.0

        # Animation timer (30 FPS)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_tick)
        self.timer.start(33)

    def _on_tick(self):
        if self.is_playing:
            self.time_sec += 0.033
            self.update()

    def set_video_snapshot(self, video_path: Optional[str]):
        if video_path and os.path.isfile(video_path):
            try:
                import ffmpeg_helper
                import tempfile
                tmp_dir = os.path.join(tempfile.gettempdir(), "KhmerAIDubbingStudio_previews")
                os.makedirs(tmp_dir, exist_ok=True)
                tmp_frame = os.path.join(tmp_dir, f"sub_prev_{abs(hash(video_path))}.jpg")
                extracted = ffmpeg_helper.extract_video_frame(video_path, timestamp_sec=1.5, output_jpg_path=tmp_frame)
                if extracted and os.path.isfile(extracted) and os.path.getsize(extracted) > 0:
                    loaded = QImage(extracted)
                    if not loaded.isNull():
                        self.background_pixmap = QPixmap.fromImage(loaded)
                        self.video_label_text = f"🎬 វីដេអូដើម៖ {Path(video_path).name}"
                        self.update()
                        return
            except Exception:
                pass
            # OpenCV fallback
            try:
                import cv2
                cap = cv2.VideoCapture(video_path)
                cap.set(cv2.CAP_PROP_POS_MSEC, 1500)
                ret, frame = cap.read()
                if not ret or frame is None:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ret, frame = cap.read()
                cap.release()
                if ret and frame is not None and frame.size > 0:
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    import numpy as np
                    if not rgb.flags['C_CONTIGUOUS']:
                        rgb = np.ascontiguousarray(rgb)
                    h, w, ch = rgb.shape
                    loaded = QImage(bytes(rgb.data), w, h, ch * w, QImage.Format.Format_RGB888)
                    self.background_pixmap = QPixmap.fromImage(loaded)
                    self.video_label_text = f"🎬 វីដេអូដើម៖ {Path(video_path).name}"
                    self.update()
                    return
            except Exception:
                pass
        self.background_pixmap = None
        self.video_label_text = "🎞️ គំរូវីដេអូ 16:9 (Stage Preview)"
        self.update()

    def toggle_playback(self):
        self.is_playing = not self.is_playing
        if self.is_playing:
            self.timer.start(33)
        else:
            self.timer.stop()
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if self.is_playing and not self.timer.isActive():
            self.timer.start(33)

    def hideEvent(self, event):
        if self.timer.isActive():
            self.timer.stop()
        super().hideEvent(event)

    def mousePressEvent(self, event):
        if event.pos().x() > self.width() - 130 and event.pos().y() < 35:
            self.toggle_playback()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        try:
            self._render_canvas(event)
        except Exception:
            pass

    def _render_canvas(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        W = self.width()
        H = self.height()

        p.fillRect(0, 0, W, H, QColor("#090D16"))

        pad = 6
        aw = max(100, W - pad * 2)
        ah = max(60, H - pad * 2)
        target_ar = 16.0 / 9.0

        if aw / ah > target_ar:
            vh = ah
            vw = int(vh * target_ar)
        else:
            vw = aw
            vh = int(vw / target_ar)

        vx = pad + (aw - vw) // 2
        vy = pad + (ah - vh) // 2
        v_rect = QRectF(vx, vy, vw, vh)

        # 1. Background video frame or gradient
        if self.background_pixmap and not self.background_pixmap.isNull():
            p.drawPixmap(int(vx), int(vy), int(vw), int(vh), self.background_pixmap)
        else:
            grad = QLinearGradient(vx, vy, vx, vy + vh)
            grad.setColorAt(0.0, QColor("#0F172A"))
            grad.setColorAt(0.5, QColor("#171E38"))
            grad.setColorAt(1.0, QColor("#0B0F19"))
            p.fillRect(v_rect, grad)
            p.setPen(QColor(255, 255, 255, 20))
            p.setFont(QFont("Khmer OS Battambang", 13, QFont.Weight.Bold))
            p.drawText(v_rect, Qt.AlignmentFlag.AlignCenter, "🎬 ផ្ទាំងគំរូវីដេអូ 16:9 (Video Stage)")

        p.setPen(QPen(QColor("#334155"), 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(v_rect, 4, 4)

        base_fs = max(10, int(vh * 0.082))

        # 2. Render Animated Video Banner / Floating Text if active
        if self.banner_enabled and self.banner_text.strip():
            b_text = self.banner_text.strip()
            banner_font_size = max(9, int(base_fs * 0.90))
            b_font = QFont(self.font_name, banner_font_size, QFont.Weight.Bold)
            p.setFont(b_font)
            fm = p.fontMetrics()
            tw = fm.horizontalAdvance(b_text)
            th = fm.height()

            style_colors = {
                "gold": QColor("#FFD54B"),
                "yellow": QColor("#FFF02B"),
                "white": QColor("#FFFFFF"),
                "cyan": QColor("#00FFFF"),
                "red": QColor("#FF3344"),
            }
            b_color = style_colors.get(self.banner_style, QColor("#FFD54B"))

            alpha_mult = 1.0
            bx_pos = vx + 10
            by_pos = vy + 10

            # --- DVD BOUNCING SCREENSAVER (លោតចុះឡើងពេញវីដេអូ) ---
            if self.banner_anim == "bounce_dvd":
                min_x = vx + 8
                max_x = max(min_x, vx + vw - tw - 24)
                min_y = vy + 8
                max_y = max(min_y, vy + vh - th - 16)
                speed_x = vw * 0.32
                speed_y = vh * 0.22
                period_x = max(1.0, 2.0 * (max_x - min_x) / speed_x)
                period_y = max(1.0, 2.0 * (max_y - min_y) / speed_y)
                nx = (self.time_sec % period_x) / period_x
                bx = 2.0 * nx if nx <= 0.5 else 2.0 * (1.0 - nx)
                bx_pos = min_x + bx * (max_x - min_x)
                ny = (self.time_sec % period_y) / period_y
                by = 2.0 * ny if ny <= 0.5 else 2.0 * (1.0 - ny)
                by_pos = min_y + by * (max_y - min_y)

            # --- RANDOM JUMPING (លោតប្តូរទីតាំងពេញវីដេអូ) ---
            elif self.banner_anim == "jump_random":
                min_x = vx + 12
                max_x = max(min_x, vx + vw - tw - 24)
                min_y = vy + 10
                max_y = max(min_y, vy + vh - th - 18)
                step = int(self.time_sec // 3.0)
                sub_t = self.time_sec % 3.0
                jx = ((step * 7 + 3) % 11) / 10.0
                jy = ((step * 5 + 2) % 9) / 8.0
                bx_pos = min_x + jx * (max_x - min_x)
                by_pos = min_y + jy * (max_y - min_y)
                if sub_t < 0.2:
                    alpha_mult = sub_t / 0.2
                elif sub_t > 2.7:
                    alpha_mult = max(0.0, (3.0 - sub_t) / 0.3)

            # --- CONTINUOUS MARQUEE (អក្សររត់ពីស្តាំទៅឆ្វេង) ---
            elif self.banner_anim == "marquee":
                tot_dist = vw + tw + 60
                speed = 95.0
                cycle = tot_dist / speed
                bx_pos = (vx + vw + 20) - ((self.time_sec % cycle) * speed)
                if self.banner_pos in ("top_center", "top_left", "top_right"):
                    by_pos = vy + 8
                elif self.banner_pos == "bottom_center":
                    by_pos = vy + vh - th - 18
                else:
                    by_pos = vy + (vh - th) / 2

            # --- FLOATING WAVE (អណ្តែតចុះឡើងថ្នមៗ) ---
            elif self.banner_anim == "float_wave":
                if self.banner_pos == "top_left":
                    bx_pos = vx + 14
                    by_base = vy + 8
                elif self.banner_pos == "top_right":
                    bx_pos = vx + vw - tw - 24
                    by_base = vy + 8
                elif self.banner_pos == "bottom_center":
                    bx_pos = vx + (vw - tw) / 2
                    by_base = vy + vh - th - 20
                elif self.banner_pos == "center":
                    bx_pos = vx + (vw - tw) / 2
                    by_base = vy + (vh - th) / 2
                else:
                    bx_pos = vx + (vw - tw) / 2
                    by_base = vy + 8
                by_pos = by_base + math.sin(self.time_sec * 3.5) * (vh * 0.07)

            # --- CINEMATIC FADE ---
            elif self.banner_anim == "fade":
                alpha_mult = 0.3 + 0.7 * abs(math.sin(self.time_sec * 1.8))
                if self.banner_pos == "top_left":
                    bx_pos = vx + 14
                    by_pos = vy + 8
                elif self.banner_pos == "top_right":
                    bx_pos = vx + vw - tw - 24
                    by_pos = vy + 8
                elif self.banner_pos == "bottom_center":
                    bx_pos = vx + (vw - tw) / 2
                    by_pos = vy + vh - th - 20
                elif self.banner_pos == "center":
                    bx_pos = vx + (vw - tw) / 2
                    by_pos = vy + (vh - th) / 2
                else:
                    bx_pos = vx + (vw - tw) / 2
                    by_pos = vy + 8

            # --- BREATHING PULSE ---
            elif self.banner_anim == "pulse":
                alpha_mult = 0.6 + 0.4 * (0.5 + 0.5 * math.sin(self.time_sec * 3.0))
                bx_pos = vx + (vw - tw) / 2
                by_pos = vy + 8

            # --- BOUNCE REVEAL ---
            elif self.banner_anim == "bounce":
                b_sub = self.time_sec % 2.5
                alpha_mult = min(1.0, b_sub / 0.2)
                bx_pos = vx + (vw - tw) / 2
                by_pos = vy + 8

            # --- STATIC ---
            else:
                if self.banner_pos == "top_left":
                    bx_pos = vx + 14
                    by_pos = vy + 8
                elif self.banner_pos == "top_right":
                    bx_pos = vx + vw - tw - 24
                    by_pos = vy + 8
                elif self.banner_pos == "bottom_center":
                    bx_pos = vx + (vw - tw) / 2
                    by_pos = vy + vh - th - 20
                elif self.banner_pos == "center":
                    bx_pos = vx + (vw - tw) / 2
                    by_pos = vy + (vh - th) / 2
                else:
                    bx_pos = vx + (vw - tw) / 2
                    by_pos = vy + 8

            banner_rect = QRectF(bx_pos - 6, by_pos - 2, tw + 12, th + 4)
            final_alpha = int(255 * self.banner_opacity * alpha_mult)
            bg_pill = QColor(0, 0, 0, int(150 * (final_alpha / 255.0)))
            p.setBrush(QBrush(bg_pill))
            p.setPen(QPen(QColor(255, 255, 255, int(40 * (final_alpha / 255.0))), 1))
            p.drawRoundedRect(banner_rect, 4, 4)

            # Draw blur glow if banner_blur > 0
            if self.banner_blur > 0:
                for r in range(1, self.banner_blur + 1):
                    glow = QColor(b_color)
                    glow.setAlpha(int((final_alpha * 0.22) / r))
                    p.setPen(glow)
                    for dx, dy in [(-r, 0), (r, 0), (0, -r), (0, r), (-r, -r), (r, r)]:
                        p.drawText(banner_rect.translated(dx, dy), Qt.AlignmentFlag.AlignCenter, b_text)

            cur_col = QColor(b_color)
            cur_col.setAlpha(final_alpha)
            p.setPen(cur_col)
            p.drawText(banner_rect, Qt.AlignmentFlag.AlignCenter, b_text)

        # 3. Render Subtitle Dialogue
        sub_cycle = 3.6
        sub_t = self.time_sec % sub_cycle
        sub_active = sub_t < 3.0

        if sub_active:
            sub_fs = max(10, int(base_fs * self.sub_size_scale))
            sub_scale = 1.0
            sub_alpha = 1.0
            slide_off = 0.0

            if self.sub_anim == "pop_bounce":
                if sub_t < 0.12:
                    sub_scale = 0.75 + 0.40 * (sub_t / 0.12)
                    sub_alpha = min(1.0, sub_t / 0.08)
                elif sub_t < 0.22:
                    sub_scale = 1.15 - 0.15 * ((sub_t - 0.12) / 0.10)
                    sub_alpha = 1.0
                elif sub_t > 2.7:
                    sub_alpha = max(0.0, (3.0 - sub_t) / 0.3)
            elif self.sub_anim == "cinematic_fade":
                if sub_t < 0.35:
                    sub_alpha = sub_t / 0.35
                elif sub_t > 2.65:
                    sub_alpha = max(0.0, (3.0 - sub_t) / 0.35)
            elif self.sub_anim == "slide_up":
                if sub_t < 0.25:
                    sub_alpha = sub_t / 0.25
                    slide_off = 12.0 * (1.0 - (sub_t / 0.25))
                elif sub_t > 2.75:
                    sub_alpha = max(0.0, (3.0 - sub_t) / 0.25)
            elif self.sub_anim == "zoom_in":
                sub_scale = 0.82 + 0.18 * min(1.0, sub_t / 0.25)
                sub_alpha = min(1.0, sub_t / 0.2)
            elif self.sub_anim == "zoom_out":
                sub_scale = 1.18 - 0.18 * min(1.0, sub_t / 0.25)
                sub_alpha = min(1.0, sub_t / 0.2)
            elif self.sub_anim == "glow_pulse":
                sub_scale = 1.0 + 0.03 * math.sin(sub_t * 6.0)
            elif self.sub_anim == "shake_energy":
                sub_alpha = min(1.0, sub_t / 0.1)

            if self.sub_pos == 8:
                sy = vy + vh * 0.14
            elif self.sub_pos == 5:
                sy = vy + vh * 0.50
            else:
                sy = vy + vh * (0.83 - (self.sub_margin_scale - 1.0) * 0.05) + slide_off

            sub_col_map = {
                "cinema_white": (QColor("#FFFFFF"), QColor("#000000"), False),
                "cinema_yellow": (QColor("#FFF02B"), QColor("#000000"), False),
                "netflix_box": (QColor("#FFFFFF"), QColor("#000000"), True),
                "tiktok_cyan": (QColor("#00FFFF"), QColor("#000000"), False),
                "luxury_gold": (QColor("#FFD54B"), QColor("#151515"), False),
                "neon_green": (QColor("#39FF14"), QColor("#000000"), False),
                "hot_pink": (QColor("#FF2A85"), QColor("#000000"), False),
            }
            p_col, o_col, has_box = sub_col_map.get(self.preset_key, (QColor("#FFFFFF"), QColor("#000000"), False))

            eff_font_size = max(9, int(sub_fs * sub_scale))
            s_font = QFont(self.font_name, eff_font_size)
            s_font.setBold(self.sub_bold)

            khmer_line = "«សូមស្វាគមន៍មកកាន់ការទស្សនាភាពយន្តខ្មែរ!»"
            dual_line = "Welcome to the cinema experience!"

            lines_to_draw = []
            if self.sub_mode == "dual":
                lines_to_draw.append((dual_line, QFont("Arial", max(8, int(eff_font_size * 0.72))), QColor("#E2E8F0")))
                lines_to_draw.append((khmer_line, s_font, p_col))
            elif self.sub_mode == "original":
                lines_to_draw.append((dual_line, QFont("Arial", eff_font_size), QColor("#FFFFFF")))
            else:
                lines_to_draw.append((khmer_line, s_font, p_col))

            tot_sub_h = 0
            for txt, fnt, _ in lines_to_draw:
                p.setFont(fnt)
                tot_sub_h += p.fontMetrics().height() + 2

            cur_y = sy - tot_sub_h / 2

            for txt, fnt, col in lines_to_draw:
                p.setFont(fnt)
                tfm = p.fontMetrics()
                ltw = tfm.horizontalAdvance(txt)
                lth = tfm.height()
                sub_rect = QRectF(vx + (vw - ltw) / 2 - 8, cur_y, ltw + 16, lth + 4)

                alpha_int = int(255 * sub_alpha)
                if has_box:
                    p.setBrush(QBrush(QColor(0, 0, 0, int(180 * sub_alpha))))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawRoundedRect(sub_rect, 4, 4)

                if self.sub_blur > 0:
                    for r in range(1, self.sub_blur + 1):
                        g_col = QColor(col)
                        g_col.setAlpha(int((alpha_int * 0.25) / r))
                        p.setPen(g_col)
                        for dx, dy in [(-r, 0), (r, 0), (0, -r), (0, r)]:
                            p.drawText(sub_rect.translated(dx, dy), Qt.AlignmentFlag.AlignCenter, txt)

                out_color = QColor(0, 0, 0, alpha_int)
                p.setPen(out_color)
                for dx, dy in [(-1.5, 0), (1.5, 0), (0, -1.5), (0, 1.5), (-1, -1), (1, 1), (-1, 1), (1, -1)]:
                    p.drawText(sub_rect.translated(dx, dy), Qt.AlignmentFlag.AlignCenter, txt)

                main_col = QColor(col)
                main_col.setAlpha(alpha_int)
                p.setPen(main_col)
                p.drawText(sub_rect, Qt.AlignmentFlag.AlignCenter, txt)
                cur_y += lth + 4

        # 4. Top Badges
        badge_bg = QColor(15, 23, 42, 215)
        p.setBrush(QBrush(badge_bg))
        p.setPen(QPen(QColor("#334155"), 1))

        v_tag = self.video_label_text
        p.setFont(QFont("Khmer OS Battambang", 8, QFont.Weight.Bold))
        v_tag_w = p.fontMetrics().horizontalAdvance(v_tag) + 14
        p.drawRoundedRect(QRectF(vx + 6, vy + 6, v_tag_w, 20), 4, 4)
        p.setPen(QColor("#38BDF8"))
        p.drawText(QRectF(vx + 6, vy + 6, v_tag_w, 20), Qt.AlignmentFlag.AlignCenter, v_tag)

        play_txt = "⏸️ កំពុងចាក់ (Live)" if self.is_playing else "▶️ បានផ្អាក (Paused)"
        play_w = p.fontMetrics().horizontalAdvance(play_txt) + 14
        play_rect = QRectF(vx + vw - play_w - 6, vy + 6, play_w, 20)
        p.setBrush(QBrush(badge_bg))
        p.setPen(QPen(QColor("#10B981") if self.is_playing else QColor("#F59E0B"), 1))
        p.drawRoundedRect(play_rect, 4, 4)
        p.setPen(QColor("#34D399") if self.is_playing else QColor("#FCD34D"))
        p.drawText(play_rect, Qt.AlignmentFlag.AlignCenter, play_txt)

        p.end()


# ==============================================================================
# RESPONSIVE SUBTITLE & MOTION STUDIO DIALOG
# ==============================================================================

class SubtitleStyleDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🎨 កំណត់ពុម្ពអក្សរ & ម៉ូដចលនាអក្សរលើវីដេអូ (Text & Motion Studio)")

        # Auto-fit screen resolution so Save button NEVER disappears on smaller displays/laptops
        screen = QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1280, 720)
        dlg_w = min(820, max(680, int(avail.width() * 0.85)))
        dlg_h = min(660, max(520, int(avail.height() * 0.88)))
        self.resize(dlg_w, dlg_h)
        self.setModal(True)

        cfg = load_config()
        self.current_mode = cfg.get("subtitle_mode", "khmer")
        if parent and hasattr(parent, 'mode_combo') and parent.mode_combo:
            self.current_mode = parent.mode_combo.currentData() or self.current_mode

        self.current_font = cfg.get("subtitle_font", "Khmer OS Battambang")
        self.current_preset = cfg.get("subtitle_preset", "cinema_white")
        self.current_size_scale = float(cfg.get("subtitle_size_scale", 1.0))
        self.current_margin_scale = float(cfg.get("subtitle_margin_scale", 1.0))
        self.current_alignment = int(cfg.get("subtitle_alignment", 2))
        self.current_bold = bool(cfg.get("subtitle_bold", True))
        self.current_anim = cfg.get("subtitle_animation", "pop_bounce")
        self.sub_blur = int(cfg.get("subtitle_blur", 0))

        # Video Banner / Floating Text
        self.banner_enabled = bool(cfg.get("video_banner_enabled", False))
        self.banner_text = cfg.get("video_banner_text", "")
        self.banner_pos = cfg.get("video_banner_pos", "top_center")
        self.banner_anim = cfg.get("video_banner_anim", "bounce_dvd")
        self.banner_style = cfg.get("video_banner_style", "gold")
        self.banner_blur = int(cfg.get("video_banner_blur", 0))
        self.banner_opacity = float(cfg.get("video_banner_opacity", 1.0))

        self.init_ui()

        # Load video snapshot from parent if video is currently loaded
        video_p = None
        if parent and hasattr(parent, 'current_video_path') and parent.current_video_path:
            video_p = parent.current_video_path
        self.preview_canvas.set_video_snapshot(video_p)
        self.update_live_preview()

    def init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(14, 10, 14, 10)
        root_layout.setSpacing(6)

        # 1. Header Frame (Compact)
        header = QFrame()
        header.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1E293B, stop:1 #0F172A);
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 4px 10px;
            }
        """)
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(2, 2, 2, 2)
        h_layout.setSpacing(8)

        title_lbl = QLabel("🎨 កំណត់ម៉ូដ & ចលនាអក្សរលើវីដេអូ (Text & Motion Studio)")
        title_lbl.setStyleSheet("font-size: 12px; font-weight: bold; color: #FCD34D;")
        desc_lbl = QLabel("👁️ ផ្ទាំងខាងក្រោមបង្ហាញចលនាផ្ទាល់ (Live 30 FPS Preview)")
        desc_lbl.setStyleSheet("font-size: 10px; color: #94A3B8;")

        h_layout.addWidget(title_lbl)
        h_layout.addStretch()
        h_layout.addWidget(desc_lbl)
        root_layout.addWidget(header)

        # 2. Live Motion Video Preview Canvas
        self.preview_canvas = MotionPreviewCanvas(self)
        root_layout.addWidget(self.preview_canvas)

        # 3. Settings Tabs (Inside a responsive QScrollArea so controls fit on ANY screen)
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background: #0F172A;
                width: 8px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: #475569;
                border-radius: 4px;
                min-height: 20px;
            }
            QScrollBar::handle:vertical:hover {
                background: #64748B;
            }
        """)

        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #334155;
                background: rgba(15, 23, 42, 0.7);
                border-radius: 6px;
                padding: 4px;
            }
            QTabBar::tab {
                background: #1E293B;
                color: #94A3B8;
                padding: 6px 14px;
                font-weight: bold;
                font-size: 11px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                margin-right: 4px;
                border: 1px solid #334155;
            }
            QTabBar::tab:selected {
                background: #334155;
                color: #FCD34D;
                border-bottom: 2px solid #F59E0B;
            }
        """)

        combo_style = "font-size: 11px; padding: 2px 8px; background: #1E293B; color: white; border: 1px solid #475569; border-radius: 5px;"
        input_style = "font-size: 11px; padding: 3px 8px; background: #1E293B; color: #FCD34D; border: 1px solid #475569; border-radius: 5px;"

        # -------------------------------------------------------------
        # TAB 1: Subtitle & Dialogues
        # -------------------------------------------------------------
        tab_sub = QWidget()
        form_layout = QGridLayout(tab_sub)
        form_layout.setContentsMargins(8, 6, 8, 6)
        form_layout.setSpacing(6)

        # Row 0: Mode
        mode_lbl = QLabel("📝 ទម្រង់បង្ហាញ (Display Mode):")
        mode_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #34D399;")
        self.mode_combo_dlg = QComboBox()
        self.mode_combo_dlg.addItem("🇰🇭 អក្សរខ្មែរតែមួយ (Khmer Only)", "khmer")
        self.mode_combo_dlg.addItem("🌐 ពីរភាសា (Dual - អក្សរដើម + ខ្មែរ)", "dual")
        self.mode_combo_dlg.addItem("🔤 ភាសាដើមតែមួយ (Original Only)", "original")
        self.mode_combo_dlg.setFixedHeight(26)
        self.mode_combo_dlg.setStyleSheet(combo_style)
        idx_m = self.mode_combo_dlg.findData(self.current_mode)
        if idx_m >= 0:
            self.mode_combo_dlg.setCurrentIndex(idx_m)
        self.mode_combo_dlg.currentIndexChanged.connect(self.update_live_preview)
        form_layout.addWidget(mode_lbl, 0, 0)
        form_layout.addWidget(self.mode_combo_dlg, 0, 1)

        # Row 1: Font Family
        font_lbl = QLabel("🔤 ពុម្ពអក្សរខ្មែរ (Font):")
        font_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #38BDF8;")
        self.font_combo = QComboBox()
        self.font_combo.addItem("🌟 Khmer OS Battambang (ណែនាំ - ស្អាតដាច់គេ)", "Khmer OS Battambang")
        self.font_combo.addItem("✨ Khmer OS Siemreap (រលូន ទន់ភ្លន់)", "Khmer OS Siemreap")
        self.font_combo.addItem("🏛️ Khmer OS Muol Light (ក្បាលធំ អក្សរមូល)", "Khmer OS Muol Light")
        self.font_combo.addItem("🇰🇭 Khmer OS (អក្សរជាតិ ផ្លូវការ)", "Khmer OS")
        self.font_combo.addItem("📱 Leelawadee UI (ទំនើប ស្រឡះភ្នែក)", "Leelawadee UI")
        self.font_combo.addItem("💻 Khmer UI (Windows Default)", "Khmer UI")
        self.font_combo.setFixedHeight(26)
        self.font_combo.setStyleSheet(combo_style)
        idx_f = self.font_combo.findData(self.current_font)
        if idx_f >= 0:
            self.font_combo.setCurrentIndex(idx_f)
        else:
            self.font_combo.setCurrentIndex(0)
        self.font_combo.currentIndexChanged.connect(self.update_live_preview)
        form_layout.addWidget(font_lbl, 1, 0)
        form_layout.addWidget(self.font_combo, 1, 1)

        # Row 2: Preset
        style_lbl = QLabel("🎨 ម៉ូដពណ៌ & ស្រមោល (Preset):")
        style_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #F59E0B;")
        self.preset_combo = QComboBox()
        self.preset_combo.addItem("🎬 ស សំបកខ្មៅ (Cinema White - ណែនាំ)", "cinema_white")
        self.preset_combo.addItem("🌟 លឿង សំបកខ្មៅ (Classic Film Yellow)", "cinema_yellow")
        self.preset_combo.addItem("⬛ ប្រអប់ខ្មៅថ្លា (Netflix Semi-transparent Box)", "netflix_box")
        self.preset_combo.addItem("🔥 Cyan TikTok / Reels (បៃតងសមុទ្រ)", "tiktok_cyan")
        self.preset_combo.addItem("👑 ពណ៌មាសប្រណិត (Luxury Gold)", "luxury_gold")
        self.preset_combo.addItem("🌿 បៃតងស្រស់ (Neon Lime Green)", "neon_green")
        self.preset_combo.addItem("💖 ផ្កាឈូកទាក់ទាញ (Vibrant Pink)", "hot_pink")
        self.preset_combo.setFixedHeight(26)
        self.preset_combo.setStyleSheet(combo_style)
        idx_p = self.preset_combo.findData(self.current_preset)
        if idx_p >= 0:
            self.preset_combo.setCurrentIndex(idx_p)
        else:
            self.preset_combo.setCurrentIndex(0)
        self.preset_combo.currentIndexChanged.connect(self.update_live_preview)
        form_layout.addWidget(style_lbl, 2, 0)
        form_layout.addWidget(self.preset_combo, 2, 1)

        # Row 3: Subtitle Animation
        anim_lbl = QLabel("💥 ចលនាបង្ហាញ Subtitle (Animation):")
        anim_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #EC4899;")
        self.anim_combo = QComboBox()
        self.anim_combo.addItem("💥 ស្ទុះលោតទាក់ទាញ (Pop-up Bounce - CapCut / TikTok)", "pop_bounce")
        self.anim_combo.addItem("🎬 ស្រទន់រលាយចូល-ចេញ (Cinematic Dissolve / Fade)", "cinematic_fade")
        self.anim_combo.addItem("⬆️ អណ្តែតរុញឡើងលើ (Smooth Slide Up)", "slide_up")
        self.anim_combo.addItem("🔍 រំលេចពង្រីកចូល (Zoom In Reveal)", "zoom_in")
        self.anim_combo.addItem("🔎 ពង្រួមទំហំចូល (Zoom Out Impact)", "zoom_out")
        self.anim_combo.addItem("✨ ភ្លឺរលោងដកដង្ហើម (Glow Breathing Pulse)", "glow_pulse")
        self.anim_combo.addItem("⚡ ញ័ររំញោចថាមពល (Dynamic Shake / Energy)", "shake_energy")
        self.anim_combo.addItem("📌 គ្មានចលនា (Static / ធម្មតា)", "none")
        self.anim_combo.setFixedHeight(26)
        self.anim_combo.setStyleSheet(combo_style)
        idx_a = self.anim_combo.findData(self.current_anim)
        if idx_a >= 0:
            self.anim_combo.setCurrentIndex(idx_a)
        else:
            self.anim_combo.setCurrentIndex(0)
        self.anim_combo.currentIndexChanged.connect(self.update_live_preview)
        form_layout.addWidget(anim_lbl, 3, 0)
        form_layout.addWidget(self.anim_combo, 3, 1)

        # Row 4: Position
        pos_lbl = QLabel("📍 ទីតាំងបង្ហាញ (Position):")
        pos_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #FB7185;")
        self.pos_combo = QComboBox()
        self.pos_combo.addItem("បាតក្រោមវីដេអូ (Bottom - ណែនាំទូទៅ)", 2)
        self.pos_combo.addItem("កណ្តាលវីដេអូ (Center / Middle)", 5)
        self.pos_combo.addItem("ផ្នែកខាងលើ (Top Header)", 8)
        self.pos_combo.setFixedHeight(26)
        self.pos_combo.setStyleSheet(combo_style)
        idx_pos = self.pos_combo.findData(self.current_alignment)
        if idx_pos >= 0:
            self.pos_combo.setCurrentIndex(idx_pos)
        self.pos_combo.currentIndexChanged.connect(self.update_live_preview)
        form_layout.addWidget(pos_lbl, 4, 0)
        form_layout.addWidget(self.pos_combo, 4, 1)

        # Row 5: Size Scale
        size_lbl = QLabel("📏 ទំហំអក្សរ (Size Scale):")
        size_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #38BDF8;")
        self.size_combo = QComboBox()
        self.size_combo.addItem("ស្វ័យប្រវត្តិ (Auto 100% - សមាមាត្រតាមវីដេអូ)", 1.0)
        self.size_combo.addItem("តូចល្មម (Small 85%)", 0.85)
        self.size_combo.addItem("ធំបន្តិច (Large 115%)", 1.15)
        self.size_combo.addItem("ធំច្បាស់ (Extra Large 130%)", 1.30)
        self.size_combo.addItem("ធំខ្លាំង (Huge 150%)", 1.50)
        self.size_combo.setFixedHeight(26)
        self.size_combo.setStyleSheet(combo_style)
        for i in range(self.size_combo.count()):
            if abs(self.size_combo.itemData(i) - self.current_size_scale) < 0.05:
                self.size_combo.setCurrentIndex(i)
                break
        self.size_combo.currentIndexChanged.connect(self.update_live_preview)
        form_layout.addWidget(size_lbl, 5, 0)
        form_layout.addWidget(self.size_combo, 5, 1)

        # Row 6: Vertical Margin
        margin_lbl = QLabel("📐 កម្ពស់លើកឡើង (Vertical Margin):")
        margin_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #A78BFA;")
        self.margin_combo = QComboBox()
        self.margin_combo.addItem("កម្រិតធម្មតា (បាតក្រោម 8.8% - ណែនាំ)", 1.0)
        self.margin_combo.addItem("លើកខ្ពស់បន្តិច (12% - ផុតបាតក្រោម)", 1.25)
        self.margin_combo.addItem("លើកខ្ពស់ខ្លាំង (16% - សម្រាប់ TikTok / Reels)", 1.50)
        self.margin_combo.addItem("កៀកបាតក្រោម (6% - Low Margin)", 0.75)
        self.margin_combo.setFixedHeight(26)
        self.margin_combo.setStyleSheet(combo_style)
        for i in range(self.margin_combo.count()):
            if abs(self.margin_combo.itemData(i) - self.current_margin_scale) < 0.05:
                self.margin_combo.setCurrentIndex(i)
                break
        self.margin_combo.currentIndexChanged.connect(self.update_live_preview)
        form_layout.addWidget(margin_lbl, 6, 0)
        form_layout.addWidget(self.margin_combo, 6, 1)

        # Row 7: Subtitle Blur
        sub_blur_lbl = QLabel("🌫️ កម្រិតព្រាល Subtitle (Blur):")
        sub_blur_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #94A3B8;")
        self.sub_blur_combo = QComboBox()
        self.sub_blur_combo.addItem("💎 គ្មាន (ច្បាស់ម៉ត់ - Sharp 0px)", 0)
        self.sub_blur_combo.addItem("🌫️ ព្រាលស្រទន់ (Soft Blur 1px)", 1)
        self.sub_blur_combo.addItem("🌫️ ព្រាលមធ្យម (Medium Blur 2px)", 2)
        self.sub_blur_combo.setFixedHeight(26)
        self.sub_blur_combo.setStyleSheet(combo_style)
        idx_sb = self.sub_blur_combo.findData(self.sub_blur)
        if idx_sb >= 0:
            self.sub_blur_combo.setCurrentIndex(idx_sb)
        self.sub_blur_combo.currentIndexChanged.connect(self.update_live_preview)
        form_layout.addWidget(sub_blur_lbl, 7, 0)
        form_layout.addWidget(self.sub_blur_combo, 7, 1)

        # Row 8: Bold Checkbox
        self.bold_check = QCheckBox("☑️ ធ្វើឱ្យអក្សរដិតច្បាស់ (Bold Font - ងាយស្រួលមើលលើគ្រប់វីដេអូ)")
        self.bold_check.setChecked(self.current_bold)
        self.bold_check.setStyleSheet("font-size: 11px; font-weight: bold; color: #FCD34D;")
        self.bold_check.toggled.connect(self.update_live_preview)
        form_layout.addWidget(self.bold_check, 8, 1)

        self.tabs.addTab(tab_sub, "📝 ម៉ូដ & ចលនា Subtitle")

        # -------------------------------------------------------------
        # TAB 2: Video Title Banner & Dynamic Motion Overlay
        # -------------------------------------------------------------
        tab_banner = QWidget()
        b_layout = QGridLayout(tab_banner)
        b_layout.setContentsMargins(8, 6, 8, 6)
        b_layout.setSpacing(6)

        # Checkbox Enable Banner
        self.banner_check = QCheckBox("🏷️ បើកដំណើរការអក្សរបដាលើវីដេអូ (Enable Video Banner / Floating Text)")
        self.banner_check.setChecked(self.banner_enabled)
        self.banner_check.setStyleSheet("font-size: 12px; font-weight: bold; color: #FCD34D;")
        self.banner_check.toggled.connect(self.update_live_preview)
        b_layout.addWidget(self.banner_check, 0, 0, 1, 2)

        # Row 1: Banner Text
        b_text_lbl = QLabel("✍️ អក្សរលើបដា (Banner Text):")
        b_text_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #38BDF8;")
        self.banner_text_input = QLineEdit()
        self.banner_text_input.setPlaceholderText("ឧ. រឿង៖ កំពូលអ្នកស៊ើបការណ៍ | ភាគទី ០១ ឬ ឈ្មោះ Channel...")
        self.banner_text_input.setText(self.banner_text)
        self.banner_text_input.setFixedHeight(26)
        self.banner_text_input.setStyleSheet(input_style)
        self.banner_text_input.textChanged.connect(self.update_live_preview)
        b_layout.addWidget(b_text_lbl, 1, 0)
        b_layout.addWidget(self.banner_text_input, 1, 1)

        # Row 2: Banner Animation
        b_anim_lbl = QLabel("🌊 ចលនាអក្សរលើវីដេអូ (Motion Style):")
        b_anim_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #34D399;")
        self.banner_anim_combo = QComboBox()
        self.banner_anim_combo.addItem("🎾 លោតចុះឡើងពេញវីដេអូ (Bouncing DVD Across Screen)", "bounce_dvd")
        self.banner_anim_combo.addItem("🔀 លោតប្តូរទីតាំងពេញវីដេអូ (Random Jump Across Video)", "jump_random")
        self.banner_anim_combo.addItem("🌊 អណ្តែតចុះឡើងថ្នមៗ (Gentle Floating Wave)", "float_wave")
        self.banner_anim_combo.addItem("📜 អក្សររត់រំកិលពីស្តាំទៅឆ្វេង (Continuous Marquee)", "marquee")
        self.banner_anim_combo.addItem("🎬 ស្រទន់រលាយចេញ-ចូល (Cinematic Fade In & Out)", "fade")
        self.banner_anim_combo.addItem("✨ ភ្លឺរលោងដកដង្ហើម (Breathing Glow Pulse)", "pulse")
        self.banner_anim_combo.addItem("💥 ស្ទុះលោតរំលេច (Bounce In & Stay)", "bounce")
        self.banner_anim_combo.addItem("📌 ស្ងៀមរឹងមាំ (Static Clean Banner)", "static")
        self.banner_anim_combo.setFixedHeight(26)
        self.banner_anim_combo.setStyleSheet(combo_style)
        idx_ba = self.banner_anim_combo.findData(self.banner_anim)
        if idx_ba >= 0:
            self.banner_anim_combo.setCurrentIndex(idx_ba)
        else:
            self.banner_anim_combo.setCurrentIndex(0)
        self.banner_anim_combo.currentIndexChanged.connect(self.update_live_preview)
        b_layout.addWidget(b_anim_lbl, 2, 0)
        b_layout.addWidget(self.banner_anim_combo, 2, 1)

        # Row 3: Banner Position
        b_pos_lbl = QLabel("📍 ទីតាំងគោល (Position):")
        b_pos_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #FB7185;")
        self.banner_pos_combo = QComboBox()
        self.banner_pos_combo.addItem("លើបង្អស់កណ្តាល (Top Header Banner - ណែនាំ)", "top_center")
        self.banner_pos_combo.addItem("លើបង្អស់ឆ្វេង (Top Left)", "top_left")
        self.banner_pos_combo.addItem("លើបង្អស់ស្តាំ (Top Right)", "top_right")
        self.banner_pos_combo.addItem("កណ្តាលវីដេអូ (Middle Center - Watermark)", "center")
        self.banner_pos_combo.addItem("បាតក្រោមកណ្តាល (Bottom Above Subtitles)", "bottom_center")
        self.banner_pos_combo.setFixedHeight(26)
        self.banner_pos_combo.setStyleSheet(combo_style)
        idx_bp = self.banner_pos_combo.findData(self.banner_pos)
        if idx_bp >= 0:
            self.banner_pos_combo.setCurrentIndex(idx_bp)
        self.banner_pos_combo.currentIndexChanged.connect(self.update_live_preview)
        b_layout.addWidget(b_pos_lbl, 3, 0)
        b_layout.addWidget(self.banner_pos_combo, 3, 1)

        # Row 4: Banner Style / Color
        b_col_lbl = QLabel("🎨 ម៉ូដពណ៌បដា (Banner Style):")
        b_col_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #F59E0B;")
        self.banner_style_combo = QComboBox()
        self.banner_style_combo.addItem("👑 មាសរាជវាំង (Royal Gold with Shadow)", "gold")
        self.banner_style_combo.addItem("🌟 លឿងរំលេច (Cinema Yellow)", "yellow")
        self.banner_style_combo.addItem("❄️ សស្អាតបរិសុទ្ធ (Pure White Glow)", "white")
        self.banner_style_combo.addItem("💎 ខៀវសមុទ្រ (Ocean Cyan)", "cyan")
        self.banner_style_combo.addItem("🔥 ក្រហមភ្លើង (Fiery Crimson)", "red")
        self.banner_style_combo.setFixedHeight(26)
        self.banner_style_combo.setStyleSheet(combo_style)
        idx_bs = self.banner_style_combo.findData(self.banner_style)
        if idx_bs >= 0:
            self.banner_style_combo.setCurrentIndex(idx_bs)
        self.banner_style_combo.currentIndexChanged.connect(self.update_live_preview)
        b_layout.addWidget(b_col_lbl, 4, 0)
        b_layout.addWidget(self.banner_style_combo, 4, 1)

        # Row 5: Banner Blur (ច្បាស់ ឬ ព្រាល)
        b_blur_lbl = QLabel("🌫️ កម្រិតព្រាល / ច្បាស់ (Blur / Clarity):")
        b_blur_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #94A3B8;")
        self.banner_blur_combo = QComboBox()
        self.banner_blur_combo.addItem("💎 គ្មាន (ច្បាស់ម៉ត់ - Sharp 0px)", 0)
        self.banner_blur_combo.addItem("🌫️ ព្រាលស្រទន់ (Soft Blur 1px)", 1)
        self.banner_blur_combo.addItem("🌫️ ព្រាលមធ្យម (Medium Blur 2px)", 2)
        self.banner_blur_combo.addItem("🌫️ ព្រាលខ្លាំង (Heavy Blur 4px)", 4)
        self.banner_blur_combo.addItem("🌫️ ព្រាលខ្លាំងណាស់ (Max Blur 6px)", 6)
        self.banner_blur_combo.setFixedHeight(26)
        self.banner_blur_combo.setStyleSheet(combo_style)
        idx_bbl = self.banner_blur_combo.findData(self.banner_blur)
        if idx_bbl >= 0:
            self.banner_blur_combo.setCurrentIndex(idx_bbl)
        self.banner_blur_combo.currentIndexChanged.connect(self.update_live_preview)
        b_layout.addWidget(b_blur_lbl, 5, 0)
        b_layout.addWidget(self.banner_blur_combo, 5, 1)

        # Row 6: Banner Opacity (ច្បាស់ដិត ឬ ថ្លា)
        b_op_lbl = QLabel("👁️ កម្រិតច្បាស់ / ថ្លា (Opacity):")
        b_op_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #38BDF8;")
        self.banner_opacity_combo = QComboBox()
        self.banner_opacity_combo.addItem("💯 100% ច្បាស់ដិត (Solid Opaque)", 1.0)
        self.banner_opacity_combo.addItem("85% ដិតច្បាស់ (Standard)", 0.85)
        self.banner_opacity_combo.addItem("65% ថ្លាល្មម (Semi-transparent)", 0.65)
        self.banner_opacity_combo.addItem("45% ថ្លា Watermark (Ghost Overlay)", 0.45)
        self.banner_opacity_combo.addItem("25% ថ្លាស្រាល (Subtle Protection)", 0.25)
        self.banner_opacity_combo.setFixedHeight(26)
        self.banner_opacity_combo.setStyleSheet(combo_style)
        for i in range(self.banner_opacity_combo.count()):
            if abs(self.banner_opacity_combo.itemData(i) - self.banner_opacity) < 0.05:
                self.banner_opacity_combo.setCurrentIndex(i)
                break
        self.banner_opacity_combo.currentIndexChanged.connect(self.update_live_preview)
        b_layout.addWidget(b_op_lbl, 6, 0)
        b_layout.addWidget(self.banner_opacity_combo, 6, 1)

        # Tip Label
        tip_lbl = QLabel("💡 គន្លឹះ៖ អាចជ្រើសរើសចលនា «លោតចុះឡើងពេញវីដេអូ» ឬ «លោតប្តូរទីតាំង» រួមទាំងសារ៉េកម្រិត «ព្រាល ឬច្បាស់» សម្រាប់ការពារការលួចចម្លងវីដេអូ ឬបង្កើត Effect ទាក់ទាញ។")
        tip_lbl.setWordWrap(True)
        tip_lbl.setStyleSheet("font-size: 10px; color: #94A3B8; font-style: italic; padding: 2px;")
        b_layout.addWidget(tip_lbl, 7, 0, 1, 2)

        self.tabs.addTab(tab_banner, "🎬 បដាអក្សរលើវីដេអូ (Title Banner & Floating Text)")
        scroll_area.setWidget(self.tabs)
        root_layout.addWidget(scroll_area, 1)

        # 4. PINNED BOTTOM ACTION FRAME (ALWAYS VISIBLE & ACCESSIBLE ON ANY SCREEN RESOLUTION)
        bottom_frame = QFrame()
        bottom_frame.setStyleSheet("""
            QFrame {
                background: #0B1120;
                border-top: 1px solid #334155;
                border-radius: 4px;
                padding-top: 4px;
            }
        """)
        btn_row = QHBoxLayout(bottom_frame)
        btn_row.setContentsMargins(6, 4, 6, 2)
        btn_row.setSpacing(10)

        self.reset_btn = QPushButton("🔄 កំណត់លំនាំដើម")
        self.reset_btn.setFixedHeight(30)
        self.reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_btn.setStyleSheet("""
            QPushButton {
                background: #334155;
                color: #CBD5E1;
                font-weight: bold;
                font-size: 11px;
                border-radius: 6px;
                padding: 4px 12px;
                border: 1px solid #475569;
            }
            QPushButton:hover { background: #475569; color: white; }
        """)
        self.reset_btn.clicked.connect(self.reset_to_defaults)

        self.cancel_btn = QPushButton("✕ បោះបង់")
        self.cancel_btn.setFixedHeight(30)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.setStyleSheet("""
            QPushButton {
                background: #1E293B;
                color: #94A3B8;
                font-weight: bold;
                font-size: 11px;
                border-radius: 6px;
                padding: 4px 12px;
                border: 1px solid #334155;
            }
            QPushButton:hover { background: #334155; color: white; }
        """)
        self.cancel_btn.clicked.connect(self.reject)

        self.save_btn = QPushButton("✓ រក្សាទុក & អនុវត្ត")
        self.save_btn.setFixedHeight(30)
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10B981, stop:1 #059669);
                color: white;
                font-weight: bold;
                font-size: 12px;
                border-radius: 6px;
                padding: 4px 20px;
                border: 1px solid #10B981;
            }
            QPushButton:hover { background: #059669; }
        """)
        self.save_btn.clicked.connect(self.save_settings)

        btn_row.addWidget(self.reset_btn)
        btn_row.addStretch()
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.save_btn)
        root_layout.addWidget(bottom_frame)

    def update_live_preview(self):
        # Forward all updated settings to the live 30 FPS Motion Preview Canvas
        self.preview_canvas.sub_mode = self.mode_combo_dlg.currentData() or "khmer"
        self.preview_canvas.font_name = self.font_combo.currentData() or "Khmer OS Battambang"
        self.preview_canvas.preset_key = self.preset_combo.currentData() or "cinema_white"
        self.preview_canvas.sub_anim = self.anim_combo.currentData() or "pop_bounce"
        self.preview_canvas.sub_pos = int(self.pos_combo.currentData() or 2)
        self.preview_canvas.sub_size_scale = float(self.size_combo.currentData() or 1.0)
        self.preview_canvas.sub_margin_scale = float(self.margin_combo.currentData() or 1.0)
        self.preview_canvas.sub_bold = self.bold_check.isChecked()
        self.preview_canvas.sub_blur = int(self.sub_blur_combo.currentData() or 0)

        self.preview_canvas.banner_enabled = self.banner_check.isChecked()
        self.preview_canvas.banner_text = self.banner_text_input.text().strip()
        self.preview_canvas.banner_anim = self.banner_anim_combo.currentData() or "bounce_dvd"
        self.preview_canvas.banner_pos = self.banner_pos_combo.currentData() or "top_center"
        self.preview_canvas.banner_style = self.banner_style_combo.currentData() or "gold"
        self.preview_canvas.banner_blur = int(self.banner_blur_combo.currentData() or 0)
        self.preview_canvas.banner_opacity = float(self.banner_opacity_combo.currentData() or 1.0)

        self.preview_canvas.update()

    def reset_to_defaults(self):
        self.mode_combo_dlg.setCurrentIndex(0)
        idx_f = self.font_combo.findData("Khmer OS Battambang")
        if idx_f >= 0:
            self.font_combo.setCurrentIndex(idx_f)
        idx_p = self.preset_combo.findData("cinema_white")
        if idx_p >= 0:
            self.preset_combo.setCurrentIndex(idx_p)
        idx_a = self.anim_combo.findData("pop_bounce")
        if idx_a >= 0:
            self.anim_combo.setCurrentIndex(idx_a)
        self.pos_combo.setCurrentIndex(0)
        self.size_combo.setCurrentIndex(0)
        self.margin_combo.setCurrentIndex(0)
        self.sub_blur_combo.setCurrentIndex(0)
        self.bold_check.setChecked(True)

        self.banner_check.setChecked(False)
        self.banner_text_input.clear()
        self.banner_anim_combo.setCurrentIndex(0)
        self.banner_pos_combo.setCurrentIndex(0)
        self.banner_style_combo.setCurrentIndex(0)
        self.banner_blur_combo.setCurrentIndex(0)
        self.banner_opacity_combo.setCurrentIndex(0)

        self.update_live_preview()

    def save_settings(self):
        cfg = load_config()
        chosen_mode = self.mode_combo_dlg.currentData() or "khmer"
        cfg["subtitle_mode"] = chosen_mode
        cfg["subtitle_font"] = self.font_combo.currentData() or "Khmer OS Battambang"
        cfg["subtitle_preset"] = self.preset_combo.currentData() or "cinema_white"
        cfg["subtitle_animation"] = self.anim_combo.currentData() or "pop_bounce"
        cfg["subtitle_alignment"] = int(self.pos_combo.currentData() or 2)
        cfg["subtitle_size_scale"] = float(self.size_combo.currentData() or 1.0)
        cfg["subtitle_margin_scale"] = float(self.margin_combo.currentData() or 1.0)
        cfg["subtitle_blur"] = int(self.sub_blur_combo.currentData() or 0)
        cfg["subtitle_bold"] = self.bold_check.isChecked()

        # Banner configuration
        cfg["video_banner_enabled"] = self.banner_check.isChecked()
        cfg["video_banner_text"] = self.banner_text_input.text().strip()
        cfg["video_banner_pos"] = self.banner_pos_combo.currentData() or "top_center"
        cfg["video_banner_anim"] = self.banner_anim_combo.currentData() or "bounce_dvd"
        cfg["video_banner_style"] = self.banner_style_combo.currentData() or "gold"
        cfg["video_banner_blur"] = int(self.banner_blur_combo.currentData() or 0)
        cfg["video_banner_opacity"] = float(self.banner_opacity_combo.currentData() or 1.0)
        save_config(cfg)

        # Stop preview timer when dialog closes
        if hasattr(self, 'preview_canvas') and hasattr(self.preview_canvas, 'timer'):
            self.preview_canvas.timer.stop()

        # Sync mode with parent main window if present
        if self.parent() and hasattr(self.parent(), 'mode_combo') and self.parent().mode_combo:
            idx = self.parent().mode_combo.findData(chosen_mode)
            if idx >= 0:
                self.parent().mode_combo.blockSignals(True)
                self.parent().mode_combo.setCurrentIndex(idx)
                self.parent().mode_combo.blockSignals(False)

        self.accept()

    def closeEvent(self, event):
        if hasattr(self, 'preview_canvas') and hasattr(self.preview_canvas, 'timer'):
            self.preview_canvas.timer.stop()
        super().closeEvent(event)

    def reject(self):
        if hasattr(self, 'preview_canvas') and hasattr(self.preview_canvas, 'timer'):
            self.preview_canvas.timer.stop()
        super().reject()


# ==============================================================================
# SUBTITLE BLUR MASK STUDIO (INTERACTIVE CANVAS & SETTINGS DIALOG)
# ==============================================================================

class BlurPreviewCanvas(QWidget):
    blur_changed = pyqtSignal(float, float, float, float)  # rx, ry, rw, rh
    position_changed = pyqtSignal(float, float)            # current_sec, duration_sec
    playback_state_changed = pyqtSignal(bool)             # is_playing

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 160)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)

        self.background_pixmap: Optional[QPixmap] = None
        self.blur_x: float = 0.04
        self.blur_y: float = 0.82
        self.blur_w: float = 0.92
        self.blur_h: float = 0.14
        self.blur_tint: bool = True
        self.blur_strength: int = 18

        self.is_dragging: bool = False
        self.drag_start_x: float = 0.0
        self.drag_start_y: float = 0.0

        # Video playback properties
        self.video_path: Optional[str] = None
        self.cap = None
        self.is_playing: bool = False
        self.fps: float = 25.0
        self.duration_sec: float = 0.0
        self.current_sec: float = 0.0
        self.total_frames: int = 0

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_timer_tick)

    def load_video(self, video_path: Optional[str]):
        self.cleanup()
        self.video_path = video_path

        if not video_path or not os.path.isfile(video_path):
            self.background_pixmap = None
            self.duration_sec = 0.0
            self.current_sec = 0.0
            self.position_changed.emit(0.0, 0.0)
            self.update()
            return

        # Check if static image file
        qimg = QImage(video_path)
        if not qimg.isNull():
            self.background_pixmap = QPixmap.fromImage(qimg)
            self.duration_sec = 0.0
            self.current_sec = 0.0
            self.position_changed.emit(0.0, 0.0)
            self.update()
            return

        # Open video with cv2 VideoCapture
        try:
            import cv2
            self.cap = cv2.VideoCapture(video_path)
            if self.cap.isOpened():
                fps_val = self.cap.get(cv2.CAP_PROP_FPS)
                self.fps = fps_val if (fps_val and 1.0 <= fps_val <= 120.0) else 25.0
                self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                self.duration_sec = (self.total_frames / self.fps) if self.fps > 0 else 0.0

                # Read first good frame (around 0.5s or 0.0s)
                self.cap.set(cv2.CAP_PROP_POS_MSEC, 500)
                ret, frame = self.cap.read()
                if not ret or frame is None or frame.size == 0:
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ret, frame = self.cap.read()

                if ret and frame is not None and frame.size > 0:
                    self.current_sec = self.cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
                    self._set_frame_as_pixmap(frame)
                self.position_changed.emit(self.current_sec, self.duration_sec)
            else:
                self.cap = None
                self._load_fallback_frame(video_path)
        except Exception:
            self.cap = None
            self._load_fallback_frame(video_path)

        self.update()

    def set_background_image(self, img_or_video_path: Optional[str]):
        self.load_video(img_or_video_path)

    def _load_fallback_frame(self, video_path: str):
        import tempfile
        tmp_dir = os.path.join(tempfile.gettempdir(), "KhmerAIDubbingStudio_previews")
        try:
            os.makedirs(tmp_dir, exist_ok=True)
        except Exception:
            pass
        tmp_frame = os.path.join(tmp_dir, f"blur_bg_{abs(hash(video_path))}.jpg")
        extracted = ffmpeg_helper.extract_video_frame(video_path, timestamp_sec=0.5, output_jpg_path=tmp_frame)
        if extracted and os.path.isfile(extracted) and os.path.getsize(extracted) > 0:
            loaded = QImage(extracted)
            self.background_pixmap = QPixmap.fromImage(loaded) if not loaded.isNull() else QPixmap(extracted)
        else:
            self.background_pixmap = None

    def _set_frame_as_pixmap(self, frame):
        try:
            if frame is None or frame.size == 0:
                return
            import cv2
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            import numpy as np
            if not rgb.flags['C_CONTIGUOUS']:
                rgb = np.ascontiguousarray(rgb)
            h, w, ch = rgb.shape
            qimg = QImage(bytes(rgb.data), w, h, ch * w, QImage.Format.Format_RGB888)
            self.background_pixmap = QPixmap.fromImage(qimg)
        except Exception:
            pass

    def play(self):
        if not self.cap or not self.cap.isOpened():
            if self.video_path and os.path.isfile(self.video_path):
                self.load_video(self.video_path)
        if self.cap and self.cap.isOpened():
            interval = max(20, min(50, int(1000.0 / max(1.0, self.fps))))
            self.timer.start(interval)
            self.is_playing = True
            self.playback_state_changed.emit(True)

    def pause(self):
        self.timer.stop()
        self.is_playing = False
        self.playback_state_changed.emit(False)

    def toggle_play_pause(self):
        if self.is_playing:
            self.pause()
        else:
            self.play()

    def _on_timer_tick(self):
        if not self.cap or not self.cap.isOpened():
            self.pause()
            return

        import cv2
        ret, frame = self.cap.read()
        if not ret or frame is None or frame.size == 0:
            # Loop back to beginning so user can continue checking
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ret, frame = self.cap.read()
            if not ret or frame is None or frame.size == 0:
                self.pause()
                return

        self.current_sec = self.cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
        self._set_frame_as_pixmap(frame)
        self.position_changed.emit(self.current_sec, self.duration_sec)
        self.update()

    def seek_seconds(self, sec: float):
        if not self.cap or not self.cap.isOpened():
            return
        try:
            import cv2
            sec = max(0.0, min(self.duration_sec, float(sec)))
            self.cap.set(cv2.CAP_PROP_POS_MSEC, sec * 1000.0)
            ret, frame = self.cap.read()
            if ret and frame is not None and frame.size > 0:
                self.current_sec = self.cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
                self._set_frame_as_pixmap(frame)
                self.position_changed.emit(self.current_sec, self.duration_sec)
                self.update()
        except Exception:
            pass

    def step_seconds(self, delta_sec: float):
        self.seek_seconds(self.current_sec + delta_sec)

    def cleanup(self):
        self.pause()
        if self.cap:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None

    def set_blur_params(self, rx: float, ry: float, rw: float, rh: float, tint: bool = True, strength: int = 18):
        self.blur_x = max(0.0, min(0.90, float(rx)))
        self.blur_y = max(0.0, min(0.95, float(ry)))
        self.blur_w = max(0.10, min(1.0, float(rw)))
        self.blur_h = max(0.04, min(0.50, float(rh)))
        self.blur_tint = bool(tint)
        self.blur_strength = int(strength)
        self.update()

    def _get_frame_rect(self) -> QRectF:
        w = self.width()
        h = self.height()
        target_aspect = 16.0 / 9.0
        if self.background_pixmap and not self.background_pixmap.isNull():
            target_aspect = max(0.2, self.background_pixmap.width() / max(1.0, self.background_pixmap.height()))

        current_aspect = w / max(1.0, h)
        if current_aspect > target_aspect:
            frame_h = h - 16
            frame_w = frame_h * target_aspect
        else:
            frame_w = w - 16
            frame_h = frame_w / target_aspect

        frame_x = (w - frame_w) / 2.0
        frame_y = (h - frame_h) / 2.0
        return QRectF(frame_x, frame_y, frame_w, frame_h)

    # Hit detection constants for mouse manipulation
    HIT_NONE = 0
    HIT_MOVE = 1
    HIT_TL = 2
    HIT_TR = 3
    HIT_BL = 4
    HIT_BR = 5
    HIT_TOP = 6
    HIT_BOTTOM = 7
    HIT_LEFT = 8
    HIT_RIGHT = 9
    HIT_DRAW = 10

    def _calc_blur_rect(self, frame_rect: QRectF) -> QRectF:
        bw = frame_rect.width() * self.blur_w
        bh = frame_rect.height() * self.blur_h
        bx = frame_rect.x() + (frame_rect.width() * self.blur_x)
        by = frame_rect.y() + (frame_rect.height() * self.blur_y)
        bx = max(frame_rect.x(), min(frame_rect.right() - bw, bx))
        by = max(frame_rect.y(), min(frame_rect.bottom() - bh, by))
        return QRectF(bx, by, bw, bh)

    def _get_hit(self, pos: QPointF, blur_rect: QRectF, frame_rect: QRectF) -> int:
        tol = 9.0  # tolerance in pixels for handles and edges

        # Check Corners first (highest priority)
        if (pos - blur_rect.topLeft()).manhattanLength() <= tol * 1.5:
            return self.HIT_TL
        if (pos - blur_rect.topRight()).manhattanLength() <= tol * 1.5:
            return self.HIT_TR
        if (pos - blur_rect.bottomLeft()).manhattanLength() <= tol * 1.5:
            return self.HIT_BL
        if (pos - blur_rect.bottomRight()).manhattanLength() <= tol * 1.5:
            return self.HIT_BR

        # Check Edges
        if abs(pos.y() - blur_rect.top()) <= tol and (blur_rect.left() - tol <= pos.x() <= blur_rect.right() + tol):
            return self.HIT_TOP
        if abs(pos.y() - blur_rect.bottom()) <= tol and (blur_rect.left() - tol <= pos.x() <= blur_rect.right() + tol):
            return self.HIT_BOTTOM
        if abs(pos.x() - blur_rect.left()) <= tol and (blur_rect.top() - tol <= pos.y() <= blur_rect.bottom() + tol):
            return self.HIT_LEFT
        if abs(pos.x() - blur_rect.right()) <= tol and (blur_rect.top() - tol <= pos.y() <= blur_rect.bottom() + tol):
            return self.HIT_RIGHT

        # Check Inside Box (for moving)
        if blur_rect.contains(pos):
            return self.HIT_MOVE

        # Check Inside Video Frame (for drawing new box)
        if frame_rect.contains(pos):
            return self.HIT_DRAW

        return self.HIT_NONE

    def _cursor_for_hit(self, hit: int) -> Qt.CursorShape:
        if hit in (self.HIT_TL, self.HIT_BR):
            return Qt.CursorShape.SizeFDiagCursor
        elif hit in (self.HIT_TR, self.HIT_BL):
            return Qt.CursorShape.SizeBDiagCursor
        elif hit in (self.HIT_TOP, self.HIT_BOTTOM):
            return Qt.CursorShape.SizeVerCursor
        elif hit in (self.HIT_LEFT, self.HIT_RIGHT):
            return Qt.CursorShape.SizeHorCursor
        elif hit == self.HIT_MOVE:
            return Qt.CursorShape.SizeAllCursor
        elif hit == self.HIT_DRAW:
            return Qt.CursorShape.CrossCursor
        return Qt.CursorShape.ArrowCursor

    def paintEvent(self, event):
        try:
            self._render_canvas(event)
        except Exception:
            pass

    def _render_canvas(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        frame_rect = self._get_frame_rect()
        blur_rect = self._calc_blur_rect(frame_rect)

        # 1. Dark widget background
        painter.fillRect(self.rect(), QColor("#090D16"))

        # 2. Draw Video Frame or Canvas background
        if self.background_pixmap and not self.background_pixmap.isNull():
            painter.drawPixmap(frame_rect.toRect(), self.background_pixmap)
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#131B2E"))
            painter.drawRoundedRect(frame_rect, 8.0, 8.0)
            painter.setPen(QColor("#64748B"))
            f = painter.font()
            f.setPointSize(11)
            painter.setFont(f)
            painter.drawText(frame_rect, Qt.AlignmentFlag.AlignCenter, "🎬 គ្មានរូបភាពវីដេអូ Preview (សូមជ្រើសរើសវីដេអូដើម្បីចាក់មើលទីតាំងផ្ទាល់)")

        # 3. Floating Instruction Helper Banner
        hint_text = "💡 ចុចអូសកណ្តាលដើម្បីរុញ | អូសគែម/ជ្រុងដើម្បីពង្រីក-បង្រួម | អូសពីក្រៅដើម្បីគូសប្រអប់ថ្មី"
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(15, 23, 42, 185))
        hint_rect = QRectF(frame_rect.x() + 8, frame_rect.y() + 8, min(480.0, max(180.0, frame_rect.width() - 16.0)), 22.0)
        painter.drawRoundedRect(hint_rect, 4.0, 4.0)
        painter.setPen(QColor("#38BDF8"))
        hf = painter.font()
        hf.setPointSize(9)
        hf.setBold(True)
        painter.setFont(hf)
        painter.drawText(hint_rect, Qt.AlignmentFlag.AlignCenter, hint_text)

        # 4. Draw Blur Mask Box
        tint_alpha = 210 if self.blur_tint else 165
        tint_color = QColor(15, 23, 42, tint_alpha)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(tint_color))
        painter.drawRoundedRect(blur_rect, 4.0, 4.0)

        # Dashed glowing border
        glow_pen = QPen(QColor("#38BDF8"), 2.0, Qt.PenStyle.DashLine)
        painter.setPen(glow_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(blur_rect, 4.0, 4.0)

        # Center indicator text
        painter.setPen(QColor("#38BDF8"))
        f = painter.font()
        f.setPointSize(10)
        f.setBold(True)
        painter.setFont(f)
        pct_w = int(self.blur_w * 100)
        pct_h = int(self.blur_h * 100)
        pct_y = int(self.blur_y * 100)
        badge_text = f"🌫️ Blur Mask [{pct_w}% × {pct_h}%] ទីតាំង Y: {pct_y}%"
        painter.drawText(blur_rect, Qt.AlignmentFlag.AlignCenter, badge_text)

        # 5. Draw 8 Interactive Tactile Resize Handles
        # Corner handles (8x8 white squares with #38BDF8 border)
        handle_size = 8.0
        painter.setPen(QPen(QColor("#38BDF8"), 1.5))
        painter.setBrush(QBrush(QColor("#FFFFFF")))
        for pt in [blur_rect.topLeft(), blur_rect.topRight(), blur_rect.bottomLeft(), blur_rect.bottomRight()]:
            h_rect = QRectF(pt.x() - handle_size / 2, pt.y() - handle_size / 2, handle_size, handle_size)
            painter.drawRect(h_rect)

        # Edge Midpoint handles (pills)
        # Top and Bottom midpoint handles
        painter.setBrush(QBrush(QColor("#38BDF8")))
        top_mid = QPointF(blur_rect.center().x(), blur_rect.top())
        bot_mid = QPointF(blur_rect.center().x(), blur_rect.bottom())
        painter.drawRoundedRect(QRectF(top_mid.x() - 9, top_mid.y() - 3, 18, 6), 2.0, 2.0)
        painter.drawRoundedRect(QRectF(bot_mid.x() - 9, bot_mid.y() - 3, 18, 6), 2.0, 2.0)

        # Left and Right midpoint handles
        left_mid = QPointF(blur_rect.left(), blur_rect.center().y())
        right_mid = QPointF(blur_rect.right(), blur_rect.center().y())
        painter.drawRoundedRect(QRectF(left_mid.x() - 3, left_mid.y() - 9, 6, 18), 2.0, 2.0)
        painter.drawRoundedRect(QRectF(right_mid.x() - 3, right_mid.y() - 9, 6, 18), 2.0, 2.0)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            frame_rect = self._get_frame_rect()
            blur_rect = self._calc_blur_rect(frame_rect)
            pos = event.position()

            self.active_hit = self._get_hit(pos, blur_rect, frame_rect)
            self.drag_start_pos = pos
            self.initial_blur_x = self.blur_x
            self.initial_blur_y = self.blur_y
            self.initial_blur_w = self.blur_w
            self.initial_blur_h = self.blur_h

            if self.active_hit == self.HIT_DRAW:
                fw = max(1.0, frame_rect.width())
                fh = max(1.0, frame_rect.height())
                rx = (pos.x() - frame_rect.x()) / fw
                ry = (pos.y() - frame_rect.y()) / fh
                self.draw_start_rx = max(0.0, min(1.0, rx))
                self.draw_start_ry = max(0.0, min(1.0, ry))
                self.blur_x = self.draw_start_rx
                self.blur_y = self.draw_start_ry
                self.blur_w = 0.02
                self.blur_h = 0.02
                self.blur_changed.emit(self.blur_x, self.blur_y, self.blur_w, self.blur_h)
                self.update()

            self.setCursor(self._cursor_for_hit(self.active_hit))

    def mouseMoveEvent(self, event):
        frame_rect = self._get_frame_rect()
        pos = event.position()

        if (event.buttons() & Qt.MouseButton.LeftButton) and self.active_hit != self.HIT_NONE:
            fw = max(1.0, frame_rect.width())
            fh = max(1.0, frame_rect.height())
            dx = (pos.x() - self.drag_start_pos.x()) / fw
            dy = (pos.y() - self.drag_start_pos.y()) / fh

            if self.active_hit == self.HIT_MOVE:
                new_x = max(0.0, min(1.0 - self.initial_blur_w, self.initial_blur_x + dx))
                new_y = max(0.0, min(1.0 - self.initial_blur_h, self.initial_blur_y + dy))
                self.blur_x = new_x
                self.blur_y = new_y

            elif self.active_hit == self.HIT_BOTTOM:
                self.blur_h = max(0.03, min(1.0 - self.initial_blur_y, self.initial_blur_h + dy))

            elif self.active_hit == self.HIT_TOP:
                new_y = max(0.0, min(self.initial_blur_y + self.initial_blur_h - 0.03, self.initial_blur_y + dy))
                self.blur_h = (self.initial_blur_y + self.initial_blur_h) - new_y
                self.blur_y = new_y

            elif self.active_hit == self.HIT_RIGHT:
                self.blur_w = max(0.05, min(1.0 - self.initial_blur_x, self.initial_blur_w + dx))

            elif self.active_hit == self.HIT_LEFT:
                new_x = max(0.0, min(self.initial_blur_x + self.initial_blur_w - 0.05, self.initial_blur_x + dx))
                self.blur_w = (self.initial_blur_x + self.initial_blur_w) - new_x
                self.blur_x = new_x

            elif self.active_hit == self.HIT_BR:
                self.blur_w = max(0.05, min(1.0 - self.initial_blur_x, self.initial_blur_w + dx))
                self.blur_h = max(0.03, min(1.0 - self.initial_blur_y, self.initial_blur_h + dy))

            elif self.active_hit == self.HIT_BL:
                new_x = max(0.0, min(self.initial_blur_x + self.initial_blur_w - 0.05, self.initial_blur_x + dx))
                self.blur_w = (self.initial_blur_x + self.initial_blur_w) - new_x
                self.blur_x = new_x
                self.blur_h = max(0.03, min(1.0 - self.initial_blur_y, self.initial_blur_h + dy))

            elif self.active_hit == self.HIT_TR:
                self.blur_w = max(0.05, min(1.0 - self.initial_blur_x, self.initial_blur_w + dx))
                new_y = max(0.0, min(self.initial_blur_y + self.initial_blur_h - 0.03, self.initial_blur_y + dy))
                self.blur_h = (self.initial_blur_y + self.initial_blur_h) - new_y
                self.blur_y = new_y

            elif self.active_hit == self.HIT_TL:
                new_x = max(0.0, min(self.initial_blur_x + self.initial_blur_w - 0.05, self.initial_blur_x + dx))
                self.blur_w = (self.initial_blur_x + self.initial_blur_w) - new_x
                self.blur_x = new_x
                new_y = max(0.0, min(self.initial_blur_y + self.initial_blur_h - 0.03, self.initial_blur_y + dy))
                self.blur_h = (self.initial_blur_y + self.initial_blur_h) - new_y
                self.blur_y = new_y

            elif self.active_hit == self.HIT_DRAW:
                cur_rx = max(0.0, min(1.0, (pos.x() - frame_rect.x()) / fw))
                cur_ry = max(0.0, min(1.0, (pos.y() - frame_rect.y()) / fh))
                self.blur_x = min(self.draw_start_rx, cur_rx)
                self.blur_y = min(self.draw_start_ry, cur_ry)
                self.blur_w = max(0.04, abs(cur_rx - self.draw_start_rx))
                self.blur_h = max(0.02, abs(cur_ry - self.draw_start_ry))

            self.blur_changed.emit(self.blur_x, self.blur_y, self.blur_w, self.blur_h)
            self.update()
        else:
            # Hover state cursor updates
            blur_rect = self._calc_blur_rect(frame_rect)
            hover_hit = self._get_hit(pos, blur_rect, frame_rect)
            self.setCursor(self._cursor_for_hit(hover_hit))

    def mouseReleaseEvent(self, event):
        if self.active_hit == self.HIT_DRAW:
            # Sane minimum limits
            self.blur_w = max(0.08, self.blur_w)
            self.blur_h = max(0.03, self.blur_h)
            self.blur_changed.emit(self.blur_x, self.blur_y, self.blur_w, self.blur_h)
            self.update()

        self.active_hit = self.HIT_NONE
        frame_rect = self._get_frame_rect()
        blur_rect = self._calc_blur_rect(frame_rect)
        hover_hit = self._get_hit(event.position(), blur_rect, frame_rect)
        self.setCursor(self._cursor_for_hit(hover_hit))

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta > 0:
            self.blur_h = min(0.40, self.blur_h + 0.01)
        else:
            self.blur_h = max(0.03, self.blur_h - 0.01)
        self.blur_changed.emit(self.blur_x, self.blur_y, self.blur_w, self.blur_h)
        self.update()


class BlurSubtitleDialog(QDialog):
    def __init__(self, parent=None, current_video_path=None):
        super().__init__(parent)
        self.setWindowTitle("🌫️ កំណត់ Blur បាំង Subtitle ចាស់លើវីដេអូ (Subtitle Blur Studio)")

        # Responsive auto-sizing for all screen resolutions (1366x768, 1280x720, 1080p, 4K)
        screen = QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1280, 720)
        dlg_w = min(880, max(640, int(avail.width() * 0.86)))
        dlg_h = min(660, max(460, int(avail.height() * 0.88)))
        self.resize(dlg_w, dlg_h)
        self.setMinimumSize(520, 400)
        self.setSizeGripEnabled(True)
        self.setModal(True)
        self.current_video_path = current_video_path

        cfg = load_config()
        self.blur_x = float(cfg.get("blur_sub_x", 0.04))
        self.blur_y = float(cfg.get("blur_sub_y", 0.82))
        self.blur_w = float(cfg.get("blur_sub_w", 0.92))
        self.blur_h = float(cfg.get("blur_sub_h", 0.14))
        self.blur_strength = int(cfg.get("blur_sub_strength", 18))
        self.blur_tint = bool(cfg.get("blur_sub_tint", True))

        self.init_ui()
        self.load_initial_data()

    def init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(10, 8, 10, 8)
        root_layout.setSpacing(6)

        # 1. Header Frame (Compact)
        header_frame = QFrame()
        header_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1E293B, stop:1 #0F172A);
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 2px 8px;
            }
        """)
        h_layout = QHBoxLayout(header_frame)
        h_layout.setContentsMargins(6, 4, 6, 4)

        title_lbl = QLabel("🌫️ ប្រអប់ Blur បាំង Subtitle ចាស់ (Live Video Playback Preview)")
        title_lbl.setStyleSheet("font-size: 12px; font-weight: bold; color: #38BDF8;")
        guide_label = QLabel("💡 អាចចុច Play ឬអូសរបារ Time Slider ដើម្បីពិនិត្យមើល Subtitle ចាស់")
        guide_label.setStyleSheet("color: #94A3B8; font-size: 10px;")

        h_layout.addWidget(title_lbl)
        h_layout.addStretch()
        h_layout.addWidget(guide_label)
        root_layout.addWidget(header_frame)

        # 2. Video File Selection Row (Compact)
        video_frame = QFrame()
        video_frame.setStyleSheet("background: rgba(15, 23, 42, 0.6); border: 1px solid #1E293B; border-radius: 6px;")
        v_layout = QHBoxLayout(video_frame)
        v_layout.setContentsMargins(6, 3, 6, 3)
        v_layout.setSpacing(6)

        v_label = QLabel("🎬 វីដេអូ Preview:")
        v_label.setStyleSheet("font-size: 11px; font-weight: bold; color: #F59E0B;")
        self.video_path_input = QLineEdit()
        self.video_path_input.setPlaceholderText("ជ្រើសរើសវីដេអូដើម្បីបង្ហាញផ្ទាំងគំរូជាក់ស្តែង...")
        self.video_path_input.setText(self.current_video_path or "")
        self.video_path_input.setStyleSheet("padding: 3px 6px; border: 1px solid #475569; border-radius: 4px; font-size: 11px; background: #0F172A; color: white;")
        self.video_path_input.textChanged.connect(self._on_video_path_changed)

        self.browse_video_btn = QPushButton("🎬 ជ្រើសរើសវីដេអូ")
        self.browse_video_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_video_btn.setStyleSheet("""
            QPushButton {
                background: #D97706; color: white; font-weight: bold;
                padding: 3px 10px; border-radius: 4px; border: none; font-size: 11px;
            }
            QPushButton:hover { background: #B45309; }
        """)
        self.browse_video_btn.clicked.connect(self._browse_video)

        v_layout.addWidget(v_label)
        v_layout.addWidget(self.video_path_input, 1)
        v_layout.addWidget(self.browse_video_btn)
        root_layout.addWidget(video_frame)

        # 3. Interactive Preview Canvas
        self.canvas = BlurPreviewCanvas(self)
        self.canvas.blur_changed.connect(self._on_canvas_blur_changed)
        self.canvas.position_changed.connect(self._on_canvas_position_changed)
        self.canvas.playback_state_changed.connect(self._on_playback_state_changed)
        root_layout.addWidget(self.canvas, 1)

        # 4. Video Playback Control Bar (Directly Under Canvas)
        playback_frame = QFrame()
        playback_frame.setStyleSheet("""
            QFrame {
                background: rgba(15, 23, 42, 0.85);
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 2px 6px;
            }
        """)
        play_layout = QHBoxLayout(playback_frame)
        play_layout.setContentsMargins(4, 3, 4, 3)
        play_layout.setSpacing(6)

        self.play_btn = QPushButton("▶ ចាក់មើល (Play)")
        self.play_btn.setFixedHeight(26)
        self.play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #10B981);
                color: white; font-weight: bold; font-size: 11px;
                padding: 2px 10px; border-radius: 4px; border: none;
            }
            QPushButton:hover { background: #047857; }
        """)
        self.play_btn.clicked.connect(self._toggle_playback)

        self.step_back_btn = QPushButton("⏪ -3s")
        self.step_back_btn.setFixedHeight(26)
        self.step_back_btn.setToolTip("ថយក្រោយ 3 វិនាទី")
        self.step_back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.step_back_btn.setStyleSheet("""
            QPushButton {
                background: #1E293B; color: #38BDF8; font-weight: bold; font-size: 11px;
                padding: 2px 8px; border-radius: 4px; border: 1px solid #334155;
            }
            QPushButton:hover { background: #334155; color: white; }
        """)
        self.step_back_btn.clicked.connect(lambda: self.canvas.step_seconds(-3.0))

        self.step_fwd_btn = QPushButton("⏩ +3s")
        self.step_fwd_btn.setFixedHeight(26)
        self.step_fwd_btn.setToolTip("ទៅមុខ 3 វិនាទី")
        self.step_fwd_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.step_fwd_btn.setStyleSheet("""
            QPushButton {
                background: #1E293B; color: #38BDF8; font-weight: bold; font-size: 11px;
                padding: 2px 8px; border-radius: 4px; border: 1px solid #334155;
            }
            QPushButton:hover { background: #334155; color: white; }
        """)
        self.step_fwd_btn.clicked.connect(lambda: self.canvas.step_seconds(3.0))

        # Timeline scrubbing slider
        self.time_slider = QSlider(Qt.Orientation.Horizontal)
        self.time_slider.setRange(0, 1000)
        self.time_slider.setValue(0)
        self.time_slider.setStyleSheet("""
            QSlider::groove:horizontal {
                height: 5px;
                background: #1E293B;
                border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #38BDF8, stop:1 #0284C7);
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #FFFFFF;
                border: 2px solid #38BDF8;
                width: 12px;
                margin-top: -4px;
                margin-bottom: -4px;
                border-radius: 6px;
            }
        """)
        self.time_slider.sliderMoved.connect(self._on_slider_seek)
        self.time_slider.sliderReleased.connect(self._on_slider_released)

        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setStyleSheet("font-size: 11px; font-weight: bold; color: #94A3B8; min-width: 80px;")

        self.open_ext_btn = QPushButton("🖥️ Player ក្រៅ")
        self.open_ext_btn.setFixedHeight(26)
        self.open_ext_btn.setToolTip("បើកមើលវីដេអូដើមពេញលេញក្នុង Video Player នៃ Windows")
        self.open_ext_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_ext_btn.setStyleSheet("""
            QPushButton {
                background: #1E293B; color: #FCD34D; font-weight: bold; font-size: 10px;
                padding: 2px 8px; border-radius: 4px; border: 1px solid #B45309;
            }
            QPushButton:hover { background: #B45309; color: white; }
        """)
        self.open_ext_btn.clicked.connect(self._open_external_player)

        play_layout.addWidget(self.play_btn)
        play_layout.addWidget(self.step_back_btn)
        play_layout.addWidget(self.step_fwd_btn)
        play_layout.addWidget(self.time_slider, 1)
        play_layout.addWidget(self.time_label)
        play_layout.addWidget(self.open_ext_btn)
        root_layout.addWidget(playback_frame)

        # 5. Responsive Scroll Area for Controls & Presets
        controls_scroll = QScrollArea()
        controls_scroll.setWidgetResizable(True)
        controls_scroll.setFrameShape(QFrame.Shape.NoFrame)
        controls_scroll.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background: #0F172A;
                width: 8px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: #475569;
                border-radius: 4px;
                min-height: 20px;
            }
            QScrollBar::handle:vertical:hover {
                background: #64748B;
            }
        """)

        controls_container = QWidget()
        ctrls_layout = QVBoxLayout(controls_container)
        ctrls_layout.setContentsMargins(0, 2, 0, 2)
        ctrls_layout.setSpacing(6)

        # Quick Presets Row
        preset_row = QHBoxLayout()
        preset_row.setSpacing(6)
        p_label = QLabel("⚡ គំរូរហ័ស (Presets):")
        p_label.setStyleSheet("font-size: 11px; font-weight: bold; color: #FCD34D;")
        preset_row.addWidget(p_label)

        btn_style = "font-size: 11px; font-weight: bold; padding: 2px 8px; background: #1E293B; color: white; border: 1px solid #475569; border-radius: 4px;"

        btn_bottom = QPushButton("🎬 ក្រោម (Standard Bottom 82%)")
        btn_bottom.setStyleSheet(btn_style)
        btn_bottom.clicked.connect(lambda: self._apply_preset(0.04, 0.82, 0.92, 0.14))
        preset_row.addWidget(btn_bottom)

        btn_full_bottom = QPushButton("📏 ពេញទទឹងក្រោម (Full-Width Bottom)")
        btn_full_bottom.setStyleSheet(btn_style)
        btn_full_bottom.clicked.connect(lambda: self._apply_preset(0.00, 0.80, 1.00, 0.16))
        preset_row.addWidget(btn_full_bottom)

        btn_top = QPushButton("📺 លើ (Top Bar)")
        btn_top.setStyleSheet(btn_style)
        btn_top.clicked.connect(lambda: self._apply_preset(0.04, 0.05, 0.92, 0.12))
        preset_row.addWidget(btn_top)
        preset_row.addStretch()

        ctrls_layout.addLayout(preset_row)

        # Controls & Sliders Card
        ctrl_card = QFrame()
        ctrl_card.setStyleSheet("background: rgba(15, 23, 42, 0.7); border: 1px solid #334155; border-radius: 6px; padding: 4px;")
        grid = QGridLayout(ctrl_card)
        grid.setContentsMargins(6, 6, 6, 6)
        grid.setSpacing(6)

        # Row 0: Y Position & Height
        lbl_y = QLabel("↕️ ទីតាំងបញ្ឈរ Y:")
        lbl_y.setStyleSheet("font-size: 11px; font-weight: bold; color: #38BDF8;")
        self.slider_y = QSlider(Qt.Orientation.Horizontal)
        self.slider_y.setRange(40, 96)
        self.slider_y.setValue(int(self.blur_y * 100))
        self.slider_y.valueChanged.connect(self._on_sliders_changed)
        self.val_y_lbl = QLabel(f"{int(self.blur_y * 100)}%")
        self.val_y_lbl.setStyleSheet("font-size: 11px; color: #38BDF8; font-weight: bold; min-width: 32px;")

        lbl_h = QLabel("📐 កម្ពស់ប្រអប់ H:")
        lbl_h.setStyleSheet("font-size: 11px; font-weight: bold; color: #38BDF8;")
        self.slider_h = QSlider(Qt.Orientation.Horizontal)
        self.slider_h.setRange(4, 30)
        self.slider_h.setValue(int(self.blur_h * 100))
        self.slider_h.valueChanged.connect(self._on_sliders_changed)
        self.val_h_lbl = QLabel(f"{int(self.blur_h * 100)}%")
        self.val_h_lbl.setStyleSheet("font-size: 11px; color: #38BDF8; font-weight: bold; min-width: 32px;")

        grid.addWidget(lbl_y, 0, 0)
        grid.addWidget(self.slider_y, 0, 1)
        grid.addWidget(self.val_y_lbl, 0, 2)
        grid.addWidget(lbl_h, 0, 3)
        grid.addWidget(self.slider_h, 0, 4)
        grid.addWidget(self.val_h_lbl, 0, 5)

        # Row 1: X Position & Width
        lbl_x = QLabel("↔️ ទីតាំងផ្តេក X:")
        lbl_x.setStyleSheet("font-size: 11px; font-weight: bold; color: #94A3B8;")
        self.slider_x = QSlider(Qt.Orientation.Horizontal)
        self.slider_x.setRange(0, 50)
        self.slider_x.setValue(int(self.blur_x * 100))
        self.slider_x.valueChanged.connect(self._on_sliders_changed)
        self.val_x_lbl = QLabel(f"{int(self.blur_x * 100)}%")
        self.val_x_lbl.setStyleSheet("font-size: 11px; color: #94A3B8; font-weight: bold; min-width: 32px;")

        lbl_w = QLabel("📏 ទទឹងប្រអប់ W:")
        lbl_w.setStyleSheet("font-size: 11px; font-weight: bold; color: #94A3B8;")
        self.slider_w = QSlider(Qt.Orientation.Horizontal)
        self.slider_w.setRange(20, 100)
        self.slider_w.setValue(int(self.blur_w * 100))
        self.slider_w.valueChanged.connect(self._on_sliders_changed)
        self.val_w_lbl = QLabel(f"{int(self.blur_w * 100)}%")
        self.val_w_lbl.setStyleSheet("font-size: 11px; color: #94A3B8; font-weight: bold; min-width: 32px;")

        grid.addWidget(lbl_x, 1, 0)
        grid.addWidget(self.slider_x, 1, 1)
        grid.addWidget(self.val_x_lbl, 1, 2)
        grid.addWidget(lbl_w, 1, 3)
        grid.addWidget(self.slider_w, 1, 4)
        grid.addWidget(self.val_w_lbl, 1, 5)

        # Row 2: Blur Strength & Tint Checkbox
        lbl_str = QLabel("🌫️ កម្រិត Blur:")
        lbl_str.setStyleSheet("font-size: 11px; font-weight: bold; color: #A78BFA;")
        self.strength_combo = QComboBox()
        self.strength_combo.addItem("ស្រាល (Light - 10px)", 10)
        self.strength_combo.addItem("មធ្យម (Medium - 18px ណែនាំ)", 18)
        self.strength_combo.addItem("ខ្លាំង (Strong - 26px)", 26)
        self.strength_combo.addItem("ខ្លាំងបំផុត (Ultra - 36px)", 36)
        self.strength_combo.setStyleSheet("font-size: 11px; padding: 2px 6px; background: #1E293B; color: white;")
        idx_str = self.strength_combo.findData(self.blur_strength)
        if idx_str >= 0:
            self.strength_combo.setCurrentIndex(idx_str)
        self.strength_combo.currentIndexChanged.connect(self._on_sliders_changed)

        self.tint_check = QCheckBox("⬛ បន្ថែមស្រមោលខ្មៅស្រាល (Dark Tint - បាំងជិត ១០០%)")
        self.tint_check.setChecked(self.blur_tint)
        self.tint_check.setStyleSheet("font-size: 11px; font-weight: bold; color: #34D399;")
        self.tint_check.toggled.connect(self._on_sliders_changed)

        grid.addWidget(lbl_str, 2, 0)
        grid.addWidget(self.strength_combo, 2, 1, 1, 2)
        grid.addWidget(self.tint_check, 2, 3, 1, 3)

        ctrls_layout.addWidget(ctrl_card)
        controls_scroll.setWidget(controls_container)
        root_layout.addWidget(controls_scroll)

        # 6. PINNED BOTTOM ACTION FRAME (ALWAYS VISIBLE & ACCESSIBLE ON ANY SCREEN RESOLUTION)
        bottom_frame = QFrame()
        bottom_frame.setStyleSheet("""
            QFrame {
                background: #0B1120;
                border-top: 1px solid #334155;
                border-radius: 6px;
                padding-top: 2px;
            }
        """)
        btn_bar = QHBoxLayout(bottom_frame)
        btn_bar.setContentsMargins(6, 4, 6, 2)
        btn_bar.setSpacing(10)

        self.reset_btn = QPushButton("🔄 កំណត់ដើម (Reset)")
        self.reset_btn.setFixedHeight(30)
        self.reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_btn.setStyleSheet("""
            QPushButton {
                padding: 4px 14px; background: #334155; color: #CBD5E1;
                border-radius: 5px; font-weight: bold; font-size: 11px;
                border: 1px solid #475569;
            }
            QPushButton:hover { background: #475569; color: white; }
        """)
        self.reset_btn.clicked.connect(self._reset_to_default)

        self.cancel_btn = QPushButton("❌ បោះបង់ (Cancel)")
        self.cancel_btn.setFixedHeight(30)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.setStyleSheet("""
            QPushButton {
                padding: 4px 16px; background: #1E293B; color: #94A3B8;
                border-radius: 5px; font-weight: bold; font-size: 11px;
                border: 1px solid #334155;
            }
            QPushButton:hover { background: #334155; color: white; }
        """)
        self.cancel_btn.clicked.connect(self.reject)

        self.save_btn = QPushButton("💾 រក្សាទុក និងបើកប្រើ (Save & Apply)")
        self.save_btn.setFixedHeight(30)
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.setStyleSheet("""
            QPushButton {
                padding: 4px 22px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284C7, stop:1 #38BDF8);
                color: white; border-radius: 5px; font-weight: bold; font-size: 12px;
                border: 1px solid #38BDF8;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0369A1, stop:1 #0284C7);
            }
        """)
        self.save_btn.clicked.connect(self.save_settings)

        btn_bar.addWidget(self.reset_btn)
        btn_bar.addStretch()
        btn_bar.addWidget(self.cancel_btn)
        btn_bar.addWidget(self.save_btn)
        root_layout.addWidget(bottom_frame)

    def load_initial_data(self):
        if self.current_video_path and os.path.isfile(self.current_video_path):
            self.canvas.load_video(self.current_video_path)
        self._update_canvas()

    def _toggle_playback(self):
        self.canvas.toggle_play_pause()

    def _on_canvas_position_changed(self, cur: float, dur: float):
        if not self.time_slider.isSliderDown():
            self.time_slider.blockSignals(True)
            if dur > 0:
                val = int((cur / dur) * 1000)
                self.time_slider.setValue(min(1000, max(0, val)))
            else:
                self.time_slider.setValue(0)
            self.time_slider.blockSignals(False)

        def _fmt(s):
            m = int(max(0.0, s)) // 60
            sec = int(max(0.0, s)) % 60
            return f"{m:02d}:{sec:02d}"

        self.time_label.setText(f"{_fmt(cur)} / {_fmt(dur)}")

    def _on_playback_state_changed(self, is_playing: bool):
        if is_playing:
            self.play_btn.setText("⏸ ផ្អាក (Pause)")
            self.play_btn.setStyleSheet("""
                QPushButton {
                    background: #EF4444; color: white; font-weight: bold; font-size: 11px;
                    padding: 2px 12px; border-radius: 4px; border: none;
                }
                QPushButton:hover { background: #DC2626; }
            """)
        else:
            self.play_btn.setText("▶ ចាក់មើល (Play)")
            self.play_btn.setStyleSheet("""
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #10B981);
                    color: white; font-weight: bold; font-size: 11px;
                    padding: 2px 12px; border-radius: 4px; border: none;
                }
                QPushButton:hover { background: #047857; }
            """)

    def _on_slider_seek(self, value: int):
        if self.canvas.duration_sec > 0:
            target = (value / 1000.0) * self.canvas.duration_sec
            self.canvas.seek_seconds(target)

    def _on_slider_released(self):
        if self.canvas.duration_sec > 0:
            target = (self.time_slider.value() / 1000.0) * self.canvas.duration_sec
            self.canvas.seek_seconds(target)

    def _open_external_player(self):
        if not self.current_video_path or not os.path.exists(self.current_video_path):
            QMessageBox.warning(self, "មិនមាន File", "សូមជ្រើសរើស File វីដេអូជាមុនសិន!")
            return
        if sys.platform == "win32":
            os.startfile(self.current_video_path)
        else:
            subprocess.run(["xdg-open", self.current_video_path])

    def _apply_preset(self, rx: float, ry: float, rw: float, rh: float):
        self.slider_x.setValue(int(rx * 100))
        self.slider_y.setValue(int(ry * 100))
        self.slider_w.setValue(int(rw * 100))
        self.slider_h.setValue(int(rh * 100))
        self._on_sliders_changed()

    def _reset_to_default(self):
        self._apply_preset(0.04, 0.82, 0.92, 0.14)
        self.strength_combo.setCurrentIndex(1)
        self.tint_check.setChecked(True)

    def _browse_video(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "ជ្រើសរើសវីដេអូសម្រាប់ Preview",
            os.path.dirname(self.current_video_path) if self.current_video_path else "",
            "Video Files (*.mp4 *.mkv *.avi *.mov *.flv *.webm);;All Files (*.*)"
        )
        if file_path:
            self.video_path_input.setText(file_path)

    def _on_video_path_changed(self, path: str):
        path = path.strip()
        if path and os.path.isfile(path):
            self.current_video_path = path
            self.canvas.load_video(path)

    def _on_sliders_changed(self):
        self.blur_x = self.slider_x.value() / 100.0
        self.blur_y = self.slider_y.value() / 100.0
        self.blur_w = self.slider_w.value() / 100.0
        self.blur_h = self.slider_h.value() / 100.0
        self.blur_strength = int(self.strength_combo.currentData() or 18)
        self.blur_tint = self.tint_check.isChecked()

        self.val_x_lbl.setText(f"{self.slider_x.value()}%")
        self.val_y_lbl.setText(f"{self.slider_y.value()}%")
        self.val_w_lbl.setText(f"{self.slider_w.value()}%")
        self.val_h_lbl.setText(f"{self.slider_h.value()}%")

        self._update_canvas()

    def _on_canvas_blur_changed(self, rx: float, ry: float, rw: float, rh: float):
        self.slider_x.blockSignals(True)
        self.slider_y.blockSignals(True)
        self.slider_w.blockSignals(True)
        self.slider_h.blockSignals(True)

        self.slider_x.setValue(int(rx * 100))
        self.slider_y.setValue(int(ry * 100))
        self.slider_w.setValue(int(rw * 100))
        self.slider_h.setValue(int(rh * 100))

        self.val_x_lbl.setText(f"{int(rx * 100)}%")
        self.val_y_lbl.setText(f"{int(ry * 100)}%")
        self.val_w_lbl.setText(f"{int(rw * 100)}%")
        self.val_h_lbl.setText(f"{int(rh * 100)}%")

        self.slider_x.blockSignals(False)
        self.slider_y.blockSignals(False)
        self.slider_w.blockSignals(False)
        self.slider_h.blockSignals(False)

        self.blur_x = rx
        self.blur_y = ry
        self.blur_w = rw
        self.blur_h = rh

    def _update_canvas(self):
        self.canvas.set_blur_params(
            self.blur_x, self.blur_y, self.blur_w, self.blur_h,
            self.blur_tint, self.blur_strength
        )

    def closeEvent(self, event):
        self.canvas.cleanup()
        super().closeEvent(event)

    def reject(self):
        self.canvas.cleanup()
        super().reject()

    def accept(self):
        self.canvas.cleanup()
        super().accept()

    def save_settings(self):
        cfg = load_config()
        cfg["blur_sub_enabled"] = True
        cfg["blur_sub_x"] = round(self.blur_x, 4)
        cfg["blur_sub_y"] = round(self.blur_y, 4)
        cfg["blur_sub_w"] = round(self.blur_w, 4)
        cfg["blur_sub_h"] = round(self.blur_h, 4)
        cfg["blur_sub_strength"] = int(self.blur_strength)
        cfg["blur_sub_tint"] = bool(self.blur_tint)
        save_config(cfg)

        if self.parent() and hasattr(self.parent(), "blur_sub_check"):
            self.parent().blur_sub_check.setChecked(True)

        self.accept()


# Custom Drag & Drop File Zone (Compact & Modern)
class DropArea(QFrame):
    files_selected = pyqtSignal(list)

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setObjectName("dropArea")
        self.setStyleSheet("""
            QFrame#dropArea {
                border: 2px dashed #4F46E5;
                border-radius: 10px;
                background-color: rgba(79, 70, 229, 0.05);
                padding: 2px 8px;
            }
            QFrame#dropArea:hover {
                border-color: #6366F1;
                background-color: rgba(99, 102, 241, 0.12);
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(8)

        self.icon_label = QLabel("🎬")
        self.icon_label.setStyleSheet("font-size: 26px;")

        text_layout = QVBoxLayout()
        text_layout.setSpacing(3)
        self.info_label = QLabel("អូសទម្លាក់វីដេអូ ឬ Folder ចូលទីនេះ (Drag & Drop Videos or Folder)")
        self.info_label.setStyleSheet("font-size: 12px; font-weight: bold; color: #E2E8F0;")

        self.sub_label = QLabel("គាំទ្រការបញ្ចូលវីដេអូទាំង Folder ម្ដងទាំងអស់ដោយមិនកំណត់ចំនួន (MP4, MKV, AVI, MOV, FLV, WEBM, TS, M4V, WMV)")
        self.sub_label.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: bold;")

        text_layout.addWidget(self.info_label)
        text_layout.addWidget(self.sub_label)

        # Buttons layout
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(6)

        self.browse_btn = QPushButton("🎬 ជ្រើសរើស File")
        self.browse_btn.setToolTip("ជ្រើសរើស File វីដេអូមួយ ឬច្រើន (Ctrl+A / Shift)")
        self.browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4F46E5, stop:1 #6366F1);
                color: white; font-weight: bold; padding: 4px 10px;
                border-radius: 8px;
                font-size: 12px;
                border: 1px solid #818CF8;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4338CA, stop:1 #4F46E5);
            }
        """)
        self.browse_btn.clicked.connect(self.browse_file)

        self.browse_folder_btn = QPushButton("📁 បញ្ចូលទាំង Folder")
        self.browse_folder_btn.setToolTip("ជ្រើសរើស Folder ដើម្បីបញ្ចូលវីដេអូទាំងអស់ដោយស្វ័យប្រវត្ត (មិនកំណត់ចំនួនវីដេអូ)")
        self.browse_folder_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_folder_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #10B981);
                color: white; font-weight: bold; padding: 4px 12px;
                border-radius: 8px;
                font-size: 12px;
                border: 1px solid #34D399;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #047857, stop:1 #059669);
            }
        """)
        self.browse_folder_btn.clicked.connect(self.browse_folder)

        btn_layout.addWidget(self.browse_btn)
        btn_layout.addWidget(self.browse_folder_btn)

        layout.addWidget(self.icon_label)
        layout.addLayout(text_layout)
        layout.addStretch()
        layout.addLayout(btn_layout)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if urls:
            file_paths = []
            for u in urls:
                path = u.toLocalFile()
                if os.path.isdir(path):
                    folder_vids = self.collect_videos_from_folder(path)
                    file_paths.extend(folder_vids)
                elif self.is_video_file(path):
                    file_paths.append(path)
            
            seen = set()
            unique_paths = []
            for p in file_paths:
                norm = os.path.normcase(os.path.abspath(p))
                if norm not in seen:
                    seen.add(norm)
                    unique_paths.append(p)

            if not unique_paths:
                QMessageBox.warning(self, "ទម្រង់មិនត្រឹមត្រូវ", "សូមជ្រើសរើស File ឬ Folder ដែលមានវីដេអូ!")
                return

            self.files_selected.emit(unique_paths)

    def browse_file(self):
        file_paths, _ = QFileDialog.getOpenFileNames(
            self,
            "ជ្រើសរើស File វីដេអូ (អាចជ្រើសរើសច្រើនក្នុងពេលតែមួយ)",
            "",
            "Video Files (*.mp4 *.mkv *.avi *.mov *.flv *.webm *.ts *.m4v *.wmv *.mpeg *.mpg);;All Files (*.*)"
        )
        if file_paths:
            self.files_selected.emit(file_paths)

    def browse_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self,
            "ជ្រើសរើស Folder ដែលមានវីដេអូ (បញ្ចូលវីដេអូទាំងអស់ដោយមិនកំណត់ចំនួន)"
        )
        if folder:
            videos = self.collect_videos_from_folder(folder)
            if not videos:
                QMessageBox.warning(
                    self,
                    "រកមិនឃើញវីដេអូ",
                    f"មិនមាន File វីដេអូនៅក្នុង Folder នេះឡើយ៖\n{folder}\n\n"
                    "ទម្រង់វីដេអូគាំទ្រ៖ MP4, MKV, AVI, MOV, FLV, WEBM, TS, M4V, WMV, MPEG, MPG"
                )
                return
            self.files_selected.emit(videos)

    @staticmethod
    def natural_sort_key(s: str):
        import re
        return [int(text) if text.isdigit() else text.lower() for text in re.split(r'(\d+)', s)]

    @classmethod
    def collect_videos_from_folder(cls, folder_path: str) -> List[str]:
        video_paths = []
        if not os.path.isdir(folder_path):
            return video_paths
        
        for root, dirs, files in os.walk(folder_path):
            for file in files:
                full_path = os.path.join(root, file)
                if cls.is_video_file(full_path):
                    video_paths.append(full_path)

        video_paths.sort(key=cls.natural_sort_key)
        return video_paths

    @staticmethod
    def is_video_file(path: str) -> bool:
        exts = {".mp4", ".mkv", ".avi", ".mov", ".flv", ".webm", ".ts", ".m4v", ".wmv", ".mpeg", ".mpg"}
        return Path(path).suffix.lower() in exts


# Registration & License Activation Dialog
class RegistrationDialog(QDialog):
    remote_done_signal = pyqtSignal(dict)

    def __init__(self, parent=None, is_update=False, is_expired=False, expire_msg=""):
        super().__init__(parent)
        self.is_update = is_update
        self.is_expired = is_expired
        self.expire_msg = expire_msg
        self.setWindowTitle("ចុះឈ្មោះប្រើប្រាស់កម្មវិធី (Software License Activation)")
        self.resize(560, 490)
        self.setModal(True)
        self.remote_done_signal.connect(self.on_remote_activated_success)

        self.init_ui()

        # Send instant telemetry check-in so Admin can see Device ID & IP immediately
        import threading
        threading.Thread(target=lambda: license_manager.send_telemetry_heartbeat(status="registering"), daemon=True).start()

        # Check online for instant remote activation from Admin
        self.remote_check_timer = QTimer(self)
        self.remote_check_timer.timeout.connect(self.check_remote_activation_tick)
        self.remote_check_timer.start(2500)


    def apply_responsive_fonts(self):
        import re
        scale = max(0.85, min(self.width() / 1180.0, 1.1))
        
        if not hasattr(self, "original_stylesheets"):
            from PyQt6.QtWidgets import QWidget
            self.original_stylesheets = {}
            for widget in self.findChildren(QWidget):
                ss = widget.styleSheet()
                if "font-size:" in ss:
                    self.original_stylesheets[widget] = ss

        for widget, ss in self.original_stylesheets.items():
            new_ss = re.sub(r'font-size:\s*(\d+)px;', lambda m: f"font-size: {int(int(m.group(1)) * scale)}px;", ss)
            widget.setStyleSheet(new_ss)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        try:
            self.apply_responsive_fonts()
        except Exception:
            pass

    def init_ui(self):
        # Set App Icon
        icon_path = get_asset_path("icon.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        # Header with Logo and Title
        header_layout = QHBoxLayout()
        header_layout.setSpacing(6)

        logo_lbl = QLabel()
        if os.path.exists(icon_path):
            pix = QPixmap(icon_path).scaled(46, 46, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            logo_lbl.setPixmap(pix)
        else:
            logo_lbl.setText("🔐")
            logo_lbl.setStyleSheet("font-size: 34px;")
        header_layout.addWidget(logo_lbl)

        title_box = QVBoxLayout()
        title_box.setSpacing(6)
        if self.is_expired:
            t_label = QLabel("⚠️ រយៈពេលសាកល្បងបានផុតកំណត់ (Trial Expired)")
            t_label.setStyleSheet("font-size: 15px; font-weight: bold; color: #F87171;")
            s_label = QLabel("ការសាកល្បង ១ ថ្ងៃបានបញ្ចប់។ សូមផ្ញើ Device ID ទៅ Admin តាម Telegram ដើម្បីបន្ត")
            s_label.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: bold;")
        else:
            t_label = QLabel("ផ្ទៀងផ្ទាត់អាជ្ញាប័ណ្ណប្រើប្រាស់ (Activation)")
            t_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #94A3B8; font-weight: bold;")
            s_label = QLabel("សូមចម្លង Device ID ផ្ញើទៅកាន់ Admin ដើម្បីទទួលបាន License Key")
            s_label.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: bold;")
        title_box.addWidget(t_label)
        title_box.addWidget(s_label)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        layout.addLayout(header_layout)

        # Separator line
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #334155; margin: 2px 0;")
        layout.addWidget(sep)

        # 1. Device ID Box
        dev_title = QLabel("🔑 Device Hardware ID (កូដសម្គាល់ម៉ាស៊ីននេះ):")
        dev_title.setStyleSheet("font-size: 12px; font-weight: bold;  color: #94A3B8; font-weight: bold;")
        layout.addWidget(dev_title)

        dev_row = QHBoxLayout()
        dev_row.setSpacing(6)

        self.device_id_edit = QLineEdit()
        self.device_id = license_manager.get_device_id()
        self.device_id_edit.setText(self.device_id)
        self.device_id_edit.setReadOnly(True)
        self.device_id_edit.setStyleSheet("""
            QLineEdit { background-color: rgba(255, 255, 255, 10); border: 1px solid #CBD5E1; border-radius: 6px; color: #94A3B8; font-weight: bold; padding: 4px; }
        """)
        dev_row.addWidget(self.device_id_edit)

        self.copy_dev_btn = QPushButton("📋 ចម្លង (Copy)")
        self.copy_dev_btn.setFixedHeight(28)
        self.copy_dev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_dev_btn.setStyleSheet("""
            QPushButton {
                background: #1E293B;
                border: 1px solid #475569;
                color: white; font-weight: bold; 
                padding: 2px 8px;
                border-radius: 6px;
                font-size: 12px;
                font-weight: bold; 
            }
            QPushButton:hover {
                background: #334155;
                border-color: #64748B;
            }
        """)
        self.copy_dev_btn.clicked.connect(self.copy_device_id)
        dev_row.addWidget(self.copy_dev_btn)

        layout.addLayout(dev_row)

        # Display detected public IP
        self.user_ip = license_manager.get_public_ip()
        self.ip_lbl = QLabel(f"🌐 IP Computer ម៉ាស៊ីននេះ: <font color='#38BDF8'><b>{self.user_ip}</b></font>")
        self.ip_lbl.setStyleSheet("font-size: 11px; color: #94A3B8; margin-bottom: 2px;")
        layout.addWidget(self.ip_lbl)

        # 2. License Key Input Box
        key_title = QLabel("📝 បញ្ចូល License Key ដំណើរការ (Enter License Key):")
        key_title.setStyleSheet("font-size: 12px; font-weight: bold;  color: #94A3B8; font-weight: bold;")
        layout.addWidget(key_title)

        key_row = QHBoxLayout()
        key_row.setSpacing(6)

        self.key_edit = QLineEdit()
        self.key_edit.setPlaceholderText("ឧ. LIC-eyJjIjoxNz...-9c2b...")
        self.key_edit.setStyleSheet("""
            QLineEdit { background-color: rgba(255, 255, 255, 10); border: 1px solid #CBD5E1; border-radius: 6px; color: #94A3B8; font-weight: bold; padding: 4px; }
            QLineEdit:focus {
                border: 1px solid #818CF8;
            }
        """)
        key_row.addWidget(self.key_edit)

        self.paste_key_btn = QPushButton("📥 បិទភ្ជាប់ (Paste)")
        self.paste_key_btn.setFixedHeight(28)
        self.paste_key_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.paste_key_btn.setStyleSheet("""
            QPushButton {
                background: #1E293B;
                border: 1px solid #475569;
                color: white; font-weight: bold; 
                padding: 2px 8px;
                border-radius: 6px;
                font-size: 12px;
                font-weight: bold; 
            }
            QPushButton:hover {
                background: #334155;
                border-color: #64748B;
            }
        """)
        self.paste_key_btn.clicked.connect(self.paste_key)
        key_row.addWidget(self.paste_key_btn)

        layout.addLayout(key_row)

        # Status Message Label
        initial_msg = self.expire_msg if self.is_expired else ""
        self.status_lbl = QLabel(initial_msg)
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setStyleSheet("font-size: 12px; font-weight: bold;  color: #F87171;")
        layout.addWidget(self.status_lbl)

        # Plan Info Notes Box
        notes_frame = QFrame()
        notes_frame.setStyleSheet("""
            QFrame {
                background-color: rgba(30, 41, 59, 0.5);
                border: 1px solid rgba(0, 0, 0, 20);
                border-radius: 8px;
                padding: 8px 12px;
            }
        """)
        n_layout = QVBoxLayout(notes_frame)
        n_layout.setContentsMargins(6, 6, 6, 6)
        n_layout.setSpacing(6)
        info_head = QLabel("💡 ជម្រើសកញ្ចប់ប្រើប្រាស់ (Available Plans):")
        info_head.setStyleSheet("font-size: 12px; font-weight: bold; color: #38BDF8;")
        info_desc = QLabel("• សាកល្បងឥតគិតថ្លៃ (Trial 1 Day) • កញ្ចប់ ១ ខែ (1 Month) • កញ្ចប់ ៣ ខែ (3 Months)\n• កញ្ចប់ ១ ឆ្នាំ (1 Year) • កញ្ចប់ពេញមួយជីវិត (Lifetime Access)")
        info_desc.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: bold; line-height: 1.4;")
        n_layout.addWidget(info_head)
        n_layout.addWidget(info_desc)
        layout.addWidget(notes_frame)

        layout.addStretch()

        # Action Buttons Layout
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(6)

        # Telegram Support / Admin Contact button
        self.telegram_btn = QPushButton("💬 ទាក់ទង Admin (@Trakula168)")
        self.telegram_btn.setFixedHeight(32)
        self.telegram_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.telegram_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1); border: none; font-weight: bold; box-shadow: 0 0 10px rgba(56,189,248,0.5);
                color: white;
                border-radius: 8px;
                font-weight: bold; 
                font-size: 12px;
                padding: 0 16px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563EB, stop:1 #4F46E5);
            }
        """)
        self.telegram_btn.clicked.connect(self.contact_admin)
        btn_layout.addWidget(self.telegram_btn)

        btn_layout.addStretch()

        self.cancel_btn = QPushButton("បិទ (Close)" if self.is_update else "ចាកចេញ (Exit)")
        self.cancel_btn.setFixedHeight(32)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.setStyleSheet("""
            QPushButton {
                background: #1E293B;
                border: 1px solid #475569;
                color: white; font-weight: bold; 
                border-radius: 8px;
                font-size: 12px;
                padding: 0 16px;
            }
            QPushButton:hover {
                background: #334155;
            }
        """)
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)

        self.activate_btn = QPushButton("🚀 ដំណើរការ Key (Activate)")
        self.activate_btn.setFixedHeight(32)
        self.activate_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.activate_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4F46E5, stop:1 #6366F1);
                color: white; font-weight: bold; font-size: 12px;
                border-radius: 8px;
                padding: 0 22px;
                border: 1px solid #818CF8;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4338CA, stop:1 #4F46E5);
            }
        """)
        self.activate_btn.clicked.connect(self.activate_key)
        btn_layout.addWidget(self.activate_btn)

        layout.addLayout(btn_layout)

    def copy_device_id(self):
        clipboard = QApplication.clipboard()
        clipboard.setText(self.device_id)
        self.copy_dev_btn.setText("✓ បានចម្លង!")
        self.status_lbl.setStyleSheet("font-size: 12px; font-weight: bold;  color: #34D399;")
        self.status_lbl.setText(f"✓ បានចម្លង Device ID: {self.device_id} (IP: {getattr(self, 'user_ip', 'N/A')}) រួចរាល់!")

    def paste_key(self):
        clipboard = QApplication.clipboard()
        text = clipboard.text().strip()
        if text:
            self.key_edit.setText(text)
            self.status_lbl.setText("")

    def contact_admin(self):
        webbrowser.open("https://t.me/Trakula168")

    def activate_key(self):
        key = self.key_edit.text().strip()
        if not key:
            self.status_lbl.setStyleSheet("font-size: 12px; font-weight: bold;  color: #F87171;")
            self.status_lbl.setText("⚠️ សូមបញ្ចូល License Key ជាមុនសិន!")
            return

        is_valid, msg, payload = license_manager.verify_license(key)
        if not is_valid:
            self.status_lbl.setStyleSheet("font-size: 12px; font-weight: bold;  color: #F87171;")
            self.status_lbl.setText(f"❌ {msg}")
            return

        # Valid! Save license
        license_manager.save_active_license(key)
        plan_name = payload.get("p", "Pro")
        days = payload.get("d", 0)
        dur_str = f"{days} ថ្ងៃ" if days < 36500 else "មួយជីវិត"
        client_name = payload.get("n", "").strip() or "ទូទៅ (Standard User)"
        
        QMessageBox.information(
            self,
            "ជោគជ័យ",
            f"🎉 អបអរសាទរ! កម្មវិធីត្រូវបានដំណើរការដោយជោគជ័យ!\n\n"
            f"• កញ្ចប់: {plan_name} ({dur_str})\n"
            f"• ឈ្មោះអតិថិជន: {client_name}\n"
            f"• ម្ចាស់កម្មសិទ្ធ: Trakula168 (https://t.me/Trakula168)\n"
            f"• ផុតកំណត់: {license_manager.format_timestamp(payload.get('e', 0))}"
        )
        self.accept()

    def check_remote_activation_tick(self):
        if getattr(self, "_is_checking_remote", False):
            return
        self._is_checking_remote = True
        import threading
        def _check():
            try:
                ok, msg, payload = license_manager.check_remote_activation()
                if ok:
                    self.remote_done_signal.emit(payload)
            except Exception:
                pass
            finally:
                self._is_checking_remote = False
        t = threading.Thread(target=_check, daemon=True)
        t.start()

    def on_remote_activated_success(self, payload: dict):
        try:
            self.remote_check_timer.stop()
        except Exception:
            pass
        plan_name = license_manager.get_plan_display_name(payload.get("p", ""), payload.get("d", 0))
        days = payload.get("d", 0)
        dur_str = f"{days} ថ្ងៃ" if days < 36500 else "មួយជីវិត"
        client_name = payload.get("n", "").strip() or "ទូទៅ (Standard User)"

        QMessageBox.information(
            self,
            "🎉 ជោគជ័យ (Remote Activation)",
            f"🎉 អបអរសាទរ! កម្មវិធីត្រូវបាន Activate ពីចម្ងាយដោយ Admin ដោយជោគជ័យ!\n\n"
            f"• គម្រោង: {plan_name} ({dur_str})\n"
            f"• អតិថិជន: {client_name}\n"
            f"• ផុតកំណត់: {license_manager.format_timestamp(payload.get('e', 0))}"
        )
        self.accept()

    def accept(self):
        try:
            self.remote_check_timer.stop()
        except Exception:
            pass
        super().accept()

    def reject(self):
        try:
            self.remote_check_timer.stop()
        except Exception:
            pass
        super().reject()

    def closeEvent(self, event):
        try:
            self.remote_check_timer.stop()
        except Exception:
            pass
        super().closeEvent(event)





CURRENT_VERSION = _get_active_patch_version(_BUILT_IN_VERSION)
try:
    license_manager.CURRENT_VERSION = CURRENT_VERSION
except Exception:
    pass

class MandatoryUpdateDialog(QDialog):
    def __init__(self, current_v: str, new_v: str, changelog: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("🚨 តម្រូវឱ្យធ្វើបច្ចុប្បន្នភាពជាចាំបាច់ (Mandatory Update Required)")
        self.setFixedSize(540, 390)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        # Prevent closing without deciding
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowCloseButtonHint)
        self.should_update = False
        self.init_ui(current_v, new_v, changelog)

    def init_ui(self, current_v, new_v, changelog):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        header_layout = QHBoxLayout()
        icon_lbl = QLabel("🚨")
        icon_lbl.setStyleSheet("font-size: 38px;")
        header_layout.addWidget(icon_lbl)

        title_box = QVBoxLayout()
        title_lbl = QLabel("តម្រូវឱ្យធ្វើបច្ចុប្បន្នភាពជាចាំបាច់!")
        title_lbl.setStyleSheet("font-size: 17px; font-weight: bold; color: #EF4444;")
        subtitle_lbl = QLabel(f"កំណែរបស់អ្នក: <b style='color:#94A3B8;'>v{current_v}</b>  ➔  <b style='color:#38BDF8;'>កំណែថ្មីបង្ខំ: v{new_v}</b>")
        subtitle_lbl.setStyleSheet("font-size: 13px;")
        title_box.addWidget(title_lbl)
        title_box.addWidget(subtitle_lbl)
        header_layout.addLayout(title_box)
        header_layout.addStretch()
        layout.addLayout(header_layout)

        msg_box = QTextEdit()
        msg_box.setReadOnly(True)
        msg_box.setStyleSheet("""
            QTextEdit {
                background-color: #0F172A;
                border: 1.5px solid #334155;
                border-radius: 10px;
                padding: 12px;
                color: #F8FAFC;
                font-size: 13px;
                line-height: 1.5;
            }
        """)
        detail_text = changelog.strip() if changelog else "មានការពង្រឹងប្រព័ន្ធសុវត្ថិភាពខ្ពស់ និងបន្ថែមមុខងារថ្មីៗ។"
        html_msg = f"""
        <p style='color:#E2E8F0; font-size:13px; margin:0;'>
        ⚠️ <b>ការជូនដំណឹងពី Admin៖</b> កំណែចាស់ដែលអ្នកកំពុងប្រើប្រាស់ត្រូវបានបិទលែងឱ្យដំណើរការហើយ។
        <br><br>
        លោកអ្នក<b>ចាំបាច់ត្រូវតែ Update ទៅកាន់ Version {new_v}</b> ទើបអាចបន្តប្រើប្រាស់កម្មវិធីបាន។
        </p>
        <hr style='border: 0; border-top: 1px solid #334155; margin: 10px 0;'>
        <p style='color:#94A3B8; font-size:12px; margin:0;'>
        💡 <b>ព័ត៌មាននៃការកែលម្អ (Release Notes):</b><br>
        {detail_text}
        </p>
        """
        msg_box.setHtml(html_msg)
        layout.addWidget(msg_box)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)

        exit_btn = QPushButton("❌ ចាកចេញពីកម្មវិធី (Exit)")
        exit_btn.setFixedHeight(44)
        exit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        exit_btn.setStyleSheet("""
            QPushButton {
                background-color: #1E293B;
                color: #94A3B8;
                border: 1.5px solid #334155;
                border-radius: 8px;
                font-size: 13px;
                font-weight: bold;
                padding: 0 16px;
            }
            QPushButton:hover {
                background-color: #334155;
                color: #F8FAFC;
                border-color: #EF4444;
            }
        """)
        exit_btn.clicked.connect(self.reject)

        update_btn = QPushButton("🚀 ធ្វើបច្ចុប្បន្នភាពឥឡូវនេះ (Update Now)")
        update_btn.setFixedHeight(44)
        update_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        update_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10B981, stop:1 #059669);
                color: #FFFFFF;
                border: none;
                border-radius: 8px;
                font-size: 13px;
                font-weight: bold;
                padding: 0 20px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #047857);
            }
        """)
        update_btn.clicked.connect(self.on_click_update)

        btn_layout.addWidget(exit_btn, 1)
        btn_layout.addWidget(update_btn, 2)
        layout.addLayout(btn_layout)

    def on_click_update(self):
        self.should_update = True
        self.accept()

    def closeEvent(self, event):
        if not self.should_update:
            self.reject()
        super().closeEvent(event)


def is_version_newer(latest_v: str, current_v: str) -> bool:
    """Returns True only if latest_v is strictly greater than current_v (e.g. 1.3.7 > 1.3.6)."""
    try:
        import re
        def parse(v):
            return [int(x) for x in re.findall(r'\d+', str(v))]
        p_latest = parse(latest_v)
        p_curr = parse(current_v)
        return p_latest > p_curr
    except Exception:
        return str(latest_v).strip() != str(current_v).strip()


class UpdateCheckerThread(QThread):
    update_available = pyqtSignal(str, str, bool, str) # version, update_spec_or_url, is_force, changelog
    announcement_available = pyqtSignal(str) # announcement message
    no_update_signal = pyqtSignal()
    error_occurred = pyqtSignal(str)

    def __init__(self, is_manual: bool = False, parent=None):
        super().__init__(parent)
        self.is_manual = is_manual

    def run(self):
        try:
            import requests
            import time

            active_data = None
            ann = ""

            # 1. Primary: Check Firebase Realtime Database for instant Live Admin Control
            try:
                fb_url = "https://khmer-ai-dubber-default-rtdb.asia-southeast1.firebasedatabase.app/app_config.json"
                fb_resp = requests.get(fb_url, timeout=4)
                if fb_resp.status_code == 200 and fb_resp.json():
                    fb_data = fb_resp.json()
                    if isinstance(fb_data, dict):
                        if fb_data.get("latest_version"):
                            active_data = fb_data
                        ann = fb_data.get("announcement", "") or ""
            except Exception:
                pass

            # 2. Secondary / Fallback: Check GitHub app_info.json (with cache-busting timestamp)
            try:
                gh_url = f"https://raw.githubusercontent.com/sorsochetra168-gif/KhmerAI-Translator/refs/heads/main/app_info.json?t={int(time.time())}"
                gh_resp = requests.get(gh_url, timeout=5)
                if gh_resp.status_code == 200 and gh_resp.json():
                    gh_data = gh_resp.json()
                    if isinstance(gh_data, dict):
                        if not active_data and gh_data.get("latest_version"):
                            active_data = gh_data
                        if not ann:
                            ann = gh_data.get("announcement", "") or ""
            except Exception:
                pass

            if ann:
                self.announcement_available.emit(ann)

            if active_data:
                latest_v = str(active_data.get("latest_version", "")).strip()
                dl_url = str(active_data.get("download_url", "") or "").strip()
                patch_files = active_data.get("patch_files") or []
                patch_base_url = str(active_data.get("patch_base_url", "") or "").strip()
                update_mode = str(active_data.get("update_mode", "") or ("patch" if patch_files else "full")).lower().strip()
                is_force = bool(active_data.get("force_update", False))
                changelog = active_data.get("changelog", "") or ""

                has_valid_source = bool(dl_url) or bool(patch_files)
                if latest_v and has_valid_source and is_version_newer(latest_v, CURRENT_VERSION):
                    payload = json.dumps({
                        "version": latest_v,
                        "mode": update_mode,
                        "download_url": dl_url,
                        "patch_base_url": patch_base_url,
                        "patch_files": patch_files,
                    }, ensure_ascii=False)
                    self.update_available.emit(latest_v, payload, is_force, changelog)
                    return

            self.no_update_signal.emit()
        except Exception as e:
            self.error_occurred.emit(str(e))

class UpdateDownloaderThread(QThread):
    progress_signal = pyqtSignal(int, str)  # percentage (0-100), status_text
    finished_signal = pyqtSignal(str, str) # staging_dir, target_exe_name
    error_signal = pyqtSignal(str)

    def __init__(self, download_url: str):
        super().__init__()
        self.download_url = download_url
        self.is_cancelled = False

    def cancel(self):
        self.is_cancelled = True

    @staticmethod
    def _safe_rel_path(rel_path: str) -> str:
        clean = str(rel_path or "").replace("\\", "/").strip().lstrip("/")
        parts = [p for p in clean.split("/") if p and p not in (".", "..")]
        return "/".join(parts)

    @staticmethod
    def _file_sha256(path: str) -> str:
        import hashlib
        if not os.path.isfile(path):
            return ""
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest().lower()

    def run(self):
        try:
            import os, sys, shutil, zipfile, hashlib, time, requests

            # Support both JSON update spec (patch/full) and plain legacy URL string
            spec = None
            raw_spec = str(self.download_url or "").strip()
            if raw_spec.startswith("{"):
                try:
                    spec = json.loads(raw_spec)
                except Exception:
                    spec = None
            if not isinstance(spec, dict):
                spec = {
                    "version": "",
                    "mode": "full",
                    "download_url": raw_spec,
                    "patch_base_url": "",
                    "patch_files": [],
                }

            new_version = str(spec.get("version", "")).strip()
            update_mode = str(spec.get("mode", "full")).lower().strip()
            dl_url = str(spec.get("download_url", "") or "").strip()
            patch_base_url = str(spec.get("patch_base_url", "") or "").strip()
            patch_files = spec.get("patch_files") or []
            is_frozen = getattr(sys, 'frozen', False)

            if is_frozen:
                current_exe_path = sys.executable
            else:
                current_exe_path = os.path.abspath(sys.argv[0])

            exe_dir = os.path.dirname(current_exe_path)
            target_exe_name = os.path.basename(current_exe_path) if is_frozen else "VideoSubtitleAI.exe"

            temp_zip_path = os.path.join(exe_dir, "update_download.tmp")
            staging_dir = os.path.join(exe_dir, "_update_staging")

            if os.path.exists(temp_zip_path):
                try: os.remove(temp_zip_path)
                except Exception: pass
            if os.path.exists(staging_dir):
                try: shutil.rmtree(staging_dir, ignore_errors=True)
                except Exception: pass

            os.makedirs(staging_dir, exist_ok=True)

            # ── MODE A: Smart File-by-File Delta Patch (downloads ONLY changed files, ~20-500 KB) ──
            if patch_files:
                if not patch_base_url:
                    patch_base_url = "https://raw.githubusercontent.com/sorsochetra168-gif/KhmerAI-Translator/main/"
                if not patch_base_url.endswith("/"):
                    patch_base_url += "/"

                total_items = len(patch_files)
                applied_hashes = {}
                patches_existing_dir = os.path.join(exe_dir, "_patches")

                # Preserve hashes from existing _patch_meta.json if any
                existing_meta_path = os.path.join(patches_existing_dir, "_patch_meta.json")
                if os.path.isfile(existing_meta_path):
                    try:
                        with open(existing_meta_path, "r", encoding="utf-8") as mf:
                            old_meta = json.load(mf)
                        if isinstance(old_meta.get("files"), dict):
                            applied_hashes.update(old_meta["files"])
                    except Exception:
                        pass

                self.progress_signal.emit(5, f"⚡ កំពុងដោនឡូតតែ File ដែលបានកែ ({total_items} files)...")
                dl_headers = {"User-Agent": f"KhmerAI-AutoUpdater/{CURRENT_VERSION}", "Cache-Control": "no-cache"}
                ts_bust = int(time.time())
                total_kb = 0.0

                for idx, entry in enumerate(patch_files):
                    if self.is_cancelled:
                        return
                    if isinstance(entry, dict):
                        rel_raw = entry.get("path") or entry.get("file") or ""
                        file_url = str(entry.get("url") or "").strip()
                        expected_sha = str(entry.get("sha256") or "").strip().lower()
                    else:
                        rel_raw = str(entry)
                        file_url = ""
                        expected_sha = ""

                    rel_posix = self._safe_rel_path(rel_raw)
                    if not rel_posix:
                        continue

                    if not file_url:
                        file_url = patch_base_url + rel_posix
                    sep = "&" if "?" in file_url else "?"
                    fetch_url = f"{file_url}{sep}t={ts_bust}"

                    is_py = rel_posix.lower().endswith(".py")
                    # Frozen EXE routes .py into _patches/, while assets/bin/source go straight to exe_dir
                    if is_frozen and is_py:
                        dest_rel = os.path.join("_patches", rel_posix.replace("/", os.sep))
                        existing_local = os.path.join(patches_existing_dir, rel_posix.replace("/", os.sep))
                    else:
                        dest_rel = rel_posix.replace("/", os.sep)
                        existing_local = os.path.join(exe_dir, dest_rel)

                    # Skip download if SHA-256 matches existing local file
                    if expected_sha and self._file_sha256(existing_local) == expected_sha:
                        applied_hashes[rel_posix] = expected_sha
                        pct = 5 + int(((idx + 1) / max(1, total_items)) * 90)
                        self.progress_signal.emit(pct, f"✓ {rel_posix} ដូចគ្នា (រំលង) [{idx + 1}/{total_items}]")
                        continue

                    pct_start = 5 + int((idx / max(1, total_items)) * 90)
                    self.progress_signal.emit(pct_start, f"⬇️ កំពុងទាញយក {rel_posix} [{idx + 1}/{total_items}]...")

                    r = requests.get(fetch_url, timeout=(15, 45), headers=dl_headers)
                    r.raise_for_status()
                    content = r.content
                    if not content:
                        raise ValueError(f"File '{rel_posix}' ទទេ (0 bytes)!")

                    # Validate Python syntax before staging so broken network payloads never crash app
                    if is_py:
                        try:
                            src_text = content.decode("utf-8")
                            compile(src_text, rel_posix, "exec")
                        except Exception as syn_err:
                            raise ValueError(f"File '{rel_posix}' មិនត្រឹមត្រូវ (Syntax Error): {syn_err}")

                    actual_sha = hashlib.sha256(content).hexdigest().lower()
                    if expected_sha and actual_sha != expected_sha:
                        raise ValueError(f"Checksum mismatch for '{rel_posix}'!")

                    dest_path = os.path.join(staging_dir, dest_rel)
                    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                    with open(dest_path, "wb") as df:
                        df.write(content)

                    applied_hashes[rel_posix] = actual_sha
                    total_kb += len(content) / 1024.0
                    pct_done = 5 + int(((idx + 1) / max(1, total_items)) * 90)
                    self.progress_signal.emit(pct_done, f"✅ រួចរាល់ {rel_posix} ({len(content)/1024:.1f} KB)")

                # Record patch version & hashes in _patches/_patch_meta.json (for frozen & effective version sync)
                if new_version:
                    meta_stage_path = os.path.join(staging_dir, "_patches", "_patch_meta.json")
                    os.makedirs(os.path.dirname(meta_stage_path), exist_ok=True)
                    with open(meta_stage_path, "w", encoding="utf-8") as mf:
                        json.dump({
                            "version": new_version,
                            "files": applied_hashes,
                            "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        }, mf, indent=2, ensure_ascii=False)

                self.progress_signal.emit(100, f"⚡ ទាញយក Patch រួចរាល់ ({total_kb:.1f} KB)! កំពុងដំឡើង...")
                self.finished_signal.emit(staging_dir, target_exe_name)
                return

            # ── MODE B: Zip Update (supports both Full Update.zip and Mini Patch.zip) ──
            if not dl_url:
                raise ValueError("គ្មាន Download URL ឬ Patch Files សម្រាប់ Update ឡើយ!")

            self.progress_signal.emit(5, "កំពុងភ្ជាប់ទៅកាន់ Server ដើម្បីទាញយក Update...")

            resp = requests.get(
                dl_url,
                stream=True,
                timeout=(15, 60),
                headers={"User-Agent": f"KhmerAI-AutoUpdater/{CURRENT_VERSION}"}
            )
            resp.raise_for_status()

            total_bytes = int(resp.headers.get('content-length', 0))
            downloaded = 0
            last_pct = 0

            with open(temp_zip_path, 'wb') as f:
                for chunk in resp.iter_content(chunk_size=131072): # 128 KB
                    if self.is_cancelled:
                        return
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        if total_bytes > 0:
                            dl_pct = min(70, int((downloaded / total_bytes) * 70))
                            if dl_pct != last_pct:
                                last_pct = dl_pct
                                mb_down = downloaded / (1024 * 1024)
                                mb_tot = total_bytes / (1024 * 1024)
                                self.progress_signal.emit(
                                    dl_pct,
                                    f"កំពុងទាញយក Version ថ្មី... {mb_down:.1f} MB / {mb_tot:.1f} MB ({int((downloaded / total_bytes) * 100)}%)"
                                )

            if self.is_cancelled:
                return

            self.progress_signal.emit(72, "កំពុងត្រួតពិនិត្យ និងពន្លាឯកសារ (Extracting update files)...")

            if not zipfile.is_zipfile(temp_zip_path):
                raise ValueError("ឯកសារ Update ដែលទាញយកមកមិនត្រឹមត្រូវ ឬខូច (Invalid Zip File)!")

            with zipfile.ZipFile(temp_zip_path, 'r') as zf:
                infolist = zf.infolist()
                total_files = len(infolist)
                if total_files == 0:
                    raise ValueError("ឯកសារ Zip ទទេ គ្មានទិន្នន័យឡើយ!")

                first_parts = set()
                for info in infolist:
                    parts = info.filename.split('/')
                    if parts[0]:
                        first_parts.add(parts[0])

                has_single_parent = (len(first_parts) == 1 and not any(info.filename == list(first_parts)[0] for info in infolist if not info.is_dir()))
                parent_prefix = list(first_parts)[0] + '/' if has_single_parent else ""

                last_ext_pct = 70
                patch_zip_hashes = {}
                for idx, info in enumerate(infolist):
                    if self.is_cancelled:
                        return
                    fn = info.filename
                    if parent_prefix and fn.startswith(parent_prefix):
                        fn = fn[len(parent_prefix):]
                    fn = self._safe_rel_path(fn)
                    if not fn or info.is_dir():
                        continue

                    # In patch zip mode on frozen EXE, route root .py files into _patches/
                    if update_mode == "patch" and is_frozen and fn.lower().endswith(".py") and "/" not in fn:
                        dest_rel = os.path.join("_patches", fn)
                    else:
                        dest_rel = fn.replace("/", os.sep)

                    dest_file = os.path.join(staging_dir, dest_rel)
                    os.makedirs(os.path.dirname(dest_file), exist_ok=True)
                    with zf.open(info) as src, open(dest_file, 'wb') as dst:
                        shutil.copyfileobj(src, dst, length=65536)

                    if update_mode == "patch":
                        patch_zip_hashes[fn] = self._file_sha256(dest_file)

                    ext_pct = 70 + int((idx / max(1, total_files)) * 28)
                    if ext_pct != last_ext_pct and ext_pct % 2 == 0:
                        last_ext_pct = ext_pct
                        self.progress_signal.emit(ext_pct, f"កំពុងពន្លាឯកសារ... ({idx + 1}/{total_files})")

            if update_mode == "patch" and new_version:
                meta_stage_path = os.path.join(staging_dir, "_patches", "_patch_meta.json")
                os.makedirs(os.path.dirname(meta_stage_path), exist_ok=True)
                with open(meta_stage_path, "w", encoding="utf-8") as mf:
                    json.dump({"version": new_version, "files": patch_zip_hashes}, mf, indent=2, ensure_ascii=False)
            elif update_mode == "full":
                # Marker telling updater.bat to wipe old _patches folder when applying a full package
                with open(os.path.join(staging_dir, "_clear_patches.flag"), "w", encoding="utf-8") as cf:
                    cf.write("1")

            found_exe = None
            if os.path.isfile(os.path.join(staging_dir, target_exe_name)):
                found_exe = target_exe_name
            else:
                for root, dirs, files in os.walk(staging_dir):
                    for file in files:
                        if file.lower().endswith(".exe"):
                            found_exe = file
                            break
                    if found_exe:
                        break

            if not found_exe:
                found_exe = target_exe_name if is_frozen else "VideoSubtitleAI.exe"

            self.progress_signal.emit(100, "រួចរាល់! កំពុងចាប់ផ្តើមដំឡើង និងបើកដំណើរការឡើងវិញ...")
            self.finished_signal.emit(staging_dir, found_exe)

        except Exception as e:
            self.error_signal.emit(str(e))


class FloatingToastNotification(QDialog):
    def __init__(self, message: str, parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        
        frame = QFrame()
        frame.setStyleSheet("""
            QFrame {
                background-color: #1E1B4B;
                border: 2px solid #8B5CF6;
                border-radius: 10px;
                padding: 6px 14px;
            }
        """)
        f_layout = QHBoxLayout(frame)
        
        lbl = QLabel(message)
        lbl.setStyleSheet("color: white; font-weight: bold; font-size: 12px;")
        f_layout.addWidget(lbl)
        
        layout.addWidget(frame)
        
        try:
            screen = QApplication.primaryScreen().geometry()
            self.move(int((screen.width() - 520) / 2), 35)
            self.resize(520, 50)
        except Exception:
            pass

        from PyQt6.QtCore import QTimer
        QTimer.singleShot(9000, self.close)


class ClipboardWatcherThread(QThread):
    srt_detected = pyqtSignal(str)

    def __init__(self, initial_text: str, parent=None):
        super().__init__(parent)
        self.initial_text = initial_text
        self._running = True

    def stop(self):
        self._running = False

    def run(self):
        import time, re
        start_time = time.time()
        # Watch clipboard for up to 300 seconds (5 minutes)
        while self._running and (time.time() - start_time < 300):
            time.sleep(0.5)
            try:
                cb_text = QApplication.clipboard().text()
                if cb_text and cb_text != self.initial_text:
                    clean_cb = cb_text.replace("```srt", "").replace("```", "").strip()
                    if "-->" in clean_cb or re.search(r"[\u1780-\u17ff]", clean_cb):
                        self.srt_detected.emit(clean_cb)
                        break
            except Exception:
                pass
class QueueListDialog(QDialog):
    def __init__(self, parent=None, video_queue=None, current_index=0):
        super().__init__(parent)
        self.video_queue = list(video_queue or [])
        self.current_index = current_index
        self.selected_index = current_index
        self.setWindowTitle(f"បញ្ជីវីដេអូដែលត្រូវដំណើរការ ({len(self.video_queue)} Videos Queue)")
        self.resize(860, 520)
        self.setModal(True)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Header info
        header_layout = QHBoxLayout()
        self.title_label = QLabel(f"📂 បញ្ជីវីដេអូទាំងអស់ក្នុង Queue (សរុប {len(self.video_queue)} វីដេអូ)")
        self.title_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #38BDF8;")
        header_layout.addWidget(self.title_label)
        header_layout.addStretch()

        layout.addLayout(header_layout)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["#", "ឈ្មោះវីដេអូ (Video File)", "ទំហំ (Size)", "ទីតាំង (Full Path)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #0F172A;
                color: #E2E8F0;
                gridline-color: #334155;
                border: 1px solid #1E293B;
                border-radius: 8px;
            }
            QTableWidget::item:selected {
                background-color: #2563EB;
                color: white;
            }
            QHeaderView::section {
                background-color: #1E293B;
                color: #94A3B8;
                font-weight: bold;
                padding: 6px;
                border: none;
            }
        """)
        self.table.doubleClicked.connect(self.select_and_close)
        layout.addWidget(self.table)

        self.populate_table()

        # Action Buttons Row
        action_layout = QHBoxLayout()
        action_layout.setSpacing(8)

        self.add_folder_btn = QPushButton("📁 បន្ថែម Folder ទៀត")
        self.add_folder_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_folder_btn.setStyleSheet("""
            QPushButton {
                background: #059669; color: white; font-weight: bold; padding: 6px 12px;
                border-radius: 6px; border: 1px solid #34D399;
            }
            QPushButton:hover { background: #047857; }
        """)
        self.add_folder_btn.clicked.connect(self.add_folder)

        self.add_files_btn = QPushButton("🎬 បន្ថែម File ទៀត")
        self.add_files_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_files_btn.setStyleSheet("""
            QPushButton {
                background: #2563EB; color: white; font-weight: bold; padding: 6px 12px;
                border-radius: 6px; border: 1px solid #60A5FA;
            }
            QPushButton:hover { background: #1D4ED8; }
        """)
        self.add_files_btn.clicked.connect(self.add_files)

        self.remove_btn = QPushButton("🗑️ លុបវីដេអូដែលជ្រើស")
        self.remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remove_btn.setStyleSheet("""
            QPushButton {
                background: #DC2626; color: white; font-weight: bold; padding: 6px 12px;
                border-radius: 6px; border: 1px solid #F87171;
            }
            QPushButton:hover { background: #B91C1C; }
        """)
        self.remove_btn.clicked.connect(self.remove_selected)

        self.clear_btn = QPushButton("🧹 សម្អាតទាំងអស់")
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_btn.setStyleSheet("""
            QPushButton {
                background: #475569; color: white; font-weight: bold; padding: 6px 12px;
                border-radius: 6px; border: 1px solid #64748B;
            }
            QPushButton:hover { background: #334155; }
        """)
        self.clear_btn.clicked.connect(self.clear_all)

        action_layout.addWidget(self.add_folder_btn)
        action_layout.addWidget(self.add_files_btn)
        action_layout.addWidget(self.remove_btn)
        action_layout.addWidget(self.clear_btn)
        action_layout.addStretch()

        self.select_btn = QPushButton("▶ ជ្រើសរើសវីដេអូនេះ")
        self.select_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.select_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4F46E5, stop:1 #6366F1);
                color: white; font-weight: bold; padding: 6px 16px;
                border-radius: 6px; border: 1px solid #818CF8;
            }
            QPushButton:hover { background: #4338CA; }
        """)
        self.select_btn.clicked.connect(self.select_and_close)

        self.close_btn = QPushButton("បិទ (Close)")
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.setStyleSheet("""
            QPushButton {
                background: #1E293B; color: #CBD5E1; font-weight: bold; padding: 6px 16px;
                border-radius: 6px; border: 1px solid #334155;
            }
            QPushButton:hover { background: #334155; }
        """)
        self.close_btn.clicked.connect(self.reject)

        action_layout.addWidget(self.select_btn)
        action_layout.addWidget(self.close_btn)

        layout.addLayout(action_layout)

    def populate_table(self):
        self.table.setRowCount(0)
        self.title_label.setText(f"📂 បញ្ជីវីដេអូទាំងអស់ក្នុង Queue (សរុប {len(self.video_queue)} វីដេអូ)")
        self.setWindowTitle(f"បញ្ជីវីដេអូដែលត្រូវដំណើរការ ({len(self.video_queue)} Videos Queue)")
        for i, path in enumerate(self.video_queue):
            row = self.table.rowCount()
            self.table.insertRow(row)

            is_active = (i == self.current_index)
            prefix = "👉 " if is_active else ""
            idx_item = QTableWidgetItem(f"{prefix}{i + 1}")
            idx_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if is_active:
                idx_item.setForeground(QColor("#38BDF8"))

            p = Path(path)
            name_item = QTableWidgetItem(p.name)
            if is_active:
                name_item.setForeground(QColor("#38BDF8"))
                f = name_item.font()
                f.setBold(True)
                name_item.setFont(f)

            try:
                sz_mb = os.path.getsize(path) / (1024 * 1024)
                sz_item = QTableWidgetItem(f"{sz_mb:.1f} MB")
            except Exception:
                sz_item = QTableWidgetItem("N/A")
            sz_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            path_item = QTableWidgetItem(path)
            path_item.setForeground(QColor("#94A3B8"))

            self.table.setItem(row, 0, idx_item)
            self.table.setItem(row, 1, name_item)
            self.table.setItem(row, 2, sz_item)
            self.table.setItem(row, 3, path_item)

        if 0 <= self.current_index < len(self.video_queue):
            self.table.selectRow(self.current_index)

    def select_and_close(self):
        curr_row = self.table.currentRow()
        if 0 <= curr_row < len(self.video_queue):
            self.selected_index = curr_row
            self.accept()

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "ជ្រើសរើស Folder ដែលមានវីដេអូដើម្បីបន្ថែម")
        if folder:
            vids = DropArea.collect_videos_from_folder(folder)
            if not vids:
                QMessageBox.warning(self, "រកមិនឃើញ", "មិនមាន File វីដេអូនៅក្នុង Folder នេះឡើយ។")
                return
            seen = set(os.path.normcase(os.path.abspath(p)) for p in self.video_queue)
            added = 0
            for v in vids:
                norm = os.path.normcase(os.path.abspath(v))
                if norm not in seen:
                    self.video_queue.append(v)
                    seen.add(norm)
                    added += 1
            self.populate_table()
            QMessageBox.information(self, "បានបន្ថែម", f"បានបន្ថែមវីដេអូចំនួន {added} ចូលក្នុង Queue!")

    def add_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "ជ្រើសរើស File វីដេអូដើម្បីបន្ថែម",
            "",
            "Video Files (*.mp4 *.mkv *.avi *.mov *.flv *.webm *.ts *.m4v *.wmv *.mpeg *.mpg);;All Files (*.*)"
        )
        if files:
            seen = set(os.path.normcase(os.path.abspath(p)) for p in self.video_queue)
            added = 0
            for v in files:
                norm = os.path.normcase(os.path.abspath(v))
                if norm not in seen:
                    self.video_queue.append(v)
                    seen.add(norm)
                    added += 1
            self.populate_table()
            QMessageBox.information(self, "បានបន្ថែម", f"បានបន្ថែមវីដេអូចំនួន {added} ចូលក្នុង Queue!")

    def remove_selected(self):
        curr_row = self.table.currentRow()
        if 0 <= curr_row < len(self.video_queue):
            del self.video_queue[curr_row]
            if self.current_index >= len(self.video_queue):
                self.current_index = max(0, len(self.video_queue) - 1)
            self.populate_table()

    def clear_all(self):
        if not self.video_queue:
            return
        reply = QMessageBox.question(
            self,
            "បញ្ជាក់ការសម្អាត",
            "តើលោកអ្នកពិតជាចង់សម្អាតបញ្ជីវីដេអូទាំងអស់មែនទេ?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.video_queue.clear()
            self.current_index = 0
            self.selected_index = 0
            self.populate_table()
            self.accept()


class MainWindow(QMainWindow):
    device_blocked_signal = pyqtSignal()
    admin_message_signal = pyqtSignal(dict)
    remote_activated_signal = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Khmer AI Video Dubbing Studio v{CURRENT_VERSION} - 1-Click Video Translator")
        self.resize(1180, 880)
        self.setMinimumSize(920, 600)

        # Set Window and App Icon
        icon_path = get_asset_path("icon.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.current_video_path = None
        self.video_queue = []
        self.current_video_index = 0
        self.segments_data: List[Dict] = []
        self.worker_thread = None
        self.tts_worker_thread = None
        self.video_merge_thread = None
        self.last_exported_srt = None
        self.last_exported_audio = None
        self.last_exported_video = None
        self._tts_complete_callback = None

        self.device_blocked_signal.connect(self.on_device_remotely_blocked)
        self.admin_message_signal.connect(self.on_admin_message_received)
        self.remote_activated_signal.connect(self.on_remote_activated)
        try:
            license_manager.set_block_callback(lambda: self.device_blocked_signal.emit())
            license_manager.set_message_callback(lambda msg: self.admin_message_signal.emit(msg))
            license_manager.set_remote_activation_callback(lambda p: self.remote_activated_signal.emit(p))
        except Exception:
            pass

        self.init_ui()
        ffmpeg_helper.setup_ffmpeg_environment()
        self.check_for_updates()

    def on_admin_message_received(self, msg: dict):
        if not msg:
            return
        title = msg.get("title", "សារពី Admin")
        text = msg.get("text", "")
        sender = msg.get("sent_by", "Admin (@Trakula168)")
        msg_type = msg.get("type", "info")
        sent_at = msg.get("sent_at", 0)
        sent_str = license_manager.format_timestamp(int(sent_at / 1000)) if sent_at else "ទើបតែផ្ញើ"

        icon = "💬"
        theme_color = "#38BDF8"
        if msg_type in ("urgent", "danger"):
            icon = "🚨"
            theme_color = "#EF4444"
        elif msg_type == "warning":
            icon = "⚠️"
            theme_color = "#F59E0B"
        elif msg_type == "success":
            icon = "✅"
            theme_color = "#10B981"

        dialog = QMessageBox(self)
        dialog.setWindowTitle(f"{icon} {title}")
        dialog.setTextFormat(Qt.TextFormat.RichText)
        dialog.setText(
            f"<div style='font-family: Kantumruy Pro, Segoe UI, sans-serif; min-width: 340px;'>"
            f"<h3 style='color: {theme_color}; margin-top: 0; font-size: 16px;'>{icon} {title}</h3>"
            f"<div style='font-size: 13px; color: #FFFFFF; line-height: 1.6; margin: 12px 0;'>{text}</div>"
            f"<hr style='border: 0; border-top: 1px solid #334155; margin: 12px 0;'>"
            f"<div style='font-size: 11px; color: #94A3B8;'>"
            f"👤 ផ្ញើដោយ: <b style='color:#E2E8F0;'>{sender}</b> &nbsp;|&nbsp; 🕒 ម៉ោង: <b style='color:#E2E8F0;'>{sent_str}</b>"
            f"</div>"
            f"</div>"
        )
        dialog.setIcon(QMessageBox.Icon.Information)
        dialog.setStandardButtons(QMessageBox.StandardButton.Ok)
        dialog.exec()

    def on_remote_activated(self, payload: dict):
        plan_name = license_manager.get_plan_display_name(payload.get("p", ""), payload.get("d", 0))
        days = payload.get("d", 0)
        dur_str = f"{days} ថ្ងៃ" if days < 36500 else "មួយជីវិត"
        exp_date = license_manager.format_timestamp(payload.get("e", 0))

        if days <= 0:
            QMessageBox.warning(
                self,
                "⚠️ អាជ្ញាប័ណ្ណផុតកំណត់",
                "⚠️ <b>ការជូនដំណឹងពី Admin</b><br><br>"
                "អាជ្ញាប័ណ្ណនៃកម្មវិធីនេះត្រូវបានកំណត់ឱ្យផុតកំណត់ដោយ Admin។<br><br>"
                "សូមទាក់ទងមកកាន់ Telegram: <a href='https://t.me/Trakula168' style='color:#38BDF8;'>@Trakula168</a> ដើម្បីបន្តសុពលភាព!"
            )
            try:
                license_manager.stop_telemetry_heartbeat()
            except Exception:
                pass
            import sys
            sys.exit(0)
        else:
            QMessageBox.information(
                self,
                "🎉 អាជ្ញាប័ណ្ណត្រូវបានធ្វើបច្ចុប្បន្នភាព",
                f"🎉 <b>អបអរសាទរ! អាជ្ញាប័ណ្ណត្រូវបានធ្វើបច្ចុប្បន្នភាពពីចម្ងាយដោយ Admin ជោគជ័យ!</b><br><br>"
                f"• គម្រោង: <b style='color:#38BDF8;'>{plan_name} ({dur_str})</b><br>"
                f"• កាលបរិច្ឆេទផុតកំណត់: <b style='color:#34D399;'>{exp_date}</b><br><br>"
                f"លោកអ្នកអាចបន្តប្រើប្រាស់មុខងារទាំងអស់ដោយពេញសិទ្ធិ។ សូមអរគុណ!"
            )


    def on_device_remotely_blocked(self):
        QMessageBox.critical(
            self,
            "🚫 ឧបករណ៍ត្រូវបានផ្អាក",
            "⚠️ <b>ការជូនដំណឹងសំខាន់ (Device Suspended)</b><br><br>"
            "ឧបករណ៍នេះត្រូវបានផ្អាកការប្រើប្រាស់ជាបណ្ដោះអាសន្នដោយ Admin។<br><br>"
            "សូមទាក់ទងមកកាន់ Telegram: <a href='https://t.me/Trakula168' style='color:#38BDF8;'>@Trakula168</a> សម្រាប់ព័ត៌មានបន្ថែម!"
        )
        try:
            license_manager.stop_telemetry_heartbeat()
        except Exception:
            pass
        import sys
        sys.exit(0)

    def closeEvent(self, event):
        try:
            self.cancel_processing()
        except Exception:
            pass
        try:
            license_manager.stop_telemetry_heartbeat()
        except Exception:
            pass
        super().closeEvent(event)

    def check_for_updates(self, manual: bool = False):
        self.update_checker = UpdateCheckerThread(is_manual=manual)
        self.update_checker.update_available.connect(self.on_update_available)
        self.update_checker.announcement_available.connect(self.on_announcement_available)
        if manual:
            self.update_checker.no_update_signal.connect(lambda: QMessageBox.information(
                self,
                "គ្មាន Version ថ្មី",
                f"🎉 លោកអ្នកកំពុងប្រើប្រាស់ Version ចុងក្រោយបំផុតរួចរាល់ហើយ (v{CURRENT_VERSION})!"
            ))
        self.update_checker.start()

    def on_announcement_available(self, ann):
        if ann and ann.strip():
            QMessageBox.information(self, "សារពីអ្នកបង្កើតកម្មវិធី", ann)

    def on_update_available(self, version, download_url, is_force=False, changelog=""):
        # Show friendly info if this is a lightweight File-Patch update
        patch_summary = ""
        try:
            if str(download_url or "").strip().startswith("{"):
                spec = json.loads(download_url)
                p_files = spec.get("patch_files") or []
                if p_files:
                    names = [os.path.basename(f.get("path", f) if isinstance(f, dict) else str(f)) for f in p_files[:4]]
                    extra = f" (+{len(p_files)-4} ទៀត)" if len(p_files) > 4 else ""
                    patch_summary = f"⚡ អាប់ដេតរហ័ស (ដោនឡូតតែ {len(p_files)} File: {', '.join(names)}{extra})\n"
                elif spec.get("mode") == "patch":
                    patch_summary = "⚡ អាប់ដេតរហ័ស (Smart Patch Update)\n"
        except Exception:
            pass

        if is_force:
            # Mandatory Force Update Dialog
            full_notes = (patch_summary + "\n" + changelog).strip() if patch_summary else changelog
            dialog = MandatoryUpdateDialog(CURRENT_VERSION, version, full_notes, self)
            result = dialog.exec()
            if result == QDialog.DialogCode.Accepted and dialog.should_update:
                self.start_download_update(download_url, is_force=True)
            else:
                import sys
                sys.exit(0)
        else:
            reply = QMessageBox.question(
                self,
                "🎉 មាន Version ថ្មី",
                f"កម្មវិធីមាន Version ថ្មី (v{version})!\n\n"
                f"• កំណែប្រែបច្ចុប្បន្ន: v{CURRENT_VERSION}\n"
                f"• កំណែប្រែថ្មី: v{version}\n"
                + (f"• ប្រភេទ: {patch_summary}" if patch_summary else "")
                + (f"• កំណត់សម្គាល់: {changelog}\n\n" if changelog else "\n")
                + "តើអ្នកចង់ធ្វើបច្ចុប្បន្នភាពឥឡូវនេះទេ?\n"
                "ចំណាំ: កម្មវិធីនឹងទាញយកតែឯកសារថ្មី ហើយចាប់ផ្ដើមឡើងវិញដោយស្វ័យប្រវត្តិ។",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.start_download_update(download_url, is_force=False)

    def start_download_update(self, download_url, is_force=False):
        self._is_current_update_forced = is_force
        cancel_text = "បោះបង់" if not is_force else "ចាកចេញ (Exit)"
        self.update_progress_dialog = QProgressDialog("កំពុងភ្ជាប់ទៅកាន់ Server...", cancel_text, 0, 100, self)
        self.update_progress_dialog.setWindowTitle("🚀 Auto-Updating Khmer AI Video Dubbing Studio")
        self.update_progress_dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.update_progress_dialog.setValue(0)
        self.update_progress_dialog.setAutoClose(False)
        self.update_progress_dialog.setAutoReset(False)
        self.update_progress_dialog.setMinimumWidth(450)
        self.update_progress_dialog.canceled.connect(self.on_update_canceled)
        self.update_progress_dialog.show()

        self.update_downloader = UpdateDownloaderThread(download_url)
        def on_prog_update(val, text):
            if hasattr(self, 'update_progress_dialog') and self.update_progress_dialog:
                self.update_progress_dialog.setValue(val)
                self.update_progress_dialog.setLabelText(text)
        self.update_downloader.progress_signal.connect(on_prog_update)
        self.update_downloader.finished_signal.connect(self.on_update_downloaded)
        self.update_downloader.error_signal.connect(self.on_update_error)
        self.update_downloader.start()

    def on_update_canceled(self):
        if hasattr(self, 'update_downloader') and self.update_downloader:
            self.update_downloader.cancel()
        if getattr(self, "_is_current_update_forced", False):
            import sys
            sys.exit(0)

    def on_update_error(self, error_msg):
        if hasattr(self, 'update_progress_dialog') and self.update_progress_dialog:
            self.update_progress_dialog.close()
        QMessageBox.critical(self, "បរាជ័យក្នុងការ Update", f"មានបញ្ហាក្នុងការទាញយក ឬពន្លាឯកសារ:\n{error_msg}")
        if getattr(self, "_is_current_update_forced", False):
            import sys
            sys.exit(0)

    def on_update_downloaded(self, staging_dir, target_exe_name):
        if hasattr(self, 'update_progress_dialog') and self.update_progress_dialog:
            self.update_progress_dialog.close()
        try:
            import os, sys, subprocess

            if getattr(sys, 'frozen', False):
                current_exe_path = sys.executable
            else:
                current_exe_path = os.path.abspath(sys.argv[0])

            exe_dir = os.path.dirname(current_exe_path)
            curr_pid = os.getpid()
            updater_bat_path = os.path.join(exe_dir, "updater.bat")
            temp_zip_path = os.path.join(exe_dir, "update_download.tmp")
            clear_flag = os.path.join(staging_dir, "_clear_patches.flag")
            is_full_update = os.path.isfile(clear_flag)
            if is_full_update:
                try: os.remove(clear_flag)
                except Exception: pass

            clear_patches_cmd = f'if exist "{exe_dir}\\_patches" rmdir /s /q "{exe_dir}\\_patches" >nul 2>&1' if is_full_update else ""
            if getattr(sys, 'frozen', False):
                relaunch_block = f"""set "LAUNCH_EXE={target_exe_name}"
if not exist "%LAUNCH_EXE%" (
    if exist "VideoSubtitleAI.exe" set "LAUNCH_EXE=VideoSubtitleAI.exe"
)
if not exist "%LAUNCH_EXE%" (
    for /f "delims=" %%F in ('dir /b /od *.exe 2^>nul') do set "LAUNCH_EXE=%%F"
)
if exist "%LAUNCH_EXE%" (
    start "" "%LAUNCH_EXE%"
)"""
            else:
                relaunch_block = f'start "" "{sys.executable}" "{os.path.abspath(__file__)}"'

            bat_content = f"""@echo off
title Khmer AI Video Dubbing Studio - Auto Updater
color 0B
chcp 65001 >nul
cd /d "{exe_dir}"

echo ========================================================
echo       Khmer AI Video Dubbing Studio - Auto-Updater
echo ========================================================
echo.
echo [1/3] កំពុងបិទកម្មវិធីចាស់ (Closing PID {curr_pid})...

:: Terminate running instance and helper media processes
taskkill /F /PID {curr_pid} >nul 2>&1
taskkill /F /IM ffmpeg.exe >nul 2>&1
taskkill /F /IM ffprobe.exe >nul 2>&1

:: Actively wait until the process handle is completely unlocked by Windows
for /l %%i in (1,1,10) do (
    tasklist /fi "PID eq {curr_pid}" 2>nul | find "{curr_pid}" >nul
    if errorlevel 1 goto :proc_closed
    timeout /t 1 /nobreak >nul
)
:proc_closed
timeout /t 1 /nobreak >nul

echo [2/3] កំពុងដំឡើង Version ថ្មី (Applying updated files)...

{clear_patches_cmd}
:: Use robocopy for fast, atomic overwrite with automatic file retries
robocopy "{staging_dir}" "{exe_dir}" /E /IS /IT /NP /R:3 /W:1 >nul 2>&1
if %ERRORLEVEL% geq 8 (
    xcopy /s /e /y /h /r "{staging_dir}\\*" "{exe_dir}\\" >nul 2>&1
)

:: Clean up temporary staging and zip download
if exist "{staging_dir}" rmdir /s /q "{staging_dir}" >nul 2>&1
if exist "{temp_zip_path}" del /f /q "{temp_zip_path}" >nul 2>&1

echo [3/3] កំពុងបើកកម្មវិធី Version ថ្មី (Launching updated application)...
timeout /t 1 /nobreak >nul

{relaunch_block}

:: Self delete updater batch
(goto) 2>nul & del "%~f0"
"""
            with open(updater_bat_path, "w", encoding="utf-8") as f:
                f.write(bat_content)

            creationflags = 0
            if sys.platform == "win32":
                creationflags = subprocess.CREATE_NEW_CONSOLE

            subprocess.Popen(["cmd.exe", "/c", updater_bat_path], creationflags=creationflags)

            from PyQt6.QtWidgets import QApplication
            app_inst = QApplication.instance()
            if app_inst:
                app_inst.quit()
            os._exit(0)
        except Exception as e:
            QMessageBox.critical(self, "បរាជ័យ", f"មានបញ្ហាក្នុងការដំឡើង (Install):\n{str(e)}")


    def apply_responsive_fonts(self):
        import re
        scale = max(0.85, min(self.width() / 1180.0, 1.1))
        
        if not hasattr(self, "original_stylesheets"):
            from PyQt6.QtWidgets import QWidget
            self.original_stylesheets = {}
            for widget in self.findChildren(QWidget):
                ss = widget.styleSheet()
                if "font-size:" in ss:
                    self.original_stylesheets[widget] = ss

        for widget, ss in self.original_stylesheets.items():
            new_ss = re.sub(r'font-size:\s*(\d+)px;', lambda m: f"font-size: {int(int(m.group(1)) * scale)}px;", ss)
            widget.setStyleSheet(new_ss)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        try:
            self.apply_responsive_fonts()
        except Exception:
            pass

    def init_ui(self):
        saved_cfg = load_config()
        self.setObjectName("MainWindow")
        self.setStyleSheet("""
            #MainWindow {
                background: #111827;
            }
        """)
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(6)

        # 1. Header Layout with Quick Output Dock
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(6, 6, 6, 6)
        header_layout.setSpacing(6)

        # App Logo Image Label
        self.logo_label = QLabel()
        logo_path = get_asset_path("icon.png")
        if os.path.exists(logo_path):
            pixmap = QPixmap(logo_path).scaled(46, 46, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self.logo_label.setPixmap(pixmap)
            self.logo_label.setStyleSheet("border-radius: 10px; background: transparent;")
        else:
            self.logo_label.setText("🎬")
            self.logo_label.setStyleSheet("font-size: 30px;")

        title_box = QVBoxLayout()
        title_box.setSpacing(6)
        title_row = QHBoxLayout()
        title_row.setSpacing(6)

        title_label = QLabel("Khmer AI Video Dubbing Studio")
        title_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #E2E8F0; letter-spacing: 0.5px;")

        self.version_badge = QPushButton(f"✨ v{CURRENT_VERSION}")
        self.version_badge.setCursor(Qt.CursorShape.PointingHandCursor)
        self.version_badge.setToolTip("🔄 ចុចដើម្បីពិនិត្យមើល Version ថ្មី (Check for Updates)")
        self.version_badge.setStyleSheet("""
            QPushButton {
                background: rgba(56, 189, 248, 0.18);
                color: #38BDF8;
                font-size: 11px;
                font-weight: bold;
                padding: 2px 7px;
                border: 1px solid rgba(56, 189, 248, 0.45);
                border-radius: 4px;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.35);
                color: #FFFFFF;
                border: 1px solid #38BDF8;
            }
        """)
        self.version_badge.clicked.connect(lambda: self.check_for_updates(manual=True))

        tag_label = QLabel("PRO 1-CLICK")
        tag_label.setStyleSheet("""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6366F1, stop:1 #8B5CF6);
            color: white;
            font-size: 12px;
            font-weight: bold;
            padding: 2px 6px;
            border-radius: 4px;
        """)

        title_row.addWidget(title_label)
        title_row.addWidget(self.version_badge)
        title_row.addWidget(tag_label)

        # License Badge
        self.license_badge = QPushButton("🔑 អាជ្ញាប័ណ្ណ")
        self.license_badge.setFixedHeight(28)
        self.license_badge.setCursor(Qt.CursorShape.PointingHandCursor)
        self.license_badge.clicked.connect(self.show_license_info_dialog)
        title_row.addWidget(self.license_badge)
        self.update_license_badge()

        title_row.addStretch()

        subtitle_label = QLabel(f"កម្មវិធីបកប្រែ & បញ្ចូលសំឡេងវីដេអូជាភាសាខ្មែរស្វ័យប្រវត្ត v{CURRENT_VERSION} (AI-Powered Audio/Video Synchronization)")
        subtitle_label.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: bold;")

        title_box.addLayout(title_row)
        title_box.addWidget(subtitle_label)

        header_layout.addWidget(self.logo_label)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        # Output & Playback Hub (Docked neatly in header, saving massive screen space)
        output_hub_layout = QHBoxLayout()
        output_hub_layout.setSpacing(6)

        # Play Video Button
        self.play_video_btn = QPushButton("▶ មើលវីដេអូ")
        self.play_video_btn.setFixedHeight(28)
        self.play_video_btn.setEnabled(False)
        self.play_video_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_video_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1); border: none; font-weight: bold;
                color: white;
                font-weight: bold; 
                font-size: 12px;
                padding: 3px 8px;
                border-radius: 6px;
            }
            QPushButton:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10B981, stop:1 #059669); }
            QPushButton:disabled { background: #334155; color: #94A3B8; font-weight: bold; }
        """)
        self.play_video_btn.clicked.connect(self.play_video)

        # Play Audio Button
        self.play_audio_btn = QPushButton("▶ ចាក់សំឡេង")
        self.play_audio_btn.setFixedHeight(28)
        self.play_audio_btn.setEnabled(False)
        self.play_audio_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_audio_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1); border: none; font-weight: bold;
                color: white;
                font-weight: bold; 
                font-size: 12px;
                padding: 3px 8px;
                border-radius: 6px;
            }
            QPushButton:hover { background-color: #6D28D9; }
            QPushButton:disabled { background: #334155; color: #94A3B8; font-weight: bold; }
        """)
        self.play_audio_btn.clicked.connect(self.play_audio)

        # Export SRT Button
        self.export_btn = QPushButton("💾 Export SRT")
        self.export_btn.setFixedHeight(28)
        self.export_btn.setEnabled(False)
        self.export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1); border: none; font-weight: bold; box-shadow: 0 0 10px rgba(56,189,248,0.5);
                color: white;
                font-weight: bold; 
                font-size: 12px;
                padding: 3px 8px;
                border-radius: 6px;
            }
            QPushButton:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563EB, stop:1 #4F46E5); }
            QPushButton:disabled { background: #334155; color: #94A3B8; font-weight: bold; }
        """)
        self.export_btn.clicked.connect(self.manual_export_srt)

        # Open Folder Button
        self.save_video_as_btn = QPushButton("📂 Save វីដេអូទុក...")
        self.save_video_as_btn.setFixedHeight(28)
        self.save_video_as_btn.setEnabled(False)
        self.save_video_as_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_video_as_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1); border: none; font-weight: bold;
                color: #94A3B8; font-weight: bold; font-size: 12px;
                padding: 3px 8px;
                border-radius: 6px;
                border: 1px solid #475569;
            }
            QPushButton:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4F46E5, stop:1 #7C3AED); font-weight: bold; color: white; }
            QPushButton:disabled { background: #334155; color: #94A3B8; font-weight: bold; }
        """)
        self.save_video_as_btn.clicked.connect(self.save_video_as)

        # Header Logo Watermark Settings Button
        self.header_logo_btn = QPushButton("🖼️ Logo / Watermark")
        self.header_logo_btn.setFixedHeight(28)
        self.header_logo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.header_logo_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1E293B, stop:1 #0F172A);
                color: #38BDF8; font-weight: bold; font-size: 12px;
                padding: 3px 10px;
                border-radius: 6px;
                border: 1px solid #0284C7;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284C7, stop:1 #0369A1);
                color: white;
            }
        """)
        self.header_logo_btn.clicked.connect(self.open_logo_dialog)

        output_hub_layout.addWidget(self.play_video_btn)
        output_hub_layout.addWidget(self.play_audio_btn)
        output_hub_layout.addWidget(self.header_logo_btn)
        output_hub_layout.addWidget(self.export_btn)
        output_hub_layout.addWidget(self.save_video_as_btn)

        header_layout.addLayout(output_hub_layout)
        main_layout.addLayout(header_layout)

        # 2. Compact Video Input / Drop Area
        self.drop_area = DropArea()
        self.drop_area.files_selected.connect(self.on_files_selected)
        main_layout.addWidget(self.drop_area)

        # Selected File Banner (Replaces DropArea when a video is loaded)
        self.file_banner = QFrame()
        self.file_banner.setStyleSheet("""
            QFrame {
                background-color: rgba(15, 23, 42, 0.85);
                border: 1px solid #2563EB;
                border-radius: 8px;
                padding: 2px 8px;
            }
        """)
        self.file_banner.setVisible(False)
        banner_layout = QHBoxLayout(self.file_banner)
        banner_layout.setContentsMargins(6, 6, 6, 6)
        banner_layout.setSpacing(6)

        file_icon = QLabel("🎬")
        file_icon.setStyleSheet("font-size: 16px;")

        self.selected_file_label = QLabel("គ្មានវីដេអូត្រូវបានជ្រើសរើស")
        self.selected_file_label.setStyleSheet("font-size: 10px; color: #38BDF8; font-weight: bold; ")

        # Navigation buttons for queue
        self.prev_file_btn = QPushButton("◀")
        self.prev_file_btn.setFixedSize(26, 26)
        self.prev_file_btn.setToolTip("វីដេអូមុនក្នុង Queue (Previous Video)")
        self.prev_file_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.prev_file_btn.setStyleSheet("""
            QPushButton {
                background: #1E293B; color: #38BDF8; font-weight: bold; font-size: 11px;
                border: 1px solid #334155; border-radius: 6px;
            }
            QPushButton:hover { background: #334155; color: white; }
            QPushButton:disabled { color: #64748B; border-color: #1E293B; background: transparent; }
        """)
        self.prev_file_btn.clicked.connect(self.prev_video_in_queue)
        self.prev_file_btn.setVisible(False)

        self.next_file_btn = QPushButton("▶")
        self.next_file_btn.setFixedSize(26, 26)
        self.next_file_btn.setToolTip("វីដេអូបន្ទាប់ក្នុង Queue (Next Video)")
        self.next_file_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.next_file_btn.setStyleSheet("""
            QPushButton {
                background: #1E293B; color: #38BDF8; font-weight: bold; font-size: 11px;
                border: 1px solid #334155; border-radius: 6px;
            }
            QPushButton:hover { background: #334155; color: white; }
            QPushButton:disabled { color: #64748B; border-color: #1E293B; background: transparent; }
        """)
        self.next_file_btn.clicked.connect(self.next_video_in_queue)
        self.next_file_btn.setVisible(False)

        self.queue_list_btn = QPushButton("📋 បញ្ជីវីដេអូ")
        self.queue_list_btn.setToolTip("មើលបញ្ជីវីដេអូទាំងអស់ក្នុង Queue និងគ្រប់គ្រង")
        self.queue_list_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.queue_list_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284C7, stop:1 #0EA5E9);
                color: white; font-weight: bold; padding: 2px 8px;
                border-radius: 6px; font-size: 12px; border: 1px solid #38BDF8;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0369A1, stop:1 #0284C7);
            }
        """)
        self.queue_list_btn.clicked.connect(self.open_queue_dialog)
        self.queue_list_btn.setVisible(False)

        self.change_folder_btn = QPushButton("📁 ប្តូរ Folder")
        self.change_folder_btn.setToolTip("ជ្រើសរើស Folder ថ្មី ដើម្បីបញ្ចូលវីដេអូទាំងអស់")
        self.change_folder_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.change_folder_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #10B981);
                color: white; font-weight: bold; padding: 2px 8px;
                border-radius: 6px; font-size: 12px; border: 1px solid #34D399;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #047857, stop:1 #059669);
            }
        """)
        self.change_folder_btn.clicked.connect(self.drop_area.browse_folder)

        self.change_file_btn = QPushButton("🎬 ប្តូរ File")
        self.change_file_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.change_file_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1); border: none; font-weight: bold;
                color: white; font-weight: bold; 
                border: 1px solid rgba(0, 0, 0, 20);
                font-size: 12px;
                font-weight: bold; 
                padding: 2px 8px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4F46E5, stop:1 #7C3AED);
                color: white;
            }
        """)
        self.change_file_btn.clicked.connect(self.drop_area.browse_file)

        self.reset_btn = QPushButton("🔄 បញ្ចូលថ្មី")
        self.reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1); border: none; font-weight: bold;
                color: white;
                font-weight: bold; 
                font-size: 12px;
                padding: 2px 8px;
                border-radius: 6px;
                border: 1px solid #B91C1C;
            }
            QPushButton:hover { background-color: qlineargradient(spread:pad, x1:0, y1:0, x2:1, y2:1, stop:0 rgba(220, 38, 38, 255), stop:1 rgba(153, 27, 27, 255)); }
            QPushButton:disabled { background: #334155; color: #94A3B8; font-weight: bold; }
        """)
        self.reset_btn.clicked.connect(self.reset_app)

        self.clear_file_btn = QPushButton("✕")
        self.clear_file_btn.setFixedSize(26, 26)
        self.clear_file_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_file_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: white; font-weight: bold; font-size: 12px;
                border: none;
                border-radius: 13px;
            }
            QPushButton:hover {
                background-color: rgba(239, 68, 68, 0.15);
            }
        """)
        self.clear_file_btn.clicked.connect(self.clear_selected_file)

        banner_layout.addWidget(file_icon)
        banner_layout.addWidget(self.selected_file_label)
        banner_layout.addWidget(self.prev_file_btn)
        banner_layout.addWidget(self.next_file_btn)
        banner_layout.addStretch()
        banner_layout.addWidget(self.queue_list_btn)
        banner_layout.addWidget(self.change_folder_btn)
        banner_layout.addWidget(self.change_file_btn)
        banner_layout.addWidget(self.reset_btn)
        banner_layout.addWidget(self.clear_file_btn)
        main_layout.addWidget(self.file_banner)

        # 3. Primary Control Deck (Responsive 2-Tier Command Bar)
        control_deck = QFrame()
        control_deck.setStyleSheet("""
            QFrame {
                background-color: rgba(30, 41, 59, 0.75);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
                padding: 4px 6px;
            }
        """)
        deck_layout = QVBoxLayout(control_deck)
        deck_layout.setContentsMargins(6, 6, 6, 6)
        deck_layout.setSpacing(6)

        # Tier 1: Primary Dubbing & Audio Controls
        deck_row1 = QHBoxLayout()
        deck_row1.setContentsMargins(0, 0, 0, 0)
        deck_row1.setSpacing(8)

        # 1-Click Master Hero Button
        self.one_click_btn = QPushButton("⚡ ១-Click បកប្រែ & ចេញវីដេអូភ្លាម")
        self.one_click_btn.setFixedHeight(26)
        self.one_click_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.one_click_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:0.5 #2563EB, stop:1 #7C3AED);
                color: white; font-weight: bold; font-size: 11px;
                padding: 2px 10px;
                border-radius: 6px;
                border: 1px solid #34D399;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #047857, stop:0.5 #1D4ED8, stop:1 #6D28D9);
            }
            QPushButton:disabled { background: #334155; color: #94A3B8; font-weight: bold; }
        """)
        self.one_click_btn.clicked.connect(self.start_one_click_dubbing)

        # Cancel Button
        self.cancel_btn = QPushButton("⏹ បោះបង់")
        self.cancel_btn.setFixedHeight(26)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.setStyleSheet("""
            QPushButton {
                background: #EF4444; border: none; font-weight: bold;
                color: white;
                font-size: 11px;
                padding: 2px 10px;
                border-radius: 6px;
            }
            QPushButton:hover { background-color: #DC2626; }
            QPushButton:disabled { background: #334155; color: #94A3B8; font-weight: bold; }
        """)
        self.cancel_btn.clicked.connect(self.cancel_processing)

        # Voice Selector Combo
        voice_box = QHBoxLayout()
        voice_box.setSpacing(4)
        v_icon = QLabel("🎙")
        v_icon.setStyleSheet("font-size: 11px;")
        self.voice_combo = QComboBox()
        self.voice_combo.addItem("👨 ពិសិដ្ឋ (សំឡេងប្រុស - Male)", "piseth")
        self.voice_combo.addItem("👩 ស្រីមុំ (សំឡេងស្រី - Female)", "sreymom")
        self.voice_combo.addItem("✨ ស្វ័យប្រវត្តតាមតួអង្គ (Auto Detect)", "auto_gender")
        self.voice_combo.setStyleSheet("padding: 2px 6px; min-width: 135px; font-size: 11px;")
        self.voice_combo.setFixedHeight(26)
        voice_box.addWidget(v_icon)
        voice_box.addWidget(self.voice_combo)

        # Speed Combo
        speed_box = QHBoxLayout()
        speed_box.setSpacing(4)
        s_icon = QLabel("⚡")
        s_icon.setStyleSheet("font-size: 11px;")
        self.tts_speed_combo = QComboBox()
        self.tts_speed_combo.addItem("Auto (ស៊ីតាមនាទី និងចំនួនពាក្យ ណែនាំ)", "auto")
        self.tts_speed_combo.addItem("យឺតតាមរឿងភាគ (-10%)", "-10%")
        self.tts_speed_combo.addItem("យឺតបន្តិច (-5%)", "-5%")
        self.tts_speed_combo.addItem("ធម្មតា (+0%)", "+0%")
        self.tts_speed_combo.addItem("រហ័ស (+10%)", "+10%")
        self.tts_speed_combo.addItem("រហ័សជាងធម្មតា (+20%)", "+20%")
        self.tts_speed_combo.setStyleSheet("padding: 2px 6px; min-width: 120px; font-size: 11px;")
        self.tts_speed_combo.setFixedHeight(26)
        speed_box.addWidget(s_icon)
        speed_box.addWidget(self.tts_speed_combo)

        # Original Volume Combo
        vol_box = QHBoxLayout()
        vol_box.setSpacing(4)
        vol_icon = QLabel("🔊")
        vol_icon.setStyleSheet("font-size: 11px;")
        self.orig_vol_combo = QComboBox()
        self.orig_vol_combo.addItem("🎵 ទុកតែភ្លេង BGM (លុបសំឡេងនិយាយ) 15% (ណែនាំ)", {"vol": 0.15, "vocal_remover": True})
        self.orig_vol_combo.addItem("🎵 ទុកតែភ្លេង BGM (លុបសំឡេងនិយាយ) 25%", {"vol": 0.25, "vocal_remover": True})
        self.orig_vol_combo.addItem("🎵 ទុកតែភ្លេង BGM (លុបសំឡេងនិយាយ) 10%", {"vol": 0.10, "vocal_remover": True})
        self.orig_vol_combo.addItem("🔊 បន្ថយសំឡេងដើមសល់ 15%", {"vol": 0.15, "vocal_remover": False})
        self.orig_vol_combo.addItem("🔊 បន្ថយសំឡេងដើមសល់ 10%", {"vol": 0.10, "vocal_remover": False})
        self.orig_vol_combo.addItem("🔊 បន្ថយសំឡេងដើមសល់ 25%", {"vol": 0.25, "vocal_remover": False})
        self.orig_vol_combo.addItem("🔇 បិទ 0% (Mute) (គ្មានភ្លេង)", {"vol": 0.00, "vocal_remover": False})
        self.orig_vol_combo.addItem("🔊 រក្សា 100% (សំឡេងដើមពេញ)", {"vol": 1.00, "vocal_remover": False})
        self.orig_vol_combo.setStyleSheet("padding: 2px 6px; min-width: 145px; font-size: 11px;")
        self.orig_vol_combo.setFixedHeight(26)
        vol_box.addWidget(vol_icon)
        vol_box.addWidget(self.orig_vol_combo)

        # Sync Offset (Lip-sync Timing) Combo
        sync_box = QHBoxLayout()
        sync_box.setSpacing(4)
        sync_icon = QLabel("⏱")
        sync_icon.setStyleSheet("font-size: 11px;")
        self.sync_offset_combo = QComboBox()
        self.sync_offset_combo.addItem("⏱ ធម្មតា (+0.12s ណែនាំ)", 0.12)
        self.sync_offset_combo.addItem("⏱ ទាន់មាត់ (+0.20s)", 0.20)
        self.sync_offset_combo.addItem("⏱ យឺតបន្តិច (+0.30s)", 0.30)
        self.sync_offset_combo.addItem("⏱ យឺតច្រើន (+0.50s)", 0.50)
        self.sync_offset_combo.addItem("⏱ ចង្វាក់ដើម (0.0s)", 0.00)
        self.sync_offset_combo.addItem("⏱ លឿនបន្តិច (-0.10s)", -0.10)
        self.sync_offset_combo.setStyleSheet("padding: 2px 6px; min-width: 130px; font-size: 11px;")
        self.sync_offset_combo.setFixedHeight(26)
        sync_box.addWidget(sync_icon)
        sync_box.addWidget(self.sync_offset_combo)

        # Advanced Settings Toggle Button
        self.toggle_settings_btn = QPushButton("⚙️ កម្រិតខ្ពស់ ▾")
        self.toggle_settings_btn.setFixedHeight(26)
        self.toggle_settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_settings_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1);
                color: white; font-weight: bold; 
                border: 1px solid #475569;
                font-size: 11px;
                padding: 2px 10px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4F46E5, stop:1 #7C3AED);
                border-color: #6366F1;
            }
        """)
        self.toggle_settings_btn.clicked.connect(self.toggle_advanced_settings)

        deck_row1.addWidget(self.one_click_btn)
        deck_row1.addWidget(self.cancel_btn)
        deck_row1.addLayout(voice_box)
        deck_row1.addLayout(speed_box)
        deck_row1.addLayout(vol_box)
        deck_row1.addLayout(sync_box)
        deck_row1.addStretch()
        deck_row1.addWidget(self.toggle_settings_btn)

        # Tier 2: Visual Overlays & Effects (Blur, Subtitles, Logo) in grouped pills
        deck_row2 = QHBoxLayout()
        deck_row2.setContentsMargins(0, 0, 0, 0)
        deck_row2.setSpacing(8)

        # 1. Blur Subtitle Pill
        blur_pill = QFrame()
        blur_pill.setStyleSheet("""
            QFrame {
                background-color: rgba(15, 23, 42, 0.65);
                border: 1px solid rgba(56, 189, 248, 0.3);
                border-radius: 6px;
                padding: 1px 4px;
            }
        """)
        blur_pill_layout = QHBoxLayout(blur_pill)
        blur_pill_layout.setContentsMargins(4, 2, 4, 2)
        blur_pill_layout.setSpacing(6)

        self.blur_sub_check = QCheckBox("🌫️ Blur បាំង Subtitle")
        self.blur_sub_check.setChecked(saved_cfg.get("blur_sub_enabled", False))
        self.blur_sub_check.toggled.connect(self._on_blur_sub_toggled)
        self.blur_sub_check.setStyleSheet("""
            QCheckBox {
                font-size: 11px;
                color: #38BDF8;
                font-weight: bold;
                border: none;
                background: transparent;
            }
            QCheckBox::indicator {
                width: 14px;
                height: 14px;
            }
        """)

        self.blur_settings_btn = QPushButton("⚙️ កំណត់ Blur")
        self.blur_settings_btn.setToolTip("កំណត់ទីតាំង កម្ពស់ និងកម្រិត Blur បាំង Subtitle ចាស់")
        self.blur_settings_btn.setFixedHeight(22)
        self.blur_settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.blur_settings_btn.setStyleSheet("""
            QPushButton {
                background: #1E293B;
                color: #38BDF8;
                font-size: 10px;
                font-weight: bold;
                border: 1px solid #0284C7;
                padding: 1px 8px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background: #0284C7;
                color: white;
            }
        """)
        self.blur_settings_btn.clicked.connect(self.open_blur_dialog)

        blur_pill_layout.addWidget(self.blur_sub_check)
        blur_pill_layout.addWidget(self.blur_settings_btn)

        # 2. Burn Subtitle Pill
        sub_pill = QFrame()
        sub_pill.setStyleSheet("""
            QFrame {
                background-color: rgba(15, 23, 42, 0.65);
                border: 1px solid rgba(252, 211, 77, 0.3);
                border-radius: 6px;
                padding: 1px 4px;
            }
        """)
        sub_pill_layout = QHBoxLayout(sub_pill)
        sub_pill_layout.setContentsMargins(4, 2, 4, 2)
        sub_pill_layout.setSpacing(6)

        self.burn_subtitles_check = QCheckBox("🔤 បង្កប់ Subtitle លើវីដេអូ")
        self.burn_subtitles_check.setChecked(saved_cfg.get("burn_subtitles", True))
        self.burn_subtitles_check.toggled.connect(self._on_burn_subtitles_toggled)
        self.burn_subtitles_check.setStyleSheet("""
            QCheckBox {
                font-size: 11px;
                color: #FCD34D;
                font-weight: bold;
                border: none;
                background: transparent;
            }
            QCheckBox::indicator {
                width: 14px;
                height: 14px;
            }
        """)

        self.sub_settings_btn = QPushButton("🎨 ម៉ូដ & ចលនាអក្សរ")
        self.sub_settings_btn.setToolTip("ជ្រើសរើស Font អក្សរខ្មែរ (Khmer OS Battambang...) និងម៉ូដពណ៌ Subtitle លើវីដេអូ")
        self.sub_settings_btn.setFixedHeight(22)
        self.sub_settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sub_settings_btn.setStyleSheet("""
            QPushButton {
                background: #1E293B;
                color: #FCD34D;
                font-size: 10px;
                font-weight: bold;
                border: 1px solid #D97706;
                padding: 1px 8px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background: #D97706;
                color: white;
            }
        """)
        self.sub_settings_btn.clicked.connect(self.open_subtitle_style_dialog)

        sub_pill_layout.addWidget(self.burn_subtitles_check)
        sub_pill_layout.addWidget(self.sub_settings_btn)

        # 3. Logo / Watermark Pill
        logo_pill = QFrame()
        logo_pill.setStyleSheet("""
            QFrame {
                background-color: rgba(15, 23, 42, 0.65);
                border: 1px solid rgba(167, 139, 250, 0.3);
                border-radius: 6px;
                padding: 1px 4px;
            }
        """)
        logo_pill_layout = QHBoxLayout(logo_pill)
        logo_pill_layout.setContentsMargins(4, 2, 4, 2)
        logo_pill_layout.setSpacing(6)

        self.burn_logo_check = QCheckBox("🖼️ បង្កប់ Logo")
        has_burn_flag = saved_cfg.get("burn_logo")
        if has_burn_flag is not None:
            logo_active_initial = bool(has_burn_flag and (saved_cfg.get("logo_enabled", False) or saved_cfg.get("video_wm_enabled", False)))
        else:
            logo_active_initial = bool(saved_cfg.get("logo_enabled", False) or saved_cfg.get("video_wm_enabled", False))
        self.burn_logo_check.setChecked(logo_active_initial)
        self.burn_logo_check.setToolTip("បើក/បិទ ការបង្កប់ Logo ឬ Video Watermark លើវីដេអូស្រង់ (បើដោះធីក នឹងមិនមាន Logo លើវីដេអូឡើយ)")
        self.burn_logo_check.setStyleSheet("""
            QCheckBox {
                font-size: 11px;
                color: #A78BFA;
                font-weight: bold;
                border: none;
                background: transparent;
            }
            QCheckBox::indicator {
                width: 14px;
                height: 14px;
            }
        """)
        self.burn_logo_check.toggled.connect(self._on_burn_logo_toggled)

        self.logo_settings_btn = QPushButton("⚙️ កំណត់ Logo")
        self.logo_settings_btn.setToolTip("បើកផ្ទាំងសារ៉េទីតាំង និងជ្រើសរើស Logo / Video Watermark")
        self.logo_settings_btn.setFixedHeight(22)
        self.logo_settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.logo_settings_btn.setStyleSheet("""
            QPushButton {
                background: #1E293B;
                color: #A78BFA;
                font-size: 10px;
                font-weight: bold;
                border: 1px solid #7C3AED;
                padding: 1px 8px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background: #7C3AED;
                color: white;
            }
        """)
        self.logo_settings_btn.clicked.connect(self.open_logo_dialog)

        logo_pill_layout.addWidget(self.burn_logo_check)
        logo_pill_layout.addWidget(self.logo_settings_btn)

        deck_row2.addWidget(blur_pill)
        deck_row2.addWidget(sub_pill)
        deck_row2.addWidget(logo_pill)
        deck_row2.addStretch()

        deck_layout.addLayout(deck_row1)
        deck_layout.addLayout(deck_row2)

        main_layout.addWidget(control_deck)

        # 4. Collapsible Advanced Drawer (Hidden by default to keep GUI clean and spacious)
        self.advanced_drawer = QFrame()
        self.advanced_drawer.setStyleSheet("""
            QFrame {
                background-color: rgba(15, 23, 42, 0.75);
                border: 1px solid rgba(0, 0, 0, 20);
                border-radius: 8px;
                padding: 4px;
            }
        """)
        self.advanced_drawer.setVisible(False)
        drawer_layout = QVBoxLayout(self.advanced_drawer)
        drawer_layout.setContentsMargins(6, 6, 6, 6)
        drawer_layout.setSpacing(6)

        # Advanced Row 1: Model, Engine, Mode, Sync Offset
        adv_row1 = QHBoxLayout()
        adv_row1.setSpacing(8)

        m_label = QLabel("Whisper:")
        m_label.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: bold;")
        self.model_combo = QComboBox()
        self.model_combo.addItem("Groq API (Cloud - លឿនបំផុត)", "groq")
        self.model_combo.addItem("Base (Turbo ណែនាំ)", "base")
        self.model_combo.addItem("Small (កម្រិតច្បាស់ខ្ពស់)", "small")
        self.model_combo.addItem("Tiny (លឿនបំផុត)", "tiny")
        self.model_combo.addItem("Medium (ច្បាស់បំផុត)", "medium")
        self.model_combo.setStyleSheet("padding: 1px 4px; font-size: 10px; min-width: 140px;")
        self.model_combo.setFixedHeight(24)
        self.model_combo.currentIndexChanged.connect(self.on_model_changed)

        e_label = QLabel("ម៉ាស៊ីនបកប្រែ:")
        e_label.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: bold;")
        self.engine_combo = QComboBox()
        self.engine_combo.addItem("🆓 Gemini Flash-Lite (ប្រើកូតា Free បានច្រើនវីដេអូ)", "gemini_free")
        self.engine_combo.addItem("🎬 Gemini 3 Flash (គុណភាពសាច់រឿងខ្ពស់បំផុត)", "gemini")
        saved_engine = saved_cfg.get("translation_engine", "gemini_free")
        idx_eng = self.engine_combo.findData(saved_engine)
        self.engine_combo.setCurrentIndex(idx_eng if idx_eng >= 0 else 0)
        self.engine_combo.currentIndexChanged.connect(self.on_engine_changed)
        self.engine_combo.setStyleSheet("padding: 1px 4px; font-size: 10px; min-width: 195px;")
        self.engine_combo.setFixedHeight(24)

        mode_label = QLabel("ទម្រង់ SRT / ម៉ូដ:")
        mode_label.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: bold;")
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("អក្សរខ្មែរ (Khmer Only)", "khmer")
        self.mode_combo.addItem("ពីរភាសា (Dual)", "dual")
        self.mode_combo.addItem("ភាសាដើម (Original)", "original")
        self.mode_combo.setStyleSheet("padding: 1px 4px; font-size: 10px; min-width: 135px;")
        self.mode_combo.setFixedHeight(24)
        saved_mode = saved_cfg.get("subtitle_mode", "khmer")
        idx_sm = self.mode_combo.findData(saved_mode)
        if idx_sm >= 0:
            self.mode_combo.setCurrentIndex(idx_sm)
        def on_main_mode_changed(idx):
            c = load_config()
            c["subtitle_mode"] = self.mode_combo.currentData()
            save_config(c)
        self.mode_combo.currentIndexChanged.connect(on_main_mode_changed)

        adv_row1.addWidget(m_label)
        adv_row1.addWidget(self.model_combo)
        adv_row1.addWidget(e_label)
        adv_row1.addWidget(self.engine_combo)
        adv_row1.addWidget(mode_label)
        adv_row1.addWidget(self.mode_combo)
        adv_row1.addStretch()
        drawer_layout.addLayout(adv_row1)

        # Advanced Row 1b: Automation Options
        adv_row_opts = QHBoxLayout()
        adv_row_opts.setSpacing(14)

        self.auto_export_check = QCheckBox("Auto Export SRT")
        self.auto_export_check.setChecked(saved_cfg.get("auto_export_srt", False))
        self.auto_export_check.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: bold;")
        def on_auto_export_toggled(checked: bool):
            c = load_config()
            c["auto_export_srt"] = checked
            save_config(c)
        self.auto_export_check.toggled.connect(on_auto_export_toggled)

        self.auto_dub_check = QCheckBox("Auto Dub វីដេអូ")
        self.auto_dub_check.setChecked(True)
        self.auto_dub_check.setStyleSheet("font-size: 10px; color: #34D399; font-weight: bold;")

        self.loop_main_video_check = QCheckBox("🔁 Loop វីដេអូដើម (សារឡើងវិញបើ audio វែងជាង)")
        self.loop_main_video_check.setToolTip("សារវីដេអូដើមឡើងវិញ បើសិនជាសំឡេងបកប្រែវែងជាងវីដេអូ")
        self.loop_main_video_check.setChecked(saved_cfg.get("loop_main_video", False))
        self.loop_main_video_check.setStyleSheet("font-size: 10px; color: #38BDF8; font-weight: bold;")
        def on_loop_main_changed(checked: bool):
            c = load_config()
            c["loop_main_video"] = checked
            save_config(c)
        self.loop_main_video_check.toggled.connect(on_loop_main_changed)

        adv_row_opts.addWidget(self.auto_export_check)
        adv_row_opts.addWidget(self.auto_dub_check)
        adv_row_opts.addWidget(self.loop_main_video_check)
        adv_row_opts.addStretch()
        drawer_layout.addLayout(adv_row_opts)

        def count_keys(txt: str) -> int:
            import re
            return len([x for x in re.split(r'[,;\n\r\t]+', txt.strip()) if x.strip()])

        # Gemini API Key Row (inside drawer)
        self.gemini_row = QWidget()
        gemini_layout = QHBoxLayout(self.gemini_row)
        gemini_layout.setContentsMargins(6, 6, 6, 6)
        self.gemini_label = QLabel("🔑 Gemini API Key:")
        self.gemini_label.setStyleSheet("font-size: 10px; color: #38BDF8; font-weight: bold; ")
        self.gemini_key_input = QLineEdit()
        self.gemini_key_input.setPlaceholderText("បញ្ចូល Gemini API Keys (អាចដាក់ច្រើនបំបែកដោយក្បៀស , វានឹង auto switch ពេលអស់ limit)...")
        self.gemini_key_input.setToolTip("💡 គន្លឹះ៖ អាចដាក់ Free Keys ច្រើន (ឧ. Key1, Key2, Key3) បំបែកដោយសញ្ញាក្បៀស (,) ដើម្បីឱ្យកម្មវិធី Auto-Rotate កុំឱ្យជាប់ Limit 15 RPM!")
        self.gemini_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.gemini_key_input.setStyleSheet("padding: 1px 4px; background-color: rgba(255, 255, 255, 150); border: 1px solid rgba(0, 0, 0, 20); border-radius: 4px; font-size: 10px;")
        self.gemini_key_input.setFixedHeight(24)

        self.gemini_eye_btn = QPushButton("👁️")
        self.gemini_eye_btn.setFixedSize(24, 24)
        self.gemini_eye_btn.setToolTip("បង្ហាញ / លាក់ API Keys")
        self.gemini_eye_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.gemini_eye_btn.setStyleSheet("padding: 0px; font-size: 11px; background: rgba(255,255,255,100); border: 1px solid rgba(0,0,0,30); border-radius: 4px;")
        def toggle_gemini_eye():
            if self.gemini_key_input.echoMode() == QLineEdit.EchoMode.Password:
                self.gemini_key_input.setEchoMode(QLineEdit.EchoMode.Normal)
            else:
                self.gemini_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.gemini_eye_btn.clicked.connect(toggle_gemini_eye)

        saved_key = saved_cfg.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")
        if saved_key:
            self.gemini_key_input.setText(saved_key)

        def update_gemini_label(txt: str):
            cnt = count_keys(txt)
            if cnt > 1:
                self.gemini_label.setText(f"🔑 Gemini API Keys ({cnt} Keys Auto-Rotate):")
                self.gemini_label.setStyleSheet("font-size: 10px; color: #10B981; font-weight: bold; ")
            else:
                self.gemini_label.setText("🔑 Gemini API Key:")
                self.gemini_label.setStyleSheet("font-size: 10px; color: #38BDF8; font-weight: bold; ")

        def on_gemini_key_changed(new_key: str):
            cfg = load_config()
            cfg["gemini_api_key"] = new_key.strip()
            save_config(cfg)
            update_gemini_label(new_key)
        self.gemini_key_input.textChanged.connect(on_gemini_key_changed)
        update_gemini_label(saved_key)

        self.get_key_btn = QPushButton("🔗 យក Key ឥតគិតថ្លៃ")
        self.get_key_btn.setFixedHeight(24)
        self.get_key_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.get_key_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1); border: none; font-weight: bold;
                color: white; font-weight: bold; 
                border: 1px solid #0284C7;
                font-size: 10px;
                font-weight: bold; 
                padding: 2px 8px;
                border-radius: 4px;
            }
            QPushButton:hover { background-color: qlineargradient(spread:pad, x1:0, y1:0, x2:1, y2:1, stop:0 rgba(56, 189, 248, 255), stop:1 rgba(2, 132, 199, 255)); box-shadow: 0 0 10px rgba(56,189,248,0.5); color: white; }
        """)
        self.get_key_btn.clicked.connect(lambda: webbrowser.open("https://aistudio.google.com/app/apikey"))

        gemini_layout.addWidget(self.gemini_label)
        gemini_layout.addWidget(self.gemini_key_input)
        gemini_layout.addWidget(self.gemini_eye_btn)
        gemini_layout.addWidget(self.get_key_btn)
        self.gemini_row.setVisible(True)
        drawer_layout.addWidget(self.gemini_row)
        
        # Now that gemini_row is initialized, apply saved translation engine mode
        self.on_engine_changed()

        # Groq API Key Row (inside drawer)
        self.groq_row = QWidget()
        groq_layout = QHBoxLayout(self.groq_row)
        groq_layout.setContentsMargins(6, 6, 6, 6)
        self.groq_label = QLabel("⚡ Groq API Key:")
        self.groq_label.setStyleSheet("font-size: 10px; color: #F59E0B; font-weight: bold; ")
        self.groq_key_input = QLineEdit()
        self.groq_key_input.setPlaceholderText("បញ្ចូល Groq API Keys (អាចដាក់ច្រើនបំបែកដោយក្បៀស , វានឹង auto switch ពេលអស់ limit)...")
        self.groq_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.groq_key_input.setStyleSheet("padding: 1px 4px; background-color: rgba(255, 255, 255, 150); border: 1px solid rgba(0, 0, 0, 20); border-radius: 4px; font-size: 10px;")
        self.groq_key_input.setFixedHeight(24)

        self.groq_eye_btn = QPushButton("👁️")
        self.groq_eye_btn.setFixedSize(24, 24)
        self.groq_eye_btn.setToolTip("បង្ហាញ / លាក់ API Keys")
        self.groq_eye_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.groq_eye_btn.setStyleSheet("padding: 0px; font-size: 11px; background: rgba(255,255,255,100); border: 1px solid rgba(0,0,0,30); border-radius: 4px;")
        def toggle_groq_eye():
            if self.groq_key_input.echoMode() == QLineEdit.EchoMode.Password:
                self.groq_key_input.setEchoMode(QLineEdit.EchoMode.Normal)
            else:
                self.groq_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.groq_eye_btn.clicked.connect(toggle_groq_eye)

        saved_groq_key = saved_cfg.get("groq_api_key") or os.environ.get("GROQ_API_KEY", "")
        if saved_groq_key:
            self.groq_key_input.setText(saved_groq_key)

        def update_groq_label(txt: str):
            cnt = count_keys(txt)
            if cnt > 1:
                self.groq_label.setText(f"⚡ Groq API Keys ({cnt} Keys Auto-Rotate):")
                self.groq_label.setStyleSheet("font-size: 10px; color: #10B981; font-weight: bold; ")
            else:
                self.groq_label.setText("⚡ Groq API Key:")
                self.groq_label.setStyleSheet("font-size: 10px; color: #F59E0B; font-weight: bold; ")

        def on_groq_key_changed(new_key: str):
            cfg = load_config()
            cfg["groq_api_key"] = new_key.strip()
            save_config(cfg)
            update_groq_label(new_key)
        self.groq_key_input.textChanged.connect(on_groq_key_changed)
        update_groq_label(saved_groq_key)

        self.get_groq_key_btn = QPushButton("🔗 យក Key ឥតគិតថ្លៃ")
        self.get_groq_key_btn.setFixedHeight(24)
        self.get_groq_key_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.get_groq_key_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1); border: none; font-weight: bold;
                color: white; font-weight: bold; 
                border: 1px solid #D97706;
                font-size: 10px;
                font-weight: bold; 
                padding: 2px 8px;
                border-radius: 4px;
            }
            QPushButton:hover { background-color: #D97706; color: white; }
        """)
        self.get_groq_key_btn.clicked.connect(lambda: webbrowser.open("https://console.groq.com/keys"))

        groq_layout.addWidget(self.groq_label)
        groq_layout.addWidget(self.groq_key_input)
        groq_layout.addWidget(self.groq_eye_btn)
        groq_layout.addWidget(self.get_groq_key_btn)
        self.groq_row.setVisible(self.model_combo.currentData() == "groq")
        drawer_layout.addWidget(self.groq_row)

        # Custom Background Music (BGM) Row
        self.bgm_row = QWidget()
        bgm_layout = QHBoxLayout(self.bgm_row)
        bgm_layout.setContentsMargins(6, 4, 6, 4)
        bgm_layout.setSpacing(6)

        bgm_lbl = QLabel("🎵 ភ្លេង Background (BGM):")
        bgm_lbl.setStyleSheet("font-size: 10px; color: #F43F5E; font-weight: bold;")
        self.bgm_path_input = QLineEdit()
        self.bgm_path_input.setPlaceholderText("ជ្រើសរើស File ភ្លេង MP3, WAV, M4A... ដើម្បីចាក់កំដរ Background វីដេអូ")
        self.bgm_path_input.setText(saved_cfg.get("bgm_path", ""))
        self.bgm_path_input.setStyleSheet("padding: 1px 4px; background-color: rgba(255, 255, 255, 150); border: 1px solid rgba(0, 0, 0, 20); border-radius: 4px; font-size: 10px;")
        self.bgm_path_input.setFixedHeight(24)
        def on_bgm_path_changed(txt: str):
            c = load_config()
            c["bgm_path"] = txt.strip()
            save_config(c)
        self.bgm_path_input.textChanged.connect(on_bgm_path_changed)

        self.browse_bgm_btn = QPushButton("🎵 រក File ភ្លេង")
        self.browse_bgm_btn.setFixedHeight(24)
        self.browse_bgm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_bgm_btn.setStyleSheet("""
            QPushButton {
                background: #E11D48; color: white; font-weight: bold;
                padding: 2px 10px; border-radius: 4px; border: none; font-size: 10px;
            }
            QPushButton:hover { background: #BE123C; }
        """)
        self.browse_bgm_btn.clicked.connect(self._browse_bgm)

        self.clear_bgm_btn = QPushButton("❌")
        self.clear_bgm_btn.setFixedSize(24, 24)
        self.clear_bgm_btn.setToolTip("លុប File ភ្លេងចេញ")
        self.clear_bgm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_bgm_btn.setStyleSheet("padding: 0px; font-size: 10px; background: rgba(255,255,255,100); border: 1px solid rgba(0,0,0,30); border-radius: 4px;")
        self.clear_bgm_btn.clicked.connect(lambda: self.bgm_path_input.setText(""))

        vol_lbl = QLabel("កម្រិត BGM:")
        vol_lbl.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: bold;")

        self.bgm_vol_combo = QComboBox()
        self.bgm_vol_combo.addItem("15% (ណែនាំ)", 0.15)
        self.bgm_vol_combo.addItem("10% (ស្រាល)", 0.10)
        self.bgm_vol_combo.addItem("20% (ល្មម)", 0.20)
        self.bgm_vol_combo.addItem("25%", 0.25)
        self.bgm_vol_combo.addItem("30% (ខ្លាំង)", 0.30)
        self.bgm_vol_combo.addItem("5% (ស្រទន់)", 0.05)
        self.bgm_vol_combo.setStyleSheet("padding: 1px 4px; font-size: 10px; min-width: 90px;")
        self.bgm_vol_combo.setFixedHeight(24)
        saved_bgm_vol = float(saved_cfg.get("bgm_volume", 0.15))
        idx_bvol = self.bgm_vol_combo.findData(saved_bgm_vol)
        if idx_bvol >= 0:
            self.bgm_vol_combo.setCurrentIndex(idx_bvol)
        def on_bgm_vol_changed(idx: int):
            c = load_config()
            c["bgm_volume"] = float(self.bgm_vol_combo.currentData() or 0.15)
            save_config(c)
        self.bgm_vol_combo.currentIndexChanged.connect(on_bgm_vol_changed)

        bgm_layout.addWidget(bgm_lbl)
        bgm_layout.addWidget(self.bgm_path_input, 1)
        bgm_layout.addWidget(self.browse_bgm_btn)
        bgm_layout.addWidget(self.clear_bgm_btn)
        bgm_layout.addWidget(vol_lbl)
        bgm_layout.addWidget(self.bgm_vol_combo)
        drawer_layout.addWidget(self.bgm_row)

        # Advanced Row 2: Manual Step-by-Step Action Buttons
        manual_actions_row = QHBoxLayout()
        manual_actions_row.setSpacing(6)

        manual_label = QLabel("🛠️ ដំណើរការម្តងមួយជំហាន:")
        manual_label.setStyleSheet("font-size: 10px; font-weight: bold; color: #F59E0B;")

        self.start_btn = QPushButton("🚀 ស្រង់ & បកប្រែតែ Subtitle")
        self.start_btn.setFixedHeight(24)
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1); border: none; font-weight: bold;
                color: white;
                font-size: 10px;
                font-weight: bold; 
                padding: 2px 8px;
                border-radius: 4px;
            }
            QPushButton:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #BFDBFE, stop:1 #93C5FD); }
            QPushButton:disabled { background: #334155; color: #94A3B8; font-weight: bold; }
        """)
        self.start_btn.clicked.connect(self.start_processing)

        self.generate_audio_btn = QPushButton("🎙 បង្កើតតែសំឡេង .MP3")
        self.generate_audio_btn.setFixedHeight(24)
        self.generate_audio_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.generate_audio_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1); border: none; font-weight: bold;
                color: white;
                font-size: 10px;
                font-weight: bold; 
                padding: 2px 8px;
                border-radius: 4px;
            }
            QPushButton:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #FCA5A5, stop:1 #F87171); }
            QPushButton:disabled { background: #334155; color: #94A3B8; font-weight: bold; }
        """)
        self.generate_audio_btn.clicked.connect(self.generate_khmer_audio)

        self.import_srt_btn = QPushButton("📥 នាំចូល File SRT")
        self.import_srt_btn.setFixedHeight(24)
        self.import_srt_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.import_srt_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1); border: none; font-weight: bold;
                color: white;
                font-size: 10px;
                font-weight: bold; 
                padding: 2px 8px;
                border-radius: 4px;
            }
            QPushButton:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #A5B4FC, stop:1 #818CF8); }
        """)
        self.import_srt_btn.clicked.connect(self.import_srt_file)

        manual_actions_row.addWidget(manual_label)
        manual_actions_row.addWidget(self.start_btn)
        manual_actions_row.addWidget(self.generate_audio_btn)
        manual_actions_row.addWidget(self.import_srt_btn)
        manual_actions_row.addStretch()

        drawer_layout.addLayout(manual_actions_row)
        main_layout.addWidget(self.advanced_drawer)

        # 5. Status & Live Progress Strip
        progress_strip = QFrame()
        progress_strip.setStyleSheet("""
            QFrame {
                background-color: rgba(15, 23, 42, 0.45);
                border-radius: 6px;
                padding: 2px 4px;
            }
        """)
        strip_layout = QVBoxLayout(progress_strip)
        strip_layout.setContentsMargins(6, 6, 6, 6)
        strip_layout.setSpacing(6)

        status_row = QHBoxLayout()
        self.status_indicator = QLabel("●")
        self.status_indicator.setStyleSheet("color: #10B981; font-size: 12px;")

        self.status_label = QLabel("ត្រៀមរួចរាល់ (Ready)")
        self.status_label.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: bold;")

        self.progress_pct_label = QLabel("0%")
        self.progress_pct_label.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: bold;")

        status_row.addWidget(self.status_indicator)
        status_row.addWidget(self.status_label)
        status_row.addStretch()
        status_row.addWidget(self.progress_pct_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: rgba(255, 255, 255, 180);
                border-radius: 3px;
                border: none;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6366F1, stop:0.5 #3B82F6, stop:1 #10B981);
                border-radius: 3px;
            }
        """)

        strip_layout.addLayout(status_row)
        strip_layout.addWidget(self.progress_bar)
        main_layout.addWidget(progress_strip)

        # 6. Subtitle Table Section (Hero View - Expands to occupy full window height!)
        table_container = QWidget()
        table_container_layout = QVBoxLayout(table_container)
        table_container_layout.setContentsMargins(6, 6, 6, 6)
        table_container_layout.setSpacing(6)

        table_header_row = QHBoxLayout()
        table_header_row.setSpacing(6)

        table_title = QLabel("📋 តារាង Subtitle ផ្ទាល់ (Live Subtitles)")
        table_title.setStyleSheet("font-size: 12px; font-weight: bold; color: #94A3B8;")

        self.segment_count_badge = QLabel("0 ឃ្លា (0 Segments)")
        self.segment_count_badge.setStyleSheet("""
            QLabel {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284C7, stop:1 #0369A1);
                color: #FFFFFF;
                font-size: 11px;
                font-weight: bold; 
                padding: 2px 10px;
                border-radius: 8px;
                border: 1px solid #38BDF8;
            }
        """)

        tip_label = QLabel("💡 ចុចកែពាក្យ ឬប្តូរសំឡេងក្នុងតារាងបាន")
        tip_label.setStyleSheet("font-size: 11px; color: #64748B;")

        # Export Orig SRT Button
        self.export_orig_btn = QPushButton("💾 ទាញយក SRT ដើម")
        self.export_orig_btn.setFixedHeight(26)
        self.export_orig_btn.setEnabled(False)
        self.export_orig_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_orig_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1);
                color: white;
                font-weight: bold; 
                font-size: 11px;
                padding: 2px 8px;
                border-radius: 6px;
                border: 1px solid #4F46E5;
            }
            QPushButton:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563EB, stop:1 #4F46E5); }
            QPushButton:disabled { background: #334155; color: #94A3B8; font-weight: bold; border: none; }
        """)
        self.export_orig_btn.clicked.connect(self.manual_export_orig_srt)

        # Copy Subtitles Button
        self.copy_subtitles_btn = QPushButton("📋 ចម្លង Subtitle ទាំងអស់")
        self.copy_subtitles_btn.setFixedHeight(26)
        self.copy_subtitles_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_subtitles_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10B981, stop:1 #059669);
                color: white;
                font-weight: bold;
                font-size: 11px;
                padding: 2px 8px;
                border-radius: 6px;
                border: 1px solid #059669;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #047857);
            }
        """)
        self.copy_subtitles_btn.clicked.connect(self.copy_all_subtitles)

        # Fast Merge Video Button
        self.merge_video_btn = QPushButton("🎬 បញ្ចូលតែវីដេអូ (Fast Merge)")
        self.merge_video_btn.setFixedHeight(26)
        self.merge_video_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.merge_video_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #F59E0B, stop:1 #D97706);
                color: white;
                font-weight: bold;
                font-size: 11px;
                padding: 2px 8px;
                border-radius: 6px;
                border: 1px solid #D97706;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #D97706, stop:1 #B45309);
            }
            QPushButton:disabled {
                background: #334155;
                color: #94A3B8;
                font-weight: bold;
                border: none;
            }
        """)
        self.merge_video_btn.clicked.connect(self.merge_audio_to_video)

        # Live Search / Filter Bar
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 ស្វែងរកក្នុងតារាង...")
        self.search_input.setFixedHeight(26)
        self.search_input.setMinimumWidth(130)
        self.search_input.setMaximumWidth(220)
        self.search_input.setStyleSheet("""
            QLineEdit { background-color: rgba(255, 255, 255, 10); border: 1px solid #CBD5E1; border-radius: 6px; color: #94A3B8; font-weight: bold; padding: 2px 6px; font-size: 11px; }
            QLineEdit:focus {
                border-color: #6366F1;
            }
        """)
        self.search_input.textChanged.connect(self.filter_table)

        table_header_row.addWidget(table_title)
        table_header_row.addWidget(self.segment_count_badge)
        table_header_row.addWidget(self.export_orig_btn)
        table_header_row.addWidget(self.copy_subtitles_btn)
        table_header_row.addWidget(self.merge_video_btn)
        table_header_row.addWidget(tip_label)
        table_header_row.addStretch()
        table_header_row.addWidget(self.search_input)

        table_container_layout.addLayout(table_header_row)

        self.table = QTableWidget()
        self.table_paste_filter = TablePasteEventFilter(self)
        self.table.installEventFilter(self.table_paste_filter)
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "ល.រ",
            "ចាប់ផ្តើម",
            "បញ្ចប់",
            "តួអង្គ (Voice)",
            "អត្ថបទដើម (Original Text)",
            "បកប្រែជាខ្មែរ (Khmer Translation)"
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(True)
        self.table.setStyleSheet("""
            QTableWidget {
                border: 1px solid rgba(0, 0, 0, 20);
                border-radius: 8px;
                background-color: rgba(255, 255, 255, 180);
                alternate-background-color: rgba(255, 255, 255, 120);
                gridline-color: rgba(0, 0, 0, 20); font-weight: bold;
                font-size: 14px;
                selection-background-color: rgba(99, 102, 241, 0.35);
                color: #0F172A;
            }
            QHeaderView::section { background-color: rgba(255, 255, 255, 15); color: #94A3B8; font-weight: bold;
                padding: 7px 10px;
                font-size: 12px;
                border: none;
                border-right: 1px solid rgba(0, 0, 0, 20);
                border-bottom: 1px solid rgba(0, 0, 0, 20);
            }
            QTableWidget::item {
                padding: 6px 10px;
            }
        """)
        table_container_layout.addWidget(self.table)

        def _on_global_voice_changed(idx):
            try:
                chosen = self.voice_combo.currentData()
                if chosen in ("piseth", "sreymom"):
                    target_idx = 0 if chosen == "piseth" else 1
                    for r in range(self.table.rowCount()):
                        w = self.table.cellWidget(r, 3)
                        if isinstance(w, QComboBox):
                            w.blockSignals(True)
                            w.setCurrentIndex(target_idx)
                            w.blockSignals(False)
                        if hasattr(self, "segments_data") and r < len(self.segments_data):
                            self.segments_data[r]["voice"] = chosen
                            self.segments_data[r]["speaker"] = "female" if chosen == "sreymom" else "male"
            except Exception:
                pass
        self.voice_combo.currentIndexChanged.connect(_on_global_voice_changed)

        # Add table container with stretch=1 so it expands to occupy all remaining space!
        main_layout.addWidget(table_container, 1)

        # Footer
        footer_label = QLabel("<a href='https://t.me/Trakula168' style='color: #64748B; text-decoration: none;'>រក្សារសិទ្ធគ្រប់យ៉ាង Trakula168 @2026</a>")
        footer_label.setOpenExternalLinks(True)
        footer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer_label.setStyleSheet("font-size: 12px; padding-top: 5px;")
        main_layout.addWidget(footer_label)

    def _on_burn_subtitles_toggled(self, checked: bool):
        cfg = load_config()
        cfg["burn_subtitles"] = checked
        save_config(cfg)

    def open_subtitle_style_dialog(self):
        dlg = SubtitleStyleDialog(self)
        if dlg.exec():
            cfg = load_config()
            font_name = cfg.get("subtitle_font", "Khmer OS Battambang")
            preset_name = cfg.get("subtitle_preset", "cinema_white")
            self.status_label.setText(f"✓ បានកែប្រែម៉ូដ Subtitle ({font_name} | {preset_name}) រួចរាល់!")

    def _on_burn_logo_toggled(self, checked: bool):
        cfg = load_config()
        cfg["burn_logo"] = checked
        if not checked:
            cfg["logo_enabled"] = False
            cfg["video_wm_enabled"] = False
            save_config(cfg)
            self.status_label.setText("🚫 បានបិទការបង្កប់ Logo/Watermark លើវីដេអូ")
        else:
            has_logo = bool(cfg.get("logo_path") and os.path.exists(cfg.get("logo_path")))
            has_vwm = bool(cfg.get("video_wm_path") and os.path.exists(cfg.get("video_wm_path")))
            if not has_logo and not has_vwm:
                self.open_logo_dialog()
                return
            if has_logo:
                cfg["logo_enabled"] = True
            if has_vwm:
                cfg["video_wm_enabled"] = True
            save_config(cfg)
            self.status_label.setText("✓ បានបើកការបង្កប់ Logo/Watermark")

    def open_logo_dialog(self):
        dlg = LogoSettingsDialog(self, current_video_path=self.current_video_path)
        dlg.exec()
        cfg = load_config()
        is_any_enabled = bool(cfg.get("logo_enabled", False) or cfg.get("video_wm_enabled", False))
        if hasattr(self, 'burn_logo_check'):
            self.burn_logo_check.blockSignals(True)
            self.burn_logo_check.setChecked(is_any_enabled)
            self.burn_logo_check.blockSignals(False)

    def _on_blur_sub_toggled(self, checked: bool):
        cfg = load_config()
        cfg["blur_sub_enabled"] = checked
        save_config(cfg)
        if checked:
            self.status_label.setText("🌫️ បានបើកមុខងារ Blur បាំង Subtitle ចាស់លើវីដេអូ")
        else:
            self.status_label.setText("🚫 បានបិទមុខងារ Blur បាំង Subtitle ចាស់")

    def open_blur_dialog(self):
        dlg = BlurSubtitleDialog(self, current_video_path=self.current_video_path)
        if dlg.exec():
            cfg = load_config()
            if hasattr(self, 'blur_sub_check'):
                self.blur_sub_check.blockSignals(True)
                self.blur_sub_check.setChecked(bool(cfg.get("blur_sub_enabled", True)))
                self.blur_sub_check.blockSignals(False)
            self.status_label.setText(f"✓ បានកំណត់តំបន់ Blur បាំង Subtitle (Y: {int(cfg.get('blur_sub_y', 0.82)*100)}%, H: {int(cfg.get('blur_sub_h', 0.14)*100)}%) រួចរាល់!")

    def _browse_bgm(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "ជ្រើសរើស File ភ្លេង Background (MP3, WAV, M4A, AAC)",
            "",
            "Audio Files (*.mp3 *.wav *.m4a *.aac *.flac *.ogg *.wma);;All Files (*.*)"
        )
        if file_path:
            self.bgm_path_input.setText(file_path)

    def _get_orig_volume_and_vocal_remover(self) -> Tuple[float, bool]:
        data = self.orig_vol_combo.currentData()
        if isinstance(data, dict):
            return float(data.get("vol", 0.15)), bool(data.get("vocal_remover", False))
        elif isinstance(data, (int, float)):
            return float(data), False
        return 0.15, False

    def toggle_advanced_settings(self):
        visible = not self.advanced_drawer.isVisible()
        self.advanced_drawer.setVisible(visible)
        if visible:
            self.toggle_settings_btn.setText("⚙️ កម្រិតខ្ពស់ ▴")
            self.toggle_settings_btn.setStyleSheet("""
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1); border: none; font-weight: bold;
                    color: #38BDF8;
                    border: 1px solid #38BDF8;
                    font-size: 12px;
                    font-weight: bold; 
                    padding: 2px 8px;
                    border-radius: 8px;
                }
            """)
        else:
            self.toggle_settings_btn.setText("⚙️ កម្រិតខ្ពស់ ▾")
            self.toggle_settings_btn.setStyleSheet("""
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #6366F1); border: none; font-weight: bold;
                    color: white; font-weight: bold; 
                    border: 1px solid #475569;
                    font-size: 12px;
                    font-weight: bold; 
                    padding: 2px 8px;
                    border-radius: 8px;
                }
                QPushButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4F46E5, stop:1 #7C3AED);
                    color: #94A3B8; font-weight: bold;
                    border-color: #6366F1;
                }
            """)

    def filter_table(self, query: str):
        q = query.strip().lower()
        visible_count = 0
        total = self.table.rowCount()
        for row in range(total):
            if not q:
                self.table.setRowHidden(row, False)
                visible_count += 1
                continue
            orig = self.table.item(row, 4).text().lower() if self.table.item(row, 4) else ""
            km = self.table.item(row, 5).text().lower() if self.table.item(row, 5) else ""
            idx = self.table.item(row, 0).text() if self.table.item(row, 0) else ""
            matches = (q in orig) or (q in km) or (q == idx)
            self.table.setRowHidden(row, not matches)
            if matches:
                visible_count += 1

        if q:
            self.segment_count_badge.setText(f"{visible_count}/{total} ឃ្លា")
        else:
            self.segment_count_badge.setText(f"{total} ឃ្លា ({total} Segments)")

    def copy_all_subtitles(self):
        if self.table.rowCount() == 0:
            QMessageBox.warning(self, "គ្មាន Subtitle", "មិនទាន់មាន Subtitle នៅក្នុងតារាងដើម្បីចម្លងទេ!")
            return

        segments = self.get_current_table_segments()
        srt_blocks = []
        for seg in segments:
            idx = seg.get("index", 1)
            start_str = srt_exporter.format_timestamp(seg.get("start", 0.0))
            end_str = srt_exporter.format_timestamp(seg.get("end", 0.0))
            orig_text = seg.get("text", "").strip()
            km_text = seg.get("khmer", "").strip()

            text_out = orig_text if orig_text else km_text

            block = f"{idx}\n{start_str} --> {end_str}\n{text_out}\n"
            srt_blocks.append(block)

        clipboard_text = f"{TRANSLATION_PROMPT_HEADER}\n\n" + "\n".join(srt_blocks).strip()
        QApplication.clipboard().setText(clipboard_text)

        self.copy_subtitles_btn.setText("✓ បានចម្លង!")
        self.status_label.setText(f"✓ បានចម្លង Subtitle ទាំង {len(segments)} ឃ្លា ទៅកាន់ Clipboard រួចរាល់!")
        self.status_indicator.setStyleSheet("color: #10B981; font-size: 12px;")

        from PyQt6.QtCore import QTimer
        QTimer.singleShot(2000, lambda: self.copy_subtitles_btn.setText("📋 ចម្លង Subtitle ទាំងអស់"))

    def auto_translate_subtitles_in_app(self):
        if self.table.rowCount() == 0:
            QMessageBox.warning(self, "គ្មាន Subtitle", "មិនទាន់មាន Subtitle នៅក្នុងតារាងដើម្បីបកប្រែទេ!")
            return

        segments = self.get_current_table_segments()
        texts_to_translate = [s.get("text", "").strip() or s.get("khmer", "").strip() for s in segments]
        speaker_hints = [s.get("speaker", "") for s in segments]

        if not any(texts_to_translate):
            QMessageBox.warning(self, "គ្មានអត្ថបទ", "មិនទាន់មានអត្ថបទ Subtitle ដើមដើម្បីបកប្រែទេ!")
            return

        self.status_label.setText("⚡ កំពុងបកប្រែ Subtitle ទាំងអស់ដោយស្វ័យប្រវត្តិ...")
        self.status_indicator.setStyleSheet("color: #38BDF8; font-size: 12px;")

        class AutoTranslateWorker(QThread):
            progress_signal = pyqtSignal(int, int, str, str)
            finished_signal = pyqtSignal(list)
            error_signal = pyqtSignal(str)

            def __init__(self, texts, engine="gemini", gemini_key="", speakers=None):
                super().__init__()
                self.texts = texts
                self.engine = engine
                self.gemini_key = gemini_key
                self.speakers = speakers

            def run(self):
                try:
                    from translator import KhmerTranslator
                    t = KhmerTranslator(target_lang="km", engine=self.engine, gemini_api_key=self.gemini_key)
                    def cb(cur, tot, orig, km):
                        self.progress_signal.emit(cur, tot, orig, km)
                    res = t.translate_segments(self.texts, progress_callback=cb, speakers=self.speakers)
                    self.finished_signal.emit(res)
                except Exception as e:
                    self.error_signal.emit(str(e))
                finally:
                    import gc
                    gc.collect()

        engine = self.engine_combo.currentData() if hasattr(self, "engine_combo") else "gemini"
        gemini_key = self.gemini_key_input.text().strip() if hasattr(self, "gemini_key_input") else ""

        self._auto_trans_worker = AutoTranslateWorker(texts_to_translate, engine=engine, gemini_key=gemini_key, speakers=speaker_hints)

        def on_prog(cur, tot, orig, km):
            if cur <= 0 or tot <= 0:
                self.status_label.setText(f"{km or orig}")
                return
            pct = int((cur / max(1, tot)) * 100)
            self.progress_bar.setValue(pct)
            self.status_label.setText(f"⚡ កំពុងបកប្រែ ({cur}/{tot}): {km or orig}")

        def on_done(results):
            for idx, km_text in enumerate(results):
                if idx < self.table.rowCount():
                    text_val = (km_text or "").strip()
                    item_km = QTableWidgetItem(text_val)
                    self.table.setItem(idx, 5, item_km)
                    if idx < len(self.segments_data):
                        self.segments_data[idx]["khmer"] = text_val
            self.progress_bar.setValue(100)
            self.status_label.setText(f"🎉 បកប្រែស្វ័យប្រវត្តិជោគជ័យ {len(results)} ឃ្លា!")
            self.status_indicator.setStyleSheet("color: #10B981; font-size: 12px;")
            self.export_btn.setEnabled(True)
            self.generate_audio_btn.setEnabled(True)
            self.save_video_as_btn.setEnabled(True)
            QMessageBox.information(self, "ជោគជ័យ", f"🎉 បានបកប្រែ Subtitle ទាំង {len(results)} ឃ្លាជាភាសាខ្មែររួចរាល់!")

        def on_err(err):
            self.status_label.setText(f"កំហុសបកប្រែ: {err}")
            QMessageBox.critical(self, "កំហុស", f"មិនអាចបកប្រែបានឡើយ:\n{err}")

        self._auto_trans_worker.progress_signal.connect(on_prog)
        self._auto_trans_worker.finished_signal.connect(on_done)
        self._auto_trans_worker.error_signal.connect(on_err)
        self._auto_trans_worker.start()


    def import_translated_srt(self, srt_text: str) -> bool:
        if not srt_text or not srt_text.strip():
            return False

        import re
        # 1. Clean markdown code fences and carriage returns
        clean_text = re.sub(r"```[a-zA-Z]*", "", srt_text).replace("```", "").strip()
        lines = [l.strip("\r") for l in clean_text.split("\n")]

        # 2. Extract strictly valid SRT blocks via timestamps (-->)
        ts_pattern = re.compile(r"(\d{1,2}:\d{2}:\d{2}[,\.]\d{1,3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}[,\.]\d{1,3})")
        parsed_blocks = []

        i = 0
        while i < len(lines):
            line = lines[i].strip()
            ts_match = ts_pattern.search(line)

            if ts_match:
                idx_num = len(parsed_blocks) + 1
                if i > 0 and re.match(r"^\d+$", lines[i - 1].strip()):
                    try:
                        idx_num = int(lines[i - 1].strip())
                    except Exception:
                        pass

                start_ts_str = ts_match.group(1).replace(".", ",")
                end_ts_str = ts_match.group(2).replace(".", ",")

                text_lines = []
                i += 1
                while i < len(lines):
                    sub_line = lines[i].strip()
                    if not sub_line:
                        break

                    if ts_pattern.search(sub_line):
                        i -= 1
                        break

                    if re.match(r"^\d+$", sub_line):
                        if i + 1 < len(lines) and ts_pattern.search(lines[i + 1]):
                            break

                    clean_line = re.sub(r"<[^>]+>", "", sub_line).strip()
                    if clean_line:
                        if not ("បកប្រែឯកសារ" in clean_line or "លក្ខខណ្ឌដាច់ខាត" in clean_line or "ទិន្នន័យ SRT" in clean_line):
                            text_lines.append(clean_line)
                    i += 1

                if text_lines:
                    km_parts = [l for l in text_lines if re.search(r"[\u1780-\u17ff]", l)]
                    orig_parts = [l for l in text_lines if not re.search(r"[\u1780-\u17ff]", l)]

                    km_text = " ".join(km_parts).strip() if km_parts else " ".join(text_lines).strip()
                    orig_text = " ".join(orig_parts).strip() if orig_parts else ""

                    parsed_blocks.append({
                        "index": idx_num,
                        "start_str": start_ts_str,
                        "end_str": end_ts_str,
                        "start_sec": srt_exporter.parse_timestamp(start_ts_str),
                        "end_sec": srt_exporter.parse_timestamp(end_ts_str),
                        "khmer": km_text,
                        "orig": orig_text or km_text
                    })
            else:
                i += 1

        # 3. If SRT blocks with timestamps were extracted
        if parsed_blocks:
            if self.table.rowCount() > 0:
                for idx, block in enumerate(parsed_blocks):
                    if idx < self.table.rowCount():
                        km_text_clean = block["khmer"]
                        item_km = QTableWidgetItem(km_text_clean)
                        self.table.setItem(idx, 5, item_km)
                        if idx < len(self.segments_data):
                            self.segments_data[idx]["khmer"] = km_text_clean
            else:
                self.segments_data.clear()
                self.table.setRowCount(0)
                for block in parsed_blocks:
                    self.on_segment_ready({
                        "index": block["index"],
                        "start": block["start_sec"],
                        "end": block["end_sec"],
                        "text": block["orig"],
                        "khmer": block["khmer"],
                        "speaker": "male",
                        "voice": "piseth",
                        "pitch": 120.0
                    })
            return True

        # 4. Fallback: Plain text line-by-line translation without timestamps
        plain_lines = []
        has_khmer = bool(re.search(r"[\u1780-\u17ff]", clean_text))
        for line in lines:
            l = line.strip()
            if not l:
                continue
            if any(k in l for k in ["បកប្រែ", "SRT", "Timestamps", "Blocks", "ចំណាំ", "here is", "translation"]):
                continue
            if re.match(r"^\d+$", l) or re.match(r"^[១-៩០]+[\.\)]", l):
                continue
            l_clean = re.sub(r"^\d+[\.\)\:\-]\s*", "", l).strip()
            if l_clean:
                if has_khmer:
                    if re.search(r"[\u1780-\u17ff]", l_clean):
                        plain_lines.append(l_clean)
                else:
                    plain_lines.append(l_clean)

        if not plain_lines:
            return False

        if self.table.rowCount() > 0:
            for idx, km_text in enumerate(plain_lines):
                if idx < self.table.rowCount():
                    km_text_clean = km_text.strip()
                    item_km = QTableWidgetItem(km_text_clean)
                    self.table.setItem(idx, 5, item_km)
                    if idx < len(self.segments_data):
                        self.segments_data[idx]["khmer"] = km_text_clean
        else:
            self.segments_data.clear()
            self.table.setRowCount(0)
            for idx, km_text in enumerate(plain_lines):
                self.on_segment_ready({
                    "index": idx + 1,
                    "start": float(idx * 3),
                    "end": float((idx + 1) * 3),
                    "text": km_text,
                    "khmer": km_text,
                    "speaker": "male",
                    "voice": "piseth",
                    "pitch": 120.0
                })
        return True



    def on_model_changed(self):
        is_groq = self.model_combo.currentData() == "groq"
        self.groq_row.setVisible(is_groq)

    def on_engine_changed(self):
        eng_val = self.engine_combo.currentData()
        is_gemini = str(eng_val or "").startswith("gemini")
        self.gemini_row.setVisible(is_gemini)
        try:
            c = load_config()
            if c.get("translation_engine") != eng_val:
                c["translation_engine"] = eng_val
                save_config(c)
        except Exception:
            pass

    def on_files_selected(self, file_paths: list):
        if not file_paths: return
        self.custom_output_folder = None
        self._queue_cancelled = False
        self.video_queue = list(file_paths)
        self.current_video_index = 0
        self.load_video_from_queue()
        if len(file_paths) > 1:
            self.status_label.setText(f"បានបញ្ចូល Folder/បញ្ជីវីដេអូចំនួន {len(file_paths)} វីដេអូ (ចុច '១-Click' ដើម្បីដំណើរការម្ដងទាំងអស់)")

    def load_video_from_queue(self):
        if not self.video_queue or self.current_video_index >= len(self.video_queue):
            return
        file_path = self.video_queue[self.current_video_index]
        self.current_video_path = file_path
        self.last_exported_audio = None
        self.last_exported_video = None
        file_name = Path(file_path).name
        try:
            file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
            size_str = f"{file_size_mb:.1f} MB"
        except Exception:
            size_str = "N/A"
        
        total_q = len(self.video_queue)
        queue_info = f" ({self.current_video_index + 1}/{total_q})" if total_q > 1 else ""
        self.selected_file_label.setText(f"📹 {file_name}{queue_info}  •  {size_str}  ➔  {file_path}")
        self.file_banner.setVisible(True)
        self.drop_area.setVisible(False)

        if total_q > 1:
            self.prev_file_btn.setVisible(True)
            self.next_file_btn.setVisible(True)
            self.queue_list_btn.setVisible(True)
            self.prev_file_btn.setEnabled(self.current_video_index > 0)
            self.next_file_btn.setEnabled(self.current_video_index < total_q - 1)
            self.queue_list_btn.setText(f"📋 បញ្ជីវីដេអូ ({total_q})")
            self.status_label.setText(f"វីដេអូទី {self.current_video_index + 1}/{total_q}: {file_name} (ចុច '១-Click' ដើម្បីដំណើរការម្ដងទាំងអស់)")
        else:
            self.prev_file_btn.setVisible(False)
            self.next_file_btn.setVisible(False)
            self.queue_list_btn.setVisible(False)
            self.status_label.setText(f"បានជ្រើសរើស: {file_name} (ចុច '១-Click' ដើម្បីបកប្រែ & ចេញវីដេអូភ្លាម)")

        self.status_indicator.setStyleSheet("color: #38BDF8; font-size: 12px;")
        self.export_orig_btn.setEnabled(True)
        if hasattr(self, 'start_btn'):
            self.start_btn.setEnabled(True)
        if hasattr(self, 'one_click_btn'):
            self.one_click_btn.setEnabled(True)

    def prev_video_in_queue(self):
        if hasattr(self, 'video_queue') and self.video_queue and self.current_video_index > 0:
            self.current_video_index -= 1
            self.load_video_from_queue()

    def next_video_in_queue(self):
        if hasattr(self, 'video_queue') and self.video_queue and self.current_video_index < len(self.video_queue) - 1:
            self.current_video_index += 1
            self.load_video_from_queue()

    def open_queue_dialog(self):
        if not getattr(self, 'video_queue', None):
            return
        dlg = QueueListDialog(self, self.video_queue, self.current_video_index)
        if dlg.exec():
            self.video_queue = dlg.video_queue
            if not self.video_queue:
                self.clear_selected_file()
            else:
                self.current_video_index = max(0, min(dlg.selected_index, len(self.video_queue) - 1))
                self.load_video_from_queue()

    def clear_selected_file(self):
        self.current_video_path = None
        self.last_exported_audio = None
        self.last_exported_video = None
        self.custom_output_folder = None
        self.video_queue = []
        self.current_video_index = 0
        self._queue_cancelled = False
        self.file_banner.setVisible(False)
        self.drop_area.setVisible(True)
        if hasattr(self, 'prev_file_btn'):
            self.prev_file_btn.setVisible(False)
        if hasattr(self, 'next_file_btn'):
            self.next_file_btn.setVisible(False)
        if hasattr(self, 'queue_list_btn'):
            self.queue_list_btn.setVisible(False)
        self.selected_file_label.setText("")
        self.status_label.setText("ត្រៀមរួចរាល់ (Ready)")
        self.status_indicator.setStyleSheet("color: #10B981; font-size: 12px;")

    def start_one_click_dubbing(self):
        if not self.current_video_path:
            QMessageBox.warning(self, "មិនទាន់មានវីដេអូ", "សូមជ្រើសរើស File វីដេអូជាមុនសិន!")
            return
            
        self._queue_cancelled = False
        if not getattr(self, 'custom_output_folder', None):
            folder = QFileDialog.getExistingDirectory(self, "ជ្រើសរើសទីតាំងរក្សាទុកវីដេអូ (Select Save Folder)")
            if not folder:
                return
            self.custom_output_folder = folder

        self.auto_dub_check.setChecked(True)
        self.start_processing()

    def start_processing(self, export_orig_only=False):
        if not self.current_video_path:
            QMessageBox.warning(self, "មិនទាន់មានវីដេអូ", "សូមជ្រើសរើស File វីដេអូជាមុនសិន!")
            return
            
        if self.current_video_path.lower().endswith(".srt"):
            QMessageBox.warning(self, "ប្រភេទ File មិនត្រឹមត្រូវ", "អ្នកកំពុងព្យាយាមប្រើមុខងារ 9-Click ជាមួយ File ប្រភេទ SRT។\n\nមុខងារ 9-Click (ទាញសំឡេង->ចាប់អត្ថបទ->បកប្រែ) ត្រូវការ File វីដេអូ ឬអូឌីយ៉ូដើម។\n\nបើសិនជាអ្នកគ្រាន់តែចង់បកប្រែ File SRT នេះ សូមចុចប៊ូតុង 'បកប្រែជាខ្មែរ (Khmer Translation)' ដែលនៅខាងក្រោមតារាងអត្ថបទ!")
            return

        # Clear previous results
        self.segments_data.clear()
        self.table.setRowCount(0)
        self.segment_count_badge.setText("0 ឃ្លា (0 Segments)")
        self.progress_bar.setValue(0)
        self.progress_pct_label.setText("0%")
        self.status_indicator.setStyleSheet("color: #F59E0B; font-size: 12px;")
        self.export_btn.setEnabled(False)
        self.export_orig_btn.setEnabled(False)
        self.save_video_as_btn.setEnabled(False)
        self.play_audio_btn.setEnabled(False)
        self.play_video_btn.setEnabled(False)
        self.start_btn.setEnabled(False)
        self.one_click_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)

        model_size = self.model_combo.currentData()
        
        if export_orig_only:
            engine = "none"
            gemini_key = ""
            self._auto_export_orig_on_finish = True
        else:
            engine = self.engine_combo.currentData()
            gemini_key = self.gemini_key_input.text().strip() or os.environ.get("GEMINI_API_KEY", "")
            self._auto_export_orig_on_finish = False

            if str(engine or "").startswith("gemini") and not gemini_key:
                reply = QMessageBox.question(
                    self,
                    "មិនទាន់មាន Gemini API Key",
                    "កម្មវិធីត្រូវការ Gemini API Key ដើម្បីបកប្រែជាភាសាខ្មែរតាមអត្ថន័យពិរោះ។\n\n"
                    "តើលោកអ្នកចង់បើកយក API Key ឥតគិតថ្លៃ (Free) ពី Google AI Studio ដែរឬទេ?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes
                )
                if reply == QMessageBox.StandardButton.Yes:
                    webbrowser.open("https://aistudio.google.com/app/apikey")
                self.advanced_drawer.setVisible(True)
                self.gemini_row.setVisible(True)
                self.gemini_key_input.setFocus()
                self.start_btn.setEnabled(True)
                self.one_click_btn.setEnabled(True)
                self.cancel_btn.setEnabled(False)
                return

        # Start thread
        groq_key = getattr(self, "groq_key_input", None)
        groq_key_val = groq_key.text().strip() if groq_key else os.environ.get("GROQ_API_KEY", "")
        
        if model_size == "groq" and not groq_key_val:
            QMessageBox.warning(self, "មិនមាន Groq API Key", "សូមបញ្ចូល Groq API Key នៅក្នុងការកំណត់កម្រិតខ្ពស់ជាមុនសិន។")
            self.start_btn.setEnabled(True)
            self.one_click_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self.advanced_drawer.setVisible(True)
            self.groq_row.setVisible(True)
            self.groq_key_input.setFocus()
            return
            
        self.worker_thread = WorkerThread(
            video_path=self.current_video_path,
            model_size=model_size,
            target_lang="km",
            translation_engine=engine,
            gemini_api_key=gemini_key,
            groq_api_key=groq_key_val,
            voice_key=self.voice_combo.currentData()
        )
        self.worker_thread.progress_signal.connect(self.on_progress_update)
        self.worker_thread.segment_signal.connect(self.on_segment_ready)
        self.worker_thread.finished_signal.connect(self.on_process_finished)
        self.worker_thread.error_signal.connect(self.on_process_error)
        self.worker_thread.start()

    def cancel_processing(self):
        self._queue_cancelled = True
        if self.worker_thread and self.worker_thread.isRunning():
            self.worker_thread.cancel()
        if self.tts_worker_thread and self.tts_worker_thread.isRunning():
            self.tts_worker_thread.cancel()
        self.status_label.setText("បានបោះបង់ការដំណើរការ (Cancelled)")
        self.status_indicator.setStyleSheet("color: #EF4444; font-size: 12px;")
        self.start_btn.setEnabled(True)
        self.one_click_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)

    def reset_app(self):
        self.cancel_processing()
        self.clear_selected_file()
        self.segments_data.clear()
        self.table.setRowCount(0)
        self.segment_count_badge.setText("0 ឃ្លា (0 Segments)")
        self.progress_bar.setValue(0)
        self.progress_pct_label.setText("0%")
        import gc
        gc.collect()
        self.status_label.setText("ត្រៀមរួចរាល់ (Ready)")
        self.status_indicator.setStyleSheet("color: #10B981; font-size: 12px;")
        self.export_btn.setEnabled(False)
        self.export_orig_btn.setEnabled(False)
        self.save_video_as_btn.setEnabled(False)
        self.play_audio_btn.setEnabled(False)
        self.play_video_btn.setEnabled(False)
        if hasattr(self, 'start_btn'):
            self.start_btn.setEnabled(False)
        self.one_click_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)

    def on_progress_update(self, text: str, fraction: float):
        try:
            if self.auto_dub_check.isChecked():
                scaled = int(fraction * 70)
                self.progress_bar.setValue(scaled)
                self.progress_pct_label.setText(f"{scaled}%")
                self.status_label.setText(f"⚡ 1-Click ({scaled}%): {text}")
            else:
                pct = int(fraction * 100)
                self.status_label.setText(text)
                self.progress_bar.setValue(pct)
                self.progress_pct_label.setText(f"{pct}%")
        except Exception as e:
            _log_step(f"[on_progress_update error] {e}")

    def on_segment_ready(self, seg: dict):
        try:
            self.segments_data.append(seg)
            row = self.table.rowCount()
            self.table.insertRow(row)

            start_str = srt_exporter.format_timestamp(seg.get("start", 0))
            end_str = srt_exporter.format_timestamp(seg.get("end", 0))

            item_idx = QTableWidgetItem(str(seg.get("index", row + 1)))
            item_idx.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_start = QTableWidgetItem(start_str)
            item_start.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_start.setForeground(QColor("#38BDF8"))
            item_end = QTableWidgetItem(end_str)
            item_end.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_end.setForeground(QColor("#38BDF8"))

            # Character voice selector per row
            voice_combo = QComboBox()
            voice_combo.addItem("👨 ពិសិដ្ឋ (ប្រុស)", "piseth")
            voice_combo.addItem("👩 ស្រីមុំ (ស្រី)", "sreymom")
            voice_combo.setStyleSheet("""
                QComboBox { background-color: rgba(255, 255, 255, 10); border: 1px solid #CBD5E1; border-radius: 6px; color: #94A3B8; font-weight: bold; padding: 4px; }
            """)

            global_voice = self.voice_combo.currentData() if hasattr(self, "voice_combo") else "auto_gender"
            if global_voice == "piseth":
                is_female = False
                seg["voice"] = "piseth"
                seg["speaker"] = "male"
            elif global_voice == "sreymom":
                is_female = True
                seg["voice"] = "sreymom"
                seg["speaker"] = "female"
            else:
                is_female = (seg.get("speaker") == "female") or (seg.get("voice") == "sreymom")
            voice_combo.setCurrentIndex(1 if is_female else 0)

            # Update underlying data when user manually toggles voice
            r_idx = row
            def on_voice_toggle(idx, r=r_idx, combo=voice_combo):
                try:
                    if r < len(self.segments_data):
                        chosen = combo.currentData()
                        self.segments_data[r]["voice"] = chosen
                        self.segments_data[r]["speaker"] = "female" if chosen == "sreymom" else "male"
                except Exception:
                    pass
            voice_combo.currentIndexChanged.connect(on_voice_toggle)

            item_orig = QTableWidgetItem(seg.get("text", ""))
            item_km = QTableWidgetItem(seg.get("khmer", ""))

            self.table.setItem(row, 0, item_idx)
            self.table.setItem(row, 1, item_start)
            self.table.setItem(row, 2, item_end)
            self.table.setCellWidget(row, 3, voice_combo)
            self.table.setItem(row, 4, item_orig)
            self.table.setItem(row, 5, item_km)

            self.table.scrollToBottom()
            self.segment_count_badge.setText(f"{row + 1} ឃ្លា ({row + 1} Segments)")
        except Exception as e:
            _log_step(f"[on_segment_ready error] {e}")

    def get_current_table_segments(self) -> List[Dict]:
        """
        Reads any manual edits made directly in the table cells,
        including start and end timestamps, voices, original text, and Khmer text.
        """
        updated_segments = []
        for row in range(self.table.rowCount()):
            idx_item = self.table.item(row, 0)
            start_item = self.table.item(row, 1)
            end_item = self.table.item(row, 2)
            orig_item = self.table.item(row, 4)
            km_item = self.table.item(row, 5)

            combo_widget = self.table.cellWidget(row, 3)
            if isinstance(combo_widget, QComboBox):
                chosen_voice = combo_widget.currentData()
            else:
                chosen_voice = self.segments_data[row].get("voice", "piseth") if row < len(self.segments_data) else "piseth"

            speaker = "female" if chosen_voice == "sreymom" else "male"

            # Parse start and end timestamps directly from table cells
            fallback_start = self.segments_data[row]["start"] if row < len(self.segments_data) else 0.0
            fallback_end = self.segments_data[row]["end"] if row < len(self.segments_data) else 0.0

            try:
                start = srt_exporter.parse_timestamp(start_item.text().strip()) if start_item and start_item.text().strip() else fallback_start
            except Exception:
                start = fallback_start

            try:
                end = srt_exporter.parse_timestamp(end_item.text().strip()) if end_item and end_item.text().strip() else fallback_end
            except Exception:
                end = fallback_end

            if end <= start:
                end = start + 0.4

            updated_segments.append({
                "index": int(idx_item.text()) if idx_item and idx_item.text().strip().isdigit() else row + 1,
                "start": round(start, 3),
                "end": round(end, 3),
                "speaker": speaker,
                "voice": chosen_voice,
                "text": orig_item.text() if orig_item else "",
                "khmer": km_item.text() if km_item else ""
            })
        return updated_segments

    def on_process_finished(self, results: list):
        try:
            self.worker_thread = None
            self.segments_data = list(results)

            if getattr(self, "_auto_export_orig_on_finish", False):
                self._auto_export_orig_on_finish = False
                self.start_btn.setEnabled(True)
                self.one_click_btn.setEnabled(True)
                self.cancel_btn.setEnabled(False)
                self.export_btn.setEnabled(True)
                self.export_orig_btn.setEnabled(True)
                self.generate_audio_btn.setEnabled(True)
                self.save_video_as_btn.setEnabled(True)
                self.progress_bar.setValue(100)
                self.status_label.setText(f"ស្រង់ Subtitle ដើមបាន {len(results)} ឃ្លា និងត្រៀមរក្សាទុក។")
                self.manual_export_orig_srt()
                return

            if not results:
                self.start_btn.setEnabled(True)
                self.one_click_btn.setEnabled(True)
                self.cancel_btn.setEnabled(False)
                self.status_label.setText("ដំណើរការចប់៖ មិនមានសំឡេងនិយាយនៅក្នុងវីដេអូនេះទេ (No speech found)")
                if not getattr(self, '_queue_cancelled', False) and hasattr(self, 'video_queue') and self.current_video_index < len(self.video_queue) - 1:
                    self.status_label.setText(f"វីដេអូទី {self.current_video_index + 1} គ្មានសំឡេងនិយាយ -> កំពុងរំលងទៅវីដេអូបន្ទាប់...")
                    self.current_video_index += 1
                    self.load_video_from_queue()
                    from PyQt6.QtCore import QTimer
                    QTimer.singleShot(1500, self.start_one_click_dubbing)
                return

            if self.auto_export_check.isChecked():
                self.auto_export_srt(show_dialog=False)

            if self.auto_dub_check.isChecked():
                self.status_label.setText("⚡ 1-Click: កំពុងបន្តបង្កើតសំឡេងអានខ្មែរស្វ័យប្រវត្ត...")
                self.progress_bar.setValue(72)
                self.progress_pct_label.setText("72%")
                self.generate_khmer_audio(on_complete=self._execute_video_merge)
            else:
                self.start_btn.setEnabled(True)
                self.one_click_btn.setEnabled(True)
                self.cancel_btn.setEnabled(False)
                self.export_btn.setEnabled(True)
                self.export_orig_btn.setEnabled(True)
                self.generate_audio_btn.setEnabled(True)
                self.save_video_as_btn.setEnabled(True)
                self.progress_bar.setValue(100)
                self.status_label.setText(f"ដំណើរការជោគជ័យ! ស្រង់បាន {len(results)} segments។ អាចចុច 'បង្កើតសំឡេងអាន .MP3' ដើម្បីអានជាសំឡេង!")
        except Exception as e:
            _log_step(f"[on_process_finished error] {e}")

    def on_process_error(self, err_msg: str):
        try:
            self.start_btn.setEnabled(True)
            self.one_click_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self.status_label.setText(f"កំហុស (Error): {err_msg}")
            if not getattr(self, '_queue_cancelled', False) and hasattr(self, 'video_queue') and self.current_video_index < len(self.video_queue) - 1:
                reply = QMessageBox.question(
                    self,
                    "កំហុសដំណើរការវីដេអូ",
                    f"មានបញ្ហាកើតឡើងលើវីដេអូទី {self.current_video_index + 1} ({Path(self.current_video_path).name})៖\n{err_msg}\n\n"
                    f"តើលោកអ្នកចង់រំលង ហើយបន្តទៅវីដេអូបន្ទាប់ ({self.current_video_index + 2}/{len(self.video_queue)}) ដែរឬទេ?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes
                )
                if reply == QMessageBox.StandardButton.Yes:
                    self.current_video_index += 1
                    self.load_video_from_queue()
                    from PyQt6.QtCore import QTimer
                    QTimer.singleShot(1500, self.start_one_click_dubbing)
                    return

            QMessageBox.critical(self, "កំហុសដំណើរការ", f"មានបញ្ហាកើតឡើងក្នុងពេលដំណើរការ:\n{err_msg}")
        except Exception as e:
            _log_step(f"[on_process_error error] {e}")

    def auto_export_srt(self, show_dialog: bool = False):
        if not self.current_video_path or not self.segments_data:
            return

        try:
            mode = self.mode_combo.currentData()
            video_p = Path(self.current_video_path)
            output_name = f"{video_p.stem}_{mode}.srt"
            
            # First try saving next to the video
            output_dir = video_p.parent
            if not os.access(str(output_dir), os.W_OK):
                output_dir = Path(get_app_dir())

            output_path = str(output_dir / output_name)
            segments = self.get_current_table_segments()
            saved_path = srt_exporter.export_srt_file(output_path, segments, mode=mode)
            self.last_exported_srt = saved_path

            self.status_label.setText(f"✅ Auto-Export ជោគជ័យ៖ {Path(saved_path).name}")
            if show_dialog:
                QMessageBox.information(
                    self,
                    "Auto-Export ជោគជ័យ",
                    f"File Subtitle .SRT ត្រូវបានរក្សាទុកដោយស្វ័យប្រវត្តនៅ:\n\n{saved_path}"
                )
        except Exception as e:
            _log_step(f"[auto_export_srt warning]: {e}")

    def manual_export_srt(self):
        if not self.segments_data:
            QMessageBox.warning(self, "គ្មានទិន្នន័យ", "មិនទាន់មានទិន្នន័យ Subtitle សម្រាប់ export ឡើយ!")
            return

        mode = self.mode_combo.currentData()
        default_name = "subtitles_khmer.srt"
        if self.current_video_path:
            default_name = f"{Path(self.current_video_path).stem}_{mode}.srt"

        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "រក្សាទុក File Subtitle",
            default_name,
            "SubRip Subtitle (*.srt);;Advanced SubStation Alpha (*.ass);;All Files (*.*)"
        )

        if save_path:
            segments = self.get_current_table_segments()
            if save_path.lower().endswith(".ass"):
                cfg = load_config()
                saved_path = srt_exporter.export_ass_file(save_path, segments, mode=mode, video_path=self.current_video_path, style_config=cfg)
            else:
                saved_path = srt_exporter.export_srt_file(save_path, segments, mode=mode)
            self.last_exported_srt = saved_path
            self.status_label.setText(f"✅ រក្សាទុកជោគជ័យ៖ {Path(saved_path).name}")
            self.save_video_as_btn.setEnabled(True)
            QMessageBox.information(self, "ជោគជ័យ", f"បានរក្សាទុក file Subtitle ដោយជោគជ័យនៅ:\n{saved_path}")

    def manual_export_orig_srt(self):
        if not self.segments_data:
            if not self.current_video_path:
                QMessageBox.warning(self, "គ្មានទិន្នន័យ", "សូមជ្រើសរើសវីដេអូ ឬនាំចូល File SRT ជាមុនសិន!")
                return
            # Auto start extracting original subtitles directly without confirmation popup
            self.start_processing(export_orig_only=True)
            return

        # Direct auto-save without opening QFileDialog
        if self.current_video_path:
            video_p = Path(self.current_video_path)
            out_dir = Path(self.custom_output_folder) if getattr(self, 'custom_output_folder', None) else video_p.parent
            if not os.access(str(out_dir), os.W_OK):
                out_dir = Path(get_app_dir())
            save_path = str(out_dir / f"{video_p.stem}_original.srt")
        else:
            save_path = os.path.join(get_app_dir(), "subtitles_original.srt")

        try:
            segments = self.get_current_table_segments()
            saved_path = srt_exporter.export_srt_file(save_path, segments, mode="original")
            self.last_exported_srt = saved_path
            self.status_label.setText(f"✅ បានរក្សាទុក SRT ដើមស្វ័យប្រវត្ត៖ {Path(saved_path).name}")
            self.status_indicator.setStyleSheet("color: #10B981; font-size: 12px;")
            self.save_video_as_btn.setEnabled(True)
        except Exception as e:
            QMessageBox.critical(self, "កំហុស", f"មិនអាចរក្សាទុក File SRT ដើមបានឡើយ៖ {e}")

    def save_video_as(self):
        if getattr(self, 'last_exported_video', None) is None or not os.path.exists(self.last_exported_video):
            QMessageBox.warning(self, "រក្សាទុកវីដេអូ", "មិនមានវីដេអូដែលបានបកប្រែរួចសម្រាប់ Save ទេ! សូមបង្កើតវីដេអូជាមុនសិន។")
            return

        video_p = Path(self.last_exported_video)
        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "ជ្រើសរើសទីតាំងរក្សាទុកវីដេអូ",
            str(video_p),
            "Video Files (*.mp4 *.mkv *.avi)"
        )

        if save_path:
            import shutil
            try:
                if os.path.abspath(save_path) != os.path.abspath(self.last_exported_video):
                    shutil.copy2(self.last_exported_video, save_path)
                QMessageBox.information(self, "ជោគជ័យ", f"វីដេអូត្រូវបានរក្សាទុកដោយជោគជ័យនៅ៖\\n{save_path}")
            except Exception as e:
                QMessageBox.critical(self, "បរាជ័យ", f"មានបញ្ហាក្នុងការរក្សាទុកវីដេអូ៖ {e}")

    def import_srt_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "ជ្រើសរើស File SRT ដើម្បីអានជាសំឡេង",
            "",
            "SubRip Subtitle (*.srt);;All Files (*.*)"
        )
        if not file_path:
            return

        self.last_exported_audio = None
        self.last_exported_video = None
        self.voice_combo.setCurrentIndex(0)

        from tts_reader import parse_srt_file
        try:
            segs = parse_srt_file(file_path)
            if not segs:
                QMessageBox.warning(self, "គ្មានទិន្នន័យ", "File SRT នេះគ្មានទិន្នន័យ Subtitle ឬអត្ថបទឡើយ!")
                return

            self.current_video_path = file_path
            self.segments_data.clear()
            self.table.setRowCount(0)

            for s in segs:
                self.on_segment_ready({
                    "index": s["index"],
                    "start": s["start"],
                    "end": s["end"],
                    "text": s["text"],
                    "khmer": s["text"]
                })

            self.file_banner.setVisible(True)
            self.selected_file_label.setText(f"📄 SRT: {Path(file_path).name} ➔ {file_path}")
            self.status_label.setText(f"បាននាំចូល {len(segs)} ឃ្លាពី SRT។ អាចចុច 'បង្កើតសំឡេងអាន .MP3' បានភ្លាមៗ!")
            self.export_btn.setEnabled(True)
            self.export_orig_btn.setEnabled(True)
            self.generate_audio_btn.setEnabled(True)
        except Exception as e:
            QMessageBox.critical(self, "កំហុស", f"មិនអាចបើក File SRT បានទេ:\n{e}")

    def generate_khmer_audio(self, on_complete=None):
        segments = self.get_current_table_segments()
        if not segments:
            QMessageBox.warning(self, "គ្មានទិន្នន័យ", "សូមបញ្ចូលវីដេអូ ឬនាំចូល File SRT ជាមុនសិន!")
            return

        is_for_dubbing = callable(on_complete)
        self._tts_complete_callback = on_complete if is_for_dubbing else None
        voice_key = self.voice_combo.currentData()
        rate = self.tts_speed_combo.currentData()

        # Format segments for TTS: ensure 'text' has the Khmer column content
        tts_segments = []
        for s in segments:
            text_to_speak = s.get("khmer", "").strip() or s.get("text", "").strip()
            if text_to_speak:
                # If user selected a single global voice (piseth or sreymom), strictly enforce it!
                if voice_key in ("piseth", "sreymom"):
                    seg_voice = voice_key
                    seg_speaker = "female" if voice_key == "sreymom" else "male"
                else:
                    seg_voice = s.get("voice", "piseth")
                    seg_speaker = s.get("speaker", "male")

                tts_segments.append({
                    "index": s.get("index", 1),
                    "start": s.get("start", 0.0),
                    "end": s.get("end", 0.0),
                    "speaker": seg_speaker,
                    "voice": seg_voice,
                    "text": text_to_speak
                })

        if not tts_segments:
            QMessageBox.warning(self, "គ្មានអត្ថបទ", "មិនមានអត្ថបទភាសាខ្មែរសម្រាប់អានឡើយ!")
            return

        # Output audio path: if running for video dubbing, use temp directory and clean up after merge!
        import tempfile
        import time
        if is_for_dubbing:
            temp_dir = os.path.join(tempfile.gettempdir(), "KhmerAIDubbingStudio_temp")
            try:
                os.makedirs(temp_dir, exist_ok=True)
            except Exception:
                pass
            base_name = Path(self.current_video_path).stem if self.current_video_path else "subtitles"
            output_name = f"temp_{base_name}_{voice_key}_{int(time.time())}.mp3"
            output_path = os.path.join(temp_dir, output_name)
            self._temp_dub_audio = output_path
        else:
            default_dir = os.path.dirname(os.path.abspath(self.current_video_path)) if self.current_video_path else os.getcwd()
            if hasattr(self, 'custom_output_folder') and self.custom_output_folder:
                default_dir = self.custom_output_folder
            base_name = Path(self.current_video_path).stem if self.current_video_path else "subtitles"
            output_name = f"{base_name}_{voice_key}_voice.mp3"
            output_path = os.path.join(default_dir, output_name)
            self._temp_dub_audio = None

        self.generate_audio_btn.setEnabled(False)
        self.merge_video_btn.setEnabled(False)
        self.start_btn.setEnabled(False)
        self.one_click_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        if not on_complete:
            self.progress_bar.setValue(0)
            self.status_label.setText("កំពុងចាប់ផ្តើមបង្កើតសំឡេង...")

        sync_offset = float(self.sync_offset_combo.currentData()) if hasattr(self, "sync_offset_combo") else 0.0

        self.tts_worker_thread = TTSWorkerThread(
            segments=tts_segments,
            output_path=output_path,
            voice_key=voice_key,
            rate=rate,
            sync_offset=sync_offset
        )
        self.tts_worker_thread.progress_signal.connect(self.on_tts_progress)
        self.tts_worker_thread.finished_signal.connect(self.on_tts_finished)
        self.tts_worker_thread.error_signal.connect(self.on_tts_error)
        self.tts_worker_thread.start()

    def on_tts_progress(self, text: str, pct: float):
        try:
            if self._tts_complete_callback or self.auto_dub_check.isChecked():
                scaled = max(71, min(91, 70 + int(pct * 20)))
                self.progress_bar.setValue(scaled)
                self.progress_pct_label.setText(f"{scaled}%")
                self.status_label.setText(f"⚡ 1-Click ({scaled}%): {text}")
            else:
                val = max(0, min(100, int(pct * 100)))
                self.status_label.setText(text)
                self.progress_bar.setValue(val)
                self.progress_pct_label.setText(f"{val}%")
        except Exception as e:
            _log_step(f"[on_tts_progress error] {e}")

    def on_tts_finished(self, out_path: str):
        try:
            self.last_exported_audio = out_path
            self.play_audio_btn.setEnabled(True)

            # If chained with callback (e.g. video merge in 1-Click), execute immediately without intermediate modal
            if self._tts_complete_callback:
                cb = self._tts_complete_callback
                self._tts_complete_callback = None
                cb()
                return

            self.generate_audio_btn.setEnabled(True)
            self.merge_video_btn.setEnabled(True)
            self.start_btn.setEnabled(True)
            self.one_click_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self.progress_bar.setValue(100)
            self.progress_pct_label.setText("100%")
            self.save_video_as_btn.setEnabled(True)
            self.status_label.setText(f"✅ បង្កើតសំឡេងជោគជ័យ៖ {Path(out_path).name}")

            QMessageBox.information(
                self,
                "បង្កើតសំឡេងជោគជ័យ",
                f"File សំឡេងអានជាភាសាខ្មែរត្រូវបានរក្សាទុកដោយជោគជ័យនៅ:\n\n{out_path}"
            )
        except Exception as e:
            _log_step(f"[on_tts_finished error] {e}")

    def on_tts_error(self, err_msg: str):
        try:
            self.generate_audio_btn.setEnabled(True)
            self.merge_video_btn.setEnabled(True)
            self.start_btn.setEnabled(True)
            self.one_click_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self._tts_complete_callback = None
            self.status_label.setText(f"កំហុសបង្កើតសំឡេង: {err_msg}")
            QMessageBox.critical(self, "កំហុសសំឡេង", f"មានបញ្ហាក្នុងការបង្កើតសំឡេង:\n{err_msg}")
        except Exception as e:
            _log_step(f"[on_tts_error error] {e}")

    def play_audio(self):
        if not self.last_exported_audio or not os.path.exists(self.last_exported_audio):
            QMessageBox.warning(self, "មិនមាន File", "មិនទាន់មាន File សំឡេងសម្រាប់ចាក់ស្តាប់ឡើយ!")
            return

        if sys.platform == "win32":
            os.startfile(self.last_exported_audio)
        else:
            subprocess.run(["xdg-open", self.last_exported_audio])

    def merge_audio_to_video(self):
        if not self.current_video_path or not DropArea.is_video_file(self.current_video_path):
            QMessageBox.warning(self, "មិនមានវីដេអូ", "សូមជ្រើសរើស File វីដេអូ (MP4, MKV, AVI, etc.) ជាមុនសិន!")
            return

        if not getattr(self, 'custom_output_folder', None):
            folder = QFileDialog.getExistingDirectory(self, "ជ្រើសរើសទីតាំងរក្សាទុកវីដេអូ (Select Save Folder)")
            if not folder:
                return
            self.custom_output_folder = folder

        # If audio doesn't exist yet, auto generate audio first then merge
        if not self.last_exported_audio or not os.path.exists(self.last_exported_audio):
            segments = self.get_current_table_segments()
            if not segments:
                QMessageBox.warning(self, "គ្មានទិន្នន័យ", "សូមដំណើរការវីដេអូដើម្បីស្រង់ Subtitle ជាមុនសិន!")
                return

            self.status_label.setText("កំពុងបង្កើតសំឡេងខ្មែរជាមុន មុននឹងបញ្ចូលក្នុងវីដេអូ...")
            self.generate_khmer_audio(on_complete=self._execute_video_merge)
            return

        self._execute_video_merge()

    def _execute_video_merge(self):
        orig_vol, vocal_remover = self._get_orig_volume_and_vocal_remover()
        video_p = Path(self.current_video_path)
        voice_key = self.voice_combo.currentData()
        output_video_name = f"{video_p.stem}_{voice_key}_dubbed.mp4"
        
        if hasattr(self, 'custom_output_folder') and self.custom_output_folder:
            output_video_path = str(Path(self.custom_output_folder) / output_video_name)
        else:
            output_video_path = str(video_p.parent / output_video_name)

        cfg = load_config()

        # Handle Subtitle Blur Mask if enabled
        blur_sub_master = self.blur_sub_check.isChecked() if hasattr(self, 'blur_sub_check') else bool(cfg.get("blur_sub_enabled", False))
        blur_sub_x = float(cfg.get("blur_sub_x", 0.04))
        blur_sub_y = float(cfg.get("blur_sub_y", 0.82))
        blur_sub_w = float(cfg.get("blur_sub_w", 0.92))
        blur_sub_h = float(cfg.get("blur_sub_h", 0.14))
        blur_sub_strength = int(cfg.get("blur_sub_strength", 18))
        blur_sub_tint = bool(cfg.get("blur_sub_tint", True))

        # Handle Background Music (BGM) Track if selected
        bgm_path = self.bgm_path_input.text().strip() if hasattr(self, 'bgm_path_input') else cfg.get("bgm_path", "")
        if not (bgm_path and os.path.isfile(bgm_path)):
            bgm_path = None
        bgm_volume = float(self.bgm_vol_combo.currentData() or 0.15) if hasattr(self, 'bgm_vol_combo') else float(cfg.get("bgm_volume", 0.15))

        # Handle Subtitle & Animated Banner Burn-in if Checkbox or Banner is enabled
        subtitle_to_burn = None
        has_sub_burn = hasattr(self, 'burn_subtitles_check') and self.burn_subtitles_check.isChecked()
        has_banner = bool(cfg.get("video_banner_enabled", False)) and bool(str(cfg.get("video_banner_text", "")).strip())
        if has_sub_burn or has_banner:
            segments = self.get_current_table_segments() if has_sub_burn else []
            if segments or has_banner:
                mode = self.mode_combo.currentData() if hasattr(self, 'mode_combo') else cfg.get("subtitle_mode", "khmer")
                tmp_dir = os.path.join(get_app_dir(), "temp_subtitles")
                os.makedirs(tmp_dir, exist_ok=True)
                safe_stem = "".join(c for c in video_p.stem if c.isalnum() or c in " _-()[]").strip() or "video"
                ass_path = os.path.join(tmp_dir, f"{safe_stem}_sub.ass")
                srt_exporter.export_ass_file(ass_path, segments, mode=mode, video_path=self.current_video_path, style_config=cfg)
                subtitle_to_burn = ass_path
                self._temp_burned_sub = ass_path

        # Handle Image Logo & Video Watermark overlays if enabled
        burn_logo_master = self.burn_logo_check.isChecked() if hasattr(self, 'burn_logo_check') else bool(cfg.get("burn_logo", True))
        logo_to_burn = None
        logo_x = float(cfg.get("logo_x", 0.85))
        logo_y = float(cfg.get("logo_y", 0.05))
        logo_scale = float(cfg.get("logo_scale", 0.15))
        logo_opacity = float(cfg.get("logo_opacity", 0.85))
        logo_w = float(cfg.get("logo_w", 0.0))
        logo_h = float(cfg.get("logo_h", 0.0))

        if burn_logo_master and cfg.get("logo_enabled", False):
            candidate_logo = cfg.get("logo_path", "")
            if candidate_logo and os.path.isfile(candidate_logo):
                logo_to_burn = candidate_logo

        video_wm_to_burn = None
        video_wm_x = float(cfg.get("video_wm_x", 0.05))
        video_wm_y = float(cfg.get("video_wm_y", 0.05))
        video_wm_scale = float(cfg.get("video_wm_scale", 0.15))
        video_wm_opacity = float(cfg.get("video_wm_opacity", 0.85))
        video_wm_w = float(cfg.get("video_wm_w", 0.0))
        video_wm_h = float(cfg.get("video_wm_h", 0.0))

        if burn_logo_master and cfg.get("video_wm_enabled", False):
            candidate_vwm = cfg.get("video_wm_path", "")
            if candidate_vwm and os.path.isfile(candidate_vwm):
                video_wm_to_burn = candidate_vwm

        video_wm_loop = cfg.get("video_wm_loop", True)
        loop_main_video = cfg.get("loop_main_video", False)
        if hasattr(self, 'loop_main_video_check'):
            loop_main_video = self.loop_main_video_check.isChecked()

        self.merge_video_btn.setEnabled(False)
        self.generate_audio_btn.setEnabled(False)
        self.start_btn.setEnabled(False)
        self.one_click_btn.setEnabled(False)
        self.cancel_btn.setEnabled(False)
        self.progress_bar.setValue(92)
        self.progress_pct_label.setText("92%")
        blur_status = " + 🌫️ Blur Subtitle" if blur_sub_master else ""
        vocal_status = " (លុបសំឡេងនិយាយ)" if vocal_remover and orig_vol > 0.01 else ""
        bgm_status = " + 🎵 BGM" if bgm_path else ""
        sub_status = " + 🔤 Subtitle" if subtitle_to_burn else ""
        logo_status = " + 🖼️ Logo" if logo_to_burn else ""
        vwm_status = " + 🎥 Video Watermark" if video_wm_to_burn else ""
        loop_status = " (🔁 Loop)" if video_wm_loop and video_wm_to_burn else ""
        self.status_label.setText(f"⚡ 1-Click (92%): កំពុងបញ្ចូលសំឡេង{sub_status}{blur_status}{bgm_status}{vocal_status}{logo_status}{vwm_status}{loop_status}ទៅក្នុងវីដេអូ...")

        self.video_merge_thread = VideoMergeWorkerThread(
            video_path=self.current_video_path,
            audio_path=self.last_exported_audio,
            output_video_path=output_video_path,
            orig_volume=orig_vol,
            voice_volume=1.00,
            orig_audio_vocal_remover=vocal_remover,
            bgm_path=bgm_path,
            bgm_volume=bgm_volume,
            blur_sub_enabled=blur_sub_master,
            blur_sub_x=blur_sub_x,
            blur_sub_y=blur_sub_y,
            blur_sub_w=blur_sub_w,
            blur_sub_h=blur_sub_h,
            blur_sub_strength=blur_sub_strength,
            blur_sub_tint=blur_sub_tint,
            subtitle_path=subtitle_to_burn,
            logo_path=logo_to_burn,
            logo_x=logo_x,
            logo_y=logo_y,
            logo_scale=logo_scale,
            logo_opacity=logo_opacity,
            logo_w=logo_w,
            logo_h=logo_h,
            video_watermark_path=video_wm_to_burn,
            video_wm_x=video_wm_x,
            video_wm_y=video_wm_y,
            video_wm_scale=video_wm_scale,
            video_wm_opacity=video_wm_opacity,
            video_wm_w=video_wm_w,
            video_wm_h=video_wm_h,
            video_wm_loop=video_wm_loop,
            loop_main_video=loop_main_video
        )
        self.video_merge_thread.finished_signal.connect(self.on_video_merge_finished)
        self.video_merge_thread.error_signal.connect(self.on_video_merge_error)
        self.video_merge_thread.start()

    def on_video_merge_finished(self, out_video_path: str):
        try:
            self.last_exported_video = out_video_path
            self.progress_bar.setValue(100)
            self.status_label.setText(f"🎉 1-Click ជោគជ័យ ១០០%៖ {Path(out_video_path).name}")

            # Clean up temporary dub audio and temporary burned subtitle files
            if getattr(self, '_temp_dub_audio', None) and os.path.isfile(self._temp_dub_audio):
                try:
                    os.remove(self._temp_dub_audio)
                except Exception:
                    pass
                self._temp_dub_audio = None

            if getattr(self, '_temp_burned_sub', None) and os.path.isfile(self._temp_burned_sub):
                try:
                    os.remove(self._temp_burned_sub)
                except Exception:
                    pass
                self._temp_burned_sub = None

            if not getattr(self, '_queue_cancelled', False) and hasattr(self, 'video_queue') and self.current_video_index < len(self.video_queue) - 1:
                self.current_video_index += 1
                self.load_video_from_queue()
                from PyQt6.QtCore import QTimer
                QTimer.singleShot(1500, self.start_one_click_dubbing)
                return

            self.merge_video_btn.setEnabled(True)
            self.generate_audio_btn.setEnabled(True)
            self.start_btn.setEnabled(True)
            self.one_click_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self.export_btn.setEnabled(True)
            self.export_orig_btn.setEnabled(True)
            self.play_video_btn.setEnabled(True)
            self.save_video_as_btn.setEnabled(True)

            msg = f"វីដេអូបកប្រែ និងបញ្ចូលសំឡេងខ្មែរត្រូវបានបង្កើតដោយជោគជ័យនៅ:\n\n{out_video_path}\n\n"
            if hasattr(self, 'video_queue') and len(self.video_queue) > 1:
                msg = f"វីដេអូទាំង {len(self.video_queue)} ត្រូវបានបកប្រែ និងបញ្ចូលសំឡេងខ្មែរដោយជោគជ័យ!\n\nវីដេអូចុងក្រោយនៅ:\n{out_video_path}\n\n"

            reply = QMessageBox.question(
                self,
                "🎉 1-Click Dubbing ជោគជ័យ ១០០%",
                msg + "តើលោកអ្នកចង់ចាក់ទស្សនាវីដេអូចុងក្រោយឥឡូវនេះដែរឬទេ?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.play_video()
        except Exception as e:
            _log_step(f"[on_video_merge_finished error] {e}")

    def on_video_merge_error(self, err_msg: str):
        try:
            # Clean up temporary dub audio and temporary burned subtitle files
            if getattr(self, '_temp_dub_audio', None) and os.path.isfile(self._temp_dub_audio):
                try:
                    os.remove(self._temp_dub_audio)
                except Exception:
                    pass
                self._temp_dub_audio = None

            if getattr(self, '_temp_burned_sub', None) and os.path.isfile(self._temp_burned_sub):
                try:
                    os.remove(self._temp_burned_sub)
                except Exception:
                    pass
                self._temp_burned_sub = None

            self.merge_video_btn.setEnabled(True)
            self.generate_audio_btn.setEnabled(True)
            self.start_btn.setEnabled(True)
            self.one_click_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self.status_label.setText(f"កំហុសបញ្ចូលសំឡេង: {err_msg}")
            if not getattr(self, '_queue_cancelled', False) and hasattr(self, 'video_queue') and self.current_video_index < len(self.video_queue) - 1:
                reply = QMessageBox.question(
                    self,
                    "កំហុសបញ្ចូលសំឡេងវីដេអូ",
                    f"មានបញ្ហាក្នុងការបញ្ចូលសំឡេងលើវីដេអូទី {self.current_video_index + 1} ({Path(self.current_video_path).name})៖\n{err_msg}\n\n"
                    f"តើលោកអ្នកចង់រំលង ហើយបន្តទៅវីដេអូបន្ទាប់ ({self.current_video_index + 2}/{len(self.video_queue)}) ដែរឬទេ?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes
                )
                if reply == QMessageBox.StandardButton.Yes:
                    self.current_video_index += 1
                    self.load_video_from_queue()
                    from PyQt6.QtCore import QTimer
                    QTimer.singleShot(1000, self.start_one_click_dubbing)
                    return

            QMessageBox.critical(self, "កំហុស", f"មានបញ្ហាក្នុងការបញ្ចូលសំឡេងទៅក្នុងវីដេអូ:\n{err_msg}")
        except Exception as e:
            _log_step(f"[on_video_merge_error error] {e}")

    def play_video(self):
        if not self.last_exported_video or not os.path.exists(self.last_exported_video):
            QMessageBox.warning(self, "មិនមាន File", "មិនទាន់មាន File វីដេអូសម្រាប់ចាក់មើលឡើយ!")
            return

        if sys.platform == "win32":
            os.startfile(self.last_exported_video)
        else:
            subprocess.run(["xdg-open", self.last_exported_video])

    def update_license_badge(self):
        is_active, msg, days_left, plan_name = license_manager.is_license_active()
        if is_active:
            if days_left >= 36500:
                text = f"♾️ {plan_name} (មួយជីវិត)"
            elif "trial" in plan_name.lower() or "សាកល្បង" in plan_name:
                hours_left = license_manager.get_trial_hours_remaining()
                if hours_left > 1:
                    text = f"⚡ សាកល្បងឥតគិតថ្លៃ (សល់ {hours_left} ម៉ោង)"
                else:
                    text = "⚡ សាកល្បងឥតគិតថ្លៃ (ម៉ោងចុងក្រោយ)"
            elif days_left > 1:
                text = f"👑 {plan_name} (សល់ {days_left} ថ្ងៃ)"
            elif days_left == 1:
                text = f"⚡ {plan_name} (សល់ 1 ថ្ងៃ)"
            else:
                text = f"⚡ {plan_name} (ថ្ងៃចុងក្រោយ)"

            self.license_badge.setText(text)
            self.license_badge.setToolTip("ចុចដើម្បីពិនិត្យព័ត៌មាន License ឬ បញ្ចូល Key ថ្មី")
            self.license_badge.setStyleSheet("""
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #10B981);
                    color: white; font-weight: bold; 
                    font-size: 12px;
                    font-weight: bold;
                    padding: 3px 10px;
                    border-radius: 6px;
                    border: 1px solid #34D399;
                }
                QPushButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #047857, stop:1 #059669);
                }
            """)
        else:
            self.license_badge.setText("⚠️ ផុតកំណត់ (Expired)")
            self.license_badge.setToolTip("ចុចដើម្បីបញ្ចូល Key ថ្មី")
            self.license_badge.setStyleSheet("""
                QPushButton {
                    background: #DC2626;
                    color: white; font-weight: bold; 
                    font-size: 12px;
                    font-weight: bold;
                    padding: 3px 10px;
                    border-radius: 6px;
                    border: 1px solid #EF4444;
                }
                QPushButton:hover {
                    background: #B91C1C;
                }
            """)

    def show_license_info_dialog(self):
        info = license_manager.get_active_license_info()
        is_active, msg, days_left, plan_name = license_manager.is_license_active()
        
        dialog = QDialog(self)
        dialog.setWindowTitle("ព័ត៌មានអាជ្ញាប័ណ្ណ (License Information)")
        dialog.setMinimumWidth(440)
        d_layout = QVBoxLayout(dialog)
        d_layout.setContentsMargins(6, 6, 6, 6)
        d_layout.setSpacing(6)

        title = QLabel("📋 ព័ត៌មានអាជ្ញាប័ណ្ណប្រើប្រាស់ (License Info)")
        title.setStyleSheet("font-size: 15px; font-weight: bold; color: #94A3B8; font-weight: bold;")
        d_layout.addWidget(title)

        box = QFrame()
        box.setStyleSheet("background-color: rgba(255, 255, 255, 180); border-radius: 8px; padding: 14px;")
        b_layout = QVBoxLayout(box)
        b_layout.setSpacing(6)

        hwid = license_manager.get_device_id()
        name = info.get("name", "") if info else ""
        if not name:
            name = info.get("client_name", "") if info else ""
        client_display = name.strip() if (name and name.strip()) else "ទូទៅ (Standard User)"
        plan = info.get("plan", "N/A") if info else "N/A"
        exp_str = info.get("expires_formatted", "N/A") if info else "N/A"
        days_str = f"{days_left} ថ្ងៃ" if days_left < 36500 else "មួយជីវិត (Lifetime)"

        status_str = "🟢 កំពុងដំណើរការ (Active)" if is_active else f"🔴 {msg}"

        b_layout.addWidget(QLabel(f"• <b>កម្មវិធី:</b> Khmer AI Video Dubbing Studio <font color='#38BDF8'><b>v{CURRENT_VERSION}</b></font>"))
        b_layout.addWidget(QLabel(f"• <b>ស្ថានភាព:</b> {status_str}"))
        b_layout.addWidget(QLabel(f"• <b>កញ្ចប់:</b> {plan}"))
        b_layout.addWidget(QLabel(f"• <b>ឈ្មោះអតិថិជន:</b> <font color='#38BDF8'>{client_display}</font>"))
        owner_lbl = QLabel("• <b>ម្ចាស់កម្មសិទ្ធ:</b> <a href='https://t.me/Trakula168' style='color: #38BDF8; text-decoration: none; font-weight: bold;'>Trakula168 (Telegram: @Trakula168)</a>")
        owner_lbl.setOpenExternalLinks(True)
        b_layout.addWidget(owner_lbl)
        b_layout.addWidget(QLabel(f"• <b>Device ID:</b> <font color='#38BDF8'>{hwid}</font>"))
        b_layout.addWidget(QLabel(f"• <b>ផុតកំណត់នៅ:</b> {exp_str} ({days_str})"))
        # Location info display
        try:
            loc = license_manager.get_device_location()
        except Exception:
            loc = None

        if loc and (loc.get("city") or loc.get("country")):
            city_str = loc.get("city", "")
            country_str = loc.get("country", "")
            wifi_str = f" (📶 Wi-Fi: {loc.get('wifi_ssid')})" if loc.get("wifi_ssid") else ""
            b_layout.addWidget(QLabel(f"• <b>ទីតាំងម៉ាស៊ីន:</b> <font color='#10B981'>{city_str}, {country_str}</font>{wifi_str}"))

        d_layout.addWidget(box)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        update_key_btn = QPushButton("🔄 បញ្ចូល Key ថ្មី (Update Key)")
        update_key_btn.setFixedHeight(34)
        update_key_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        update_key_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #818CF8, stop:1 #6366F1); border: none;
                color: white; font-weight: bold; font-size: 12px;
                padding: 2px 8px;
                border-radius: 6px;
            }
            QPushButton:hover { background: #4338CA; }
        """)
        
        def open_reg():
            reg = RegistrationDialog(dialog, is_update=True)
            if reg.exec() == QDialog.DialogCode.Accepted:
                dialog.accept()
                self.update_license_badge()

        update_key_btn.clicked.connect(open_reg)
        btn_row.addWidget(update_key_btn)

        if loc and loc.get("maps_url"):
            map_btn = QPushButton("🗺️ មើលលើផែនទី (Map)")
            map_btn.setFixedHeight(34)
            map_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            map_btn.setStyleSheet("""
                QPushButton {
                    background: rgba(16, 185, 129, 0.2);
                    border: 1px solid #10B981;
                    color: #10B981; font-weight: bold; font-size: 12px;
                    padding: 2px 8px;
                    border-radius: 6px;
                }
                QPushButton:hover { background: #10B981; color: white; }
            """)
            m_url = loc.get("maps_url")
            map_btn.clicked.connect(lambda: webbrowser.open(m_url))
            btn_row.addWidget(map_btn)

        close_btn = QPushButton("បិទ (Close)")
        close_btn.setFixedHeight(34)
        close_btn.setStyleSheet("""
            QPushButton {
                background: #334155;
                color: white; font-weight: bold; 
                font-size: 12px;
                padding: 2px 8px;
                border-radius: 6px;
            }
            QPushButton:hover { background: #475569; }
        """)
        close_btn.clicked.connect(dialog.accept)
        btn_row.addWidget(close_btn)

        d_layout.addLayout(btn_row)
        dialog.exec()


def main():
    _log_step("main(): Starting application setup...")
    
    # Remove old admin_license_generator.html if it exists in _internal to prevent access after update
    try:
        admin_file = os.path.join(get_app_dir(), "_internal", "admin_license_generator.html")
        if os.path.exists(admin_file):
            os.remove(admin_file)
            _log_step("main(): Removed legacy admin_license_generator.html from _internal")
    except Exception as e:
        _log_step(f"main(): Failed to remove admin_license_generator.html: {e}")
    # Set Windows AppUserModelID so taskbar displays the custom icon properly
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("khmer.ai.video.dubbing.studio.pro")
        except Exception as e:
            _log_step(f"main(): AppUserModelID note: {e}")

    _log_step("main(): Instantiating QApplication...")
    app = QApplication(sys.argv)
    _log_step("main(): QApplication instantiated successfully.")

    # Set Application Icon
    icon_path = get_asset_path("icon.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))
    
    # Apply dark theme
    try:
        if hasattr(qdarktheme, "setup_theme"):
            qdarktheme.setup_theme("dark")
        elif hasattr(qdarktheme, "load_stylesheet"):
            app.setStyleSheet(qdarktheme.load_stylesheet("dark"))
    except Exception as e:
        _log_step(f"main(): qdarktheme note: {e}")

    # Load bundled Khmer fonts from assets/fonts into Qt application font database
    try:
        from PyQt6.QtGui import QFontDatabase
        fonts_dir = get_asset_path("fonts")
        if os.path.isdir(fonts_dir):
            for fn in os.listdir(fonts_dir):
                if fn.lower().endswith(('.ttf', '.otf')):
                    fpath = os.path.join(fonts_dir, fn)
                    fid = QFontDatabase.addApplicationFont(fpath)
                    _log_step(f"main(): Loaded bundled font {fn} (id={fid})")
    except Exception as e:
        _log_step(f"main(): Font loading note: {e}")

    # Set Khmer font fallback if available
    font = app.font()
    font.setFamilies(['Khmer OS Battambang', 'Kantumruy Pro', 'Khmer OS Siemreap', "Leelawadee UI", "Segoe UI", "Arial"])
    font.setBold(True)
    app.setFont(font)

    _log_step("main(): Checking license trial status...")
    # Check License Registration & Free 1-Day Trial
    is_active, msg, days_left, plan_name, is_first_trial = license_manager.check_and_prepare_trial()
    _log_step(f"main(): license check result -> active={is_active}, plan={plan_name}, days_left={days_left}, first_trial={is_first_trial}")

    if is_first_trial:
        _log_step("main(): Showing first trial information dialog...")
        QMessageBox.information(
            None,
            "🎉 ស្វាគមន៍ការប្រើប្រាស់ (Free Trial 1 Day)",
            "🎉 <b>សូមស្វាគមន៍មកកាន់ Khmer AI Video Dubbing Studio!</b><br><br>"
            "លោកអ្នកទទួលបានការ<b>សាកល្បងឥតគិតថ្លៃរយៈពេល ១ ថ្ងៃពេញ (24 ម៉ោង)</b> "
            "ដោយមិនចាំបាច់ចុះឈ្មោះ ឬទាក់ទងមកកាន់ Admin ឡើយ!<br><br>"
            "💡 នៅពេលផុតកំណត់ ២៤ ម៉ោង កម្មវិធីនឹងតម្រូវឱ្យចុះឈ្មោះបន្ត។ លោកអ្នកអាចទាក់ទង Admin តាម Telegram: "
            "<a href='https://t.me/Trakula168' style='color:#38BDF8; font-weight:bold;'>@Trakula168</a> បានគ្រប់ពេល។<br><br>"
            "សូមរីករាយជាមួយការប្រើប្រាស់!"
        )

    if not is_active:
        _log_step("main(): License not active, opening RegistrationDialog...")
        reg_dialog = RegistrationDialog(is_expired=True, expire_msg=msg)
        result = reg_dialog.exec()
        _log_step(f"main(): RegistrationDialog closed with code {result}")
        if result != QDialog.DialogCode.Accepted:
            _log_step("main(): Registration dialog rejected or closed. Exiting...")
            sys.exit(0)

    _log_step("main(): Initializing MainWindow...")
    window = MainWindow()
    _log_step("main(): Showing MainWindow...")
    window.show()

    # Start Realtime Telemetry Heartbeat (Tracks online PC count & active users in Firebase)
    try:
        license_manager.start_telemetry_heartbeat(interval=60)
        _log_step("main(): Telemetry heartbeat thread started.")
    except Exception as e:
        _log_step(f"main(): Telemetry heartbeat note: {e}")

    _log_step("main(): Entering Qt event loop app.exec()...")
    exit_code = app.exec()
    try:
        license_manager.stop_telemetry_heartbeat()
    except Exception:
        pass
    _log_step(f"main(): Qt event loop finished with exit code {exit_code}")
    sys.exit(exit_code)


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    main()
