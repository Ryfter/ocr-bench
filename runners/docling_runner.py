#!/usr/bin/env python3
"""Standalone Docling standard pipeline runner.

In `--worker` mode, constructs `DocumentConverter` lazily on the first PDF
(measuring true cold model load) and reuses it across subsequent PDFs (true warm).
"""
import argparse
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runners._common import configure_utf8, run_worker_or_oneshot, torch_device_name, write_markdown

PAGE_BREAK_TOKEN = "<!-- ocr-bench-page-break -->"


def _export_with_pages(doc_obj: Any, pages_count: int) -> tuple[str, Optional[List[str]]]:
    try:
        md_marked = doc_obj.export_to_markdown(page_break_placeholder=PAGE_BREAK_TOKEN)
        parts = [p.strip() for p in md_marked.split(PAGE_BREAK_TOKEN)]
        md_clean = "\n\n".join(parts)
        return md_clean, parts
    except TypeError:
        pass
    md = doc_obj.export_to_markdown()
    page_texts: Optional[List[str]] = None
    if pages_count > 0:
        try:
            page_texts = [doc_obj.export_to_markdown(page_no=p) for p in range(1, pages_count + 1)]
        except Exception:
            page_texts = None
    return md, page_texts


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
    state: Dict[str, Any] = {"converter": None, "version": ""}

    def convert_one(pdf_path: str, out_path: str, _timeout: Optional[int]) -> Dict[str, Any]:
        t0 = time.perf_counter()
        if state["converter"] is None:
            import docling
            from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import PdfPipelineOptions
            from docling.document_converter import DocumentConverter, PdfFormatOption

            accel = AcceleratorDevice(device)
            opts = PdfPipelineOptions(
                accelerator_options=AcceleratorOptions(device=accel),
                do_ocr=True,
                do_table_structure=True,
            )
            state["converter"] = DocumentConverter(
                format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
            )
            state["version"] = str(getattr(docling, "__version__", ""))

        res = state["converter"].convert(pdf_path)
        pages = len(res.document.pages) if hasattr(res.document, "pages") else 0
        md, page_texts = _export_with_pages(res.document, pages)
        elapsed = time.perf_counter() - t0
        chars = write_markdown(out_path, md, pages=page_texts)
        return {
            "ok": True,
            "pages": pages,
            "chars": chars,
            "elapsed_sec": round(elapsed, 3),
            "version": state["version"],
            "backend": f"docling-standard-{device}",
            "device": device,
            "metadata": {},
        }

    run_worker_or_oneshot(args, convert_one)


if __name__ == "__main__":
    main()
