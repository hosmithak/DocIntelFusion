"""CLI entry point."""

from __future__ import annotations

import json
from pathlib import Path

import click

from docintel_fusion import __version__
from docintel_fusion.core.logging import configure_logging
from docintel_fusion.backends.fusion_stack import FusionStackOrchestrator
from docintel_fusion.core.config import FusionSettings, default_config_path
from docintel_fusion.core.types import OutputFormat
from docintel_fusion.pipelines.main_pipeline import FusionPipeline


def _stack_orchestrator(config: str | None) -> FusionStackOrchestrator:
    cfg_path = Path(config) if config else default_config_path()
    effort = "standard"
    if cfg_path.is_file():
        effort = FusionSettings.from_yaml(cfg_path).pipeline.stack_effort
    return FusionStackOrchestrator(effort=effort)


@click.group()
@click.version_option(__version__, prog_name="docintel")
@click.option("--log-level", default="INFO", show_default=True)
def cli(log_level: str) -> None:
    """DocIntel Fusion — modular Document Intelligence platform."""
    configure_logging(log_level)


@cli.command("plan")
@click.argument("source_path", type=click.Path(exists=True, dir_okay=False))
@click.option("--json-output", is_flag=True, help="Print plan as JSON.")
def plan_cmd(source_path: str, json_output: bool) -> None:
    """Show pipeline execution plan for a document."""
    pipeline = FusionPipeline.default()
    plan = pipeline.plan(source_path)
    if json_output:
        click.echo(plan.model_dump_json(indent=2))
        return
    click.echo(f"Document: {plan.input.source_path}")
    click.echo(f"Type:     {plan.classification.document_type.value}")
    click.echo(f"Mode:     {plan.route.mode.value}")
    click.echo(f"Reason:   {plan.route.reason}")
    for stage in plan.route.enabled_stages:
        click.echo(f"  - {stage}")


@cli.command("stack-status")
def stack_status_cmd() -> None:
    """Show installed DL stack packages in this environment."""
    stack = FusionStackOrchestrator()
    status = stack.status()
    click.echo("In-process DL stacks (pip install docintel-fusion[stacks]):")
    for name, ok in status.items():
        if name in ("docling", "marker", "mineru", "paddleocr", "surya"):
            click.echo(f"  {name}: {'installed' if ok else 'NOT INSTALLED'}")


@cli.command("convert")
@click.argument("source_path", type=click.Path(exists=True, dir_okay=False))
@click.option("--output", "-o", default="output", show_default=True, help="Output directory.")
@click.option("--format", "-f", "formats", multiple=True, type=click.Choice(["markdown", "json", "html", "csv", "document_graph"]))
@click.option("--config", type=click.Path(exists=True, dir_okay=False), default=None)
@click.option("--stack/--heuristic", default=True, help="Real DL stacks (default) or lightweight heuristic pipeline.")
def convert_cmd(source_path: str, output: str, formats: tuple[str, ...], config: str | None, stack: bool) -> None:
    """Convert a document through DocIntel Fusion."""
    fmt_list = [OutputFormat(f) for f in formats] if formats else None
    if stack:
        context = _stack_orchestrator(config).run(source_path, output_dir=output, formats=fmt_list)
        click.echo("Mode: real DL stacks (Docling/Marker/MinerU/PaddleOCR/Surya)")
    else:
        pipeline = FusionPipeline.default(config)
        context = pipeline.run(source_path, output_dir=output, formats=fmt_list, use_stack=False)
        click.echo(f"Mode: heuristic ({context.route.mode.value if context.route else 'default'})")
    paths = context.artifacts.get("export_paths", [])
    click.echo(f"Converted: {source_path}")
    for path in paths:
        click.echo(f"  -> {path}")
    if context.validations:
        passed = sum(1 for v in context.validations if v.passed)
        click.echo(f"Validations: {passed}/{len(context.validations)} passed")


@cli.command("run")
@click.argument("source_path", type=click.Path(exists=True, dir_okay=False))
@click.option("--output", "-o", default="output")
@click.option("--stop-after", default=None)
def run_cmd(source_path: str, output: str, stop_after: str | None) -> None:
    """Execute pipeline stages."""
    pipeline = FusionPipeline.default()
    context = pipeline.run(source_path, output_dir=output, stop_after=stop_after)
    click.echo(json.dumps({
        "mode": context.route.mode.value if context.route else None,
        "blocks": len(context.blocks),
        "tables": len(context.tables),
        "validations": len(context.validations),
        "exports": context.artifacts.get("export_paths", []),
    }, indent=2))


@cli.command("stages")
def stages_cmd() -> None:
    """List canonical pipeline stages."""
    from docintel_fusion.router.pipeline_router import ALL_STAGES
    for stage in ALL_STAGES:
        click.echo(stage)


@cli.command("serve")
@click.option("--host", default="0.0.0.0")
@click.option("--port", default=8080)
def serve_cmd(host: str, port: int) -> None:
    """Start FastAPI server."""
    try:
        import uvicorn
        from docintel_fusion.api.app import create_app
    except ImportError as exc:
        raise click.ClickException("Install api extras: pip install docintel-fusion[api]") from exc
    uvicorn.run(create_app(), host=host, port=port)


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
