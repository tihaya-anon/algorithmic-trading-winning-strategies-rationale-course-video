from __future__ import annotations

import json
import subprocess
from pathlib import Path

SEGMENT_AUDIO_SAMPLE_RATE = 44100
SEGMENT_AUDIO_CHANNELS = 2
FFMPEG_LOGLEVEL = "error"
FFMPEG_VIDEO_FILTER = "scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p"


def export_presentation_pdf(
    *,
    node_binary: Path,
    script_path: Path,
    url: str,
    output_pdf: Path,
    browser_executable: Path | None,
    puppeteer_module_path: Path | None,
    headless: bool,
    viewport_width: int,
    viewport_height: int,
    run_node_config,
) -> None:
    payload = {
        "url": url,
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


def rasterize_pdf_to_frames(
    *,
    pdf_path: Path,
    frames_dir: Path,
    pdftoppm_binary: Path,
) -> list[Path]:
    frames_dir.mkdir(parents=True, exist_ok=True)
    prefix = frames_dir / "page"
    subprocess.run(
        [
            str(pdftoppm_binary),
            "-png",
            str(pdf_path),
            str(prefix),
        ],
        check=True,
    )

    generated = sorted(frames_dir.glob("page-*.png"))
    if not generated:
        raise FileNotFoundError(f"no PNG frames generated from PDF: {pdf_path}")

    ordered_frames: list[Path] = []
    for index, frame in enumerate(generated):
        target = frames_dir / f"slide-{index:03d}.png"
        frame.replace(target)
        ordered_frames.append(target)
    return ordered_frames


def compose_section_video(
    *,
    output_dir: Path,
    manifest_path: Path,
    ffmpeg_binary: Path,
) -> Path:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    slides = manifest.get("slides", [])
    frames_dir = output_dir / "frames"
    frames = sorted(frames_dir.glob("slide-*.png"))
    if not frames:
        raise FileNotFoundError(f"missing recording frames in {output_dir / 'frames'}")

    segments_dir = output_dir / "segments"
    segments_dir.mkdir(parents=True, exist_ok=True)
    segment_paths: list[Path] = []
    if len(frames) != len(slides):
        raise ValueError(
            f"frame count does not match manifest: {len(frames)} frame(s) for {len(slides)} narration slide(s)"
        )

    for slide in slides:
        index = int(slide["index"])
        image_path = frames_dir / f"slide-{index - 1:03d}.png"
        audio_path = manifest_path.parent / str(slide["audio"])
        output_path = segments_dir / f"slide-{index:03d}.mp4"
        ensure_exists(image_path, f"recording frame for slide {index}")
        ensure_exists(audio_path, f"audio for slide {index}")
        create_still_video_segment(
            image_path=image_path,
            audio_path=audio_path,
            output_path=output_path,
            duration_seconds=int(slide["autoslide_ms"]) / 1000,
            ffmpeg_binary=ffmpeg_binary,
        )
        segment_paths.append(output_path)

    concat_file = output_dir / "segments.txt"
    concat_file.write_text(
        "\n".join(f"file '{segment_path.resolve().as_posix()}'" for segment_path in segment_paths) + "\n",
        encoding="utf-8",
    )

    output_video = output_dir / "section.mp4"
    run_ffmpeg(
        ffmpeg_binary=ffmpeg_binary,
        args=[
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_file),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(output_video),
        ],
    )
    return output_video


def ensure_exists(path: Path, label: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"missing {label}: {path}")


def create_still_video_segment(
    *,
    image_path: Path,
    audio_path: Path | None,
    output_path: Path,
    duration_seconds: float,
    ffmpeg_binary: Path,
) -> None:
    if audio_path is None:
        run_ffmpeg(
            ffmpeg_binary=ffmpeg_binary,
            args=[
                "-y",
                "-loop",
                "1",
                "-i",
                str(image_path),
                "-f",
                "lavfi",
                "-i",
                "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-t",
                f"{duration_seconds:.3f}",
                "-vf",
                FFMPEG_VIDEO_FILTER,
                "-ar",
                str(SEGMENT_AUDIO_SAMPLE_RATE),
                "-ac",
                str(SEGMENT_AUDIO_CHANNELS),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
                str(output_path),
            ],
        )
        return

    run_ffmpeg(
        ffmpeg_binary=ffmpeg_binary,
        args=[
            "-y",
            "-loop",
            "1",
            "-i",
            str(image_path),
            "-i",
            str(audio_path),
            "-shortest",
            "-t",
            f"{duration_seconds:.3f}",
            "-vf",
            FFMPEG_VIDEO_FILTER,
            "-ar",
            str(SEGMENT_AUDIO_SAMPLE_RATE),
            "-ac",
            str(SEGMENT_AUDIO_CHANNELS),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(output_path),
        ],
    )


def ffmpeg_command(*, ffmpeg_binary: Path, args: list[str]) -> list[str]:
    return [
        str(ffmpeg_binary),
        "-loglevel",
        FFMPEG_LOGLEVEL,
        *args,
    ]


def run_ffmpeg(*, ffmpeg_binary: Path, args: list[str]) -> None:
    command = ffmpeg_command(ffmpeg_binary=ffmpeg_binary, args=args)
    try:
        subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or "").strip()
        stdout = (exc.stdout or "").strip()
        details = stderr or stdout or "ffmpeg failed without stderr output"
        raise RuntimeError(f"ffmpeg failed: {details}") from exc
