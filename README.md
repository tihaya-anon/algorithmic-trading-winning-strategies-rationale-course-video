# Course Video Pipeline

This repository owns narration generation and render-ready slide preparation for
the course content in `../illustration`.

## Scope

- read `video-lesson-slides.qmd` from `../illustration`
- extract slide notes into narration units
- call the adjacent `../tts` project for audio synthesis
- write generated artifacts under this repository

Generated outputs are organized by section slug under `artifacts/`.

## Setup

```bash
cd course-video
uv sync
```

## Usage

Build narration and render-ready slides for all sections:

```bash
uv run build-slide-narration
```

Build one section:

```bash
uv run build-slide-narration \
  --section chapters/chapter-01/sections/01-the-importance-of-backtesting
```

Validate generated outputs without calling TTS:

```bash
uv run build-slide-narration --check
```

The command reads from `../illustration` by default and writes generated files
to:

```text
artifacts/
  chapter-01/
    01-the-importance-of-backtesting/
      manifest.json
      video-lesson-slides.auto.qmd
      slide-001.mp3
```
