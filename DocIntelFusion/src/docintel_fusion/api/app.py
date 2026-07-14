"""FastAPI REST service for DocIntel Fusion."""

from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from docintel_fusion.api.feature_matrix import build_feature_verification
from docintel_fusion.api.serializers import serialize_context
from docintel_fusion.backends.fusion_stack import FusionStackOrchestrator
from docintel_fusion.core.config import FusionSettings, default_config_path
from docintel_fusion.core.types import OutputFormat
from docintel_fusion.pipelines.main_pipeline import FusionPipeline
from docintel_fusion.verification.reference_audit import build_verification_report

_settings = FusionSettings.from_yaml(default_config_path())
_pipeline = FusionPipeline.default()
_stack = FusionStackOrchestrator(effort=_settings.pipeline.stack_effort)
_FRONTEND_DIR = Path(__file__).resolve().parents[3] / "frontend"


def create_app() -> FastAPI:
    app = FastAPI(
        title="DocIntel Fusion API",
        description="Modular enterprise Document Intelligence platform",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "docintel-fusion", "pipeline": "real-stack-v1"}

    @app.get("/api/stack/status")
    def stack_status() -> JSONResponse:
        return JSONResponse({"frameworks": _stack.status(), "mode": "in_process_imports"})

    @app.get("/api/verify")
    def verify_references() -> JSONResponse:
        return JSONResponse(build_verification_report())

    @app.get("/api/features")
    def list_features() -> JSONResponse:
        return JSONResponse({"features": build_feature_verification()})

    @app.get("/api/stages")
    def list_stages() -> dict[str, list[str]]:
        from docintel_fusion.router.pipeline_router import ALL_STAGES
        return {"stages": ALL_STAGES}

    @app.post("/api/plan")
    async def plan_document(file: UploadFile = File(...)) -> JSONResponse:
        suffix = Path(file.filename or "doc.pdf").suffix
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(await file.read())
            tmp_path = tmp.name
        try:
            plan = _pipeline.plan(tmp_path)
            return JSONResponse({
                "filename": file.filename,
                "plan": plan.model_dump(),
                "feature_verification": build_feature_verification(),
            })
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    @app.post("/api/convert")
    async def convert_document(
        file: UploadFile = File(...),
        stack: bool = Query(True, description="Use real DL stacks from reference frameworks (default)"),
        heuristic: bool = Query(False, description="Use lightweight heuristic pipeline instead of DL stacks"),
    ) -> JSONResponse:
        suffix = Path(file.filename or "doc.pdf").suffix or ".pdf"
        use_stack = stack and not heuristic
        with tempfile.TemporaryDirectory() as tmpdir:
            input_path = Path(tmpdir) / f"input{suffix}"
            input_path.write_bytes(await file.read())
            try:
                if use_stack:
                    context = _stack.run(
                        str(input_path),
                        output_dir=tmpdir,
                        formats=None,
                    )
                else:
                    context = _pipeline.run(
                        str(input_path),
                        output_dir=tmpdir,
                        formats=[
                            OutputFormat.JSON,
                            OutputFormat.MARKDOWN,
                            OutputFormat.HTML,
                            OutputFormat.DOCUMENT_GRAPH,
                            OutputFormat.CSV,
                        ],
                        use_stack=False,
                    )
            except Exception as exc:
                raise HTTPException(status_code=500, detail=str(exc)) from exc
            payload = serialize_context(context, filename=file.filename)
            payload["stack_mode"] = use_stack
            payload["pipeline_mode"] = "real_dl_stacks" if use_stack else "heuristic"
            return JSONResponse(payload)

    # Legacy endpoints
    @app.get("/stages")
    def legacy_stages() -> dict[str, list[str]]:
        from docintel_fusion.router.pipeline_router import ALL_STAGES
        return {"stages": ALL_STAGES}

    @app.post("/plan")
    async def legacy_plan(file: UploadFile = File(...)) -> JSONResponse:
        return await plan_document(file)

    @app.post("/convert")
    async def legacy_convert(
        file: UploadFile = File(...),
        stack: bool = Query(True),
    ) -> JSONResponse:
        return await convert_document(file, stack=stack)

    if _FRONTEND_DIR.is_dir():
        app.mount("/assets", StaticFiles(directory=_FRONTEND_DIR), name="assets")

        @app.get("/")
        def index() -> FileResponse:
            return FileResponse(_FRONTEND_DIR / "index.html")

    return app
