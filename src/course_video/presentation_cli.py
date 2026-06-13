#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console

from .cli import (
    CliError,
    build_section_target,
    resolve_path,
    resolve_section_file,
    validate_repository_paths,
)
from .models import RepositoryPaths
from .presentation import build_presentation

console = Console(stderr=True)


def main() -> None:
    try:
        typer.run(build_slide_presentation)
    except CliError as exc:
        console.print(f"[bold red]build-slide-presentation failed:[/bold red] {exc}")
        raise SystemExit(1) from exc


def build_slide_presentation(
    section: Path = typer.Option(
        ...,
        help="Section directory or video-lesson-slides.qmd path relative to the illustration repository.",
    ),
    illustration_dir: Path = typer.Option(
        Path("../illustration"),
        help="Illustration repository path.",
    ),
    tts_dir: Path = typer.Option(
        Path("../tts"),
        help="Adjacent TTS repository path.",
    ),
    artifacts_dir: Path = typer.Option(
        Path("artifacts"),
        help="Narration artifact directory.",
    ),
) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    repository_paths = RepositoryPaths(
        repo_root=repo_root,
        illustration_dir=resolve_path(repo_root, illustration_dir),
        tts_dir=resolve_path(repo_root, tts_dir),
        artifacts_dir=resolve_path(repo_root, artifacts_dir),
    )
    validate_repository_paths(repository_paths)

    source_file = resolve_section_file(repository_paths.illustration_dir, section)
    if not source_file.is_file():
        raise CliError(f"section file not found: {source_file}")

    section_target = build_section_target(
        repository_paths.illustration_dir,
        repository_paths.artifacts_dir,
        source_file,
    )
    output_html = build_presentation(
        section_target=section_target,
        repository_paths=repository_paths,
    )
    console.print(f"[bold green]built[/bold green] {output_html}")


if __name__ == "__main__":
    main()
