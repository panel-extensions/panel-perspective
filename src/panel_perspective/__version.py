"""Read the version shipped in this package, including vendored copies."""

from importlib.metadata import PackageNotFoundError, version

try:
    from ._version import __version__
except ModuleNotFoundError:
    try:
        __version__ = version("panel-perspective")
    except PackageNotFoundError:
        __version__ = "0.0.0+unknown"

__all__ = ("__version__",)
