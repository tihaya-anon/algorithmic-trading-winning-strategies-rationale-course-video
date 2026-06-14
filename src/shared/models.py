from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SlideNotes:
    index: int
    heading: str
    slide_id: str
    text: str
    notes_hash: str
    is_title: bool = False


@dataclass(frozen=True)
class RenderedSlideTiming:
    index: int
    heading_line: str
    autoslide_ms: int


@dataclass(frozen=True)
class SectionTarget:
    source_file: Path
    output_dir: Path


@dataclass(frozen=True)
class RepositoryPaths:
    repo_root: Path
    illustration_dir: Path
    tts_dir: Path
    artifacts_dir: Path


@dataclass(frozen=True)
class BuildOptions:
    section: Path | None
    check: bool
    rebuild: bool
    voice: str
    model: str
    audio_format: str
    engine: str
    padding_ms: int
