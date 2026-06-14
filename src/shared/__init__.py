from .cli import APP_LOG_PATH, CliError, ERROR_LOG_PATH, cli_console, log_app, log_error
from .config import (
    DEFAULT_FORMAT,
    DEFAULT_MODEL,
    DEFAULT_PADDING_MS,
    DEFAULT_VOICE,
    HEADING_RE,
    NOTES_BLOCK_START,
    BLOCK_END,
    PRESENTATION_RUNTIME_NAME,
    RECORDING_TITLE_HOLD_MS,
    SCHEMA,
    VIDEO_AUTO_SLIDE_FALLBACK_MS,
)
from .models import BuildOptions, RenderedSlideTiming, RepositoryPaths, SectionTarget, SlideNotes
from .paths import (
    build_section_target,
    discover_section_targets,
    resolve_path,
    resolve_repository_paths,
    resolve_section_file,
    validate_build_options,
    validate_repository_paths,
)
