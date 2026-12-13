"""IBM Granite-Docling VLM pipeline engine (via Docling VlmPipeline).

Default HuggingFace model ID is `ibm-granite/granite-docling-v2-2b` (Granite
Docling V2 2B, DocLang output). Older V1 `ibm-granite/granite-docling-258M`
(DocTags output) is also supported via the `granite-docling-258m` registry ID
or explicit `--granite-model` CLI override.

`--granite-backend auto|mlx|transformers` is resolved by the runner inside the docling venv,
because only that venv knows whether `mlx_vlm` is importable. The runner reports the backend
it used (`docling-vlm-mlx:<repo>` or `docling-vlm:<repo>`), which replaces the planned label.
"""

from pathlib import Path
from typing import Any, Dict, List

from engines.base import DocSpec, Engine, RunConfig


class GraniteDoclingEngine(Engine):
    name = "granite-docling"
    venv_name = "docling"
    runner_script = "granite_docling_runner.py"

    def _resolve_model(self, entry: Dict[str, Any], cfg: RunConfig) -> str:
        return cfg.granite_model or entry.get("hf_model") or "ibm-granite/granite-docling-v2-2b"

    def effective_backend(self, entry: Dict[str, Any], cfg: RunConfig) -> str:
        return f"docling-vlm:{self._resolve_model(entry, cfg)}"

    def build_worker_args(self, entry: Dict[str, Any], cfg: RunConfig) -> List[str]:
        model_id = self._resolve_model(entry, cfg)
        return [
            "--worker",
            "--device", self.resolve_device(cfg),
            "--model", model_id,
            "--backend", cfg.granite_backend,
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
        model_id = self._resolve_model(entry, cfg)
        return [
            "--pdf", str(pdf_path),
            "--out", str(out_md_path),
            "--device", self.resolve_device(cfg),
            "--model", model_id,
            "--backend", cfg.granite_backend,
            "--timeout", str(cfg.timeout_sec),
        ]
