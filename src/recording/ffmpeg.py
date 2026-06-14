from __future__ import annotations

import json
import subprocess
from pathlib import Path

from shared import RECORDING_TITLE_HOLD_MS


def compose_section_video(
    *,
    output_dir: Path,
    manifest_path: Path,
    ffmpeg_binary: Path,
) -> Path:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    slides = manifest.get("slides", [])
    frames_dir = output_dir / "frames"
    segments_dir = output_dir / "segments"
    segments_dir.mkdir(parents=True, exist_ok=True)

    title_segment = segments_dir / "slide-000.mp4"
    ensure_exists(frames_dir / "slide-000.png", "recording title frame")
    create_still_video_segment(
        image_path=frames_dir / "slide-000.png",
        audio_path=None,
        output_path=title_segment,
        duration_seconds=RECORDING_TITLE_HOLD_MS / 1000,
        ffmpeg_binary=ffmpeg_binary,
    )

    segment_paths = [title_segment]
    for slide in slides:
        index = int(slide["index"])
        image_path = frames_dir / f"slide-{index:03d}.png"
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
    subprocess.run(
        [
            str(ffmpeg_binary),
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
        check=True,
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
        subprocess.run(
            [
                str(ffmpeg_binary),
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
                "format=yuv420p",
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
            check=True,
        )
        return

    subprocess.run(
        [
            str(ffmpeg_binary),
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
            "format=yuv420p",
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
        check=True,
    )
