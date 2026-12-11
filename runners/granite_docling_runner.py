#!/usr/bin/env python3
"""Standalone Granite-Docling VLM pipeline runner (via Docling VlmPipeline).

Naming truth:
- `ibm-granite/granite-docling-v2-2b` is IBM's Granite Docling V2 2B model (DocLang output).
- `ibm-granite/granite-docling-v2-500m` is the compact V2 500M variant.
- `ibm-granite/granite-docling-258M` is the earlier V1 258M model (DocTags output) bundled
  as Docling's default `GRANITEDOCLING_TRANSFORMERS` preset in older Docling releases.

Backends (`--backend`):
- `transformers`: Docling's Transformers VLM engine on cuda, mps, or cpu.
- `mlx`: Docling's MLX inference framework on Apple Silicon, using the `-mlx` build of the
  same model (e.g. `ibm-granite/granite-docling-v2-2b-mlx`). Needs `mlx-vlm` in this venv.
- `auto` (default): `mlx` on macOS arm64 when `mlx_vlm` is importable here, else `transformers`.
"""
import argparse
import platform
import sys
import time
from importlib.util import find_spec
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runners._common import configure_utf8, run_worker_or_oneshot, torch_device_name, write_markdown

PAGE_BREAK_TOKEN = "<!-- ocr-bench-page-break -->"

_MLX_REPOS = {
    "ibm-granite/granite-docling-v2-2b": "ibm-granite/granite-docling-v2-2b-mlx",
    "ibm-granite/granite-docling-258m": "ibm-granite/granite-docling-258M-mlx",
}


def select_granite_backend(requested: str, sys_platform: str, machine: str, mlx_importable: bool) -> str:
    """Resolve auto|mlx|transformers to the backend this venv can actually run."""
    mlx_ok = sys_platform == "darwin" and machine == "arm64" and mlx_importable
    if requested == "transformers":
        return "transformers"
    if requested == "mlx":
        if not mlx_ok:
            raise ValueError("--backend mlx needs macOS on Apple Silicon with mlx_vlm installed in the docling venv")
        return "mlx"
    return "mlx" if mlx_ok else "transformers"


def mlx_repo_for(model: str) -> str:
    """The MLX build of a Granite-Docling model id. Unknown ids pass through unchanged."""
    if model.lower().endswith("-mlx"):
        return model
    return _MLX_REPOS.get(model.lower(), model)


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


def _transformers_vlm_options(model: str, device: str) -> Any:
    from docling.datamodel import vlm_model_specs
    from docling.datamodel.accelerator_options import AcceleratorDevice

    accel = AcceleratorDevice(device)
    preset_map = {
        "ibm-granite/granite-docling-v2-2b": "granite_docling_v2_2b",
        "ibm-granite/granite-docling-v2-500m": "granite_docling_v2_500m",
        "ibm-granite/granite-docling-258m": "granite_docling",
    }
    try:
        from docling.datamodel.pipeline_options import VlmConvertOptions
        from docling.datamodel.vlm_engine_options import TransformersVlmEngineOptions

        preset_id = preset_map.get(model.lower())
        if preset_id and preset_id in VlmConvertOptions.list_preset_ids():
            eng_opts = TransformersVlmEngineOptions(device=accel, load_in_8bit=False)
            return VlmConvertOptions.from_preset(preset_id, engine_options=eng_opts)
    except Exception:
        pass

    preset = getattr(vlm_model_specs, "GRANITEDOCLING_TRANSFORMERS", None)
    if preset is not None and hasattr(preset, "model_copy"):
        return preset.model_copy(update={"repo_id": model})
    if preset is not None:
        return preset
    raise RuntimeError("Installed docling version lacks Granite-Docling VLM spec")


def _mlx_vlm_options(repo_id: str) -> Any:
    if "258m" in repo_id.lower():
        # V1 emits DocTags; Docling ships a ready MLX preset for it.
        from docling.datamodel import vlm_model_specs

        preset = getattr(vlm_model_specs, "GRANITEDOCLING_MLX", None)
        if preset is None:
            raise RuntimeError("Installed docling version lacks the GRANITEDOCLING_MLX preset")
        return preset.model_copy(update={"repo_id": repo_id})

    # V2 emits DocLang. Same settings as the transformers preset, on the MLX framework.
    from docling.datamodel.pipeline_options_vlm_model import (
        InferenceFramework,
        InlineVlmOptions,
        ResponseFormat,
        TransformersModelType,
    )
    from docling.datamodel.vlm_prompts import DOCLANG_PAGE_PROMPT

    return InlineVlmOptions(
        repo_id=repo_id,
        trust_remote_code=False,
        load_in_8bit=False,
        inference_framework=InferenceFramework.MLX,
        transformers_model_type=TransformersModelType.AUTOMODEL_IMAGETEXTTOTEXT,
        response_format=ResponseFormat.DOCLANG,
        prompt=DOCLANG_PAGE_PROMPT,
        temperature=0.0,
        max_new_tokens=8192,
        stop_strings=["</doclang>", "<|end_of_text|>"],
        torch_dtype="bfloat16",
        extra_generation_config={"skip_special_tokens": False},
    )


def main() -> None:
    configure_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--model", default="ibm-granite/granite-docling-v2-2b")
    ap.add_argument("--backend", default="auto", choices=["auto", "mlx", "transformers"])
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--timeout", type=int, default=None)
    args = ap.parse_args()

    backend = select_granite_backend(
        args.backend, sys.platform, platform.machine(), mlx_importable=find_spec("mlx_vlm") is not None
    )
    if backend == "mlx":
        model_id = mlx_repo_for(args.model)
        device = "mps"  # MLX always runs on the Apple GPU
        backend_label = f"docling-vlm-mlx:{model_id}"
    else:
        model_id = args.model
        device = torch_device_name(args.device)
        backend_label = f"docling-vlm:{model_id}"

    state: Dict[str, Any] = {"converter": None, "version": ""}

    def convert_one(pdf_path: str, out_path: str, _timeout: Optional[int]) -> Dict[str, Any]:
        t0 = time.perf_counter()
        if state["converter"] is None:
            import docling
            from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import VlmPipelineOptions
            from docling.document_converter import DocumentConverter, PdfFormatOption
            from docling.pipeline.vlm_pipeline import VlmPipeline

            if backend == "mlx":
                vlm_opts = _mlx_vlm_options(model_id)
            else:
                vlm_opts = _transformers_vlm_options(model_id, device)
            pipe_opts = VlmPipelineOptions(
                vlm_options=vlm_opts,
                accelerator_options=AcceleratorOptions(device=AcceleratorDevice(device)),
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
            "backend": backend_label,
            "device": device,
            "metadata": {"model_id": model_id, "granite_backend": backend, "granite_backend_requested": args.backend},
        }

    run_worker_or_oneshot(args, convert_one)


if __name__ == "__main__":
    main()
