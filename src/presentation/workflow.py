from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from narration.manifest import load_manifest
from narration.render import write_render_ready_slides
from shared.models import RepositoryPaths, SectionTarget

from .pdf_export import export_presentation_pdf
from .runtime import runtime_filename, runtime_source


def build_presentation(
    *,
    section_target: SectionTarget,
    repository_paths: RepositoryPaths,
) -> Path:
    rendered_qmd = section_target.output_dir / "video-lesson-slides.auto.qmd"
    manifest_path = section_target.output_dir / "manifest.json"

    if not manifest_path.is_file():
        raise FileNotFoundError(f"narration manifest not found: {manifest_path}")
    refresh_render_ready_slides(
        source_file=section_target.source_file,
        rendered_qmd=rendered_qmd,
        manifest_path=manifest_path,
    )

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
    run_quarto_render(rendered_qmd=rendered_qmd, output_html=output_html)
    copy_presentation_support_files(
        source_section_dir=section_target.source_file.parent,
        illustration_dir=repository_paths.illustration_dir,
        output_dir=output_dir,
    )
    rewrite_presentation_asset_paths(output_html=output_html)
    inject_audio_runtime(output_html=output_html, runtime_tag=runtime_tag)

    return output_html


def refresh_render_ready_slides(
    *,
    source_file: Path,
    rendered_qmd: Path,
    manifest_path: Path,
) -> None:
    manifest = load_manifest(manifest_path)
    if manifest is None:
        raise FileNotFoundError(f"narration manifest not found: {manifest_path}")
    rendered_qmd.parent.mkdir(parents=True, exist_ok=True)
    write_render_ready_slides(
        source_file=source_file,
        rendered_file=rendered_qmd,
        manifest=manifest,
    )


def build_presentation_pdf(
    *,
    section_target: SectionTarget,
    repository_paths: RepositoryPaths,
    node_binary: Path,
    browser_executable: Path | None,
    puppeteer_module_path: Path | None,
    headless: bool,
    viewport_width: int,
    viewport_height: int,
) -> Path:
    output_html = build_presentation(
        section_target=section_target,
        repository_paths=repository_paths,
    )
    output_pdf = output_html.parent / "slides.pdf"
    export_presentation_pdf(
        output_html=output_html,
        output_pdf=output_pdf,
        node_binary=node_binary,
        browser_executable=browser_executable,
        puppeteer_module_path=puppeteer_module_path,
        headless=headless,
        viewport_width=viewport_width,
        viewport_height=viewport_height,
    )
    return output_pdf


def build_runtime_tag(
    *,
    output_dir: Path,
    manifest_path: Path,
    runtime_path: Path,
) -> str:
    manifest_rel = relative_posix_path(output_dir, manifest_path)
    runtime_rel = relative_posix_path(output_dir, runtime_path)
    return f'<script src="{runtime_rel}" data-manifest="{manifest_rel}"></script>\n'


def run_quarto_render(
    *,
    rendered_qmd: Path,
    output_html: Path,
) -> None:
    output_html.parent.mkdir(parents=True, exist_ok=True)
    working_dir = rendered_qmd.parent
    output_dir_rel = Path(os.path.relpath(output_html.parent, start=working_dir))
    subprocess.run(
        [
            "quarto",
            "render",
            rendered_qmd.name,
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


def copy_presentation_support_files(*, source_section_dir: Path, illustration_dir: Path, output_dir: Path) -> None:
    figures_dir = source_section_dir / "figures"
    if figures_dir.is_dir():
        destination = output_dir / "figures"
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(figures_dir, destination)

    copy_tree_if_exists(
        source=illustration_dir / "assets",
        destination=output_dir / "assets",
    )
    copy_file_if_exists(
        source=illustration_dir / "styles" / "reveal.css",
        destination=output_dir / "styles" / "reveal.css",
    )


def copy_tree_if_exists(*, source: Path, destination: Path) -> None:
    if not source.is_dir():
        return
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(source, destination)


def copy_file_if_exists(*, source: Path, destination: Path) -> None:
    if not source.is_file():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def rewrite_presentation_asset_paths(*, output_html: Path) -> None:
    html = output_html.read_text(encoding="utf-8")
    updated = html.replace(
        "../../../../illustration/styles/reveal.css",
        "styles/reveal.css",
    )
    if updated != html:
        output_html.write_text(updated, encoding="utf-8")


def inject_audio_runtime(*, output_html: Path, runtime_tag: str) -> None:
    html = output_html.read_text(encoding="utf-8")
    runtime_script = runtime_tag.strip()
    if runtime_script in html:
        return
    if "</body>" not in html:
        raise ValueError(f"rendered HTML does not contain </body>: {output_html}")
    output_html.write_text(html.replace("</body>", f"{runtime_script}\n</body>"), encoding="utf-8")
