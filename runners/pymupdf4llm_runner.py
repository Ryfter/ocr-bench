#!/usr/bin/env python3
"""Standalone pymupdf4llm runner (CPU text-layer baseline)."""
import argparse
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runners._common import configure_utf8, run_worker_or_oneshot, write_markdown


def main() -> None:
    configure_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--timeout", type=int, default=None)
    args = ap.parse_args()

    state: Dict[str, Any] = {"loaded": False, "pymupdf": None, "pymupdf4llm": None, "version": ""}

    def convert_one(pdf_path: str, out_path: str, _timeout: Optional[int]) -> Dict[str, Any]:
        t0 = time.perf_counter()
        if not state["loaded"]:
            import pymupdf
            import pymupdf4llm

            state["pymupdf"] = pymupdf
            state["pymupdf4llm"] = pymupdf4llm
            state["version"] = str(getattr(pymupdf4llm, "__version__", "") or getattr(pymupdf, "__version__", ""))
            state["loaded"] = True

        pymupdf = state["pymupdf"]
        pymupdf4llm = state["pymupdf4llm"]

        doc = pymupdf.open(pdf_path)
        pages = len(doc)
        doc.close()

        page_texts: Optional[List[str]] = None
        try:
            chunks = pymupdf4llm.to_markdown(pdf_path, page_chunks=True)
            if isinstance(chunks, list) and chunks:
                page_texts = [str(c.get("text", "") if isinstance(c, dict) else c) for c in chunks]
                md = "\n\n".join(page_texts)
            else:
                md = pymupdf4llm.to_markdown(pdf_path)
        except TypeError:
            md = pymupdf4llm.to_markdown(pdf_path)

        elapsed = time.perf_counter() - t0
        chars = write_markdown(out_path, md, pages=page_texts)
        return {
            "ok": True,
            "pages": pages,
            "chars": chars,
            "elapsed_sec": round(elapsed, 3),
            "version": state["version"],
            "backend": "pymupdf4llm-cpu",
            "device": "cpu",
            "metadata": {},
        }

    run_worker_or_oneshot(args, convert_one)


if __name__ == "__main__":
    main()
