from __future__ import annotations

from pathlib import Path

from recording.runner import run_node_config


def export_presentation_pdf(
    *,
    output_html: Path,
    output_pdf: Path,
    node_binary: Path,
    browser_executable: Path | None,
    puppeteer_module_path: Path | None,
    headless: bool,
    viewport_width: int,
    viewport_height: int,
) -> None:
    script_path = Path(__file__).resolve().parents[1] / "recording" / "puppeteer_export_pdf.js"
    payload = {
        "url": output_html.resolve().as_uri() + "?print-pdf&record=1",
        "output_pdf": str(output_pdf),
        "browser_executable": str(browser_executable) if browser_executable else None,
        "puppeteer_module_path": str(puppeteer_module_path) if puppeteer_module_path else None,
        "headless": headless,
        "viewport": {
            "width": viewport_width,
            "height": viewport_height,
        },
    }
    run_node_config(
        node_binary=node_binary,
        script_path=script_path,
        payload=payload,
    )
