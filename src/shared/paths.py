from __future__ import annotations

from pathlib import Path

from .cli import CliError
from .models import BuildOptions, RepositoryPaths, SectionTarget


def resolve_repository_paths(
    *,
    illustration_dir: Path,
    tts_dir: Path,
    artifacts_dir: Path,
) -> RepositoryPaths:
    repo_root = Path(__file__).resolve().parents[2]
    paths = RepositoryPaths(
        repo_root=repo_root,
        illustration_dir=resolve_path(repo_root, illustration_dir),
        tts_dir=resolve_path(repo_root, tts_dir),
        artifacts_dir=resolve_path(repo_root, artifacts_dir),
    )
    validate_repository_paths(paths)
    return paths


def validate_repository_paths(paths: RepositoryPaths) -> None:
    if not paths.illustration_dir.is_dir():
        raise CliError(f"illustration directory not found: {paths.illustration_dir}")
    if not paths.tts_dir.is_dir():
        raise CliError(f"TTS directory not found: {paths.tts_dir}")


def validate_build_options(options: BuildOptions) -> None:
    if options.audio_format not in {"mp3", "wav"}:
        raise CliError(f"unsupported audio format: {options.audio_format}. Expected one of: mp3, wav")
    if not options.voice.strip():
        raise CliError("--voice must not be empty")
    if not options.model.strip():
        raise CliError("--model must not be empty")
    if not options.engine.strip():
        raise CliError("--engine must not be empty")
    if options.check and options.rebuild:
        raise CliError("--check and --rebuild cannot be used together")


def resolve_path(repo_root: Path, path: Path) -> Path:
    if path.is_absolute():
        return path.resolve()
    return (repo_root / path).resolve()


def discover_section_targets(
    repository_paths: RepositoryPaths,
    requested_section: Path | None,
) -> list[SectionTarget]:
    illustration_dir = repository_paths.illustration_dir
    artifacts_dir = repository_paths.artifacts_dir
    if requested_section is None:
        source_files = sorted(illustration_dir.glob("chapters/chapter-*/sections/[0-9][0-9]-*/video-lesson-slides.qmd"))
        return [build_section_target(illustration_dir, artifacts_dir, source_file) for source_file in source_files]

    candidate = resolve_section_file(illustration_dir, requested_section)
    if not candidate.is_file():
        raise CliError(f"section file not found: {candidate}")
    return [build_section_target(illustration_dir, artifacts_dir, candidate)]


def resolve_section_file(illustration_dir: Path, requested_section: Path) -> Path:
    candidate = requested_section.resolve() if requested_section.is_absolute() else (illustration_dir / requested_section).resolve()
    if candidate.is_dir():
        return candidate / "video-lesson-slides.qmd"
    return candidate


def build_section_target(illustration_dir: Path, artifacts_dir: Path, source_file: Path) -> SectionTarget:
    rel = source_file.relative_to(illustration_dir)
    if len(rel.parts) < 5:
        raise CliError(f"unexpected section path layout: {source_file}")
    output_dir = artifacts_dir / rel.parts[1] / rel.parts[3]
    return SectionTarget(source_file=source_file, output_dir=output_dir)
