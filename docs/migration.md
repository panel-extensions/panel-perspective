# Migrating from Panel

Panel used to include the `Perspective` pane as `pn.pane.Perspective`. It now lives in `panel-perspective` with the same parameters and behavior.

## Imports

Replace `pn.pane.Perspective` (and `Plugin`, `PerspectiveClickEvent`, `PERSPECTIVE_VERSION`) with imports from `panel_perspective`:

```python
from panel_perspective import PERSPECTIVE_VERSION, Perspective, PerspectiveClickEvent, Plugin
```

## Extension

`pn.extension("perspective")` is no longer required. Perspective 5.12.0, its plugins, themes, and WebAssembly binaries are bundled with `panel-perspective` and loaded on demand the first time a `Perspective` pane is rendered. Declaring `pn.extension("perspective")` still works on Panel versions that discover extensions via the `panel.extensions` entry point.

## JavaScript callbacks and model internals

The pane is now built on Panel's `JSComponent` instead of a custom Bokeh TypeScript model. Parameter values live on the Bokeh model's `data` object:

```python
# Before
widget.jslink(perspective_pane, code={"value": "target.theme = source.value"})

# After
widget.jslink(perspective_pane, code={"value": "target.data.theme = source.value"})
```

`jslink` with a parameter mapping such as `widget.jslink(perspective_pane, value="theme")` and `perspective_pane.controls(jslink=True)` work unchanged.

Code that inspected internal Bokeh model attributes directly should note that:

- The `ColumnDataSource` now lives at `model.data._source` instead of `model.source`.
- The column schema now lives at `model.data._schema` instead of `model.schema`.
- Viewer configuration parameters live on `model.data.<param>` instead of `model.<param>`.
- `PerspectiveClickEvent` is now a lightweight Python event object with the same `config`, `column_names`, and `row` attributes (dispatched through `JSComponent` custom messages instead of a Bokeh `ModelEvent` subclass).
- The `window.perspective` and `window.perspective_viewer` globals are no longer injected on `window` because Perspective is imported as an ES module inside the compiled bundle.
