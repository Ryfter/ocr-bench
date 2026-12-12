#!/usr/bin/env python3
"""Standalone PaddleOCR PP-StructureV3 runner.

In `--worker` mode, initializes `PPStructureV3` once on the first document
(true cold time) and reuses it across subsequent documents. In offline mode
(`OCR_BENCH_OFFLINE=1`), verifies local cached models exist under
`PADDLE_PDX_CACHE_HOME` (PaddleX 3), `PADDLEX_HOME`, or `PADDLE_HOME` and fails
fast rather than attempting network downloads.
"""
import argparse
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runners._common import configure_utf8, get_scratch_root, run_worker_or_oneshot, write_markdown


def _verify_offline_paddle_cache() -> None:
    if os.environ.get("OCR_BENCH_OFFLINE") != "1":
        return
    roots = [
        Path(p)
        for p in (
            os.environ.get("PADDLE_PDX_CACHE_HOME"),
            os.environ.get("PADDLEX_HOME"),
            os.environ.get("PADDLE_HOME"),
        )
        if p
    ]
    for root in roots:
        if root.is_dir():
            # PaddleX stores pre-downloaded models under official_models/ or subdirs with *.pdmodel / *.json / *.pdiparams
            for pattern in ("*.pdmodel", "*.pdiparams", "*.json", "*.onnx"):
                if any(root.rglob(pattern)):
                    return
    raise RuntimeError(
        "offline mode enabled (OCR_BENCH_OFFLINE=1) but no pre-downloaded PaddleOCR/PaddleX "
        "model weights were found in PADDLE_PDX_CACHE_HOME/PADDLEX_HOME/PADDLE_HOME; run warmup with --online first"
    )


def main() -> None:
    configure_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--timeout", type=int, default=None)
    args = ap.parse_args()

    # PaddlePaddle has no Metal build: anything but cuda runs on CPU, and the payload says so.
    device = "cuda" if args.device.lower() == "cuda" else "cpu"
    state: Dict[str, Any] = {"pipeline": None, "pymupdf": None, "version": ""}

    def convert_one(pdf_path: str, out_path: str, _timeout: Optional[int]) -> Dict[str, Any]:
        t0 = time.perf_counter()
        if state["pipeline"] is None:
            _verify_offline_paddle_cache()
            import importlib.metadata
            import pymupdf
            from paddleocr import PPStructureV3

            state["pymupdf"] = pymupdf
            state["pipeline"] = PPStructureV3(
                device="gpu" if device == "cuda" else "cpu"
            )
            try:
                state["version"] = importlib.metadata.version("paddleocr")
            except Exception:
                state["version"] = ""

        doc = state["pymupdf"].open(pdf_path)
        pages = len(doc)
        doc.close()

        tmp_out = Path(tempfile.mkdtemp(prefix="paddle_out_", dir=get_scratch_root()))
        try:
            outputs = state["pipeline"].predict(input=pdf_path)
            md_parts = []
            for i, res in enumerate(outputs):
                sub = tmp_out / f"p{i:04d}"
                sub.mkdir(parents=True, exist_ok=True)
                res.save_to_markdown(save_path=str(sub))
                page_chunks = [
                    mf.read_text(encoding="utf-8", errors="replace")
                    for mf in sorted(sub.glob("*.md"))
                ]
                md_parts.append("\n\n".join(page_chunks))
            md = "\n\n---\n\n".join(md_parts)
            elapsed = time.perf_counter() - t0
            chars = write_markdown(out_path, md, pages=md_parts)
        finally:
            shutil.rmtree(tmp_out, ignore_errors=True)

        return {
            "ok": True,
            "pages": pages,
            "chars": chars,
            "elapsed_sec": round(elapsed, 3),
            "version": state["version"],
            "backend": f"paddleocr-ppstructurev3-{device}",
            "device": device,
            "metadata": {"device_requested": args.device},
        }

    run_worker_or_oneshot(args, convert_one)


if __name__ == "__main__":
    main()
