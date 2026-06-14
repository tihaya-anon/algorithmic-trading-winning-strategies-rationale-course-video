from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from shared.config import HEADING_RE, VIDEO_AUTO_SLIDE_FALLBACK_MS
from shared.models import RenderedSlideTiming


def write_render_ready_slides(
    *,
    source_file: Path,
    rendered_file: Path,
    manifest: dict[str, Any],
) -> None:
    source_lines = source_file.read_text(encoding="utf-8").splitlines()
    source_lines = inject_video_front_matter_settings(
        source_lines,
        source_dir=source_file.parent,
        rendered_dir=rendered_file.parent,
    )
    timings_by_index = {
        int(item["index"]): RenderedSlideTiming(
            index=int(item["index"]),
            heading_line=str(item["heading"]),
            autoslide_ms=int(item["autoslide_ms"]),
        )
        for item in manifest.get("slides", [])
    }

    output_lines: list[str] = []
    slide_index = 0

    for line in source_lines:
        heading_match = HEADING_RE.match(line)
        if heading_match and heading_match.group(1) == "##":
            slide_index += 1
            timing = timings_by_index.get(slide_index)
            if timing is not None:
                output_lines.append(with_autoslide_attribute(line, timing.autoslide_ms))
                continue
        output_lines.append(line)

    rendered_file.write_text("\n".join(output_lines) + "\n", encoding="utf-8")


def inject_video_front_matter_settings(
    source_lines: list[str],
    *,
    source_dir: Path,
    rendered_dir: Path,
) -> list[str]:
    output_lines: list[str] = []
    in_yaml = False
    in_revealjs = False
    yaml_section: str | None = None
    inserted_auto_slide = False
    inserted_stoppable = False
    inserted_controls = False
    inserted_progress = False
    inserted_slide_number = False
    reveal_indent = ""
    reveal_option_indent = ""

    for index, line in enumerate(source_lines):
        stripped = line.strip()
        line_indent = len(line) - len(line.lstrip(" "))

        if index == 0 and stripped == "---":
            in_yaml = True
            output_lines.append(line)
            continue

        if in_yaml and stripped == "---":
            if in_revealjs and not inserted_auto_slide:
                output_lines.append(f"{reveal_indent}  auto-slide: {VIDEO_AUTO_SLIDE_FALLBACK_MS}")
            if in_revealjs and not inserted_stoppable:
                output_lines.append(f"{reveal_indent}  auto-slide-stoppable: false")
            if in_revealjs and not inserted_controls:
                output_lines.append(f"{reveal_indent}  controls: false")
            if in_revealjs and not inserted_progress:
                output_lines.append(f"{reveal_indent}  progress: false")
            if in_revealjs and not inserted_slide_number:
                output_lines.append(f"{reveal_indent}  slide-number: false")
            in_yaml = False
            in_revealjs = False
            yaml_section = None
            output_lines.append(line)
            continue

        if in_yaml:
            section_match = re.match(r"^([A-Za-z0-9_-]+):\s*$", line)
            if section_match and line_indent == 0:
                yaml_section = section_match.group(1)

        if in_yaml and re.match(r"^\s*revealjs:\s*$", line):
            in_revealjs = True
            reveal_indent = re.match(r"^(\s*)", line).group(1)
            reveal_option_indent = f"{reveal_indent}  "
            output_lines.append(line)
            continue

        if in_yaml and in_revealjs and stripped and line_indent <= len(reveal_indent) and not re.match(
            rf"^{reveal_option_indent}(auto-slide|auto-slide-stoppable|controls|progress|slide-number):",
            line,
        ):
            if not inserted_auto_slide:
                output_lines.append(f"{reveal_option_indent}auto-slide: {VIDEO_AUTO_SLIDE_FALLBACK_MS}")
            if not inserted_stoppable:
                output_lines.append(f"{reveal_option_indent}auto-slide-stoppable: false")
            if not inserted_controls:
                output_lines.append(f"{reveal_option_indent}controls: false")
            if not inserted_progress:
                output_lines.append(f"{reveal_option_indent}progress: false")
            if not inserted_slide_number:
                output_lines.append(f"{reveal_option_indent}slide-number: false")
            in_revealjs = False

        if in_yaml and in_revealjs and re.match(rf"^{reveal_option_indent}auto-slide:\s*", line):
            output_lines.append(f"{reveal_option_indent}auto-slide: {VIDEO_AUTO_SLIDE_FALLBACK_MS}")
            inserted_auto_slide = True
            continue

        if in_yaml and in_revealjs and re.match(rf"^{reveal_option_indent}auto-slide-stoppable:\s*", line):
            output_lines.append(f"{reveal_option_indent}auto-slide-stoppable: false")
            inserted_stoppable = True
            continue

        if in_yaml and in_revealjs and re.match(rf"^{reveal_option_indent}controls:\s*", line):
            output_lines.append(f"{reveal_option_indent}controls: false")
            inserted_controls = True
            continue

        if in_yaml and in_revealjs and re.match(rf"^{reveal_option_indent}progress:\s*", line):
            output_lines.append(f"{reveal_option_indent}progress: false")
            inserted_progress = True
            continue

        if in_yaml and in_revealjs and re.match(rf"^{reveal_option_indent}slide-number:\s*", line):
            output_lines.append(f"{reveal_option_indent}slide-number: false")
            inserted_slide_number = True
            continue

        if in_yaml:
            rewritten_line = rewrite_front_matter_asset_path(
                line=line,
                yaml_section=yaml_section,
                in_revealjs=in_revealjs,
                reveal_option_indent=reveal_option_indent,
                source_dir=source_dir,
                rendered_dir=rendered_dir,
            )
            if rewritten_line != line:
                output_lines.append(rewritten_line)
                continue

        output_lines.append(line)

    if in_yaml and in_revealjs:
        if not inserted_auto_slide:
            output_lines.append(f"{reveal_option_indent}auto-slide: {VIDEO_AUTO_SLIDE_FALLBACK_MS}")
        if not inserted_stoppable:
            output_lines.append(f"{reveal_option_indent}auto-slide-stoppable: false")
        if not inserted_controls:
            output_lines.append(f"{reveal_option_indent}controls: false")
        if not inserted_progress:
            output_lines.append(f"{reveal_option_indent}progress: false")
        if not inserted_slide_number:
            output_lines.append(f"{reveal_option_indent}slide-number: false")

    return output_lines


def with_autoslide_attribute(line: str, autoslide_ms: int) -> str:
    autoslide_attr = f'data-autoslide="{autoslide_ms}"'
    if "{" in line and "}" in line:
        if "data-autoslide=" in line:
            return re.sub(r'data-autoslide="\d+"', autoslide_attr, line)
        return re.sub(r"\}\s*$", f" {autoslide_attr}" + "}", line)
    return f'{line} {{{autoslide_attr}}}'


def rewrite_front_matter_asset_path(
    *,
    line: str,
    yaml_section: str | None,
    in_revealjs: bool,
    reveal_option_indent: str,
    source_dir: Path,
    rendered_dir: Path,
) -> str:
    if in_revealjs:
        css_match = re.match(rf"^({re.escape(reveal_option_indent)}css:\s+)(.+?)\s*$", line)
        if css_match:
            return css_match.group(1) + relocate_relative_path(
                path_text=css_match.group(2),
                source_dir=source_dir,
                rendered_dir=rendered_dir,
            )

    if yaml_section not in {"filters", "include-before-body", "include-after-body", "include-in-header"}:
        return line

    list_item_match = re.match(r"^(\s*-\s+)(.+?)\s*$", line)
    if list_item_match:
        return list_item_match.group(1) + relocate_relative_path(
            path_text=list_item_match.group(2),
            source_dir=source_dir,
            rendered_dir=rendered_dir,
        )

    return line


def relocate_relative_path(*, path_text: str, source_dir: Path, rendered_dir: Path) -> str:
    stripped = path_text.strip()
    if not is_relocatable_relative_path(stripped):
        return path_text

    resolved_source_path = (source_dir / stripped).resolve()
    resolved_rendered_dir = rendered_dir.resolve()
    return Path(os.path.relpath(resolved_source_path, start=resolved_rendered_dir)).as_posix()


def is_relocatable_relative_path(path_text: str) -> bool:
    if not path_text or path_text.startswith(("/", "http://", "https://")):
        return False
    if path_text.startswith(("'", '"', "{", "[")):
        return False
    return "/" in path_text or path_text.startswith(".")


def validate_rendered_slides(
    *,
    source_file: Path,
    rendered_file: Path,
    manifest_path: Path,
) -> None:
    if not rendered_file.is_file():
        raise FileNotFoundError(f"missing rendered slides file: {rendered_file}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_output = tempfile.NamedTemporaryFile("w+", encoding="utf-8", delete=False)
    expected_path = Path(expected_output.name)
    expected_output.close()
    try:
        write_render_ready_slides(
            source_file=source_file,
            rendered_file=expected_path,
            manifest=manifest,
        )
        actual = rendered_file.read_text(encoding="utf-8")
        expected = expected_path.read_text(encoding="utf-8")
        if actual != expected:
            raise ValueError("render-ready slides file is stale")
    finally:
        expected_path.unlink(missing_ok=True)
