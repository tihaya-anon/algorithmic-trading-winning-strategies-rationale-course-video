#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path

import typer

from presentation import build_presentation
from recording import PresentationServer, build_presentation_url, wait_for_presentation_finish
from shared import CliError, build_section_target, cli_console, resolve_repository_paths, resolve_section_file


def main() -> None:
    try:
        typer.run(record_command)
    except CliError as exc:
        cli_console.print(f"[bold red]presentation-record failed:[/bold red] {exc}")
        raise SystemExit(1) from exc


def record_command(
    section: Path = typer.Option(
        ...,
        help="Section directory or video-lesson-slides.qmd path relative to the illustration repository.",
    ),
    illustration_dir: Path = typer.Option(Path("../illustration"), help="Illustration repository path."),
    tts_dir: Path = typer.Option(Path("../tts"), help="Adjacent TTS repository path."),
    artifacts_dir: Path = typer.Option(Path("artifacts"), help="Narration artifact directory."),
    host: str = typer.Option("127.0.0.1", help="Bind address for the local presentation server."),
    port: int = typer.Option(8000, min=1, max=65535, help="Port for the local presentation server."),
    node_binary: Path = typer.Option(Path("node"), help="Node executable used to run the Puppeteer script."),
    browser_executable: Path | None = typer.Option(None, help="Browser executable for Puppeteer."),
    puppeteer_module_path: Path | None = typer.Option(None, help="Optional path to a Puppeteer install when require('puppeteer') is not available."),
    headless: bool = typer.Option(False, help="Run browser in headless mode."),
    viewport_width: int = typer.Option(1600, min=1, help="Viewport width."),
    viewport_height: int = typer.Option(900, min=1, help="Viewport height."),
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
    url = build_presentation_url(
        root_dir=repository_paths.repo_root,
        html_path=output_html,
        host=host,
        port=port,
    )
    puppeteer_script = Path(__file__).with_name("puppeteer_wait.js")

    cli_console.print(f"[bold green]record target[/bold green] {url}")
    with PresentationServer(root_dir=repository_paths.repo_root, host=host, port=port):
        wait_for_presentation_finish(
            node_binary=node_binary,
            script_path=puppeteer_script,
            url=url,
            browser_executable=browser_executable,
            puppeteer_module_path=puppeteer_module_path,
            headless=headless,
            viewport_width=viewport_width,
            viewport_height=viewport_height,
        )
    cli_console.print("[bold green]finished[/bold green] presentation playback")


if __name__ == "__main__":
    main()
