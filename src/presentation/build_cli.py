#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path

import typer

from shared import CliError, cli_console, discover_section_targets, log_app, log_error, resolve_repository_paths

from . import build_presentation, build_presentation_pdf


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
    section: Path | None = typer.Option(
        None,
        help="Section directory or video-lesson-slides.qmd path relative to the illustration repository.",
    ),
    illustration_dir: Path = typer.Option(Path("../illustration"), help="Illustration repository path."),
    tts_dir: Path = typer.Option(Path("../tts"), help="Adjacent TTS repository path."),
    artifacts_dir: Path = typer.Option(Path("artifacts"), help="Narration artifact directory."),
    export_pdf: bool = typer.Option(False, "--pdf", help="Also export a PDF via Puppeteer print mode."),
    node_binary: Path = typer.Option(Path("node"), help="Node executable used for PDF export."),
    browser_executable: Path | None = typer.Option(None, help="Browser executable for PDF export."),
    puppeteer_module_path: Path | None = typer.Option(None, help="Optional Puppeteer module path for PDF export."),
    headless: bool = typer.Option(True, help="Run browser in headless mode for PDF export."),
    viewport_width: int = typer.Option(1600, min=1, help="Viewport width for PDF export."),
    viewport_height: int = typer.Option(900, min=1, help="Viewport height for PDF export."),
) -> None:
    repository_paths = resolve_repository_paths(
        illustration_dir=illustration_dir,
        tts_dir=tts_dir,
        artifacts_dir=artifacts_dir,
    )
    section_targets = discover_section_targets(repository_paths, section)
    if not section_targets:
        raise CliError("no video-lesson-slides.qmd files found for the requested section")

    for section_target in section_targets:
        output_html = build_presentation(
            section_target=section_target,
            repository_paths=repository_paths,
        )
        log_app("presentation-build", f"built {output_html}")
        cli_console.print(f"[bold green]built[/bold green] {output_html}")
        if export_pdf:
            output_pdf = build_presentation_pdf(
                section_target=section_target,
                repository_paths=repository_paths,
                node_binary=node_binary,
                browser_executable=browser_executable,
                puppeteer_module_path=puppeteer_module_path,
                headless=headless,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
            )
            log_app("presentation-build", f"built {output_pdf}")
            cli_console.print(f"[bold green]built[/bold green] {output_pdf}")


if __name__ == "__main__":
    main()
