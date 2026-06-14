from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path


def capture_presentation_frames(
    *,
    node_binary: Path,
    script_path: Path,
    url: str,
    frames_dir: Path,
    browser_executable: Path | None,
    puppeteer_module_path: Path | None,
    headless: bool,
    viewport_width: int,
    viewport_height: int,
) -> None:
    payload = {
        "url": url,
        "frames_dir": str(frames_dir),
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


def wait_for_presentation_finish(
    *,
    node_binary: Path,
    script_path: Path,
    url: str,
    browser_executable: Path | None,
    puppeteer_module_path: Path | None,
    headless: bool,
    viewport_width: int,
    viewport_height: int,
) -> None:
    payload = {
        "url": url,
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


def run_node_config(
    *,
    node_binary: Path,
    script_path: Path,
    payload: dict,
) -> None:
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False) as config_file:
        config_path = Path(config_file.name)
        config_file.write(json.dumps(payload, ensure_ascii=False))

    try:
        subprocess.run(
            [str(node_binary), str(script_path), str(config_path)],
            check=True,
        )
    finally:
        config_path.unlink(missing_ok=True)
