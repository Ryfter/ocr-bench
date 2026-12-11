"""Engine plugin registry for ocr-bench."""

from typing import Dict

from engines.base import Engine
from engines.deepseek_ocr import DeepSeekOCREngine
from engines.docling import DoclingEngine
from engines.granite_docling import GraniteDoclingEngine
from engines.grobid import GrobidEngine
from engines.marker import MarkerEngine
from engines.mineru import MinerUEngine
from engines.paddleocr import PaddleOCREngine
from engines.pymupdf4llm import PyMuPDF4LLMEngine

ENGINES: Dict[str, Engine] = {
    "pymupdf4llm": PyMuPDF4LLMEngine(),
    "docling": DoclingEngine(),
    "granite-docling": GraniteDoclingEngine(),
    "mineru": MinerUEngine(),
    "marker": MarkerEngine(),
    "paddleocr": PaddleOCREngine(),
    "deepseek-ocr": DeepSeekOCREngine(),
    "grobid": GrobidEngine(),
}
