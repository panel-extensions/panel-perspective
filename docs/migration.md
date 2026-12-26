# Migrating from Panel

If you use `pn.pane.Perspective`, you can switch to `panel-perspective` without changing the parameters, methods or click callbacks in your Python code.

## Imports

Replace `pn.pane.Perspective` (and `Plugin`, `PerspectiveClickEvent`, `PERSPECTIVE_VERSION`) with imports from `panel_perspective`:

```python
from panel_perspective import PERSPECTIVE_VERSION, Perspective, PerspectiveClickEvent, Plugin
```

## Extension

`pn.extension("perspective")` is no longer required. Perspective 5.12.0, its plugins, themes, and WebAssembly binaries are bundled with `panel-perspective` and loaded on demand the first time a `Perspective` pane is rendered. Declaring `pn.extension("perspective")` still works on Panel versions that discover extensions via the `panel.extensions` entry point.

## Saved HTML and notebooks

Released versions load the viewer, themes and WebAssembly files from the HoloViz CDN for `save(..., resources="cdn")` and notebooks without the Panel server extension. Panel servers and the Jupyter server extension use local files. For a self-contained export, use `save(..., resources="inline")`. Development versions have no CDN release, so CDN exports embed the script and fetch WebAssembly from the configured npm CDN.

## JavaScript callbacks and model internals

The pane uses Panel's `JSComponent`. JavaScript callbacks now access parameter values on the Bokeh model's `data` object:

```python
# Before
widget.jslink(perspective_pane, code={"value": "target.theme = source.value"})

# After
widget.jslink(perspective_pane, code={"value": "target.data.theme = source.value"})
```

`jslink` with a parameter mapping such as `widget.jslink(perspective_pane, value="theme")` and `perspective_pane.controls(jslink=True)` work unchanged.

If your code reads the Bokeh model directly, update these paths:

| Value | Old path | New path |
| --- | --- | --- |
| ColumnDataSource | `model.source` | `model.data._source` |
| Column schema | `model.schema` | `model.data._schema` |
| Viewer parameters | `model.<param>` | `model.data.<param>` |

`PerspectiveClickEvent` is now a Python object with the same `config`, `column_names` and `row` attributes. The viewer sends clicks through `JSComponent` messages rather than Bokeh model events.

The compiled bundle imports Perspective as an ES module, so `window.perspective` and `window.perspective_viewer` are no longer available.
