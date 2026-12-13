#!/usr/bin/env python3
"""Standalone Marker (`marker-pdf` / Surya) runner.

In `--worker` mode, loads `create_model_dict()` and `PdfConverter` once on the
first document (true cold time) and reuses them for all subsequent documents.
"""
import argparse
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runners._common import configure_utf8, run_worker_or_oneshot, torch_device_name, write_markdown

_MARKER_PAGE_SPLIT_RE = re.compile(r"\n?\{(\d+)\}-{20,}\n?")


def _split_marker_pages(md: str, expected_pages: int) -> Optional[List[str]]:
    if not md:
        return None
    matches = list(_MARKER_PAGE_SPLIT_RE.finditer(md))
    if not matches:
        return None
    buckets: Dict[int, str] = {}
    for i, m in enumerate(matches):
        pidx = int(m.group(1))
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(md)
        buckets[pidx] = md[start:end].strip()
    total = max(expected_pages, max(buckets.keys(), default=0) + 1)
    return [buckets.get(i, "") for i in range(total)]


def main() -> None:
    configure_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--timeout", type=int, default=None)
    args = ap.parse_args()

    device = torch_device_name(args.device)
    os.environ["TORCH_DEVICE"] = device
    state: Dict[str, Any] = {"converter": None, "text_from_rendered": None, "pymupdf": None, "version": ""}

    def convert_one(pdf_path: str, out_path: str, _timeout: Optional[int]) -> Dict[str, Any]:
        t0 = time.perf_counter()
        if state["converter"] is None:
            import importlib.metadata
            import pymupdf
            from marker.converters.pdf import PdfConverter
            from marker.models import create_model_dict
            from marker.output import text_from_rendered

            state["pymupdf"] = pymupdf
            state["text_from_rendered"] = text_from_rendered
            try:
                state["converter"] = PdfConverter(
                    artifact_dict=create_model_dict(),
                    config={"paginate_output": True},
                )
            except TypeError:
                state["converter"] = PdfConverter(artifact_dict=create_model_dict())
            try:
                state["version"] = importlib.metadata.version("marker-pdf")
            except Exception:
                state["version"] = ""

        doc = state["pymupdf"].open(pdf_path)
        pages = len(doc)
        doc.close()

        rendered = state["converter"](pdf_path)
        md_raw, _, _ = state["text_from_rendered"](rendered)
        page_texts = _split_marker_pages(md_raw, pages)
        md = "\n\n".join(page_texts) if page_texts else md_raw
        elapsed = time.perf_counter() - t0
        chars = write_markdown(out_path, md, pages=page_texts)
        return {
            "ok": True,
            "pages": pages,
            "chars": chars,
            "elapsed_sec": round(elapsed, 3),
            "version": state["version"],
            "backend": f"marker-surya-{device}",
            "device": device,
            "metadata": {},
        }

    run_worker_or_oneshot(args, convert_one)


if __name__ == "__main__":
    main()
