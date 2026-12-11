"""Shared helpers for standalone engine subprocess runners.

Every runner redirects Python sys.stdout AND OS file descriptor 1 to stderr
during conversion (mirroring asr-bench's nemo_runner.py / whisperx_runner.py)
and emits exactly ONE single-line JSON document per request on the saved real
stdout fd. Supports both one-shot (`--pdf` / `--out`) and persistent worker
(`--worker`) modes so heavy models load once for cold/warm timing fidelity.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional


def configure_utf8() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, OSError):
            pass


_TORCH_DEVICES = ("cuda", "mps", "cpu")


def torch_device_name(device: str) -> str:
    """Normalize a --device value to a torch/Docling accelerator name."""
    name = (device or "").strip().lower()
    if name not in _TORCH_DEVICES:
        raise ValueError(f"unsupported device {device!r}; expected one of {', '.join(_TORCH_DEVICES)}")
    return name


def get_scratch_root() -> Optional[str]:
    """Return bench-scoped scratch temp directory from env if configured."""
    for var in ("TMP", "TEMP", "TMPDIR"):
        val = os.environ.get(var)
        if val:
            Path(val).mkdir(parents=True, exist_ok=True)
            return val
    return None


@contextlib.contextmanager
def redirect_stdout_to_stderr() -> Iterator[Any]:
    """Redirect both Python sys.stdout and OS fd 1 to stderr; yield saved real stdout stream."""
    sys.stdout.flush()
    sys.stderr.flush()
    saved_fd = os.dup(1)
    os.dup2(2, 1)
    orig_stdout = sys.stdout
    sys.stdout = sys.stderr
    real_stream = os.fdopen(saved_fd, "w", encoding="utf-8", closefd=False)
    try:
        yield real_stream
    finally:
        try:
            real_stream.flush()
            real_stream.close()
        except Exception:
            pass
        sys.stderr.flush()
        os.dup2(saved_fd, 1)
        os.close(saved_fd)
        sys.stdout = orig_stdout


def emit_json(payload: Dict[str, Any], stream=None) -> None:
    """Emit a single compact JSON line to the dedicated stdout stream."""
    target = stream or sys.stdout
    line = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    target.write(line + "\n")
    target.flush()


def write_markdown(
    out_path: str,
    text: str,
    pages: Optional[List[str]] = None,
) -> int:
    """Write full Markdown to `out_path` and optional per-page list to `<stem>.pages.json`."""
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text or "", encoding="utf-8")
    if pages is not None:
        pages_path = p.with_suffix(".pages.json")
        pages_path.write_text(
            json.dumps({"pages": [str(pg or "") for pg in pages]}, ensure_ascii=False),
            encoding="utf-8",
        )
    return len(text or "")


def run_worker_or_oneshot(
    args: Any,
    convert_fn: Callable[[str, str, Optional[int]], Dict[str, Any]],
) -> None:
    """Run either persistent `--worker` JSON-lines loop or one-shot `--pdf`/`--out`."""
    with redirect_stdout_to_stderr() as real_stdout:
        if getattr(args, "worker", False):
            emit_json({"ready": True}, real_stdout)
            for raw_line in sys.stdin:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    req = json.loads(line)
                except Exception as exc:
                    emit_json({"ok": False, "error": f"bad worker request JSON: {exc}"}, real_stdout)
                    continue
                if req.get("cmd") == "shutdown":
                    emit_json({"ok": True, "shutdown": True}, real_stdout)
                    break
                pdf_path = str(req.get("pdf", ""))
                out_path = str(req.get("out", ""))
                timeout_sec = req.get("timeout_sec")
                try:
                    payload = convert_fn(pdf_path, out_path, int(timeout_sec) if timeout_sec else None)
                    payload.setdefault("ok", True)
                    emit_json(payload, real_stdout)
                except Exception as exc:
                    traceback.print_exc(file=sys.stderr)
                    tb = traceback.format_exc(limit=6)
                    emit_json(
                        {"ok": False, "error": f"{type(exc).__name__}: {exc}\n{tb}"[-1200:]},
                        real_stdout,
                    )
        else:
            if not getattr(args, "pdf", None) or not getattr(args, "out", None):
                raise SystemExit("--pdf and --out are required unless --worker is specified")
            timeout_sec = getattr(args, "timeout", None)
            payload = convert_fn(args.pdf, args.out, int(timeout_sec) if timeout_sec else None)
            payload.setdefault("ok", True)
            emit_json(payload, real_stdout)
