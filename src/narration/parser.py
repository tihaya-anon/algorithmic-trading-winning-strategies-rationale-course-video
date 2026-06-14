from __future__ import annotations

from pathlib import Path

import yaml
from shared.config import BLOCK_END, HEADING_RE, NOTES_BLOCK_START
from shared.models import SlideNotes
from utils import normalize_notes, sha256_text, slugify


def extract_slides(section_file: Path) -> list[SlideNotes]:
    source_text = section_file.read_text(encoding="utf-8")
    lines = source_text.splitlines()
    slides: list[SlideNotes] = []
    append_title_slide(slides, source_text)
    current_heading: str | None = None
    current_notes: list[str] = []
    inside_notes = False

    for line in lines:
        heading_match = HEADING_RE.match(line)
        if heading_match and heading_match.group(1) == "##":
            finalize_slide(slides, current_heading, current_notes)
            current_heading = heading_match.group(2).strip()
            current_notes = []
            inside_notes = False
            continue

        stripped = line.strip()
        if stripped == NOTES_BLOCK_START:
            if current_heading is None:
                raise ValueError("found notes block before first level-2 slide heading")
            if inside_notes:
                raise ValueError(f"nested notes block under slide {current_heading!r}")
            inside_notes = True
            current_notes = []
            continue

        if inside_notes and stripped == BLOCK_END:
            inside_notes = False
            continue

        if inside_notes:
            current_notes.append(line.rstrip())

    finalize_slide(slides, current_heading, current_notes)
    if not slides:
        raise ValueError("no level-2 slides found")
    return slides


def finalize_slide(slides: list[SlideNotes], heading: str | None, note_lines: list[str]) -> None:
    if heading is None:
        return
    text = normalize_notes(note_lines)
    if not text:
        return
    index = len(slides) + 1
    slides.append(
        SlideNotes(
            index=index,
            heading=heading,
            slide_id=slugify(heading),
            text=text,
            notes_hash=sha256_text(text),
        )
    )


def append_title_slide(slides: list[SlideNotes], source_text: str) -> None:
    front_matter = parse_front_matter(source_text)
    notes = front_matter.get("notes")
    title = str(front_matter.get("title", "")).strip()
    if not isinstance(notes, str) or not notes.strip() or not title:
        return

    text = normalize_notes(notes.splitlines())
    if not text:
        return

    slides.append(
        SlideNotes(
            index=1,
            heading=title,
            slide_id="title-slide",
            text=text,
            notes_hash=sha256_text(text),
            is_title=True,
        )
    )


def parse_front_matter(source_text: str) -> dict:
    if not source_text.startswith("---\n"):
        return {}

    end_marker = source_text.find("\n---\n", len("---\n"))
    if end_marker == -1:
        return {}

    header = source_text[len("---\n") : end_marker]
    payload = yaml.safe_load(header)
    return payload if isinstance(payload, dict) else {}
