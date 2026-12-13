"""PaddleOCR PP-StructureV3 engine."""

from engines.base import Engine, RunConfig


class PaddleOCREngine(Engine):
    name = "paddleocr"
    venv_name = "paddleocr"
    runner_script = "paddleocr_runner.py"

    def resolve_device(self, cfg: RunConfig) -> str:
        # PaddlePaddle has no Metal build, so an MPS request runs on CPU.
        return "cpu" if cfg.device == "mps" else cfg.device

    def device_note(self, cfg: RunConfig) -> str:
        if cfg.device == "mps":
            return "PaddlePaddle has no Metal build; ran on CPU (requested mps)."
        return ""
