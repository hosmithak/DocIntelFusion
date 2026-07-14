"""Main pipeline orchestrator — all stages wired."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from docintel_fusion.core.config import FusionSettings, default_config_path
from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import OutputFormat, PipelinePlan
from docintel_fusion.export.formatters import MultiFormatExporter
from docintel_fusion.interfaces.base import PipelineStage, StageResult
from docintel_fusion.models.figure.basic import BasicFigureExtractor
from docintel_fusion.models.formula.heuristic import HeuristicFormulaRecognizer
from docintel_fusion.models.layout.pdfplumber_layout import PdfPlumberLayoutDetector
from docintel_fusion.models.loader.universal import UniversalInputLoader
from docintel_fusion.models.ocr.ensemble import EnsembleOCREngine
from docintel_fusion.models.quality_gate.heuristic import HeuristicOCRQualityGate
from docintel_fusion.models.reading_order.column_order import ColumnReadingOrderRecoverer
from docintel_fusion.models.tables.ensemble import EnsembleTablePipeline, TableDetectionStage
from docintel_fusion.models.validation.semantic import SemanticValidator
from docintel_fusion.models.vlm.conditional import ConditionalVLMResolver
from docintel_fusion.router.classifier import HeuristicDocumentClassifier
from docintel_fusion.router.pipeline_router import IntelligentPipelineRouter

StageFactory = Callable[[], PipelineStage]


@dataclass
class FusionPipeline:
    """Orchestrates the full DocIntel Fusion modular pipeline."""

    stages: dict[str, StageFactory] = field(default_factory=dict)
    settings: FusionSettings = field(default_factory=FusionSettings)

    @classmethod
    def default(cls, config_path: str | Path | None = None) -> FusionPipeline:
        path = Path(config_path) if config_path else default_config_path()
        settings = FusionSettings.from_yaml(path) if path.is_file() else FusionSettings()
        pipeline = cls(settings=settings)
        pipeline.register("input_loader", UniversalInputLoader)
        pipeline.register("document_classifier", HeuristicDocumentClassifier)
        pipeline.register("pipeline_router", IntelligentPipelineRouter)
        pipeline.register("layout_detection", PdfPlumberLayoutDetector)
        pipeline.register("reading_order", ColumnReadingOrderRecoverer)
        pipeline.register("ocr", EnsembleOCREngine)
        pipeline.register("ocr_quality_gate", HeuristicOCRQualityGate)
        pipeline.register("table_detection", TableDetectionStage)
        pipeline.register("table_structure", EnsembleTablePipeline)
        pipeline.register("formula_recognition", HeuristicFormulaRecognizer)
        pipeline.register("figure_extraction", BasicFigureExtractor)
        pipeline.register("vlm_fallback", ConditionalVLMResolver)
        pipeline.register("semantic_validation", SemanticValidator)
        pipeline.register("output_export", MultiFormatExporter)
        return pipeline

    def register(self, stage_id: str, factory: StageFactory) -> None:
        self.stages[stage_id] = factory

    def plan(self, source_path: str) -> PipelinePlan:
        loader = UniversalInputLoader()
        classifier = HeuristicDocumentClassifier()
        router = IntelligentPipelineRouter()
        doc_input = loader.load(source_path)
        context = PipelineContext(input=doc_input)
        loader.process(context)
        classifier.process(context)
        return router.build_plan(context)

    def run(
        self,
        source_path: str,
        *,
        output_dir: str | Path = "output",
        formats: list[OutputFormat] | None = None,
        stop_after: str | None = None,
        use_stack: bool | None = None,
    ) -> PipelineContext:
        if use_stack is None:
            use_stack = self.settings.pipeline.use_real_stacks
        if use_stack:
            from docintel_fusion.backends.fusion_stack import FusionStackOrchestrator

            return FusionStackOrchestrator().run(
                source_path,
                output_dir=output_dir,
                formats=formats,
            )

        loader = UniversalInputLoader()
        doc_input = loader.load(source_path)
        context = PipelineContext(input=doc_input)
        loader.process(context)

        classifier = HeuristicDocumentClassifier()
        classifier.process(context)

        router = IntelligentPipelineRouter()
        plan = router.build_plan(context)
        context.plan = plan
        context.route = plan.route
        context.artifacts["output_dir"] = str(output_dir)
        context.artifacts["export_formats"] = formats

        for stage_id in plan.route.enabled_stages:
            factory = self.stages.get(stage_id)
            if factory is None:
                context.artifacts.setdefault("skipped", []).append(stage_id)
                continue
            stage = factory()
            result: StageResult = stage.process(context)
            if not result.success:
                raise RuntimeError(f"Stage {stage_id} failed: {result.message}")
            if stop_after == stage_id:
                break

        return context

    def convert(self, source_path: str, output_dir: str | Path = "output") -> list[str]:
        formats = [
            OutputFormat.MARKDOWN,
            OutputFormat.JSON,
            OutputFormat.HTML,
            OutputFormat.DOCUMENT_GRAPH,
        ]
        if self.settings.pipeline.export.formats:
            formats = [OutputFormat(f) for f in self.settings.pipeline.export.formats]
        context = self.run(source_path, output_dir=output_dir, formats=formats)
        return list(context.artifacts.get("export_paths", []))
