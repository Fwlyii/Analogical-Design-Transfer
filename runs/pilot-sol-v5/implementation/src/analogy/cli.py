from __future__ import annotations

import json
from pathlib import Path

import typer

from .core import Config, ModelClient, ROOT, read_json
from .library import build_library
from .models import Brief
from .pipeline import experiment, generate_report, run_pipeline

app = typer.Typer(no_args_is_help=True)


@app.command("build-library")
def build(config: Path = ROOT / "config.example.toml", out: Path = ROOT / "library", exemplars: Path = ROOT / "data/exemplars"):
    summary = build_library(Config(config), out, exemplars)
    typer.echo(json.dumps(summary, ensure_ascii=False, indent=2))
    if not summary["structures"]:
        raise typer.Exit(2)


@app.command()
def run(brief_file: Path | None = None, brief: str | None = None, config: Path = ROOT / "config.example.toml",
        out: Path = ROOT / "runs/demo", library: Path = ROOT / "library", method: str = "transfer",
        auto: bool = typer.Option(True, "--auto/--interactive")):
    if (brief_file is None) == (brief is None):
        raise typer.BadParameter("Provide exactly one of --brief or --brief-file")
    if method not in ("direct", "reference", "transfer"):
        raise typer.BadParameter("Unknown method")
    if not auto:
        raise typer.BadParameter("This pilot supports --auto only; inspect the gallery afterwards.")
    settings = Config(config)
    value = read_json(brief_file) if brief_file else ModelClient(settings, out).complete("brief", {"request": brief}, Brief).model_dump()
    summary = run_pipeline(settings, value, library, out, method, resume=True)
    typer.echo(json.dumps(summary, ensure_ascii=False, indent=2))
    raise typer.Exit(0 if summary["cards"] else 3 if summary["status"] == "budget_exceeded" else 2)


@app.command()
def resume(run_dir: Path, library: Path = ROOT / "library", config: Path = ROOT / "config.example.toml"):
    state = read_json(run_dir / "state.json")
    settings = Config(config)
    settings.data = read_json(run_dir / "config.snapshot.json")
    summary = run_pipeline(settings, read_json(run_dir / "s1-brief/brief.json"), library, run_dir,
                           state["method"], state.get("seed", 0), resume=True)
    typer.echo(json.dumps(summary, ensure_ascii=False, indent=2))


@app.command("experiment")
def bench(config: Path = ROOT / "config.example.toml", library: Path = ROOT / "library", out: Path = ROOT / "runs/pilot",
          tasks: int = 2, repeats: int = 1, candidates: int = 3):
    files = sorted((ROOT / "data/briefs").glob("*.json"))[:tasks]
    if tasks < 1 or repeats < 1 or candidates < 1 or not files:
        raise typer.BadParameter("tasks, repeats and candidates must be positive; briefs must exist")
    typer.echo(json.dumps(experiment(Config(config), files, library, out, repeats, candidates), ensure_ascii=False, indent=2))


@app.command()
def report(run_dir: Path):
    typer.echo(json.dumps(generate_report(run_dir), ensure_ascii=False, indent=2))


@app.command()
def doctor(config: Path = ROOT / "config.example.toml"):
    import httpx
    settings = Config(config).section("llm")
    if settings.get("backend") == "session":
        typer.echo(f'Session file bridge configured for {settings["model"]}. A model-capable assistant must process pending requests; this is not an HTTP endpoint.')
        return
    try:
        response = httpx.get(settings["base_url"].rstrip("/") + "/models", timeout=10)
        response.raise_for_status()
    except httpx.HTTPError as error:
        typer.echo(f"Model endpoint unavailable: {type(error).__name__}. Configure an OpenAI-compatible endpoint or start a local llama-server.")
        raise typer.Exit(1)
    typer.echo("Model endpoint reachable. No mock results will be used for experiments.")


if __name__ == "__main__":
    app()
