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


@dataclass(frozen=True)
class RenderedSlideTiming:
    index: int
    heading_line: str
    autoslide_ms: int


@dataclass(frozen=True)
class SectionTarget:
    source_file: Path
    output_dir: Path
