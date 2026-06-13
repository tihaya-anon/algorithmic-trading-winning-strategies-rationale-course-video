from __future__ import annotations

import hashlib
import re


def normalize_notes(note_lines: list[str]) -> str:
    paragraphs = split_paragraphs(note_lines)
    normalized_paragraphs = [join_paragraph_lines(paragraph) for paragraph in paragraphs]
    return "\n\n".join(paragraph for paragraph in normalized_paragraphs if paragraph)


def split_paragraphs(note_lines: list[str]) -> list[list[str]]:
    paragraphs: list[list[str]] = []
    current_paragraph: list[str] = []

    for raw_line in note_lines:
        stripped_line = raw_line.strip()
        if not stripped_line:
            if current_paragraph:
                paragraphs.append(current_paragraph)
                current_paragraph = []
            continue
        current_paragraph.append(stripped_line)

    if current_paragraph:
        paragraphs.append(current_paragraph)

    return paragraphs


def join_paragraph_lines(paragraph_lines: list[str]) -> str:
    return re.sub(r"\s+", " ", " ".join(paragraph_lines)).strip()


def slugify(text: str) -> str:
    lowered = text.lower()
    lowered = re.sub(r"[^\w\s-]", "", lowered)
    lowered = re.sub(r"[\s_]+", "-", lowered)
    lowered = re.sub(r"-{2,}", "-", lowered)
    return lowered.strip("-")


def sha256_text(text: str) -> str:
    return f"sha256:{hashlib.sha256(text.encode('utf-8')).hexdigest()}"
