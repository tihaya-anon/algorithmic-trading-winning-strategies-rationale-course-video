from .cli import CliError, cli_console
from .config import (
    DEFAULT_FORMAT,
    DEFAULT_MODEL,
    DEFAULT_PADDING_MS,
    DEFAULT_VOICE,
    HEADING_RE,
    NOTES_BLOCK_START,
    BLOCK_END,
    PRESENTATION_RUNTIME_NAME,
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
