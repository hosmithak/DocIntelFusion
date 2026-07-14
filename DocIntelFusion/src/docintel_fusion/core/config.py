"""Configuration loading for DocIntel Fusion."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings


class OCRConfig(BaseModel):
    primary: str = "native-text"
    fallback: str = "rapidocr"
    ensemble: bool = True
    confidence_threshold: float = 0.75


class TableConfig(BaseModel):
    ensemble: bool = True
    confidence_merge: str = "weighted_vote"


class VLMConfig(BaseModel):
    primary: str = "heuristic-resolver-v1"
    invoke_when_ocr_below: float = 0.65
    invoke_when_table_below: float = 0.70


class ExportConfig(BaseModel):
    formats: list[str] = Field(default_factory=lambda: ["markdown", "json", "html"])
    include_bbox: bool = True
    include_confidence: bool = True
    include_provenance: bool = True


class PipelineConfig(BaseModel):
    use_real_stacks: bool = False
    stack_effort: str = "standard"
    ocr: OCRConfig = Field(default_factory=OCRConfig)
    table_pipeline: TableConfig = Field(default_factory=TableConfig)
    vlm_fallback: VLMConfig = Field(default_factory=VLMConfig)
    export: ExportConfig = Field(default_factory=ExportConfig)


class FusionSettings(BaseSettings):
    pipeline: PipelineConfig = Field(default_factory=PipelineConfig)
    device: str = "auto"
    log_level: str = "INFO"

    @classmethod
    def from_yaml(cls, path: str | Path) -> FusionSettings:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        pipeline_raw: dict[str, Any] = data.get("pipeline", {})
        return cls(
            pipeline=PipelineConfig(
                use_real_stacks=pipeline_raw.get("use_real_stacks", False),
                stack_effort=pipeline_raw.get("stack_effort", "standard"),
                ocr=OCRConfig(**pipeline_raw.get("ocr", {})),
                table_pipeline=TableConfig(**pipeline_raw.get("table_pipeline", {})),
                vlm_fallback=VLMConfig(
                    primary=pipeline_raw.get("vlm_fallback", {}).get("primary", "heuristic-resolver-v1"),
                    invoke_when_ocr_below=pipeline_raw.get("vlm_fallback", {})
                    .get("invoke_when", {})
                    .get("ocr_confidence_below", 0.65),
                    invoke_when_table_below=pipeline_raw.get("vlm_fallback", {})
                    .get("invoke_when", {})
                    .get("table_confidence_below", 0.70),
                ),
                export=ExportConfig(**pipeline_raw.get("export", {})),
            ),
            device=data.get("performance", {}).get("device", "auto"),
            log_level=data.get("enterprise", {}).get("log_level", "INFO"),
        )


def default_config_path() -> Path:
    return Path(__file__).resolve().parents[3] / "configs" / "default.yaml"
