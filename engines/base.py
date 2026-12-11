"""Shared, torch-free support layer for every OCR engine family.

Modeled on asr-bench/engines/base.py: holds the Engine ABC, result/config
dataclasses, nvidia-smi VRAM monitor (subtracting pre-run idle baseline),
`ps`-based unified-memory monitor for Apple Silicon, hardware detection,
PDF page-range slicer, allow-listed offline environment builder, process-tree
timeout enforcement (POSIX process group / Windows Job Object), and persistent
JSON-lines worker runner.

Torch-free at module scope by contract — heavy dependencies belong strictly
inside isolated per-engine venvs invoked via runners/*.py.
"""

from __future__ import annotations

import collections
import ctypes
import json
import os
import platform
import queue
import re
import shutil
import signal
import statistics
import subprocess
import sys
import threading
import time
from abc import ABC
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Sequence, Tuple


MIN_NONEMPTY_CHARS = 20

# Strict allow-list of parent environment variables safe to inherit into engine subprocesses.
# Explicitly excludes secrets/API keys (HF_TOKEN, OPENAI_API_KEY, etc.).
_ENV_ALLOWLIST = frozenset({
    "PATH",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "TERM",
    "CUDA_VISIBLE_DEVICES",
    "CUDA_PATH",
    "CUDA_HOME",
    "LD_LIBRARY_PATH",
    "DYLD_LIBRARY_PATH",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "TORCH_CUDA_ARCH_LIST",
    "CUBLAS_WORKSPACE_CONFIG",
    # Windows system runtime variables required for DLL loading & shells
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "PATHEXT",
    "PROCESSOR_ARCHITECTURE",
    "PROCESSOR_IDENTIFIER",
    "NUMBER_OF_PROCESSORS",
    "OS",
    "SYSTEMDRIVE",
    "PROGRAMFILES",
    "PROGRAMFILES(X86)",
    "COMMONPROGRAMFILES",
    "COMMONPROGRAMFILES(X86)",
    "PROGRAMDATA",
})

_WIN_ABS_PATH_RE = re.compile(r"[A-Za-z]:\\[^\s\"'<>|;,)}\]]+")
_POSIX_ABS_PATH_RE = re.compile(r"/(?:Users|home|tmp|var|opt|private|mnt|root)/[^\s\"'<>|;,)}\]]+")


def sanitize_paths(text: str, extra_roots: Optional[Sequence[Path]] = None) -> str:
    """Strip local absolute paths from error/note strings before JSON serialization."""
    if not text:
        return ""
    s = str(text)
    if extra_roots:
        for root in extra_roots:
            if not root:
                continue
            for variant in (str(root), str(root.resolve())):
                if variant and len(variant) > 2:
                    s = s.replace(variant, "<path>")
                    s = s.replace(variant.replace("\\", "/"), "<path>")
    s = _WIN_ABS_PATH_RE.sub("<path>", s)
    s = _POSIX_ABS_PATH_RE.sub("<path>", s)
    return s


# ---- Corpus & Run Dataclasses -----------------------------------------------

@dataclass
class DocSpec:
    slug: str
    pdf_path: Path
    specialty: str
    tags: List[str] = field(default_factory=list)
    page_count: int = 1
    page_range: Optional[str] = None  # 1-indexed inclusive, e.g. "1-20"
    has_text_layer: bool = True
    raw_text_layer_garbled: bool = False
    image_ratio: float = 0.0
    bytes: int = 0
    sha256: str = ""
    source: str = "local-downloads"
    is_synthetic: bool = False
    synthetic_dpi: Optional[int] = None
    source_slug: Optional[str] = None
    gt_text_path: Optional[Path] = None
    checks_path: Optional[Path] = None

    def effective_pages(self) -> int:
        if not self.page_range:
            return max(1, self.page_count)
        pages = parse_page_range(self.page_range, self.page_count)
        return max(1, len(pages))


@dataclass
class DocRunResult:
    slug: str
    specialty: str
    is_synthetic: bool
    synthetic_dpi: Optional[int]
    pages_processed: int
    wall_sec: float
    s_per_page: float
    is_cold: bool
    peak_vram_mb: Optional[float]
    baseline_vram_mb: Optional[float]
    peak_vram_delta_mb: Optional[float]
    exit_status: int
    timed_out: bool
    empty_output: bool
    chars_extracted: int
    output_md_relpath: Optional[str] = None
    output_pages_relpath: Optional[str] = None
    skipped: bool = False
    skip_reason: str = ""
    error: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    # Device-neutral memory figure: equals peak_vram_delta_mb on CUDA ("cuda-vram"),
    # runner process-tree RSS (+ Ollama server delta) on macOS ("unified-rss").
    peak_mem_delta_mb: Optional[float] = None
    mem_kind: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class EngineRunResult:
    engine_id: str
    display: str
    family: str
    backend: str = ""
    version: str = ""
    notes: str = ""
    references_only: bool = False
    offline_env: Dict[str, str] = field(default_factory=dict)
    docs: List[DocRunResult] = field(default_factory=list)
    device_requested: str = ""
    device: str = ""  # what the engine actually ran on (runner-reported when available)

    @property
    def attempted_docs(self) -> List[DocRunResult]:
        return [d for d in self.docs if not d.skipped]

    @property
    def cold_doc(self) -> Optional[DocRunResult]:
        for d in self.attempted_docs:
            if d.is_cold:
                return d
        return None

    @property
    def warm_docs(self) -> List[DocRunResult]:
        return [d for d in self.attempted_docs if not d.is_cold and d.exit_status == 0]

    @property
    def cold_sec(self) -> Optional[float]:
        c = self.cold_doc
        return round(c.wall_sec, 3) if c else None

    @property
    def cold_s_per_page(self) -> Optional[float]:
        c = self.cold_doc
        return round(c.s_per_page, 3) if c else None

    @property
    def warm_median_s_per_page(self) -> Optional[float]:
        # Never fall back to cold docs: return None when no true warm doc succeeded.
        vals = [d.s_per_page for d in self.warm_docs if d.pages_processed > 0]
        return round(statistics.median(vals), 3) if vals else None

    @property
    def warm_mean_s_per_page(self) -> Optional[float]:
        vals = [d.s_per_page for d in self.warm_docs if d.pages_processed > 0]
        return round(sum(vals) / len(vals), 3) if vals else None

    @property
    def peak_vram_delta_mb(self) -> Optional[float]:
        vals = [d.peak_vram_delta_mb for d in self.attempted_docs if d.peak_vram_delta_mb is not None]
        return round(max(vals), 1) if vals else None

    @property
    def peak_vram_raw_mb(self) -> Optional[float]:
        vals = [d.peak_vram_mb for d in self.attempted_docs if d.peak_vram_mb is not None]
        return round(max(vals), 1) if vals else None

    @property
    def peak_mem_delta_mb(self) -> Optional[float]:
        vals = [d.peak_mem_delta_mb for d in self.attempted_docs if d.peak_mem_delta_mb is not None]
        return round(max(vals), 1) if vals else None

    @property
    def mem_kind(self) -> Optional[str]:
        return next((d.mem_kind for d in self.attempted_docs if d.mem_kind), None)

    @property
    def fail_empty_rate(self) -> Optional[float]:
        att = self.attempted_docs
        if not att:
            return None
        bad = sum(1 for d in att if d.exit_status != 0 or d.timed_out or d.empty_output)
        return round(bad / len(att), 4)

    @property
    def total_pages(self) -> int:
        return sum(d.pages_processed for d in self.attempted_docs)

    @property
    def total_wall_sec(self) -> float:
        return round(sum(d.wall_sec for d in self.attempted_docs), 3)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "engine_id": self.engine_id,
            "display": self.display,
            "family": self.family,
            "backend": self.backend,
            "version": self.version,
            "notes": self.notes,
            "references_only": self.references_only,
            "device_requested": self.device_requested,
            "device": self.device,
            "offline_env": self.offline_env,
            "summary": {
                "attempted_docs": len(self.attempted_docs),
                "skipped_docs": sum(1 for d in self.docs if d.skipped),
                "total_pages": self.total_pages,
                "total_wall_sec": self.total_wall_sec,
                "cold_sec": self.cold_sec,
                "cold_s_per_page": self.cold_s_per_page,
                "warm_median_s_per_page": self.warm_median_s_per_page,
                "warm_mean_s_per_page": self.warm_mean_s_per_page,
                "peak_vram_delta_mb": self.peak_vram_delta_mb,
                "peak_vram_raw_mb": self.peak_vram_raw_mb,
                "peak_mem_delta_mb": self.peak_mem_delta_mb,
                "mem_kind": self.mem_kind,
                "fail_empty_rate": self.fail_empty_rate,
            },
            "docs": [d.to_dict() for d in self.docs],
        }


@dataclass
class RunConfig:
    corpus_dir: Path
    results_dir: Path
    run_id: str
    venvs_dir: Path
    tmp_dir: Path
    timeout_sec: int = 900
    device: str = "cuda"
    offline: bool = True
    ollama_url: str = "http://127.0.0.1:11434"
    grobid_url: str = "http://127.0.0.1:8070"
    deepseek_model: Optional[str] = None
    granite_model: Optional[str] = None
    granite_backend: str = "auto"  # auto | mlx | transformers (resolved inside the docling venv)
    mineru_backend: Optional[str] = None
    mineru_per_page: bool = False
    include_synthetic: bool = True
    max_docs: Optional[int] = None
    doc_slugs: Optional[List[str]] = None
    keep_temp_slices: bool = False


# ---- Page range & PDF slicing -----------------------------------------------

def parse_page_range(page_range: str, total_pages: int) -> List[int]:
    """Parse 1-indexed inclusive range string (e.g. '1-15' or '1-5,10,12-14')
    into sorted 0-indexed page numbers clamped to [0, total_pages - 1]."""
    indices: List[int] = []
    for part in str(page_range).split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a_s, b_s = part.split("-", 1)
            a = max(1, int(a_s.strip()))
            b = min(total_pages, int(b_s.strip()))
            if a <= b:
                indices.extend(range(a - 1, b))
        else:
            p = int(part)
            if 1 <= p <= total_pages:
                indices.append(p - 1)
    return sorted(set(indices))


def prepare_doc_pdf(doc: DocSpec, tmp_dir: Path) -> Tuple[Path, int, Optional[Path]]:
    """Return (path_to_run, page_count_to_run, temp_path_to_cleanup).

    If doc.page_range trims the PDF, writes a temporary sliced PDF under tmp_dir
    so every engine processes the exact same page subset.
    """
    if not doc.page_range:
        return doc.pdf_path, max(1, doc.page_count), None

    import pymupdf

    src = pymupdf.open(str(doc.pdf_path))
    total = len(src)
    pages = parse_page_range(doc.page_range, total)
    if not pages or len(pages) == total:
        src.close()
        return doc.pdf_path, total, None

    slice_dir = tmp_dir / "pdf_slices"
    slice_dir.mkdir(parents=True, exist_ok=True)
    out_path = slice_dir / f"{doc.slug}_slice.pdf"
    dst = pymupdf.open()
    for pno in pages:
        dst.insert_pdf(src, from_page=pno, to_page=pno)
    dst.save(str(out_path))
    dst.close()
    src.close()
    return out_path, len(pages), out_path


# ---- Offline & cache environment --------------------------------------------

def build_engine_env(
    tmp_dir: Path,
    offline: bool = True,
    extra: Optional[Dict[str, str]] = None,
) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Return (allow_listed_subprocess_env, logged_offline_flags_dict).

    Builds the child environment from a strict allow-list (never passing secret
    tokens like HF_TOKEN or OPENAI_API_KEY), routes every cache and temp/home
    directory inside `tmp_dir`, and sets explicit offline flags.
    """
    tmp_abs = tmp_dir.resolve()
    caches = tmp_abs / "caches"
    scratch = tmp_abs / "scratch"
    fake_home = tmp_abs / "home"
    cache_vars = {
        "UV_CACHE_DIR": str(caches / "uv"),
        "PIP_CACHE_DIR": str(caches / "pip"),
        "HF_HOME": str(caches / "hf"),
        "TORCH_HOME": str(caches / "torch"),
        "TORCHINDUCTOR_CACHE_DIR": str(caches / "torchinductor"),
        "XDG_CACHE_HOME": str(caches / "xdg"),
        "MODELSCOPE_CACHE": str(caches / "modelscope"),
        "PADDLE_HOME": str(caches / "paddle"),
        "PADDLEX_HOME": str(caches / "paddlex"),
        # PaddleX 3 reads this, not PADDLEX_HOME. Default is <home>/.paddlex under the fake home.
        "PADDLE_PDX_CACHE_HOME": str(fake_home / ".paddlex"),
        "MINERU_HOME": str(caches / "mineru"),
        "OCR_BENCH_TMP": str(tmp_abs),
        "TMP": str(scratch),
        "TEMP": str(scratch),
        "TMPDIR": str(scratch),
        "HOME": str(fake_home),
        "USERPROFILE": str(fake_home),
        "APPDATA": str(fake_home / "AppData" / "Roaming"),
        "LOCALAPPDATA": str(fake_home / "AppData" / "Local"),
    }
    for v in cache_vars.values():
        Path(v).mkdir(parents=True, exist_ok=True)
    # Synthetic non-PII username prevents getpass.getuser() -> `import pwd` crash in torch on Windows
    cache_vars["USERNAME"] = "ocrbench"
    cache_vars["USER"] = "ocrbench"

    if offline:
        offline_vars: Dict[str, str] = {
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_DATASETS_OFFLINE": "1",
            "MINERU_MODEL_SOURCE": "local",
            "PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK": "True",
            "OCR_BENCH_OFFLINE": "1",
        }
    else:
        offline_vars = {
            "HF_HUB_OFFLINE": "0",
            "TRANSFORMERS_OFFLINE": "0",
            "HF_DATASETS_OFFLINE": "0",
            "OCR_BENCH_OFFLINE": "0",
        }

    env: Dict[str, str] = {}
    for k, v in os.environ.items():
        if k.upper() in _ENV_ALLOWLIST:
            env[k] = v

    env.update(cache_vars)
    env.update(offline_vars)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if extra:
        env.update(extra)
    return env, offline_vars


# ---- VRAM Monitoring via nvidia-smi polling ---------------------------------

def query_gpu_memory_mb() -> Optional[float]:
    """Return current GPU 0 memory.used in MiB via nvidia-smi, or None."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        proc = subprocess.run(
            [exe, "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        first_line = proc.stdout.strip().splitlines()[0].strip()
        return float(first_line)
    except Exception:
        return None


def query_gpu_info() -> Dict[str, Any]:
    """Return static GPU metadata (name, total_vram_mb) or cpu-only summary."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return {"gpu": None, "vram_total_mb": None}
    try:
        proc = subprocess.run(
            [exe, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            parts = [p.strip() for p in proc.stdout.strip().splitlines()[0].split(",")]
            if len(parts) >= 2:
                return {"gpu": parts[0], "vram_total_mb": float(parts[1])}
    except Exception:
        pass
    return {"gpu": None, "vram_total_mb": None}


def _sysctl(key: str) -> Optional[str]:
    try:
        proc = subprocess.run(["sysctl", "-n", key], capture_output=True, text=True, timeout=5, check=False)
    except Exception:
        return None
    out = proc.stdout.strip()
    return out if proc.returncode == 0 and out else None


def _total_memory_bytes_posix() -> Optional[int]:
    try:
        return int(os.sysconf("SC_PAGE_SIZE")) * int(os.sysconf("SC_PHYS_PAGES"))
    except (AttributeError, OSError, ValueError):
        return None


def query_hardware_info(
    sys_platform: Optional[str] = None,
    machine: Optional[str] = None,
    sysctl_fn=_sysctl,
    mac_version: Optional[str] = None,
    gpu_info_fn=query_gpu_info,
) -> Dict[str, Any]:
    """Static hardware metadata for results.json: GPU fields plus chip, memory, OS, platform.

    Never records hostname or username.
    """
    plat = sys_platform or sys.platform
    info: Dict[str, Any] = dict(gpu_info_fn())
    info["platform"] = plat
    info["machine"] = machine or platform.machine()
    chip: Optional[str] = None
    mem_bytes: Optional[int] = None
    if plat == "darwin":
        chip = sysctl_fn("machdep.cpu.brand_string")
        raw = sysctl_fn("hw.memsize")
        mem_bytes = int(raw) if raw and raw.isdigit() else None
        ver = platform.mac_ver()[0] if mac_version is None else mac_version
        os_version = f"macOS {ver}" if ver else "macOS"
    else:
        chip = platform.processor() or None
        mem_bytes = _total_memory_bytes_posix() if plat != "win32" else None
        os_version = f"{platform.system()} {platform.release()}".strip()
    info["chip"] = chip
    info["total_memory_gb"] = round(mem_bytes / 1024 ** 3, 1) if mem_bytes else None
    info["os_version"] = os_version
    return info


class VramMonitor:
    """Polls nvidia-smi every `interval` seconds to capture peak VRAM minus pre-run idle baseline."""

    def __init__(self, interval: float = 0.25, query_fn=query_gpu_memory_mb):
        self._interval = interval
        self._query_fn = query_fn
        self.baseline_mb: Optional[float] = None
        self.peak_mb: Optional[float] = None
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def _loop(self) -> None:
        while not self._stop.is_set():
            val = self._query_fn()
            if val is not None:
                if self.peak_mb is None or val > self.peak_mb:
                    self.peak_mb = val
            self._stop.wait(self._interval)

    def start(self, baseline_mb: Optional[float] = None) -> "VramMonitor":
        current = self._query_fn()
        self.baseline_mb = baseline_mb if baseline_mb is not None else current
        self.peak_mb = current if current is not None else self.baseline_mb
        if self.baseline_mb is None:
            return self
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> Tuple[Optional[float], Optional[float], Optional[float]]:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        if self.peak_mb is None or self.baseline_mb is None:
            return (None, None, None)
        delta = max(0.0, self.peak_mb - self.baseline_mb)
        return (round(self.peak_mb, 1), round(self.baseline_mb, 1), round(delta, 1))


# ---- Unified-memory monitoring via ps polling (Apple Silicon) ---------------

def select_mem_kind(sys_platform: str, nvidia_smi_present: bool) -> Optional[str]:
    """Which memory figure a run can measure: CUDA VRAM, macOS unified-memory RSS, or none."""
    if nvidia_smi_present:
        return "cuda-vram"
    if sys_platform == "darwin":
        return "unified-rss"
    return None


def read_process_table() -> Optional[str]:
    """Raw `ps` listing (pid, ppid, rss KiB, command path) for every process, or None."""
    try:
        proc = subprocess.run(
            ["ps", "-A", "-o", "pid=,ppid=,rss=,comm="],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except Exception:
        return None
    return proc.stdout if proc.returncode == 0 else None


def _parse_process_table(text: str) -> Dict[int, Tuple[int, int, str]]:
    table: Dict[int, Tuple[int, int, str]] = {}
    for line in text.splitlines():
        parts = line.split(None, 3)
        if len(parts) < 3:
            continue
        try:
            pid, ppid, rss_kb = int(parts[0]), int(parts[1]), int(parts[2])
        except ValueError:
            continue
        table[pid] = (ppid, rss_kb, parts[3] if len(parts) > 3 else "")
    return table


def _with_descendants(table: Dict[int, Tuple[int, int, str]], roots: set) -> set:
    children: Dict[int, List[int]] = {}
    for pid, (ppid, _rss, _comm) in table.items():
        children.setdefault(ppid, []).append(pid)
    found = set()
    stack = [r for r in roots if r in table]
    while stack:
        pid = stack.pop()
        if pid in found:
            continue
        found.add(pid)
        stack.extend(children.get(pid, []))
    return found


def _ollama_roots(table: Dict[int, Tuple[int, int, str]]) -> set:
    return {pid for pid, (_ppid, _rss, comm) in table.items() if os.path.basename(comm).lower() == "ollama"}


def _rss_mb(table: Dict[int, Tuple[int, int, str]], pids: set) -> float:
    return sum(table[p][1] for p in pids) / 1024.0


class RssMonitor:
    """Polls `ps` every `interval` seconds for the runner process tree's resident memory.

    Apple Silicon has no nvidia-smi; GPU work shares system RAM. The runner tree did not exist
    before launch, so its baseline is zero. With `track_ollama`, the Ollama server processes
    (and their model-runner children) are added, and `baseline_mb` should be their pre-run RSS
    from `sample_ollama_mb()`. Same start/stop contract as VramMonitor.
    """

    def __init__(
        self,
        root_pid_fn,
        track_ollama: bool = False,
        interval: float = 0.25,
        table_fn=read_process_table,
    ):
        self._root_pid_fn = root_pid_fn
        self._track_ollama = track_ollama
        self._interval = interval
        self._table_fn = table_fn
        self.baseline_mb: Optional[float] = None
        self.peak_mb: Optional[float] = None
        self.samples = 0
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    @staticmethod
    def sample_ollama_mb(table_fn=read_process_table) -> Optional[float]:
        text = table_fn()
        if text is None:
            return None
        table = _parse_process_table(text)
        return round(_rss_mb(table, _with_descendants(table, _ollama_roots(table))), 1)

    def _sample(self) -> Optional[float]:
        text = self._table_fn()
        if text is None:
            return None
        self.samples += 1
        table = _parse_process_table(text)
        root = self._root_pid_fn()
        pids = _with_descendants(table, {root}) if root in table else set()
        if not pids and not self._track_ollama:
            return None
        if self._track_ollama:
            pids |= _with_descendants(table, _ollama_roots(table))
        return _rss_mb(table, pids)

    def _loop(self) -> None:
        while not self._stop.is_set():
            val = self._sample()
            if val is not None and (self.peak_mb is None or val > self.peak_mb):
                self.peak_mb = val
            self._stop.wait(self._interval)

    def start(self, baseline_mb: Optional[float] = None) -> "RssMonitor":
        self.baseline_mb = baseline_mb if baseline_mb is not None else 0.0
        self.peak_mb = None
        self.samples = 0
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> Tuple[Optional[float], Optional[float], Optional[float]]:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        if self.peak_mb is None or self.baseline_mb is None:
            return (None, None, None)
        delta = max(0.0, self.peak_mb - self.baseline_mb)
        return (round(self.peak_mb, 1), round(self.baseline_mb, 1), round(delta, 1))


# ---- Process-tree isolation & safe termination ------------------------------

class _WindowsJob:
    """Thin ctypes wrapper around a Windows Job Object for killing a child process tree."""

    def __init__(self) -> None:
        self.handle: Optional[int] = None
        if sys.platform != "win32":
            return
        try:
            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            kernel32.CreateJobObjectW.restype = ctypes.c_void_p
            kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
            job = kernel32.CreateJobObjectW(None, None)
            if not job:
                return

            class _IO_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("ReadOperationCount", ctypes.c_uint64),
                    ("WriteOperationCount", ctypes.c_uint64),
                    ("OtherOperationCount", ctypes.c_uint64),
                    ("ReadTransferCount", ctypes.c_uint64),
                    ("WriteTransferCount", ctypes.c_uint64),
                    ("OtherTransferCount", ctypes.c_uint64),
                ]

            class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
                _fields_ = [
                    ("PerProcessUserTimeLimit", ctypes.c_int64),
                    ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", ctypes.c_uint32),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", ctypes.c_uint32),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", ctypes.c_uint32),
                    ("SchedulingClass", ctypes.c_uint32),
                ]

            class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
                _fields_ = [
                    ("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION),
                    ("IoInfo", _IO_COUNTERS),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t),
                ]

            JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
            JobObjectExtendedLimitInformation = 9
            info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
            info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            kernel32.SetInformationJobObject.argtypes = [
                ctypes.c_void_p,
                ctypes.c_int,
                ctypes.c_void_p,
                ctypes.c_uint32,
            ]
            kernel32.SetInformationJobObject.restype = ctypes.c_int
            kernel32.SetInformationJobObject(
                job,
                JobObjectExtendedLimitInformation,
                ctypes.byref(info),
                ctypes.sizeof(info),
            )
            self.handle = job
        except Exception:
            self.handle = None

    def assign(self, proc: subprocess.Popen) -> bool:
        if not self.handle or sys.platform != "win32":
            return False
        try:
            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            kernel32.AssignProcessToJobObject.restype = ctypes.c_int
            return bool(kernel32.AssignProcessToJobObject(self.handle, int(proc._handle)))
        except Exception:
            return False

    def terminate_and_close(self) -> None:
        if not self.handle or sys.platform != "win32":
            return
        try:
            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            kernel32.TerminateJobObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            kernel32.TerminateJobObject.restype = ctypes.c_int
            kernel32.TerminateJobObject(self.handle, 1)
        except Exception:
            pass
        try:
            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel32.CloseHandle(self.handle)
        except Exception:
            pass
        self.handle = None


def spawn_process_tree(
    cmd: List[str],
    env: Dict[str, str],
    stdin_pipe: bool = False,
) -> Tuple[subprocess.Popen, Optional[_WindowsJob]]:
    """Launch `cmd` in its own session/process group (POSIX) or Job Object (Windows)."""
    kwargs: Dict[str, Any] = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "stdin": subprocess.PIPE if stdin_pipe else subprocess.DEVNULL,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "env": env,
    }
    job: Optional[_WindowsJob] = None
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        proc = subprocess.Popen(cmd, **kwargs)
        job = _WindowsJob()
        if not job.assign(proc):
            job.terminate_and_close()
            job = None
    else:
        kwargs["start_new_session"] = True
        proc = subprocess.Popen(cmd, **kwargs)
    return proc, job


def kill_process_tree(proc: subprocess.Popen, job: Optional[_WindowsJob] = None) -> None:
    """Terminate ONLY the subprocess tree created by `spawn_process_tree`."""
    if sys.platform == "win32":
        if job is not None and job.handle:
            job.terminate_and_close()
        else:
            try:
                proc.kill()
            except Exception:
                pass
    else:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        except Exception:
            try:
                proc.terminate()
            except Exception:
                pass
        try:
            proc.wait(timeout=2.0)
        except Exception:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
    try:
        proc.wait(timeout=5.0)
    except Exception:
        pass


# ---- Venv resolution & JSON subprocess / persistent worker runner -----------

def find_venv_python(venvs_dir: Path, engine_venv_name: str) -> Optional[Path]:
    """Locate the Python interpreter for an isolated engine venv."""
    base = venvs_dir / engine_venv_name
    for rel in ("Scripts/python.exe", "bin/python", "bin/python3"):
        cand = base / rel
        if cand.is_file():
            return cand
    return None


def extract_json_object(stdout: str) -> Dict[str, Any]:
    """Parse the final JSON object line from runner stdout."""
    text = (stdout or "").strip()
    if not text:
        raise ValueError("runner produced empty stdout")
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    lines = text.splitlines()
    # First prefer a single self-contained JSON object line (scanning backwards)
    for ln in reversed(lines):
        s = ln.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                obj = json.loads(s)
                if isinstance(obj, dict):
                    return obj
            except json.JSONDecodeError:
                continue
    # Fallback: multi-line JSON starting at the last '{' line
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].lstrip().startswith("{"):
            obj = json.loads("\n".join(lines[i:]))
            if isinstance(obj, dict):
                return obj
    raise ValueError("no valid JSON object found in runner stdout")


def run_json_subprocess(
    cmd: List[str],
    env: Dict[str, str],
    timeout_sec: int,
    pid_file: Optional[Path] = None,
) -> Tuple[Optional[Dict[str, Any]], int, bool, str]:
    """Run a one-shot runner subprocess in an isolated process tree and parse JSON output.

    Returns (payload_or_none, exit_code, timed_out, error_message).
    """
    proc, job = spawn_process_tree(cmd, env=env, stdin_pipe=False)
    if pid_file is not None:
        try:
            pid_file.parent.mkdir(parents=True, exist_ok=True)
            pid_file.write_text(f"{proc.pid}\n", encoding="utf-8")
        except Exception:
            pass
    try:
        stdout, stderr = proc.communicate(timeout=timeout_sec)
    except subprocess.TimeoutExpired:
        kill_process_tree(proc, job)
        try:
            proc.communicate(timeout=5)
        except Exception:
            pass
        return (None, -1, True, f"timed out after {timeout_sec}s")
    finally:
        if pid_file is not None:
            try:
                pid_file.unlink(missing_ok=True)
            except Exception:
                pass
        if job is not None and job.handle:
            # Process exited normally; close Job handle cleanly (no live processes left)
            job.terminate_and_close()

    if proc.returncode != 0:
        err = (stderr or stdout or "").strip()
        return (None, proc.returncode, False, err[-800:])

    try:
        payload = extract_json_object(stdout)
        if isinstance(payload, dict) and payload.get("ok") is False:
            return (payload, 1, False, str(payload.get("error", "runner returned ok=false"))[-800:])
        return (payload, 0, False, "")
    except Exception as e:
        err = f"invalid JSON stdout ({e}); stderr={(stderr or '')[-400:]}"
        return (None, 1, False, err)


class PersistentWorker:
    """Manages one long-lived `--worker` subprocess per engine so models load once."""

    def __init__(
        self,
        cmd: List[str],
        env: Dict[str, str],
        startup_timeout: int = 60,
        pid_file: Optional[Path] = None,
    ) -> None:
        self._cmd = cmd
        self._env = env
        self._startup_timeout = startup_timeout
        self._pid_file = pid_file
        self._proc: Optional[subprocess.Popen] = None
        self._job: Optional[_WindowsJob] = None
        self._stdout_q: "queue.Queue[Optional[str]]" = queue.Queue()
        self._stderr_buf: Deque[str] = collections.deque(maxlen=200)
        self._t_out: Optional[threading.Thread] = None
        self._t_err: Optional[threading.Thread] = None

    def _read_stdout(self, pipe: Any) -> None:
        try:
            for line in pipe:
                self._stdout_q.put(line)
        except Exception:
            pass
        finally:
            self._stdout_q.put(None)

    def _read_stderr(self, pipe: Any) -> None:
        try:
            for line in pipe:
                self._stderr_buf.append(line.rstrip("\r\n"))
        except Exception:
            pass

    def recent_stderr(self) -> str:
        return "\n".join(self._stderr_buf)[-800:]

    def is_alive(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def start(self) -> None:
        self.close()
        self._stdout_q = queue.Queue()
        self._stderr_buf.clear()
        self._proc, self._job = spawn_process_tree(self._cmd, env=self._env, stdin_pipe=True)
        if self._pid_file is not None:
            try:
                self._pid_file.parent.mkdir(parents=True, exist_ok=True)
                self._pid_file.write_text(f"{self._proc.pid}\n", encoding="utf-8")
            except Exception:
                pass
        self._t_out = threading.Thread(target=self._read_stdout, args=(self._proc.stdout,), daemon=True)
        self._t_err = threading.Thread(target=self._read_stderr, args=(self._proc.stderr,), daemon=True)
        self._t_out.start()
        self._t_err.start()
        # Wait for {"ready": true} line
        try:
            line = self._stdout_q.get(timeout=self._startup_timeout)
        except queue.Empty:
            self.kill()
            raise RuntimeError(f"worker failed to signal ready within {self._startup_timeout}s")
        if line is None:
            rc = self._proc.wait(timeout=5) if self._proc else -1
            err = self.recent_stderr()
            self.kill()
            raise RuntimeError(f"worker exited during startup (rc={rc}): {err}")
        obj = extract_json_object(line)
        if not obj.get("ready"):
            self.kill()
            raise RuntimeError(f"unexpected worker handshake: {line.strip()[:200]}")

    def call(
        self,
        req: Dict[str, Any],
        timeout_sec: int,
    ) -> Tuple[Optional[Dict[str, Any]], int, bool, str]:
        if not self.is_alive():
            self.start()
        assert self._proc is not None and self._proc.stdin is not None
        self._stderr_buf.clear()
        try:
            self._proc.stdin.write(json.dumps(req, ensure_ascii=False) + "\n")
            self._proc.stdin.flush()
        except Exception as exc:
            self.kill()
            return (None, 1, False, f"failed sending request to worker: {exc}")

        try:
            line = self._stdout_q.get(timeout=timeout_sec)
        except queue.Empty:
            self.kill()
            return (None, -1, True, f"timed out after {timeout_sec}s")

        if line is None:
            rc = self._proc.poll()
            if rc is None:
                try:
                    rc = self._proc.wait(timeout=5)
                except Exception:
                    rc = -1
            err = self.recent_stderr() or f"worker exited unexpectedly (rc={rc})"
            self.kill()
            return (None, rc if rc != 0 else 1, False, err)

        try:
            payload = extract_json_object(line)
        except Exception as exc:
            err = f"invalid JSON from worker ({exc}); stderr={self.recent_stderr()[-400:]}"
            self.kill()
            return (None, 1, False, err)

        if payload.get("ok") is False:
            return (payload, 1, False, str(payload.get("error") or self.recent_stderr())[-800:])
        return (payload, 0, False, "")

    def kill(self) -> None:
        if self._proc is not None:
            kill_process_tree(self._proc, self._job)
            self._proc = None
            self._job = None
        if self._pid_file is not None:
            try:
                self._pid_file.unlink(missing_ok=True)
            except Exception:
                pass
        if self._t_out is not None:
            self._t_out.join(timeout=1.0)
            self._t_out = None
        if self._t_err is not None:
            self._t_err.join(timeout=1.0)
            self._t_err = None

    def close(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            try:
                if self._proc.stdin:
                    self._proc.stdin.write(json.dumps({"cmd": "shutdown"}) + "\n")
                    self._proc.stdin.flush()
                    self._proc.stdin.close()
                self._proc.wait(timeout=5.0)
            except Exception:
                pass
        self.kill()


def _read_pid(pid_file: Path) -> Optional[int]:
    try:
        return int(pid_file.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def _runners_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "runners"


# ---- Engine Base Class ------------------------------------------------------

class Engine(ABC):
    """Contract every OCR contender engine implements."""

    name: str = ""
    venv_name: str = ""
    runner_script: str = ""
    references_only: bool = False
    reloads_per_doc: bool = False  # True for CLI-per-doc engines that cannot stay warm
    tracks_ollama_server: bool = False  # unified-memory runs add the Ollama server's RSS delta

    def supports_doc(self, doc: DocSpec) -> bool:
        return True

    def resolve_python(self, cfg: RunConfig) -> Optional[Path]:
        if self.venv_name:
            found = find_venv_python(cfg.venvs_dir, self.venv_name)
            if found:
                return found
        return None

    def is_available(self, cfg: RunConfig) -> Tuple[bool, str]:
        py = self.resolve_python(cfg)
        if not py:
            return (False, f"venv '{self.venv_name}' not found under venvs dir")
        runner = _runners_dir() / self.runner_script
        if not runner.is_file():
            return (False, f"runner script missing: {runner.name}")
        return (True, str(py))

    def effective_backend(self, entry: Dict[str, Any], cfg: RunConfig) -> str:
        return str(entry.get("backend", ""))

    def resolve_device(self, cfg: RunConfig) -> str:
        """Device passed to the runner. Engines without an accelerator build for cfg.device override this."""
        return cfg.device

    def device_label(self, cfg: RunConfig) -> str:
        """Device recorded in results when the runner does not report one."""
        return self.resolve_device(cfg)

    def device_note(self, cfg: RunConfig) -> str:
        """Why the recorded device differs from the requested one ('' when it does not)."""
        return ""

    def build_worker_args(self, entry: Dict[str, Any], cfg: RunConfig) -> List[str]:
        return [
            "--worker",
            "--device", self.resolve_device(cfg),
            "--timeout", str(cfg.timeout_sec),
        ]

    def build_runner_args(
        self,
        entry: Dict[str, Any],
        pdf_path: Path,
        out_md_path: Path,
        doc: DocSpec,
        cfg: RunConfig,
    ) -> List[str]:
        return [
            "--pdf", str(pdf_path),
            "--out", str(out_md_path),
            "--device", self.resolve_device(cfg),
            "--timeout", str(cfg.timeout_sec),
        ]

    def run(self, entry: Dict[str, Any], docs: List[DocSpec], cfg: RunConfig) -> EngineRunResult:
        env, offline_vars = build_engine_env(cfg.tmp_dir, offline=cfg.offline)
        sanitize_roots = [cfg.corpus_dir, cfg.results_dir, cfg.venvs_dir, cfg.tmp_dir]
        result = EngineRunResult(
            engine_id=entry["id"],
            display=entry["display"],
            family=entry["engine"],
            backend=self.effective_backend(entry, cfg),
            notes=entry.get("notes", ""),
            references_only=self.references_only,
            offline_env=offline_vars,
            device_requested=cfg.device,
            device=self.device_label(cfg),
        )
        note = self.device_note(cfg)
        if note:
            result.notes = f"{result.notes} {note}".strip()

        avail, info = self.is_available(cfg)
        if not avail:
            result.notes = sanitize_paths(f"SKIPPED: {info}", sanitize_roots)
            print(f"[{entry['display']}] unavailable: {info}", file=sys.stderr, flush=True)
            return result

        py_exe = self.resolve_python(cfg)
        runner = _runners_dir() / self.runner_script
        out_dir = cfg.results_dir / cfg.run_id / "outputs" / entry["id"]
        out_dir.mkdir(parents=True, exist_ok=True)

        # Sample ONE pre-run idle VRAM baseline before launching this engine's worker/first doc.
        engine_baseline_vram_mb = query_gpu_memory_mb()
        mem_kind = select_mem_kind(sys.platform, nvidia_smi_present=engine_baseline_vram_mb is not None)
        track_ollama = mem_kind == "unified-rss" and self.tracks_ollama_server
        ollama_baseline_mb = RssMonitor.sample_ollama_mb() if track_ollama else None

        print(f"\n[{entry['display']}] running {len(docs)} docs (offline={cfg.offline})", flush=True)
        pid_file = cfg.tmp_dir / "pids" / f"{entry['id']}.pid"
        worker: Optional[PersistentWorker] = None
        if not self.reloads_per_doc:
            worker_cmd = [str(py_exe), str(runner), *self.build_worker_args(entry, cfg)]
            worker = PersistentWorker(worker_cmd, env=env, pid_file=pid_file)

        first_attempted = True
        try:
            for idx, doc in enumerate(docs, start=1):
                if not self.supports_doc(doc):
                    result.docs.append(DocRunResult(
                        slug=doc.slug,
                        specialty=doc.specialty,
                        is_synthetic=doc.is_synthetic,
                        synthetic_dpi=doc.synthetic_dpi,
                        pages_processed=0,
                        wall_sec=0.0,
                        s_per_page=0.0,
                        is_cold=False,
                        peak_vram_mb=None,
                        baseline_vram_mb=None,
                        peak_vram_delta_mb=None,
                        exit_status=0,
                        timed_out=False,
                        empty_output=False,
                        chars_extracted=0,
                        skipped=True,
                        skip_reason="specialty not supported by engine",
                    ))
                    continue

                is_cold = True if self.reloads_per_doc else first_attempted
                tmp_slice: Optional[Path] = None
                page_count = doc.effective_pages()
                out_md = out_dir / f"{doc.slug}.md"
                out_pages = out_dir / f"{doc.slug}.pages.json"
                rel_md = f"outputs/{entry['id']}/{doc.slug}.md"
                rel_pages = f"outputs/{entry['id']}/{doc.slug}.pages.json"

                payload: Optional[Dict[str, Any]] = None
                rc = 1
                timed_out = False
                err = ""
                wall = 0.0
                peak_mb = base_mb = delta_mb = None
                mem_delta_mb: Optional[float] = None
                rmon: Optional[RssMonitor] = None

                try:
                    pdf_to_run, page_count, tmp_slice = prepare_doc_pdf(doc, cfg.tmp_dir)
                    mode_lbl = "cold" if is_cold else "warm"
                    print(f"  [{idx}/{len(docs)}] {doc.slug} ({page_count}p, {mode_lbl})...", flush=True)

                    vmon = VramMonitor().start(baseline_mb=engine_baseline_vram_mb)
                    if mem_kind == "unified-rss":
                        rmon = RssMonitor(
                            root_pid_fn=lambda: _read_pid(pid_file),
                            track_ollama=track_ollama,
                        ).start(baseline_mb=ollama_baseline_mb)
                    t0 = time.perf_counter()
                    if worker is not None:
                        payload, rc, timed_out, err = worker.call(
                            {
                                "pdf": str(pdf_to_run),
                                "out": str(out_md),
                                "timeout_sec": cfg.timeout_sec,
                            },
                            timeout_sec=cfg.timeout_sec,
                        )
                    else:
                        cmd = [
                            str(py_exe),
                            str(runner),
                            *self.build_runner_args(entry, pdf_to_run, out_md, doc, cfg),
                        ]
                        payload, rc, timed_out, err = run_json_subprocess(
                            cmd, env=env, timeout_sec=cfg.timeout_sec, pid_file=pid_file
                        )
                    wall = time.perf_counter() - t0
                    peak_mb, base_mb, delta_mb = vmon.stop()
                    if mem_kind == "cuda-vram":
                        mem_delta_mb = delta_mb
                    elif rmon is not None:
                        mem_delta_mb = rmon.stop()[2]
                except Exception as exc:
                    rc = 1
                    timed_out = False
                    err = f"{type(exc).__name__}: {exc}"
                finally:
                    if rmon is not None:
                        rmon.stop()
                    if tmp_slice and not cfg.keep_temp_slices:
                        try:
                            tmp_slice.unlink(missing_ok=True)
                        except Exception:
                            pass

                # Update cold/warm tracker: if worker stayed alive after this doc, next doc is warm.
                # If worker died/timed out, next doc will spawn a new worker and must be marked cold.
                if not self.reloads_per_doc:
                    if worker is not None and worker.is_alive() and rc == 0:
                        first_attempted = False
                    elif worker is None or not worker.is_alive():
                        first_attempted = True

                chars = 0
                if out_md.is_file():
                    try:
                        txt = out_md.read_text(encoding="utf-8", errors="replace")
                        chars = len(re.sub(r"\s+", "", txt))
                    except Exception:
                        chars = 0

                empty = chars < MIN_NONEMPTY_CHARS
                meta: Dict[str, Any] = {}
                if isinstance(payload, dict):
                    if payload.get("version"):
                        result.version = str(payload["version"])
                    if payload.get("backend"):
                        result.backend = str(payload["backend"])
                    if payload.get("device"):
                        result.device = str(payload["device"])
                    meta = payload.get("metadata") or {}
                    if payload.get("pages"):
                        page_count = int(payload["pages"])

                s_per_page = wall / max(page_count, 1)
                status_tag = "TIMEOUT" if timed_out else ("ERR" if rc != 0 else ("EMPTY" if empty else "OK"))
                if delta_mb is not None:
                    vram_str = f", VRAM +{delta_mb:.0f}MB"
                elif mem_delta_mb is not None:
                    vram_str = f", RSS +{mem_delta_mb:.0f}MB"
                else:
                    vram_str = ""
                print(f"    -> {status_tag} {wall:.2f}s ({s_per_page:.2f}s/p, {chars} chars{vram_str})", flush=True)

                result.docs.append(DocRunResult(
                    slug=doc.slug,
                    specialty=doc.specialty,
                    is_synthetic=doc.is_synthetic,
                    synthetic_dpi=doc.synthetic_dpi,
                    pages_processed=page_count,
                    wall_sec=round(wall, 3),
                    s_per_page=round(s_per_page, 3),
                    is_cold=is_cold,
                    peak_vram_mb=peak_mb,
                    baseline_vram_mb=base_mb,
                    peak_vram_delta_mb=delta_mb,
                    exit_status=rc,
                    timed_out=timed_out,
                    empty_output=empty,
                    chars_extracted=chars,
                    output_md_relpath=rel_md if out_md.is_file() else None,
                    output_pages_relpath=rel_pages if out_pages.is_file() else None,
                    error=sanitize_paths(err, sanitize_roots),
                    metadata=meta,
                    peak_mem_delta_mb=mem_delta_mb,
                    mem_kind=mem_kind if mem_delta_mb is not None else None,
                ))
        finally:
            if worker is not None:
                worker.close()

        return result
