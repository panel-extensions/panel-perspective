# panel-perspective

[![CI](https://img.shields.io/github/actions/workflow/status/panel-extensions/panel-perspective/test.yml?style=flat-square&branch=main)](https://github.com/panel-extensions/panel-perspective/actions/workflows/test.yml)
[![conda-forge](https://img.shields.io/conda/vn/conda-forge/panel-perspective?logoColor=white&logo=conda-forge&style=flat-square)](https://prefix.dev/channels/conda-forge/packages/panel-perspective)
[![pypi-version](https://img.shields.io/pypi/v/panel-perspective.svg?logo=pypi&logoColor=white&style=flat-square)](https://pypi.org/project/panel-perspective)
[![python-version](https://img.shields.io/pypi/pyversions/panel-perspective?logoColor=white&logo=python&style=flat-square)](https://pypi.org/project/panel-perspective)

Interactive data grids, pivot tables, and WebGL charts in [Panel](https://panel.holoviz.org/) apps and notebooks, powered by [Perspective](https://perspective-dev.github.io/).

`panel-perspective` provides the `Perspective` pane as a standalone package. It requires Python 3.12 or later and Panel 1.11 or later.

![Perspective example](docs/assets/Perspective.webp)

## Features

- Render datasets from Python dictionaries, pandas DataFrames, Polars DataFrames, or PyArrow Tables
- Interactive pivoting (`group_by`, `split_by`), filtering (`filters`), sorting (`sort`), aggregations (`aggregates`), and computed columns (`expressions`)
- Datagrid and WebGL chart plugins (`datagrid`, `d3_y_bar`, `d3_y_line`, `d3_xy_scatter`, `box`, `density`, `map_scatter`, and more)
- 16 built-in themes following `pn.config.theme` by default
- Efficient incremental data updates with `stream()` and `patch()` backed by a Bokeh `ColumnDataSource`
- Click callbacks via `on_click()` delivering `PerspectiveClickEvent` objects

## Installation

Install with `pip`. The example below also uses pandas:

```bash
pip install panel-perspective pandas
```

## Usage

```python
import pandas as pd
import panel as pn

from panel_perspective import Perspective

pn.extension()

df = pd.DataFrame({
    "A": [0.0, 1.0, 2.0, 3.0, 4.0],
    "B": [0.0, 1.0, 0.0, 1.0, 0.0],
    "C": ["foo1", "foo2", "foo3", "foo4", "foo5"],
})

pane = Perspective(
    df,
    plugin="datagrid",
    theme="pro-dark",
    height=400,
    sizing_mode="stretch_width",
)
pane.servable()
```

Put the code in `app.py` and serve it with `panel serve app.py`, or run it in a notebook.

## Saving HTML

Panel servers and the Panel Jupyter server extension serve the viewer, themes and WebAssembly files from the installed package. Other notebooks and HTML exports with CDN resources load the files for the installed release from the HoloViz CDN.

```python
pane.save("table.html", resources="cdn")
pane.save("offline.html", resources="inline")
```

Use inline resources to open the file without a network connection. Both exports include the data, but Python callbacks need a running Python session.

See the [reference notebook](examples/reference/Perspective.ipynb) for examples covering column formatting, timezones, streaming, patching, click events, and interactive controls.

## Migrating from `pn.pane.Perspective`

`Perspective` keeps the same parameters and behavior as `pn.pane.Perspective`, so most code only needs an import change:

```python
# Before
import panel as pn
pn.extension("perspective")
pn.pane.Perspective(...)

# After
from panel_perspective import Perspective
Perspective(...)
```

`pn.extension("perspective")` is no longer required because Perspective is bundled with the pane and loaded on demand. See [docs/migration.md](docs/migration.md) for details on JavaScript callbacks and model structure changes.

## Development

The frontend lives in `src/panel_perspective/models/perspective.js` and is compiled together with `@perspective-dev` 5.12.0 into `src/panel_perspective/dist/panel-perspective.bundle.js` alongside the CSS and WebAssembly assets. With [pixi](https://pixi.sh):

```bash
pixi run postinstall        # editable install
pixi run compile            # build dist/ bundle, CSS, and WASM assets
pixi run test               # unit tests
pixi run -e test-ui test-ui # Playwright UI tests
```

Use `pixi run compile-dev` to rebuild the bundle whenever the JavaScript changes.

## License

`panel-perspective` is released under the BSD 3-Clause license. Perspective is distributed under the Apache 2.0 license.
