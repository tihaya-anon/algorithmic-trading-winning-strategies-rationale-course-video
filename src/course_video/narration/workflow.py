from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from course_video.models import BuildOptions, RepositoryPaths, SectionTarget, SlideNotes
from course_video.narration.manifest import (
    build_existing_manifest_index,
    build_manifest_document,
    build_manifest_slide,
    load_manifest,
    slide_changed,
    validate_manifest,
)
from course_video.narration.parser import extract_slides
from course_video.narration.render import validate_rendered_slides, write_render_ready_slides
from course_video.narration.tts_client import synthesize_slide
from course_video.utils import sha256_text

SlideProgressCallback = Callable[[SlideNotes, int, int], None]


def build_narration(
    *,
    section_target: SectionTarget,
    repository_paths: RepositoryPaths,
    options: BuildOptions,
    on_slide_start: SlideProgressCallback | None = None,
) -> None:
    slides = extract_slides(section_target.source_file)
    source_hash = sha256_text(section_target.source_file.read_text(encoding="utf-8"))
    manifest_path = section_target.output_dir / "manifest.json"
    rendered_slides_path = section_target.output_dir / "video-lesson-slides.auto.qmd"
    existing_manifest = load_manifest(manifest_path)

    manifest = build_manifest_for_section(
        slides=slides,
        source_hash=source_hash,
        existing_manifest=existing_manifest,
        options=options,
        tts_dir=repository_paths.tts_dir,
        output_dir=section_target.output_dir,
        source_name=section_target.source_file.name,
        on_slide_start=on_slide_start,
    )
    section_target.output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_render_ready_slides(
        source_file=section_target.source_file,
        rendered_file=rendered_slides_path,
        manifest=manifest,
    )


def check_narration_outputs(
    *,
    section_target: SectionTarget,
    options: BuildOptions,
) -> None:
    slides = extract_slides(section_target.source_file)
    source_hash = sha256_text(section_target.source_file.read_text(encoding="utf-8"))
    manifest_path = section_target.output_dir / "manifest.json"
    rendered_slides_path = section_target.output_dir / "video-lesson-slides.auto.qmd"

    validate_manifest(
        manifest_path=manifest_path,
        slides=slides,
        source_hash=source_hash,
        voice=options.voice,
        model=options.model,
        audio_format=options.audio_format,
        padding_ms=options.padding_ms,
        source_name=section_target.source_file.name,
    )
    validate_rendered_slides(
        source_file=section_target.source_file,
        rendered_file=rendered_slides_path,
        manifest_path=manifest_path,
    )


def build_manifest_for_section(
    *,
    slides: list[SlideNotes],
    source_hash: str,
    existing_manifest: dict[str, Any] | None,
    options: BuildOptions,
    tts_dir: Path,
    output_dir: Path,
    source_name: str,
    on_slide_start: SlideProgressCallback | None,
) -> dict[str, Any]:
    existing_by_index = build_existing_manifest_index(existing_manifest)
    manifest_slides: list[dict[str, Any]] = []
    total_slides = len(slides)

    for slide in slides:
        if on_slide_start is not None:
            on_slide_start(slide, slide.index, total_slides)
        manifest_slide = build_or_reuse_manifest_slide(
            slide=slide,
            previous=existing_by_index.get(slide.index),
            options=options,
            tts_dir=tts_dir,
            output_dir=output_dir,
        )
        manifest_slides.append(manifest_slide)

    return build_manifest_document(
        slides=manifest_slides,
        source_hash=source_hash,
        voice=options.voice,
        model=options.model,
        audio_format=options.audio_format,
        padding_ms=options.padding_ms,
        source_name=source_name,
    )


def build_or_reuse_manifest_slide(
    *,
    slide: SlideNotes,
    previous: dict[str, Any] | None,
    options: BuildOptions,
    tts_dir: Path,
    output_dir: Path,
) -> dict[str, Any]:
    audio_name = f"slide-{slide.index:03d}.{options.audio_format}"
    audio_path = output_dir / audio_name
    should_regenerate = options.rebuild or not audio_path.is_file() or slide_changed(
        slide=slide,
        previous=previous,
        voice=options.voice,
        model=options.model,
        audio_format=options.audio_format,
        padding_ms=options.padding_ms,
    )

    if should_regenerate:
        duration_ms, engine_used = synthesize_slide(
            tts_dir=tts_dir,
            text=slide.text,
            output=audio_path,
            voice=options.voice,
            model=options.model,
            engine=options.engine,
        )
    else:
        duration_ms = int(previous["duration_ms"])
        engine_used = str(previous.get("engine", "cached"))

    return build_manifest_slide(
        slide=slide,
        audio_name=audio_name,
        duration_ms=duration_ms,
        padding_ms=options.padding_ms,
        engine=engine_used,
    )
