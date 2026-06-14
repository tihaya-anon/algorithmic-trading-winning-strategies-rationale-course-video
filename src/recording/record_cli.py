#!/usr/bin/env python3
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import typer

from narration.manifest import load_manifest
from narration.parser import extract_slides
from presentation import build_presentation
from recording import PresentationServer, build_presentation_url, compose_section_video, run_node_config
from shared import CliError, cli_console, discover_section_targets, log_app, log_error, resolve_repository_paths
from utils import sha256_text


def main() -> None:
    try:
        typer.run(record_command)
    except CliError as exc:
        log_error("presentation-record", str(exc))
        cli_console.print(f"[bold red]presentation-record failed:[/bold red] {exc}")
        raise SystemExit(1) from exc
    except Exception as exc:
        log_error("presentation-record", repr(exc))
        cli_console.print(f"[bold red]presentation-record crashed:[/bold red] {exc}")
        raise


def record_command(
    section: Path | None = typer.Option(
        None,
        help="Section directory or video-lesson-slides.qmd path relative to the illustration repository.",
    ),
    illustration_dir: Path = typer.Option(Path("../illustration"), help="Illustration repository path."),
    tts_dir: Path = typer.Option(Path("../tts"), help="Adjacent TTS repository path."),
    artifacts_dir: Path = typer.Option(Path("artifacts"), help="Narration artifact directory."),
    viewport_width: int = typer.Option(1600, min=1, help="Viewport width."),
    viewport_height: int = typer.Option(900, min=1, help="Viewport height."),
    browser_executable: Path | None = typer.Option(
        None,
        help="Optional Chrome/Chromium executable for DeckTape. In WSL, a Windows Chrome path is recommended.",
    ),
    decktape_binary: Path = typer.Option(Path("node_modules/.bin/decktape"), help="DeckTape executable used to capture slide screenshots."),
    ffmpeg_binary: Path = typer.Option(Path("ffmpeg"), help="ffmpeg executable used to compose the final video."),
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
        source_file = section_target.source_file
        manifest_path = section_target.output_dir / "manifest.json"
        validate_recording_manifest(source_file=source_file, manifest_path=manifest_path)
        output_html = build_presentation(
            section_target=section_target,
            repository_paths=repository_paths,
        )
        recording_dir = section_target.output_dir / "recording"
        frames_dir = recording_dir / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)
        clear_existing_frames(frames_dir)

        resolved_browser = resolve_decktape_browser(browser_executable)
        presentation_url = build_presentation_url(
            root_dir=repository_paths.repo_root,
            html_path=output_html,
            host="127.0.0.1",
            port=8000,
        )
        presentation_url = f"{presentation_url}?record=1"
        with PresentationServer(root_dir=repository_paths.repo_root, host="127.0.0.1", port=8000):
            capture_frames_with_decktape(
                decktape_binary=decktape_binary,
                presentation_url=presentation_url,
                frames_dir=frames_dir,
                browser_executable=resolved_browser,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
            )
            capture_title_frame_if_needed(
                manifest_path=manifest_path,
                presentation_url=presentation_url,
                frames_dir=frames_dir,
                browser_executable=resolved_browser,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
            )
        log_app("presentation-record", f"html {output_html}")
        cli_console.print(f"[bold green]html[/bold green] {output_html}")
        log_app("presentation-record", f"frames {frames_dir}")
        cli_console.print(f"[bold green]frames[/bold green] {frames_dir}")
        output_video = compose_section_video(
            output_dir=recording_dir,
            manifest_path=manifest_path,
            ffmpeg_binary=ffmpeg_binary,
        )
        log_app("presentation-record", f"video {output_video}")
        cli_console.print(f"[bold green]video[/bold green] {output_video}")


def clear_existing_frames(frames_dir: Path) -> None:
    for frame_path in frames_dir.glob("*.png"):
        frame_path.unlink()
    for frame_path in frames_dir.glob("*.pdf"):
        frame_path.unlink()
    for frame_path in frames_dir.glob("*.jpg"):
        frame_path.unlink()


def capture_frames_with_decktape(
    *,
    decktape_binary: Path,
    presentation_url: str,
    frames_dir: Path,
    browser_executable: Path,
    viewport_width: int,
    viewport_height: int,
) -> None:
    candidates = [decktape_binary if decktape_binary.is_absolute() else (Path.cwd() / decktape_binary)]
    if decktape_binary.name == "decktape":
        candidates.append(Path.cwd() / "node_modules/.bin/decktape")
        candidates.append(Path(__file__).resolve().parents[2] / "node_modules/.bin/decktape")
    decktape_path = next((candidate for candidate in candidates if candidate.is_file()), None)
    if decktape_path is None:
        raise CliError(f"DeckTape executable not found: {candidates[0]}")

    decktape_pdf_name = "decktape.pdf"
    command = [
        str(decktape_path),
        "--screenshots",
        "--screenshots-directory",
        ".",
        "--screenshots-size",
        f"{viewport_width}x{viewport_height}",
        "--screenshots-format",
        "png",
        "--pause",
        "500",
        "--load-pause",
        "1000",
    ]
    command.extend(["--chrome-path", str(browser_executable)])
    command.extend(
        [
            "reveal",
            presentation_url,
            decktape_pdf_name,
        ]
    )

    try:
        subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            cwd=frames_dir,
        )
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or "").strip()
        stdout = (exc.stdout or "").strip()
        details = stderr or stdout or "decktape failed without stderr output"
        raise CliError(f"decktape failed: {details}") from exc

    rename_decktape_screenshots(
        frames_dir=frames_dir,
        stem=Path(decktape_pdf_name).stem,
        viewport_width=viewport_width,
        viewport_height=viewport_height,
    )


def rename_decktape_screenshots(
    *,
    frames_dir: Path,
    stem: str,
    viewport_width: int,
    viewport_height: int,
) -> None:
    pattern = f"{stem}_*_{viewport_width}x{viewport_height}.png"
    screenshots = sorted(frames_dir.glob(pattern))
    if not screenshots:
        raise CliError(f"decktape did not generate screenshots matching {pattern!r} in {frames_dir}")

    for index, screenshot in enumerate(screenshots):
        target = frames_dir / f"slide-{index:03d}.png"
        if target.exists():
            target.unlink()
        shutil.move(str(screenshot), str(target))


def capture_title_frame_if_needed(
    *,
    manifest_path: Path,
    presentation_url: str,
    frames_dir: Path,
    browser_executable: Path,
    viewport_width: int,
    viewport_height: int,
) -> None:
    manifest = load_manifest(manifest_path)
    if manifest is None:
        raise CliError(f"narration manifest not found: {manifest_path}")
    slides = manifest.get("slides", [])
    if not slides or slides[0].get("slide_id") != "title-slide":
        return

    existing_frames = sorted(frames_dir.glob("slide-*.png"))
    for frame_path in reversed(existing_frames):
        frame_index = int(frame_path.stem.split("-")[1])
        frame_path.rename(frames_dir / f"slide-{frame_index + 1:03d}.png")

    payload = {
        "url": presentation_url,
        "output_path": str(frames_dir / "slide-000.png"),
        "browser_executable": str(browser_executable),
        "puppeteer_module_path": None,
        "headless": True,
        "viewport": {
            "width": viewport_width,
            "height": viewport_height,
        },
    }
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False) as config_file:
        config_path = Path(config_file.name)
        config_file.write(json.dumps(payload, ensure_ascii=False))
    try:
        subprocess.run(
            [
                "node",
                str(Path(__file__).with_name("puppeteer_capture_title.js")),
                str(config_path),
            ],
            check=True,
        )
    finally:
        config_path.unlink(missing_ok=True)


def resolve_decktape_browser(browser_executable: Path | None) -> Path:
    if browser_executable is not None:
        return browser_executable

    browser_name = shutil.which("chromium-browser") or shutil.which("chromium") or shutil.which("google-chrome")
    if browser_name is None:
        raise CliError(
            "no browser executable found for decktape; pass --browser-executable or install chromium-browser/chromium"
        )
    return Path(browser_name)


def validate_recording_manifest(*, source_file: Path, manifest_path: Path) -> None:
    manifest = load_manifest(manifest_path)
    if manifest is None:
        raise CliError(f"narration manifest not found: {manifest_path}")

    source_text = source_file.read_text(encoding="utf-8")
    source_hash = sha256_text(source_text)
    if manifest.get("source_hash") != source_hash:
        raise CliError(
            "narration manifest is stale for the current qmd; rerun narration build before recording"
        )

    extracted_slides = extract_slides(source_file)
    manifest_slides = manifest.get("slides", [])
    if len(manifest_slides) != len(extracted_slides):
        raise CliError(
            f"narration manifest slide count is stale: manifest has {len(manifest_slides)} slide(s), "
            f"qmd currently has {len(extracted_slides)} slide(s); rerun narration build before recording"
        )


if __name__ == "__main__":
    main()
