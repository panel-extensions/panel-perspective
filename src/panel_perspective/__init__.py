"""
panel-perspective renders interactive Perspective grids and charts in Panel.
"""
from .__version import __version__  # noqa: F401
from .panes import (
    DEFAULT_THEME,
    PERSPECTIVE_VERSION,
    THEMES,
    Perspective,
    PerspectiveClickEvent,
    Plugin,
)

__all__ = (
    "DEFAULT_THEME",
    "PERSPECTIVE_VERSION",
    "THEMES",
    "Perspective",
    "PerspectiveClickEvent",
    "Plugin",
    "__version__",
)
