# Course Video Pipeline

This repository owns narration generation and render-ready slide preparation for
the course content in `../illustration`.

## Scope

- read `video-lesson-slides.qmd` from `../illustration`
- extract slide notes into narration units
- call the adjacent `../tts` project for audio synthesis
- write generated artifacts under this repository

Generated outputs are organized by section slug under `artifacts/`.

The code is organized by workflow boundary:

- `src/narration/` owns slide-note extraction, TTS synthesis,
  manifest generation, and render-ready slide output.
- `src/presentation/` owns Reveal/Quarto presentation generation and playback.
- `src/recording/` holds local presentation serving and recording helpers.
- `src/shared/` holds shared CLI, config, path, and data-model logic.
- `src/utils/` holds text helpers.

## Setup

```bash
cd course-video
uv sync
```

The default paths assume this repository sits beside `../illustration` and
`../tts`.

## Usage

Build narration and render-ready slides for all sections:

```bash
uv run narration-build
```

Build one section:

```bash
uv run narration-build \
  --section chapters/chapter-01/sections/01-the-importance-of-backtesting
```

Validate generated outputs without calling TTS:

```bash
uv run narration-build --check
```

Force a section to regenerate even when matching outputs already exist:

```bash
uv run narration-build \
  --section chapters/chapter-01/sections/01-the-importance-of-backtesting \
  --rebuild
```

Use placeholder audio when you want to validate the pipeline without waiting on
full TTS initialization:

```bash
uv run narration-build \
  --section chapters/chapter-01/sections/01-the-importance-of-backtesting \
  --engine placeholder
```

Build the reveal presentation HTML:

```bash
uv run presentation-build \
  --section chapters/chapter-01/sections/01-the-importance-of-backtesting
```

Build all presentations when `--section` is omitted:

```bash
uv run presentation-build
```

Serve all generated presentations from one local server:

```bash
uv run presentation-serve
```

Record all sections when `--section` is omitted:

```bash
uv run presentation-record
```

The command reads from `../illustration` by default and writes generated files
to:

```text
artifacts/
  chapter-01/
    01-the-importance-of-backtesting/
      manifest.json
      narration/
        slide-001.mp3
      video-lesson-slides.auto.qmd
```
