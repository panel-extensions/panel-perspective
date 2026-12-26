from io import BytesIO

import panel.io.resources as resources
import pytest
from bokeh.resources import CDN, INLINE
from panel.config import config
from panel.io.resources import set_resource_mode

from panel_perspective import PERSPECTIVE_VERSION, Perspective

pytestmark = pytest.mark.parametrize("assets", ["0.1.0rc1", "0.1.0.post1+g1234567"], indirect=True)

# The base64 prefix of the WebAssembly magic and version bytes.
WASM_HEADER = "AGFzbQEAAAA"


def _urls(model):
    return [getattr(sheet, "url", sheet) for sheet in model.stylesheets]


def test_notebook(assets, document, comm):
    model = Perspective({"x": [1]}).get_root(document, comm)
    assert model.data._wasm_bundle is None
    if assets.version == "0.1.0rc1":
        base = "https://cdn.holoviz.org/panel-perspective/v0.1.0rc1"
        assert model.bundle == "url"
        assert model.esm == f"{base}/panel-perspective.bundle.js"
        assert f"{base}/css/themes.css" in _urls(model)
        assert model.importmap == {}
        assert not model.data.esm_constants
    else:
        assert model.bundle != "url"
        assert "pnx-perspective-viewer" in model.esm.source
        assert model.data.esm_constants == {"perspective_version": PERSPECTIVE_VERSION, "npm_cdn": config.npm_cdn}
        assert assets.dist not in resources.EXTENSION_CDN


def test_inline_notebook(assets, document, comm, monkeypatch):
    monkeypatch.setenv("PANEL_INLINE", "true")
    model = Perspective({"x": [1]}).get_root(document, comm)
    assert model.bundle != "url"
    assert model.data._wasm_bundle is not None
    assert f"{assets.cdn}/css/themes.css" not in _urls(model)


def test_jupyter_server(assets, document, comm, monkeypatch):
    monkeypatch.setattr(resources, "NOTEBOOK_RESOURCES", True)
    monkeypatch.setattr(resources, "jupyter_endpoint_available", lambda: True)
    monkeypatch.setattr(resources, "jupyter_endpoint_root", lambda: "http://localhost:8888/panel-preview/")
    model = Perspective({"x": [1]}).get_root(document, comm)
    assert model.bundle == "url"
    assert model.esm.startswith("http://localhost:8888/panel-preview/static/extensions/panel-perspective/panel-perspective.bundle.js?")
    assert model.data._wasm_bundle is None
    assert f"{assets.cdn}/css/themes.css" not in _urls(model)


@pytest.mark.parametrize("mode", ["server", "cdn"])
def test_server(assets, server_document, mode):
    with set_resource_mode(mode):
        model = Perspective({"x": [1]}).get_root(server_document)
    assert model.bundle == "url"
    assert model.esm.startswith("./static/extensions/panel-perspective/panel-perspective.bundle.js?")
    assert model.data._wasm_bundle is None
    assert any(url.startswith("static/extensions/panel-perspective/css/themes.css") for url in _urls(model) if isinstance(url, str))


@pytest.mark.parametrize("inline", ["true", "false"])
def test_save_cdn(assets, inline, monkeypatch):
    monkeypatch.setenv("PANEL_INLINE", inline)
    out = BytesIO()
    Perspective({"x": [1, 2]}).save(out, resources=CDN)
    html = out.getvalue().decode()
    assert WASM_HEADER not in html
    if assets.version == "0.1.0rc1":
        assert f"{assets.cdn}/{assets.bundle.name}" in html
        assert f"{assets.cdn}/css/themes.css" in html
        assert len(out.getvalue()) < 50_000
    else:
        assert assets.cdn not in html
        assert "pnx-perspective-viewer" in html


def test_save_inline(assets):
    out = BytesIO()
    Perspective({"x": [1]}).save(out, resources=INLINE)
    html = out.getvalue().decode()
    assert assets.cdn not in html
    assert "pnx-perspective-viewer" in html
    assert "--psp-theme-name" in html
    assert WASM_HEADER in html
