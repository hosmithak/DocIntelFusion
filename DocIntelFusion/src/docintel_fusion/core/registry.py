"""Plug-and-play model registry."""

from __future__ import annotations

from typing import Generic, TypeVar

from docintel_fusion.core.exceptions import ModelNotFoundError

T = TypeVar("T")


class ModelRegistry(Generic[T]):
    """Registry mapping model IDs to implementations for a pipeline stage."""

    def __init__(self, stage: str) -> None:
        self.stage = stage
        self._models: dict[str, T] = {}
        self._default: str | None = None

    def register(self, model_id: str, implementation: T, *, default: bool = False) -> None:
        self._models[model_id] = implementation
        if default or self._default is None:
            self._default = model_id

    def get(self, model_id: str | None = None) -> T:
        resolved = model_id or self._default
        if resolved is None or resolved not in self._models:
            raise ModelNotFoundError(self.stage, resolved or "<unset>")
        return self._models[resolved]

    def list_models(self) -> list[str]:
        return sorted(self._models)

    @property
    def default_model(self) -> str | None:
        return self._default
