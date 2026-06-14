#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path

import typer
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskID, TextColumn, TimeElapsedColumn

from shared import (
    BuildOptions,
    CliError,
    DEFAULT_FORMAT,
    DEFAULT_MODEL,
    DEFAULT_PADDING_MS,
    DEFAULT_VOICE,
    RepositoryPaths,
    SectionTarget,
    SlideNotes,
    build_section_target,
    cli_console,
    discover_section_targets,
    resolve_repository_paths,
    validate_build_options,
)

from . import build_narration, check_narration_outputs


def main() -> None:
    try:
        typer.run(build_command)
    except CliError as exc:
        cli_console.print(f"[bold red]narration-build failed:[/bold red] {exc}")
        raise SystemExit(1) from exc


def build_command(
    section: Path | None = typer.Option(
        None,
        help="Section directory or video-lesson-slides.qmd path relative to the illustration repository.",
    ),
    check: bool = typer.Option(
        False,
        "--check",
        help="Validate extracted notes, audio files, and rendered slide outputs without calling TTS.",
    ),
    rebuild: bool = typer.Option(
        False,
        "--rebuild",
        help="Force regeneration even when matching audio and manifest entries already exist.",
    ),
    illustration_dir: Path = typer.Option(Path("../illustration"), help="Illustration repository path."),
    tts_dir: Path = typer.Option(Path("../tts"), help="Adjacent TTS repository path."),
    artifacts_dir: Path = typer.Option(Path("artifacts"), help="Output directory for generated narration artifacts."),
    voice: str = typer.Option(DEFAULT_VOICE, help="TTS voice name."),
    model: str = typer.Option(DEFAULT_MODEL, help="TTS model identifier."),
    audio_format: str = typer.Option(DEFAULT_FORMAT, "--format", help="Audio format to generate.", case_sensitive=False),
    engine: str = typer.Option("auto", help="TTS engine forwarded to the adjacent TTS repository."),
    padding_ms: int = typer.Option(DEFAULT_PADDING_MS, min=0, help="Reveal auto-slide padding added after narration in milliseconds."),
) -> None:
    options = BuildOptions(
        section=section,
        check=check,
        rebuild=rebuild,
        voice=voice,
        model=model,
        audio_format=audio_format.lower(),
        engine=engine,
        padding_ms=padding_ms,
    )
    repository_paths = resolve_repository_paths(
        illustration_dir=illustration_dir,
        tts_dir=tts_dir,
        artifacts_dir=artifacts_dir,
    )
    validate_build_options(options)
    failures = run_pipeline(repository_paths=repository_paths, options=options)
    if failures:
        raise typer.Exit(code=1)


def run_pipeline(*, repository_paths: RepositoryPaths, options: BuildOptions) -> int:
    section_targets = discover_section_targets(repository_paths, options.section)
    if not section_targets:
        raise CliError("no video-lesson-slides.qmd files found for the requested section")

    failures = 0
    with create_progress() as progress:
        task_id = progress.add_task("sections", total=len(section_targets), current_section="waiting", current_slide="")
        for section_target in section_targets:
            section_label = str(section_target.source_file.relative_to(repository_paths.illustration_dir))
            progress.update(task_id, current_section=section_label, current_slide="preparing")
            try:
                process_section(
                    section_target=section_target,
                    repository_paths=repository_paths,
                    options=options,
                    progress=progress,
                    task_id=task_id,
                )
            except Exception as exc:
                failures += 1
                rel = section_target.source_file.relative_to(repository_paths.illustration_dir)
                cli_console.print(f"[bold red]failed[/bold red] {rel}: {exc}")
            finally:
                progress.advance(task_id)

    if failures:
        cli_console.print(f"[bold red]{failures} section(s) failed[/bold red]")
    return failures


def process_section(
    *,
    section_target: SectionTarget,
    repository_paths: RepositoryPaths,
    options: BuildOptions,
    progress: Progress,
    task_id: TaskID,
) -> None:
    if options.check:
        progress.update(task_id, current_slide="validating outputs")
        check_narration_outputs(section_target=section_target, options=options)
        log_success("checked", section_target.source_file, repository_paths.illustration_dir)
        return

    build_narration(
        section_target=section_target,
        repository_paths=repository_paths,
        options=options,
        on_slide_start=lambda slide, index, total: update_slide_progress(
            progress=progress,
            task_id=task_id,
            slide=slide,
            slide_index=index,
            total_slides=total,
        ),
    )
    log_success("built", section_target.source_file, repository_paths.illustration_dir)


def create_progress() -> Progress:
    return Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        TextColumn("{task.fields[current_section]}"),
        TextColumn("{task.fields[current_slide]}"),
        TimeElapsedColumn(),
        console=cli_console,
    )


def update_slide_progress(
    *,
    progress: Progress,
    task_id: TaskID,
    slide: SlideNotes,
    slide_index: int,
    total_slides: int,
) -> None:
    progress.update(task_id, current_slide=f"slide {slide_index}/{total_slides}: {slide.heading}")


def log_success(action: str, source_file: Path, illustration_dir: Path) -> None:
    rel = source_file.relative_to(illustration_dir)
    cli_console.print(f"[bold green]{action}[/bold green] {rel}")


if __name__ == "__main__":
    main()
