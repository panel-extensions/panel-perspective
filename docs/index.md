# panel-perspective

Interactive data grids, pivot tables, and WebGL charts in [Panel](https://panel.holoviz.org/) apps and notebooks, powered by [Perspective](https://perspective-dev.github.io/).

`panel-perspective` provides the `Perspective` pane as a standalone package. It requires Python 3.12 or later and Panel 1.11 or later.

![Perspective example](assets/Perspective.webp)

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

The [reference notebook](https://github.com/panel-extensions/panel-perspective/blob/main/examples/reference/Perspective.ipynb) documents every parameter and method of the `Perspective` pane, and the [streaming guide](streaming.md) shows how to stream live updates.
Code written against `pn.pane.Perspective` mostly needs an import change; see [Migrating from Panel](migration.md).
