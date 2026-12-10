# panel-perspective

Interactive data grids, pivot tables, and WebGL charts in [Panel](https://panel.holoviz.org/) apps and notebooks, powered by [Perspective](https://perspective-dev.github.io/).

`panel-perspective` is the standalone home of the `Perspective` pane that used to ship with Panel core.

![Perspective example](assets/Perspective.webp)

## Features

- Render datasets from Python dictionaries, pandas DataFrames, Polars DataFrames, or PyArrow Tables
- Interactive pivoting (`group_by`, `split_by`), filtering (`filters`), sorting (`sort`), aggregations (`aggregates`), and computed columns (`expressions`)
- Datagrid and WebGL chart plugins (`datagrid`, `d3_y_bar`, `d3_y_line`, `d3_xy_scatter`, `box`, `density`, `map_scatter`, and more)
- 16 built-in themes following `pn.config.theme` by default
- Efficient incremental data updates with `stream()` and `patch()` backed by a Bokeh `ColumnDataSource`
- Click callbacks via `on_click()` delivering `PerspectiveClickEvent` objects
- Ahead-of-time compiled ESM bundle with local static WebAssembly and CSS assets served directly by Panel and Jupyter, plus automatic inline WASM embedding for offline `save(..., resources="inline")` exports

## Installation

Install via `pip`:

```bash
pip install panel-perspective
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

The [reference notebook](https://github.com/panel-extensions/panel-perspective/blob/main/examples/reference/Perspective.ipynb) documents every parameter and method of the `Perspective` pane, and the [streaming guide](streaming.md) shows how to stream live updates.
Code written against `pn.pane.Perspective` mostly needs an import change; see [Migrating from Panel](migration.md).
