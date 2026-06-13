#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .constants import DEFAULT_FORMAT, DEFAULT_MODEL, DEFAULT_PADDING_MS, DEFAULT_VOICE
from .manifest import build_manifest, load_manifest, validate_manifest
from .parser import extract_slides
from .render import validate_rendered_slides, write_render_ready_slides
from .text import sha256_text
from .types import SectionTarget


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = Path(__file__).resolve().parents[3]
    illustration_dir = resolve_path(repo_root, args.illustration_dir)
    tts_dir = resolve_path(repo_root, args.tts_dir)
    artifacts_dir = resolve_path(repo_root, args.artifacts_dir)
    section_targets = discover_section_targets(illustration_dir, artifacts_dir, args.section)

    if not section_targets:
        print("build-slide-narration: no video-lesson-slides.qmd files found", file=sys.stderr)
        return 1

    failures = 0
    for target in section_targets:
        try:
            process_section(target=target, tts_dir=tts_dir, args=args)
        except Exception as exc:
            failures += 1
            rel = target.source_file.relative_to(illustration_dir)
            print(f"build-slide-narration: {rel}: {exc}", file=sys.stderr)

    return 1 if failures else 0


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="build-slide-narration",
        description="Extract slide speaker notes, synthesize narration audio, and write manifest metadata.",
    )
    parser.add_argument(
        "--section",
        type=Path,
        help="Specific section directory or video-lesson-slides.qmd path relative to the illustration repository.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate extracted notes, audio files, and manifest entries without calling TTS.",
    )
    parser.add_argument(
        "--illustration-dir",
        type=Path,
        default=Path("../illustration"),
        help="Illustration repository path. Default: ../illustration",
    )
    parser.add_argument(
        "--tts-dir",
        type=Path,
        default=Path("../tts"),
        help="Adjacent TTS repository path. Default: ../tts",
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=Path("artifacts"),
        help="Output directory for generated narration artifacts. Default: artifacts",
    )
    parser.add_argument("--voice", default=DEFAULT_VOICE, help=f"TTS voice name. Default: {DEFAULT_VOICE}")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"TTS model identifier. Default: {DEFAULT_MODEL}")
    parser.add_argument(
        "--format",
        choices=("wav", "mp3"),
        default=DEFAULT_FORMAT,
        help=f"Audio format to generate. Default: {DEFAULT_FORMAT}",
    )
    parser.add_argument("--engine", default="auto", help="TTS engine forwarded to ../tts. Default: auto")
    parser.add_argument(
        "--padding-ms",
        type=int,
        default=DEFAULT_PADDING_MS,
        help=f"Reveal auto-slide padding added after narration. Default: {DEFAULT_PADDING_MS}",
    )
    return parser.parse_args(argv)


def resolve_path(repo_root: Path, path: Path) -> Path:
    if path.is_absolute():
        return path.resolve()
    return (repo_root / path).resolve()


def discover_section_targets(
    illustration_dir: Path,
    artifacts_dir: Path,
    section: Path | None,
) -> list[SectionTarget]:
    if section is None:
        source_files = sorted(illustration_dir.glob("chapters/chapter-*/sections/[0-9][0-9]-*/video-lesson-slides.qmd"))
        return [build_section_target(illustration_dir, artifacts_dir, source_file) for source_file in source_files]

    candidate = (illustration_dir / section).resolve() if not section.is_absolute() else section.resolve()
    if candidate.is_dir():
        candidate = candidate / "video-lesson-slides.qmd"
    if not candidate.is_file():
        return []
    return [build_section_target(illustration_dir, artifacts_dir, candidate)]


def build_section_target(illustration_dir: Path, artifacts_dir: Path, source_file: Path) -> SectionTarget:
    rel = source_file.relative_to(illustration_dir)
    if len(rel.parts) < 5:
        raise ValueError(f"unexpected section path: {source_file}")
    output_dir = artifacts_dir / rel.parts[1] / rel.parts[3]
    return SectionTarget(source_file=source_file, output_dir=output_dir)


def process_section(target: SectionTarget, tts_dir: Path, args: argparse.Namespace) -> None:
    slides = extract_slides(target.source_file)
    source_hash = sha256_text(target.source_file.read_text(encoding="utf-8"))
    manifest_path = target.output_dir / "manifest.json"
    rendered_slides_path = target.output_dir / "video-lesson-slides.auto.qmd"
    existing_manifest = load_manifest(manifest_path)

    if args.check:
        validate_manifest(
            manifest_path=manifest_path,
            slides=slides,
            source_hash=source_hash,
            voice=args.voice,
            model=args.model,
            audio_format=args.format,
            padding_ms=args.padding_ms,
            source_name=target.source_file.name,
        )
        validate_rendered_slides(
            source_file=target.source_file,
            rendered_file=rendered_slides_path,
            manifest_path=manifest_path,
        )
        print(f"checked {target.source_file}")
        return

    manifest = build_manifest(
        slides=slides,
        source_hash=source_hash,
        existing_manifest=existing_manifest,
        voice=args.voice,
        model=args.model,
        audio_format=args.format,
        engine=args.engine,
        padding_ms=args.padding_ms,
        tts_dir=tts_dir,
        output_dir=target.output_dir,
        source_name=target.source_file.name,
    )
    target.output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_render_ready_slides(
        source_file=target.source_file,
        rendered_file=rendered_slides_path,
        manifest=manifest,
    )
    print(f"built {target.source_file}")
