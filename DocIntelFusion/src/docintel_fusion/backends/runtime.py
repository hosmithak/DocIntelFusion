"""Runtime environment helpers for stack routing."""

from __future__ import annotations


def gpu_available() -> bool:
    try:
        import torch

        return bool(torch.cuda.is_available())
    except Exception:
        return False


def mineru_primary_for_scanned(*, effort: str, has_gpu: bool | None = None) -> bool:
    """MinerU hybrid is accurate but very slow on CPU — primary only on GPU."""
    if effort == "fast":
        return False
    gpu = has_gpu if has_gpu is not None else gpu_available()
    return gpu and effort in ("standard", "accurate")
