"""DeepSeek-OCR engine via local Ollama (`deepseek-ocr:latest`)."""

import json
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from engines.base import DocSpec, Engine, RunConfig, find_venv_python


class DeepSeekOCREngine(Engine):
    name = "deepseek-ocr"
    venv_name = "core"
    runner_script = "deepseek_ocr_runner.py"
    tracks_ollama_server = True

    def _resolve_model(self, entry: Dict[str, Any], cfg: RunConfig) -> str:
        return cfg.deepseek_model or entry.get("ollama_model") or "deepseek-ocr:latest"

    def effective_backend(self, entry: Dict[str, Any], cfg: RunConfig) -> str:
        return f"ollama:{self._resolve_model(entry, cfg)}"

    def device_label(self, cfg: RunConfig) -> str:
        # The Ollama server picks its own accelerator; --device does not reach it.
        return "ollama-managed"

    def resolve_python(self, cfg: RunConfig) -> Optional[Path]:
        found = find_venv_python(cfg.venvs_dir, self.venv_name)
        if found:
            return found
        # Fallback to current interpreter (needs only pymupdf + pillow + stdlib)
        return Path(sys.executable)

    def is_available(self, cfg: RunConfig) -> Tuple[bool, str]:
        ok, info = super().is_available(cfg)
        if not ok:
            return (False, info)
        model_name = cfg.deepseek_model or "deepseek-ocr:latest"
        try:
            url = cfg.ollama_url.rstrip("/") + "/api/tags"
            with urllib.request.urlopen(url, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            models = [m.get("name", "") for m in data.get("models", [])]
            if model_name in models or (
                not cfg.deepseek_model and any(m.startswith("deepseek-ocr") for m in models)
            ):
                return (True, f"ollama:{model_name}")
            return (False, f"model '{model_name}' not found in local Ollama ({cfg.ollama_url})")
        except Exception as e:
            return (False, f"local Ollama unreachable at {cfg.ollama_url}: {e}")

    def build_worker_args(self, entry: Dict[str, Any], cfg: RunConfig) -> List[str]:
        model_id = self._resolve_model(entry, cfg)
        return [
            "--worker",
            "--device", cfg.device,
            "--ollama-url", cfg.ollama_url,
            "--model", model_id,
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
            "--device", cfg.device,
            "--ollama-url", cfg.ollama_url,
            "--model", model_id,
            "--timeout", str(cfg.timeout_sec),
        ]
