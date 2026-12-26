import os
import shutil
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path
from zipfile import ZipFile

import pytest


@pytest.mark.skipif(
    not all(shutil.which(tool) for tool in ("npm", "esbuild"))
    or not all(find_spec(module) for module in ("build", "hatchling", "hatch_vcs")),
    reason="Requires the wheel and frontend build tools",
)
def test_vendored_wheel(tmp_path):
    """An unpacked wheel must work without its dist-info or original import name."""
    root = Path(__file__).parents[1]
    project = tmp_path / "project"
    shutil.copytree(root / "src", project / "src", ignore=shutil.ignore_patterns("dist", "_version.py", "__pycache__"))
    for name in ("pyproject.toml", "hatch_build.py", "README.md", "LICENSE.txt"):
        shutil.copy(root / name, project)
    subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--no-isolation"],
        cwd=project, check=True, env={**os.environ, "SETUPTOOLS_SCM_PRETEND_VERSION": "0.8.9"},
    )
    wheel, = (project / "dist").glob("*.whl")
    vendor = tmp_path / "hostpkg" / "_vendor"
    with ZipFile(wheel) as archive:
        for name in archive.namelist():
            if name.startswith("panel_perspective/"):
                archive.extract(name, vendor)

    subprocess.run([sys.executable, "-c", """
import sys
from urllib.request import urlopen

from panel.io.state import state
from panel.tests.util import serve_and_wait

from hostpkg._vendor.panel_perspective import Perspective, __version__
from hostpkg._vendor.panel_perspective.panes import DIST_PATH

assert __version__ == '0.8.9'
assert Perspective._bundle_path == DIST_PATH / 'panel-perspective.bundle.js'
assert Perspective._bundle_path.is_file()
assert len(list((DIST_PATH / 'wasm').glob('*.wasm'))) == 3
assert (DIST_PATH / 'css/themes.css').is_file()
assert 'panel_perspective' not in sys.modules
pane = Perspective({'x': [1]})
try:
    port = serve_and_wait(pane)
    base = f'http://127.0.0.1:{port}/static/extensions/panel-perspective/'
    for path in DIST_PATH.rglob('*'):
        if not path.is_file():
            continue
        with urlopen(base + path.relative_to(DIST_PATH).as_posix(), timeout=10) as response:
            assert response.read() == path.read_bytes()
            if path.suffix == '.wasm':
                assert response.headers.get_content_type() == 'application/wasm'
finally:
    state.reset()
"""], cwd=tmp_path, check=True)
