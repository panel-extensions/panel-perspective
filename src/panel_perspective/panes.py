"""
Perspective pane built on Panel's JSComponent and @perspective-dev ESM/WASM packages.
"""
from __future__ import annotations

import base64
import datetime as dt
import functools
import hashlib
import json
import mimetypes
import os
import sys
import typing as t
from enum import Enum
from functools import partial
from pathlib import Path
from weakref import WeakKeyDictionary

import bokeh.core.properties as bp
import numpy as np
import param
from bokeh.embed.bundle import extension_dirs
from bokeh.models import ColumnDataSource
from panel.config import config
from panel.custom import JSComponent
from panel.io.document import hold
from panel.io.resources import get_resource_mode
from panel.io.state import state
from panel.models.esm import ESMBundle
from panel.pane.base import Pane
from panel.reactive import Reactive, ReactiveData
from panel.util import classproperty, datetime_types, updating
from panel.util.dataframe import (
    column_names,
    is_dataframe,
    is_indexless,
    to_column_data,
    to_narwhals,
)

from .__version import __version__

if t.TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from bokeh.document import Document
    from bokeh.model import Model
    from pyviz_comms import Comm

    SortLiteral = t.Literal["asc", "desc"]

PERSPECTIVE_VERSION = "5.12.0"

DEFAULT_THEME = "pro"

THEMES = [
    "blueprint", "botanical", "dracula", "eggplant", "gruvbox", "gruvbox-dark",
    "ledger", "material", "material-dark", "monokai", "nord", "phosphor", "pro",
    "pro-dark", "solarized", "solarized-dark", "vaporwave", "velvet",
]

BASE_PATH = Path(__file__).parent
DIST_PATH = BASE_PATH / "dist"
MODELS_PATH = BASE_PATH / "models"

extension_dirs["panel-perspective"] = DIST_PATH
mimetypes.add_type("application/wasm", ".wasm")

_STRETCH_HEIGHT = ("stretch_height", "stretch_both", "scale_height", "scale_both")

_INLINE_WASM_BUNDLES: WeakKeyDictionary[Document, ESMBundle] = WeakKeyDictionary()


@functools.cache
def _inline_wasm_payload() -> str:
    wasm_dir = DIST_PATH / "wasm"
    payload: dict[str, str] = {}
    for key, filename in (
        ("viewer", "perspective-viewer.wasm"),
        ("server", "perspective-server.wasm"),
        ("migrate", "perspective-migrate.wasm"),
    ):
        path = wasm_dir / filename
        if path.is_file():
            payload[key] = base64.b64encode(path.read_bytes()).decode("ascii")
    return json.dumps(payload)


def _shared_wasm_bundle(doc: Document | None) -> ESMBundle | None:
    payload = _inline_wasm_payload()
    if payload == "{}":
        return None
    if doc is None:
        return ESMBundle(source=payload)
    shared = _INLINE_WASM_BUNDLES.get(doc)
    if shared is None or shared.document not in (None, doc):
        shared = _INLINE_WASM_BUNDLES[doc] = ESMBundle(source=payload)
    return shared


class PerspectiveClickEvent:
    """
    Event emitted when a row or cell in a `Perspective` viewer is clicked.
    """

    event_name = "perspective-click"

    def __init__(
        self,
        config: dict[str, t.Any],
        column_names: list[str],
        row: dict[str, t.Any],
    ) -> None:
        self.config = config
        self.column_names = column_names
        self.row = row

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(config={self.config}, "
            f"column_names={self.column_names}, row={self.row})"
        )


class Plugin(Enum):
    """The plugins (grids/charts) available in Perspective. Pass these into
    the `plugin` arg in `Perspective`.
    """

    HYPERGRID = "hypergrid"
    GRID = "datagrid"
    # The d3_ names predate the WebGL charts that replaced d3fc upstream and
    # are kept so existing code keeps working.
    YBAR_D3 = "d3_y_bar"
    XBAR_D3 = "d3_x_bar"
    XYLINE_D3 = "d3_xy_line"
    YLINE_D3 = "d3_y_line"
    YAREA_D3 = "d3_y_area"
    YSCATTER_D3 = "d3_y_scatter"
    XYSCATTER_D3 = "d3_xy_scatter"
    TREEMAP_D3 = "d3_treemap"
    SUNBURST_D3 = "d3_sunburst"
    HEATMAP_D3 = "d3_heatmap"
    CANDLESTICK = "d3_candlestick"
    CANDLESTICK_D3 = "d3_candlestick"  # noqa: PIE796
    OHLC = "d3_ohlc"
    OHLC_D3 = "d3_ohlc"  # noqa: PIE796
    BOX = "box"
    DENSITY = "density"
    MAP_SCATTER = "map_scatter"
    MAP_LINE = "map_line"
    MAP_DENSITY = "map_density"

    @staticmethod
    def options() -> list[str]:
        """
        Returns the list of options of the PerspectiveViewer, like Hypergrid, Grid etc.

        Returns
        -------
        options: list
          A list of available options
        """
        return [c.value for c in Plugin]


def deconstruct_pandas(data, kwargs=None):
    """
    Given a dataframe, flatten it by resetting the index and memoizing
    the pivots that were applied.

    This code was copied from the Perspective repository and is
    reproduced under Apache 2.0 license. See the original at:

    https://github.com/finos/perspective/blob/master/python/perspective/perspective/core/data/pd.py

    Parameters
    ----------
    data: (pandas.DataFrame)
      A Pandas DataFrame to parse

    Returns
    -------
    data: pandas.DataFrame
      A flattened version of the DataFrame
    kwargs: dict
      A dictionary containing optional members `columns`,
      `group_by`, and `split_by`.
    """
    import pandas as pd

    kwargs = {"columns": [], "group_by": [], "split_by": []}

    if isinstance(data.index, pd.PeriodIndex):
        data.index = data.index.to_timestamp()

    if isinstance(data, pd.DataFrame):
        if hasattr(pd, "CategoricalDtype"):
            for k, v in data.dtypes.items():
                if isinstance(v, pd.CategoricalDtype):
                    data[k] = data[k].astype(str)

    if (
        isinstance(data, pd.DataFrame)
        and isinstance(data.columns, pd.MultiIndex)
        and isinstance(data.index, pd.MultiIndex)
    ):
        kwargs["group_by"].extend([str(c) for c in data.index.names])

        if None in data.columns.names:
            existent = kwargs["group_by"] + data.columns.names
            for c in data.columns.names:
                if c is not None:
                    kwargs["split_by"].append(c)
                    data = data.stack()
            data = pd.DataFrame(data).reset_index()

            for new_column in data.columns:
                if new_column not in existent:
                    kwargs["columns"].append(new_column)
        else:
            for _ in kwargs["group_by"]:
                data = data.unstack()
            data = pd.DataFrame(data)

        i = 0
        new_names = list(data.index.names)
        for j, val in enumerate(data.index.names):
            if val is None:
                new_names[j] = "index" if i == 0 else f"index-{i}"
                i += 1
            else:
                if str(val) not in kwargs["group_by"]:
                    kwargs["split_by"].append(str(val))

        data.index.names = new_names
        data = data.reset_index()
        data.columns = [
            str(c)
            if c
            in ["index"]
            + kwargs["group_by"]
            + kwargs["split_by"]
            + kwargs["columns"]
            else "value"
            for c in data.columns
        ]
        kwargs["columns"].extend(
            [
                "value"
                for c in data.columns
                if c
                not in ["index"]
                + kwargs["group_by"]
                + kwargs["split_by"]
                + kwargs["columns"]
            ]
        )
    elif isinstance(data, pd.DataFrame) and isinstance(data.columns, pd.MultiIndex):
        if data.index.name:
            kwargs["group_by"].append(str(data.index.name))
            push_row_pivot = False
        else:
            push_row_pivot = True

        data = pd.DataFrame(data.unstack())

        i = 0
        new_names = list(data.index.names)
        for j, val in enumerate(data.index.names):
            if val is None:
                new_names[j] = "index" if i == 0 else f"index-{i}"
                i += 1
                if push_row_pivot:
                    kwargs["group_by"].append(str(new_names[j]))
            else:
                if str(val) not in kwargs["group_by"]:
                    kwargs["split_by"].append(str(val))

        data.index.names = new_names
        data.columns = [
            str(c)
            if c in ["index"] + kwargs["group_by"] + kwargs["split_by"]
            else "value"
            for c in data.columns
        ]
        kwargs["columns"].extend(
            [
                "value"
                for c in data.columns
                if c not in ["index"] + kwargs["group_by"] + kwargs["split_by"]
            ]
        )

    elif isinstance(data, pd.DataFrame) and isinstance(data.index, pd.MultiIndex):
        kwargs["group_by"].extend(list(data.index.names))
        data = data.reset_index()

    if isinstance(data, pd.DataFrame):
        if "index" not in [str(c).lower() for c in data.columns]:
            data = data.reset_index(col_fill="index")

        if not kwargs["columns"]:
            kwargs["columns"].extend([str(c) for c in data.columns])
            data.columns = kwargs["columns"]

    if isinstance(data, pd.Series):
        flattened = data.reset_index()
        flattened.name = data.name
        flattened.columns = [str(c) for c in flattened.columns]
        data = flattened

    return data, kwargs


class Perspective(JSComponent, Pane, ReactiveData):
    """
    The `Perspective` pane provides an interactive visualization component for
    large, real-time datasets built on the Perspective project.

    Reference: https://panel-extensions.github.io/panel-perspective/

    :Example:

    >>> Perspective(df, plugin='datagrid', theme='pro-dark')
    """

    aggregates = param.Dict(default=None, nested_refs=True, doc="""
      How to aggregate. For example {"x": "distinct count"}""")

    columns: list[str | int] = param.List(default=None, item_type=(str, int), nested_refs=True, doc="""
      A list of source columns to show as columns. For example ["x", "y"]""")  # type: ignore[assignment]

    columns_config = param.Dict(default=None, nested_refs=True, doc="""
      Column configuration allowing specification of formatters, coloring
      and a variety of other attributes for each column.""")

    editable = param.Boolean(default=True, allow_None=True, doc="""
      Whether the cells of the datagrid can be edited. Edits are applied
      to the data in the browser and are not synced back to Python.""")

    expressions = param.ClassSelector(class_=(dict, list), default=None, nested_refs=True, doc="""
      A list of expressions computing new columns from existing columns.
      For example ['"x"+"index"']""")

    split_by: list[str | int] = param.List(default=None, item_type=(str, int), nested_refs=True, doc="""
      A list of source columns to pivot by. For example ["x", "y"]""")  # type: ignore[assignment]

    filters: list[tuple[str | int, str, t.Any] | list[t.Any]] | None = param.List(
        default=None, item_type=(tuple, list), nested_refs=True, doc="""
      How to filter. For example [["x", "<", 3],["y", "contains", "abc"]]""")  # type: ignore[assignment]

    min_width = param.Integer(default=420, bounds=(0, None), allow_None=True, doc="""
        Minimal width of the component (in pixels) if width is adjustable.""")

    object = param.Parameter(doc="""
      The plot data declared as a dictionary of arrays or a DataFrame.""")

    group_by: list[str | int] = param.List(default=None, item_type=(str, int), doc="""
      A list of source columns to group by. For example ["x", "y"]""")  # type: ignore[assignment]

    selectable = param.Boolean(default=True, allow_None=True, doc="""
      Whether rows of the datagrid can be selected, when it is not editable.""")

    sort: list[str | int | tuple[str, SortLiteral] | list[str]] | None = param.List(
        default=None, item_type=(str, int, tuple, list), doc="""
      How to sort. For example [["x","desc"]]""")  # type: ignore[assignment]

    plugin: t.Literal[
        "hypergrid", "datagrid", "d3_y_bar", "d3_x_bar", "d3_xy_line", "d3_y_line",
        "d3_y_area", "d3_y_scatter", "d3_xy_scatter", "d3_treemap", "d3_sunburst",
        "d3_heatmap", "d3_candlestick", "d3_ohlc", "box", "density",
        "map_scatter", "map_line", "map_density",
    ] = param.Selector(default=Plugin.GRID.value, objects=Plugin.options(), doc="""
      The name of a plugin to display the data. For example hypergrid or d3_xy_scatter.""")  # type: ignore[assignment]

    plugin_config = param.Dict(default={}, nested_refs=True, doc="""
      Configuration for the PerspectiveViewerPlugin.""")

    settings = param.Boolean(default=True, doc="""
      Whether to show the settings menu.""")

    theme: t.Literal[
        "blueprint", "botanical", "dracula", "eggplant", "gruvbox", "gruvbox-dark",
        "ledger", "material", "material-dark", "monokai", "nord", "phosphor", "pro",
        "pro-dark", "solarized", "solarized-dark", "vaporwave", "velvet",
    ] = param.Selector(default=DEFAULT_THEME, objects=THEMES, doc="""
      The style of the PerspectiveViewer. For example pro-dark. If not
      provided it follows pn.config.theme, as specified in the
      Perspective.THEME_CONFIGURATION dictionary.""")  # type: ignore[assignment]

    title = param.String(default=None, doc="""
      Title for the Perspective viewer.""")

    _schema = param.Dict(default={}, doc="Column name to Perspective type schema.")

    _source = param.ClassSelector(
        class_=ColumnDataSource, precedence=-1, doc="ColumnDataSource syncing table data."
    )

    _wasm_bundle = param.Parameter(
        default=None, precedence=-1, doc="Shared inline WASM payload for standalone exports."
    )

    _bundle = DIST_PATH / "panel-perspective.bundle.js"

    _esm = MODELS_PATH / "perspective.js"

    _stylesheets = [str(DIST_PATH / "css" / "themes.css")]

    _importmap = {
        "imports": {
            "@perspective-dev/client": f"https://cdn.jsdelivr.net/npm/@perspective-dev/client@{PERSPECTIVE_VERSION}/dist/esm/perspective.js",
            "@perspective-dev/viewer": f"https://cdn.jsdelivr.net/npm/@perspective-dev/viewer@{PERSPECTIVE_VERSION}/dist/esm/perspective-viewer.js",
            "@perspective-dev/viewer-datagrid": f"https://cdn.jsdelivr.net/npm/@perspective-dev/viewer-datagrid@{PERSPECTIVE_VERSION}/dist/esm/perspective-viewer-datagrid.js",
            "@perspective-dev/viewer-charts": f"https://cdn.jsdelivr.net/npm/@perspective-dev/viewer-charts@{PERSPECTIVE_VERSION}/dist/esm/perspective-viewer-charts.js",
        }
    }

    priority: t.ClassVar[float | bool | None] = None

    _data_params: t.ClassVar[list[str]] = ["object"]

    _rename: t.ClassVar[Mapping[str, str | None]] = {
        "object": None,
        "selection": None,
    }

    _rerender_params: t.ClassVar[list[str]] = []

    _updates: t.ClassVar[bool] = True

    THEME_CONFIGURATION: t.ClassVar[dict[str, str]] = {"default": "pro", "dark": "pro-dark"}

    @classmethod
    def applies(cls, object: t.Any) -> float | bool | None:
        if isinstance(object, dict) and all(isinstance(v, (list, np.ndarray)) for v in object.values()):
            return 0 if object else None
        elif "pandas" in sys.modules:
            import pandas as pd

            if isinstance(object, pd.DataFrame):
                return 0
        if is_dataframe(object):
            return 0
        return False

    def __init__(self, object=None, **params):
        click_handler = params.pop("on_click", None)
        self._on_click_callbacks: list[Callable[[PerspectiveClickEvent], None]] = []
        if "theme" not in params:
            params["theme"] = self.THEME_CONFIGURATION.get(config.theme, DEFAULT_THEME)
        super().__init__(object=object, **params)
        if click_handler:
            self.on_click(click_handler)

    @classmethod
    def _esm_path(cls, compiled: bool | t.Literal["compiling"] = True) -> os.PathLike | None:
        # The source imports @perspective-dev ESM packages that only resolve once bundled.
        return super()._esm_path(compiled or True)

    @classmethod
    def _render_esm(cls, compiled: bool | t.Literal["compiling"] = True, server: bool = False):
        esm_path = cls._esm_path(compiled=compiled)
        if esm_path is None:
            raise ValueError(f"{cls.__name__}._esm was found empty.")
        esm_file = Path(esm_path)
        if compiled != "compiling" and server:
            esm = ("" if state.rel_path else "./") + cls._component_resource_path(esm_file, compiled)
            if config.autoreload:
                esm_hash = hashlib.sha256(str(esm_file.stat().st_mtime).encode("utf-8")).hexdigest()
            else:
                esm_hash = hashlib.md5(__version__.encode("utf-8")).hexdigest()
            return f"{esm}?{esm_hash}"
        return esm_file.read_text(encoding="utf-8")

    @classproperty
    def _bundle_path(cls) -> os.PathLike | None:
        return cls._bundle

    @property
    def _synced_params(self) -> list[str]:
        ignored = ["name", "default_layout", "loading", "background", "object", "selection"]
        return [p for p in self.param if p not in ignored]

    @property
    def _linkable_params(self) -> list[str]:
        return [
            p
            for p in self._synced_params
            if not p.startswith("_") and self._property_mapping.get(p, False) is not None
        ]

    def _get_data(self):
        if self.object is None:
            return {}, {}
        # ReactiveData builds the data during super().__init__, before PaneBase
        # gets to validate the object, so the type check has to happen here to
        # cover both construction and later assignment to .object.
        if self.applies(self.object) is False:
            self._type_error(self.object)
        processed = self.object
        if isinstance(self.object, dict):
            ncols = len(self.object)
            df = data = self.object
        elif is_indexless(self.object):
            df = self.object
            data = self._indexless_data(df)
            ncols = len(data)
        else:
            # stream() and patch() address the original frame, and keeping a
            # reference makes pandas copy the shared columns before writing.
            processed = self.object.copy(deep=False)
            df, kwargs = deconstruct_pandas(self.object)
            ncols = len(df.columns)
            data = {col: df[col].values for col in df.columns}
            if kwargs:
                self.param.update(**{
                    k: v for k, v in kwargs.items()
                    if getattr(self, k) is None
                })
        cols = {self._as_digit(c) for c in column_names(df)}
        if len(cols) != ncols:
            raise ValueError(
                "Integer columns must be unique when converted to strings."
            )
        return processed, {str(k): v for k, v in data.items()}

    @staticmethod
    def _indexless_data(df) -> dict[str, np.ndarray]:
        import narwhals.stable.v2 as nw

        nw_df = to_narwhals(df)
        # Perspective does not support categoricals, cast them to strings
        nw_df = nw_df.with_columns([
            nw.col(col).cast(nw.String) for col, dtype in nw_df.schema.items()
            if dtype in (nw.Categorical, nw.Enum)
        ])
        return to_column_data(nw_df.to_native())

    @staticmethod
    def _get_schema(data: dict[str, t.Any] | None) -> dict[str, str]:
        schema: dict[str, str] = {}
        for col, array in (data or {}).items():
            if not isinstance(array, np.ndarray):
                array = np.asarray(array)
            kind = array.dtype.kind
            if kind == "M":
                schema[col] = "datetime"
            elif kind in "ui":
                schema[col] = "integer"
            elif kind == "b":
                schema[col] = "boolean"
            elif kind == "f":
                schema[col] = "float"
            elif kind in "sU":
                schema[col] = "string"
            else:
                if len(array):
                    value = array[0]
                    if isinstance(value, datetime_types) and type(value) is not dt.date:
                        schema[col] = "datetime"
                    elif isinstance(value, dt.date):
                        schema[col] = "date"
                    elif isinstance(value, str):
                        schema[col] = "string"
                    elif isinstance(value, (float, np.floating)):
                        schema[col] = "float"
                    elif isinstance(value, (int, np.integer)):
                        schema[col] = "integer"
                    else:
                        schema[col] = "string"
                else:
                    schema[col] = "string"
        return schema

    @updating
    def _sync_cds(self, *events: param.parameterized.Event) -> None:
        self._processed, self._data = self._get_data()
        schema = self._get_schema(self._data)
        schema_changed = schema != self._schema
        if schema_changed:
            with param.discard_events(self):
                self._schema = schema
        msg = {"data": self._data}
        named_events = {event.name: event for event in events}
        for ref, (m, _) in self._models.copy().items():
            doc = m.document
            # Update source data before _schema inside a single document hold so
            # the frontend reloads with the new data already in place.
            if schema_changed and doc is not None:
                with hold(doc):
                    self._apply_update(named_events, msg, m.data._source, ref)
                    self._apply_update(named_events, {"_schema": schema}, m, ref)
            else:
                self._apply_update(named_events, msg, m.data._source, ref)
                if schema_changed:
                    self._apply_update(named_events, {"_schema": schema}, m, ref)

    @updating
    def _update_selected(
        self, *events: param.parameterized.Event, indices: list[int] | None = None
    ) -> None:
        indices = self.selection if indices is None else indices
        msg = {"indices": indices}
        named_events = {event.name: event for event in events}
        for ref, (m, _) in self._models.copy().items():
            self._apply_update(named_events, msg, m.data._source.selected, ref)

    @updating
    def _stream(self, stream, rollover: int | None = None) -> None:
        self._processed, self._data = self._get_data()
        super()._stream(stream, rollover)

    def stream(
        self,
        stream_value,
        rollover: int | None = None,
        reset_index: bool = True,
    ) -> None:
        # Handle dict-to-DataFrame rollover forwarding and empty pandas DataFrames
        # consistently across Panel 1.6.2+ and newer releases.
        if not is_indexless(self._processed) and not isinstance(self._processed, dict) and "pandas" in sys.modules:
            import pandas as pd

            if isinstance(stream_value, dict):
                try:
                    stream_value = pd.DataFrame(stream_value)
                except ValueError:
                    stream_value = pd.Series(stream_value)
            if isinstance(self._processed, pd.DataFrame) and len(self._processed) == 0:
                if isinstance(stream_value, pd.DataFrame):
                    if reset_index:
                        stream_value = stream_value.reset_index(drop=True)
                    combined = pd.concat([self._processed, stream_value])
                    if rollover is not None:
                        combined = combined.iloc[-rollover:]
                    with param.discard_events(self):
                        self._update_data(combined)
                    try:
                        self._updating = True
                        self.param.trigger(self._data_params[0])
                    finally:
                        self._updating = False
                    self._stream(stream_value, rollover)
                    return
                elif isinstance(stream_value, pd.Series):
                    self._processed.loc[0] = stream_value
                    with param.discard_events(self):
                        self._update_data(self._processed)
                    self._stream(self._processed.iloc[-1:], rollover)
                    return
        super().stream(stream_value, rollover=rollover, reset_index=reset_index)

    def _apply_stream(self, ref: str, model: t.Any, stream, rollover: int | None) -> None:
        self._changing[ref] = ["data"]
        try:
            model.data._source.stream(stream, rollover)
        finally:
            del self._changing[ref]
        # Bokeh concatenates onto its own copy of each column, share ours instead
        if self._data is not None:
            dict.update(model.data._source.data, self._data)

    def _apply_patch(self, ref: str, model: t.Any, patch) -> None:
        data = model.data._source.data
        # Bokeh patches in place, which must not write into the shared columns
        dict.update(data, {col: np.array(data[col]) for col in patch})
        self._changing[ref] = ["data"]
        try:
            model.data._source.patch(patch)
        finally:
            del self._changing[ref]
        if self._data is not None:
            dict.update(data, self._data)

    def _update_model(
        self,
        events: dict[str, param.parameterized.Event],
        msg: dict[str, t.Any],
        root: Model,
        model: Model,
        doc: Document,
        comm: Comm | None,
    ) -> None:
        # SyncableData calls _apply_update directly on the ColumnDataSource and
        # its Selection model, which do not have ReactiveESM's data/children attrs.
        if not isinstance(model, self._bokeh_model):
            Reactive._update_model(self, events, msg, root, model, doc, comm)
            return
        super()._update_model(events, msg, root, model, doc, comm)

    def _get_properties(self, doc: Document | None) -> dict[str, t.Any]:
        props = super()._get_properties(doc)
        schema = self._get_schema(self._data)
        with param.discard_events(self):
            self._schema = schema
        props["data"]._source = ColumnDataSource(data=self._data)
        props["data"]._schema = schema
        props["data"].esm_constants = {
            "perspective_version": PERSPECTIVE_VERSION,
            "npm_cdn": config.npm_cdn,
        }
        if props.get("bundle") != "url":
            mode = get_resource_mode()
            if mode == "inline" or (config.inline and mode != "cdn"):
                props["data"]._wasm_bundle = _shared_wasm_bundle(doc)
        sizing_mode = props.get("sizing_mode") or self.sizing_mode
        if props.get("height") is None and sizing_mode not in _STRETCH_HEIGHT:
            props["height"] = 300 if self.settings else 150
        return props

    def _process_param_change(self, params: dict[str, t.Any]) -> dict[str, t.Any]:
        if "theme" in params and params["theme"] and "material" in params["theme"]:
            params["theme"] = params["theme"].replace("material", "pro")
        props = super()._process_param_change(params)
        for p in ("columns", "group_by", "split_by"):
            if props.get(p):
                props[p] = [None if col is None else str(col) for col in props[p]]
        if "settings" in params and self.height is None and self.sizing_mode not in _STRETCH_HEIGHT:
            props["height"] = 300 if params["settings"] else 150
        if props.get("sort"):
            props["sort"] = [[str(col), *args] for col, *args in props["sort"]]
        if props.get("filters"):
            props["filters"] = [[str(col), *args] for col, *args in props["filters"]]
        if props.get("aggregates"):
            props["aggregates"] = {str(col): agg for col, agg in props["aggregates"].items()}
        if isinstance(props.get("expressions"), list):
            props["expressions"] = {
                f"expression_{i}": exp for i, exp in enumerate(props["expressions"])
            }
        return props

    def _as_digit(self, col: t.Any) -> t.Any:
        if self._processed is None or col is None:
            return col
        columns = column_names(self._processed)
        if col in columns:
            return col
        elif isinstance(col, str) and col.isdigit() and int(col) in columns:
            return int(col)
        return col

    def _process_property_change(self, props: dict[str, t.Any]) -> dict[str, t.Any]:
        params = super()._process_property_change(props)
        for prop in ("columns", "group_by", "split_by"):
            if prop not in params or params[prop] is None:
                continue
            params[prop] = [self._as_digit(col) for col in params[prop]]
        if params.get("sort"):
            params["sort"] = [[self._as_digit(col), *args] for col, *args in params["sort"]]
        if params.get("filters"):
            params["filters"] = [[self._as_digit(col), *args] for col, *args in params["filters"]]
        if params.get("aggregates"):
            params["aggregates"] = {self._as_digit(col): agg for col, agg in params["aggregates"].items()}
        return params

    def _update_pane(self, *events) -> None:
        if not self._sent_by_stream(events):
            super()._update_pane(*events)

    def _update(self, ref: str | None = None, model: Model | None = None) -> None:
        pass

    def _handle_msg(self, data: t.Any) -> None:
        if isinstance(data, dict) and data.get("type") == "click":
            event = PerspectiveClickEvent(
                config=data.get("config") or {},
                column_names=data.get("column_names") or [],
                row=data.get("row") or {},
            )
            for cb in self._on_click_callbacks:
                state.execute(partial(cb, event), schedule=False)

    def on_click(self, callback: Callable[[PerspectiveClickEvent], None]) -> None:
        """
        Register a callback to be executed when any row is clicked.
        The callback is given a PerspectiveClickEvent declaring the
        config, column names, and row values of the row that was
        clicked.

        Parameters
        ----------
        callback: callable
            The callback to run on click events.
        """
        self._on_click_callbacks.append(callback)


# Panel's construct_data_model maps ClassSelector(ColumnDataSource) and Parameter
# to bp.Any, which has has_ref=False so Bokeh omits referenced models from the
# Document and drops stream/patch events or duplicates bundles. Override them
# with Instance properties so Bokeh attaches and shares them properly.
Perspective._data_model = type(
    f"{Perspective._data_model.__name__}Source",
    (Perspective._data_model,),
    {
        "_source": bp.Nullable(bp.Instance(ColumnDataSource)),
        "_wasm_bundle": bp.Nullable(bp.Instance(ESMBundle)),
    },
)
