"""Holds fixtures and configuration for the test suite."""

from unittest.mock import patch

import pytest
from panel.config import config
from panel.io.resources import EXTENSION_CDN
from panel.tests.conftest import comm, document, server_cleanup, server_document  # noqa: F401

from panel_perspective import Perspective
from panel_perspective._bundle import Assets
from panel_perspective.panes import DIST_PATH


@pytest.fixture
def assets(monkeypatch, request):
    """Use a known build version independently of the checkout's tag."""
    monkeypatch.setenv("PANEL_INLINE", "false")
    monkeypatch.delenv("BOKEH_RESOURCES", raising=False)
    monkeypatch.setattr(config, "autoreload", False)
    with patch.dict(EXTENSION_CDN):
        EXTENSION_CDN.pop(DIST_PATH, None)
        assets = Assets("panel-perspective", DIST_PATH, getattr(request, "param", "0.1.0"))
        monkeypatch.setattr(Perspective, "_assets", assets)
        yield assets


optional_markers = {
    "ui": {
        "help": "Runs UI related tests",
        "marker-descr": "UI test marker",
        "skip-reason": "Test only runs with the --ui option.",
    },
}


@pytest.fixture(autouse=True)
def stop_servers(server_cleanup):  # noqa: F811
    """Stop the servers a test started, so their threads do not block interpreter exit."""
    yield


@pytest.fixture(autouse=True)
def reset_design():
    """Isolate tests from a global design or theme set by an earlier test or import."""
    design, theme = config.design, config.theme
    config.design = None
    config.theme = "default"
    yield
    config.design = design
    config.theme = theme


def pytest_addoption(parser):
    """Add extra command line options."""
    for marker, info in optional_markers.items():
        parser.addoption(f"--{marker}", action="store_true", default=False, help=info["help"])


def pytest_configure(config):
    """Add extra markers."""
    for marker, info in optional_markers.items():
        config.addinivalue_line("markers", "{}: {}".format(marker, info["marker-descr"]))


def pytest_collection_modifyitems(config, items):
    skipped, selected = [], []
    markers = [m for m in optional_markers if config.getoption(f"--{m}")]
    empty = not markers
    for item in items:
        if empty and any(m in item.keywords for m in optional_markers):
            skipped.append(item)
        elif empty:
            selected.append(item)
        elif not empty and any(m in item.keywords for m in markers):
            selected.append(item)
        else:
            skipped.append(item)

    config.hook.pytest_deselected(items=skipped)
    items[:] = selected
