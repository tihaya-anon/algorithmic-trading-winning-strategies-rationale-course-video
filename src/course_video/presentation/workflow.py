from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from course_video.models import RepositoryPaths, SectionTarget
from course_video.presentation.runtime import runtime_filename, runtime_source


def build_presentation(
    *,
    section_target: SectionTarget,
    repository_paths: RepositoryPaths,
) -> Path:
    rendered_qmd = section_target.output_dir / "video-lesson-slides.auto.qmd"
    manifest_path = section_target.output_dir / "manifest.json"

    if not rendered_qmd.is_file():
        raise FileNotFoundError(f"render-ready slides file not found: {rendered_qmd}")
    if not manifest_path.is_file():
        raise FileNotFoundError(f"narration manifest not found: {manifest_path}")

    runtime_path = section_target.output_dir / runtime_filename()
    runtime_path.write_text(runtime_source(), encoding="utf-8")

    output_dir = section_target.output_dir / "presentation"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_html = output_dir / "index.html"

    runtime_tag = build_runtime_tag(
        output_dir=output_dir,
        manifest_path=manifest_path,
        runtime_path=runtime_path,
    )
    run_quarto_render(
        rendered_qmd=rendered_qmd,
        output_html=output_html,
    )
    copy_presentation_support_files(
        source_section_dir=section_target.source_file.parent,
        output_dir=output_dir,
    )
    inject_audio_runtime(output_html=output_html, runtime_tag=runtime_tag)

    return output_html


def build_runtime_tag(
    *,
    output_dir: Path,
    manifest_path: Path,
    runtime_path: Path,
) -> str:
    manifest_rel = relative_posix_path(output_dir, manifest_path)
    runtime_rel = relative_posix_path(output_dir, runtime_path)
    return (
        f'<script src="{runtime_rel}" data-manifest="{manifest_rel}"></script>\n'
    )


def run_quarto_render(
    *,
    rendered_qmd: Path,
    output_html: Path,
) -> None:
    output_html.parent.mkdir(parents=True, exist_ok=True)
    working_dir = rendered_qmd.parent
    rendered_qmd_rel = Path(rendered_qmd.name)
    output_dir_rel = Path(os.path.relpath(output_html.parent, start=working_dir))
    subprocess.run(
        [
            "quarto",
            "render",
            str(rendered_qmd_rel),
            "--to",
            "revealjs",
            "--output",
            output_html.name,
            "--output-dir",
            str(output_dir_rel),
        ],
        cwd=working_dir,
        check=True,
        env={
            **os.environ,
            "QUARTO_CACHE_DIR": os.environ.get("QUARTO_CACHE_DIR", "/tmp/quarto-cache"),
            "XDG_CACHE_HOME": os.environ.get("XDG_CACHE_HOME", "/tmp"),
        },
    )


def relative_posix_path(from_dir: Path, to_path: Path) -> str:
    return Path(os.path.relpath(to_path, start=from_dir)).as_posix()


def copy_presentation_support_files(*, source_section_dir: Path, output_dir: Path) -> None:
    figures_dir = source_section_dir / "figures"
    if figures_dir.is_dir():
        destination = output_dir / "figures"
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(figures_dir, destination)


def inject_audio_runtime(*, output_html: Path, runtime_tag: str) -> None:
    html = output_html.read_text(encoding="utf-8")
    runtime_script = runtime_tag.strip()
    if runtime_script in html:
        return
    if "</body>" not in html:
        raise ValueError(f"rendered HTML does not contain </body>: {output_html}")
    output_html.write_text(html.replace("</body>", f"{runtime_script}\n</body>"), encoding="utf-8")
