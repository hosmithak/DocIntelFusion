"""Swappable pipeline stage contracts."""

from docintel_fusion.interfaces.base import PipelineStage, StageResult
from docintel_fusion.interfaces.classifier import DocumentClassifier
from docintel_fusion.interfaces.export import OutputExporter
from docintel_fusion.interfaces.figure import FigureExtractor
from docintel_fusion.interfaces.formula import FormulaRecognizer
from docintel_fusion.interfaces.layout import LayoutDetector
from docintel_fusion.interfaces.loader import InputLoader
from docintel_fusion.interfaces.ocr import OCREngine
from docintel_fusion.interfaces.quality_gate import OCRQualityGate
from docintel_fusion.interfaces.reading_order import ReadingOrderRecoverer
from docintel_fusion.interfaces.router import PipelineRouter
from docintel_fusion.interfaces.table import TablePipeline
from docintel_fusion.interfaces.validation import SemanticValidator
from docintel_fusion.interfaces.vlm import VLMResolver

__all__ = [
    "DocumentClassifier",
    "FigureExtractor",
    "FormulaRecognizer",
    "InputLoader",
    "LayoutDetector",
    "OCREngine",
    "OCRQualityGate",
    "OutputExporter",
    "PipelineRouter",
    "PipelineStage",
    "ReadingOrderRecoverer",
    "SemanticValidator",
    "StageResult",
    "TablePipeline",
    "VLMResolver",
]
