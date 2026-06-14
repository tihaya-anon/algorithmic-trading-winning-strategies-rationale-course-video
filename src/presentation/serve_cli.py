#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import time
from pathlib import Path

import typer

from presentation import build_presentation
from recording import PresentationServer, build_presentation_url, load_manifest_total_duration_ms
from shared import CliError, build_section_target, cli_console, log_app, log_error, resolve_repository_paths, resolve_section_file


def main() -> None:
    try:
        typer.run(serve_command)
    except CliError as exc:
        log_error("presentation-serve", str(exc))
        cli_console.print(f"[bold red]presentation-serve failed:[/bold red] {exc}")
        raise SystemExit(1) from exc
    except Exception as exc:
        log_error("presentation-serve", repr(exc))
        cli_console.print(f"[bold red]presentation-serve crashed:[/bold red] {exc}")
        raise


def serve_command(
    section: Path = typer.Option(
        ...,
        help="Section directory or video-lesson-slides.qmd path relative to the illustration repository.",
    ),
    illustration_dir: Path = typer.Option(Path("../illustration"), help="Illustration repository path."),
    tts_dir: Path = typer.Option(Path("../tts"), help="Adjacent TTS repository path."),
    artifacts_dir: Path = typer.Option(Path("artifacts"), help="Narration artifact directory."),
    host: str = typer.Option("127.0.0.1", help="Bind address for the local presentation server."),
    port: int = typer.Option(8000, min=1, max=65535, help="Port for the local presentation server."),
    browser: Path | None = typer.Option(None, help="Optional browser executable to launch against the local presentation URL."),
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
    manifest_path = section_target.output_dir / "manifest.json"
    total_duration_ms = load_manifest_total_duration_ms(manifest_path)
    url = build_presentation_url(
        root_dir=repository_paths.repo_root,
        html_path=output_html,
        host=host,
        port=port,
    )

    launch_browser(browser=browser, url=url)
    log_app("presentation-serve", f"serving {url}")
    log_app("presentation-serve", f"runtime {round(total_duration_ms / 1000, 1)}s")
    cli_console.print(f"[bold green]serving[/bold green] {url}")
    cli_console.print(f"[bold green]runtime[/bold green] {round(total_duration_ms / 1000, 1)}s")
    cli_console.print("[bold yellow]stop[/bold yellow] Ctrl-C")

    with PresentationServer(root_dir=repository_paths.repo_root, host=host, port=port):
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass


def launch_browser(*, browser: Path | None, url: str) -> None:
    if browser is None:
        return
    if not browser.is_file():
        raise CliError(f"browser executable not found: {browser}")
    subprocess.Popen(
        [
            str(browser),
            "--autoplay-policy=no-user-gesture-required",
            "--start-fullscreen",
            url,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


if __name__ == "__main__":
    main()
