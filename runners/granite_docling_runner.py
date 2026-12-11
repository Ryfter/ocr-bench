#!/usr/bin/env python3
"""Standalone Granite-Docling VLM pipeline runner (via Docling VlmPipeline).

Naming truth:
- `ibm-granite/granite-docling-v2-2b` is IBM's Granite Docling V2 2B model (DocLang output).
- `ibm-granite/granite-docling-v2-500m` is the compact V2 500M variant.
- `ibm-granite/granite-docling-258M` is the earlier V1 258M model (DocTags output) bundled
  as Docling's default `GRANITEDOCLING_TRANSFORMERS` preset in older Docling releases.
"""
import argparse
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runners._common import configure_utf8, run_worker_or_oneshot, write_markdown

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
    ap.add_argument("--model", default="ibm-granite/granite-docling-v2-2b")
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--timeout", type=int, default=None)
    args = ap.parse_args()

    state: Dict[str, Any] = {"converter": None, "version": ""}

    def convert_one(pdf_path: str, out_path: str, _timeout: Optional[int]) -> Dict[str, Any]:
        t0 = time.perf_counter()
        if state["converter"] is None:
            import docling
            from docling.datamodel import vlm_model_specs
            from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import VlmPipelineOptions
            from docling.document_converter import DocumentConverter, PdfFormatOption
            from docling.pipeline.vlm_pipeline import VlmPipeline

            accel = AcceleratorDevice.CUDA if args.device.lower() == "cuda" else AcceleratorDevice.CPU
            preset_map = {
                "ibm-granite/granite-docling-v2-2b": "granite_docling_v2_2b",
                "ibm-granite/granite-docling-v2-500m": "granite_docling_v2_500m",
                "ibm-granite/granite-docling-258m": "granite_docling",
            }
            vlm_opts = None
            try:
                from docling.datamodel.pipeline_options import VlmConvertOptions
                from docling.datamodel.vlm_engine_options import TransformersVlmEngineOptions

                preset_id = preset_map.get(args.model.lower())
                if preset_id and preset_id in VlmConvertOptions.list_preset_ids():
                    eng_opts = TransformersVlmEngineOptions(
                        device=accel,
                        load_in_8bit=False,
                    )
                    vlm_opts = VlmConvertOptions.from_preset(preset_id, engine_options=eng_opts)
            except Exception:
                vlm_opts = None

            if vlm_opts is None:
                preset = getattr(vlm_model_specs, "GRANITEDOCLING_TRANSFORMERS", None)
                if preset is not None and hasattr(preset, "model_copy"):
                    vlm_opts = preset.model_copy(update={"repo_id": args.model})
                elif preset is not None:
                    vlm_opts = preset
                else:
                    raise RuntimeError("Installed docling version lacks Granite-Docling VLM spec")

            pipe_opts = VlmPipelineOptions(
                vlm_options=vlm_opts,
                accelerator_options=AcceleratorOptions(device=accel),
            )
            state["converter"] = DocumentConverter(
                format_options={
                    InputFormat.PDF: PdfFormatOption(
                        pipeline_cls=VlmPipeline,
                        pipeline_options=pipe_opts,
                    )
                }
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
            "backend": f"docling-vlm:{args.model}",
            "metadata": {"model_id": args.model},
        }

    run_worker_or_oneshot(args, convert_one)


if __name__ == "__main__":
    main()
