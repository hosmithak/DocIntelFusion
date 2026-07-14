"""Base protocol for all pipeline stages."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from docintel_fusion.core.context import PipelineContext


@dataclass
class StageResult:
    """Standard return type for pipeline stages."""

    success: bool = True
    message: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class PipelineStage(Protocol):
    """Every pipeline module implements this contract."""

    stage_id: str
    model_id: str

    def process(self, context: PipelineContext) -> StageResult:
        """Run the stage, mutating context in place."""
        ...

    def supported_formats(self) -> list[str]:
        """File formats this stage can handle."""
        ...
