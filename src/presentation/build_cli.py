#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path

import typer

from shared import CliError, build_section_target, cli_console, log_app, log_error, resolve_repository_paths, resolve_section_file

from . import build_presentation


def main() -> None:
    try:
        typer.run(build_command)
    except CliError as exc:
        log_error("presentation-build", str(exc))
        cli_console.print(f"[bold red]presentation-build failed:[/bold red] {exc}")
        raise SystemExit(1) from exc
    except Exception as exc:
        log_error("presentation-build", repr(exc))
        cli_console.print(f"[bold red]presentation-build crashed:[/bold red] {exc}")
        raise


def build_command(
    section: Path = typer.Option(
        ...,
        help="Section directory or video-lesson-slides.qmd path relative to the illustration repository.",
    ),
    illustration_dir: Path = typer.Option(Path("../illustration"), help="Illustration repository path."),
    tts_dir: Path = typer.Option(Path("../tts"), help="Adjacent TTS repository path."),
    artifacts_dir: Path = typer.Option(Path("artifacts"), help="Narration artifact directory."),
) -> None:
    repository_paths = resolve_repository_paths(
        illustration_dir=illustration_dir,
        tts_dir=tts_dir,
        artifacts_dir=artifacts_dir,
    )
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
    log_app("presentation-build", f"built {output_html}")
    cli_console.print(f"[bold green]built[/bold green] {output_html}")


if __name__ == "__main__":
    main()
