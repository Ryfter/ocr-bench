"""PaddleOCR PP-StructureV3 engine."""

from engines.base import Engine


class PaddleOCREngine(Engine):
    name = "paddleocr"
    venv_name = "paddleocr"
    runner_script = "paddleocr_runner.py"
