#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path

import typer
from rich.live import Live
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskID, TextColumn, TimeElapsedColumn
from rich.table import Table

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
    log_app,
    log_error,
    resolve_repository_paths,
    validate_build_options,
)

from . import build_narration, check_narration_outputs


def main() -> None:
    try:
        typer.run(build_command)
    except CliError as exc:
        log_error("narration-build", str(exc))
        cli_console.print(f"[bold red]narration-build failed:[/bold red] {exc}")
        raise SystemExit(1) from exc
    except Exception as exc:
        log_error("narration-build", repr(exc))
        cli_console.print(f"[bold red]narration-build crashed:[/bold red] {exc}")
        raise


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
    status = NarrationStatus.from_options(options)
    with create_progress() as progress:
        task_id = progress.add_task("sections", total=len(section_targets), current_section="waiting", current_slide="")
        with Live(build_status_table(status), console=cli_console, refresh_per_second=4) as live:
            for section_target in section_targets:
                section_label = str(section_target.source_file.relative_to(repository_paths.illustration_dir))
                status.section_path = section_label
                status.slide_label = "preparing"
                status.state = "running"
                progress.update(task_id, current_section=section_label, current_slide="preparing")
                live.update(build_status_table(status))
                try:
                    process_section(
                        section_target=section_target,
                        repository_paths=repository_paths,
                        options=options,
                        progress=progress,
                        task_id=task_id,
                        status=status,
                        live=live,
                    )
                except Exception as exc:
                    failures += 1
                    rel = section_target.source_file.relative_to(repository_paths.illustration_dir)
                    status.state = "failed"
                    status.slide_label = str(exc)
                    live.update(build_status_table(status))
                    log_error("narration-build", f"{rel}: {exc}")
                    cli_console.print(f"[bold red]failed[/bold red] {rel}: {exc}")
                finally:
                    progress.advance(task_id)
            status.state = "done" if failures == 0 else "failed"
            status.slide_label = "all sections completed" if failures == 0 else f"{failures} section(s) failed"
            live.update(build_status_table(status))

    if failures:
        log_error("narration-build", f"{failures} section(s) failed")
        cli_console.print(f"[bold red]{failures} section(s) failed[/bold red]")
    else:
        log_app("narration-build", "all sections completed")
    return failures


def process_section(
    *,
    section_target: SectionTarget,
    repository_paths: RepositoryPaths,
    options: BuildOptions,
    progress: Progress,
    task_id: TaskID,
    status: "NarrationStatus",
    live: Live,
) -> None:
    if options.check:
        progress.update(task_id, current_slide="validating outputs")
        status.slide_label = "validating outputs"
        live.update(build_status_table(status))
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
            status=status,
            live=live,
        ),
    )
    status.slide_label = "writing outputs"
    live.update(build_status_table(status))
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
    status: "NarrationStatus",
    live: Live,
) -> None:
    slide_label = f"slide {slide_index}/{total_slides}"
    progress.update(task_id, current_slide=f"{slide_label}: {slide.heading}")
    status.slide_label = slide_label
    status.slide_heading = slide.heading
    live.update(build_status_table(status))


def log_success(action: str, source_file: Path, illustration_dir: Path) -> None:
    rel = source_file.relative_to(illustration_dir)
    log_app("narration-build", f"{action} {rel}")
    cli_console.print(f"[bold green]{action}[/bold green] {rel}")


class NarrationStatus:
    def __init__(
        self,
        *,
        mode: str,
        engine: str,
        audio_format: str,
        section_path: str,
        slide_label: str,
        slide_heading: str,
        state: str,
    ) -> None:
        self.mode = mode
        self.engine = engine
        self.audio_format = audio_format
        self.section_path = section_path
        self.slide_label = slide_label
        self.slide_heading = slide_heading
        self.state = state

    @classmethod
    def from_options(cls, options: BuildOptions) -> "NarrationStatus":
        mode = "check" if options.check else "build"
        return cls(
            mode=mode,
            engine=options.engine,
            audio_format=options.audio_format,
            section_path="waiting",
            slide_label="waiting",
            slide_heading="",
            state="idle",
        )


def build_status_table(status: NarrationStatus) -> Table:
    table = Table(title="Narration Run", expand=True)
    table.add_column("Field", style="cyan", no_wrap=True)
    table.add_column("Value", overflow="fold")
    table.add_row("state", status.state)
    table.add_row("mode", status.mode)
    table.add_row("engine", status.engine)
    table.add_row("format", status.audio_format)
    table.add_row("section", status.section_path)
    table.add_row("slide", status.slide_label)
    table.add_row("heading", status.slide_heading or "-")
    return table


if __name__ == "__main__":
    main()
