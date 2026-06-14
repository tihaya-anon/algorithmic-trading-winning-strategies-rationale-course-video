#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import time
from pathlib import Path

import typer

from presentation import build_presentation
from recording import PresentationServer, build_presentation_url, load_manifest_total_duration_ms
from shared import CliError, cli_console, discover_section_targets, log_app, log_error, resolve_repository_paths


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
    section: Path | None = typer.Option(
        None,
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
    section_targets = discover_section_targets(repository_paths, section)
    if not section_targets:
        raise CliError("no video-lesson-slides.qmd files found for the requested section")
    if browser is not None and len(section_targets) != 1:
        raise CliError("--browser requires exactly one section; pass --section when launching a browser")

    served_urls: list[str] = []
    for section_target in section_targets:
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
        served_urls.append(url)
        log_app("presentation-serve", f"serving {url}")
        log_app("presentation-serve", f"runtime {round(total_duration_ms / 1000, 1)}s")
        cli_console.print(f"[bold green]serving[/bold green] {url}")
        cli_console.print(f"[bold green]runtime[/bold green] {round(total_duration_ms / 1000, 1)}s")

    if browser is not None:
        launch_browser(browser=browser, url=served_urls[0])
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
