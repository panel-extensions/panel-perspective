import perspective from "@perspective-dev/client"
import perspective_viewer from "@perspective-dev/viewer"
import "@perspective-dev/viewer-datagrid"
import "@perspective-dev/viewer-charts"
import THEME_PROPERTIES_CSS from "./theme_properties.js"

const THEMES = {
  pro: "Pro Light",
  "pro-dark": "Pro Dark",
  blueprint: "Blueprint",
  botanical: "Botanical",
  dracula: "Dracula",
  eggplant: "Eggplant",
  gruvbox: "Gruvbox Light",
  "gruvbox-dark": "Gruvbox Dark",
  ledger: "Ledger",
  monokai: "Monokai",
  nord: "Nord",
  phosphor: "Phosphor",
  solarized: "Solarized",
  "solarized-dark": "Solarized Dark",
  vaporwave: "Vaporwave",
  velvet: "Velvet",
}

const PLUGINS = {
  datagrid: "Datagrid",
  d3_x_bar: "X Bar",
  d3_y_bar: "Y Bar",
  d3_xy_line: "X/Y Line",
  d3_y_line: "Y Line",
  d3_y_area: "Y Area",
  d3_y_scatter: "Y Scatter",
  d3_xy_scatter: "X/Y Scatter",
  d3_treemap: "Treemap",
  d3_candlestick: "Candlestick",
  d3_sunburst: "Sunburst",
  d3_heatmap: "Heatmap",
  d3_ohlc: "OHLC",
  box: "Box",
  density: "Density",
  map_scatter: "Map Scatter",
  map_line: "Map Line",
  map_density: "Map Density",
}

function objectFlip(obj) {
  const ret = {}
  for (const key of Object.keys(obj)) {
    ret[obj[key]] = key
  }
  return ret
}

const PLUGINS_REVERSE = objectFlip(PLUGINS)
const THEMES_REVERSE = objectFlip(THEMES)

function pluginName(plugin) {
  return plugin === "hypergrid" ? PLUGINS.datagrid : PLUGINS[plugin]
}

const SELECT_MODES = ["SELECT_ROW", "SELECT_COLUMN", "SELECT_REGION", "SELECT_ROW_TREE"]

function editMode(editable, selectable, current) {
  if (editable === true) {
    return "EDIT"
  } else if (selectable === true) {
    return current != null && SELECT_MODES.includes(current) ? current : "SELECT_ROW"
  }
  return "READ_ONLY"
}

// Options of the datagrid's column and plugin config that Perspective
// renamed or restructured since 2.x.
const LEGACY_DATE_KEYS = ["dateStyle", "timeStyle", "timeZone"]
const LEGACY_COLUMN_KEYS = [
  "number_fg_mode", "number_bg_mode", "pos_fg_color", "neg_fg_color", "pos_bg_color",
  "neg_bg_color", "string_color_mode", "datetime_color_mode", "format", "color", "fixed",
  ...LEGACY_DATE_KEYS,
]
const LEGACY_PLUGIN_KEYS = ["columns", "editable", "selectable"]

function isLegacy(plugin_config, columns_config) {
  return (
    LEGACY_PLUGIN_KEYS.some((key) => key in plugin_config) ||
    Object.values(columns_config).some((config) => (
      config != null && LEGACY_COLUMN_KEYS.some((key) => key in config)
    ))
  )
}

// The upstream migration leaves the top-level date and precision options
// alone, which the current schema nests under date_format and number_format.
function nestFormats(columns_config) {
  const nested = {}
  for (const [col, config] of Object.entries(columns_config)) {
    if (config == null) {
      nested[col] = config
      continue
    }
    const {fixed, ...rest} = config
    const date_format = {...rest.date_format}
    for (const key of LEGACY_DATE_KEYS) {
      if (key in rest) {
        date_format[key] = rest[key]
        delete rest[key]
      }
    }
    if (Object.keys(date_format).length > 0) {
      rest.date_format = date_format
    }
    if (fixed != null) {
      rest.number_format = {...rest.number_format, minimumFractionDigits: fixed, maximumFractionDigits: fixed}
    }
    nested[col] = rest
  }
  return nested
}

const WASM_FILES = {
  viewer: {
    rel: "./wasm/perspective-viewer.wasm",
    cdn: (base, ver) => `${base}/@perspective-dev/viewer@${ver}/dist/wasm/perspective-viewer.wasm`,
  },
  server: {
    rel: "./wasm/perspective-server.wasm",
    cdn: (base, ver) => `${base}/@perspective-dev/server@${ver}/dist/wasm/perspective-server.wasm`,
  },
  migrate: {
    rel: "./wasm/perspective-migrate.wasm",
    cdn: (base, ver) => `${base}/@perspective-dev/client@${ver}/dist/wasm/perspective-migrate.wasm`,
  },
}

function decodeBase64(b64) {
  const bin = atob(b64)
  const bytes = new Uint8Array(bin.length)
  for (let i = 0; i < bin.length; i++) {
    bytes[i] = bin.charCodeAt(i)
  }
  return bytes
}

function makeWasmLoader(key, inlinePayloads, cdnBase, version) {
  if (inlinePayloads && inlinePayloads[key]) {
    const b64 = inlinePayloads[key]
    return () => decodeBase64(b64)
  }
  const spec = WASM_FILES[key]
  const cdnUrl = spec.cdn(cdnBase, version)
  const canUseRelative = /^https?:/i.test(import.meta.url)
  return async () => {
    if (canUseRelative && globalThis.__panel_live_notebook__ !== false) {
      try {
        const res = await fetch(new URL(spec.rel, import.meta.url))
        if (res.ok) {
          return res
        }
      } catch {
        // Fall back to CDN when the local server endpoint is unavailable.
      }
    }
    return fetch(cdnUrl)
  }
}

function ensureThemeProperties() {
  if (
    THEME_PROPERTIES_CSS &&
    typeof document !== "undefined" &&
    !document.querySelector("style[data-panel-perspective-properties]")
  ) {
    const style = document.createElement("style")
    style.dataset.panelPerspectiveProperties = ""
    style.textContent = THEME_PROPERTIES_CSS
    document.head.appendChild(style)
  }
}

let INIT_PROMISE = null

function ensureInitialized(model) {
  ensureThemeProperties()
  if (INIT_PROMISE == null) {
    const constants = model.esm_constants || {}
    const version = constants.perspective_version || "5.12.0"
    const cdnBase = constants.npm_cdn || "https://cdn.jsdelivr.net/npm"
    const inlinePayloads = model._wasm_bundle?.source
      ? JSON.parse(model._wasm_bundle.source)
      : null
    INIT_PROMISE = perspective.init({
      viewer: makeWasmLoader("viewer", inlinePayloads, cdnBase, version),
      server: makeWasmLoader("server", inlinePayloads, cdnBase, version),
      migrate: makeWasmLoader("migrate", inlinePayloads, cdnBase, version),
    }).catch((err) => {
      INIT_PROMISE = null
      throw err
    })
  }
  return INIT_PROMISE
}

// Every viewer on the page shares one engine and hosts its own table on it,
// so a page with many panes does not start a worker and wasm instance apiece.
let WORKER = null

function sharedWorker() {
  if (WORKER == null) {
    const worker = perspective.worker()
    worker.catch(() => { WORKER = null })
    WORKER = worker
  }
  return WORKER
}

const STYLES = "__styles__"

export function render({model, data, el}) {
  const container = document.createElement("div")
  container.className = "pnx-perspective-viewer"
  container.style.width = "100%"
  container.style.height = "100%"
  container.style.zIndex = "0"
  el.append(container)

  const viewerEl = document.createElement("perspective-viewer")
  viewerEl.style.height = "100%"
  viewerEl.style.width = "100%"
  container.append(viewerEl)

  let perspectiveElement = viewerEl
  let table = null
  let worker = null
  let updating = false
  let configListener = null
  let clickListener = null
  let currentConfig = null
  let currentPlugin = null
  let loaded = false
  // Changes that arrive while the viewer loads are applied once it has.
  let missed = {data: false, schema: false, config: {}}
  const pluginConfigs = new Map()
  let pending = null
  let restoring = Promise.resolve()

  function enqueue(fn) {
    restoring = restoring.then(fn).catch((e) => console.warn(e))
    return restoring
  }

  function getColumns() {
    const columns = model.columns
    return columns == null || columns.length === 0 ? Object.keys(model._schema || {}) : columns
  }

  function getData() {
    const out = {}
    const source = model._source
    if (!source) {
      return out
    }
    const columns = source.columns()
    if (columns.length === 0) {
      return out
    }
    // BokehJS does not truncate a plain Array column when a stream into it
    // with a rollover arrives as a typed array, leaving stale rows at its end.
    const length = Math.min(...columns.map((col) => source.get_array(col).length))
    for (const column of columns) {
      let array = source.get_array(column)
      if (array.length > length) {
        array = array.slice(0, length)
      }
      if (model._schema?.[column] === "datetime" && array.includes(-9223372036854776)) {
        array = array.map((v) => v === -9223372036854776 ? null : v)
      }
      out[column] = array
    }
    return out
  }

  // The plugin and column config, upgraded to the current schema when they
  // were written for an earlier Perspective release.
  async function styles() {
    let plugin_config = {...(model.plugin_config || {})}
    let columns_config = {...(model.columns_config || {})}
    const plugin = pluginName(model.plugin)
    const migrated = isLegacy(plugin_config, columns_config)
    if (migrated) {
      const {value, notices} = await perspective_viewer.migrate(
        "viewer", {plugin, plugin_config, columns_config: nestFormats(columns_config)}, "2.0.0",
      )
      if (notices.length) {
        console.warn("Perspective could not upgrade some of the plugin_config and columns_config options:", notices)
      }
      plugin_config = value.plugin_config ?? {}
      columns_config = value.columns_config ?? {}
    }
    if (plugin === PLUGINS.datagrid) {
      plugin_config = {
        ...plugin_config,
        edit_mode: editMode(model.editable, model.selectable, plugin_config.edit_mode),
      }
    }
    return {plugin_config, columns_config, migrated}
  }

  // Reflects an upgraded plugin and column config back onto the model.
  async function syncStyles() {
    if (perspectiveElement == null) {
      return
    }
    const {plugin_config, columns_config} = await perspectiveElement.save()
    updating = true
    try {
      data.setv({plugin_config, columns_config})
    } finally {
      updating = false
    }
  }

  function viewerConfig() {
    const config = {
      plugin: pluginName(model.plugin),
      settings: model.settings,
      theme: THEMES[model.theme],
      title: model.title,
      group_by: model.group_by ?? [],
      split_by: model.split_by ?? [],
      aggregates: model.aggregates ?? {},
      expressions: model.expressions ?? {},
      filter: model.filters ?? [],
      sort: model.sort ?? [],
    }
    if (model.columns != null && model.columns.length > 0) {
      config.columns = model.columns
    }
    return config
  }

  // The new data may lack columns the current config refers to, which the
  // viewer would reject, so those references are dropped.
  function validConfig() {
    const config = viewerConfig()
    const schemaKeys = Object.keys(model._schema || {})
    const available = new Set([...schemaKeys, ...Object.keys(config.expressions)])
    const valid = (col) => col == null || available.has(col)
    const columns = config.columns ?? []
    config.columns = columns.length && columns.every(valid) ? columns : schemaKeys
    config.group_by = config.group_by.filter(valid)
    config.split_by = config.split_by.filter(valid)
    config.sort = config.sort.filter(([col]) => valid(col))
    config.filter = config.filter.filter(([col]) => valid(col))
    config.aggregates = Object.fromEntries(Object.entries(config.aggregates).filter(([col]) => valid(col)))
    return config
  }

  // Properties changed together, e.g. columns along with the expressions
  // they reference, have to reach the viewer in a single restore.
  function queueRestore(update) {
    if (pending == null) {
      pending = {}
      queueMicrotask(() => {
        const next = pending
        pending = null
        void enqueue(async () => {
          if (perspectiveElement == null) {
            return
          }
          let migrated = false
          if (STYLES in next) {
            delete next[STYLES]
            const resolved = await styles()
            migrated = resolved.migrated
            // The viewer merges columns_config by column, an empty config
            // clears the columns that were dropped.
            const {columns_config} = await perspectiveElement.save()
            for (const col of Object.keys(columns_config ?? {})) {
              if (!(col in resolved.columns_config)) {
                resolved.columns_config[col] = {}
              }
            }
            next.plugin_config = resolved.plugin_config
            next.columns_config = resolved.columns_config
          }
          if (perspectiveElement == null) {
            return
          }
          await perspectiveElement.restore(next)
          if (migrated) {
            await syncStyles()
          }
        })
      })
    }
    Object.assign(pending, update)
  }

  function replace() {
    const current = getData()
    void enqueue(() => table?.replace(current))
  }

  function setData() {
    if (!loaded) {
      missed.data = true
      return
    }
    const source = model._source
    if (!source) {
      return
    }
    const cols = source.columns()
    const schema = model._schema || {}
    if (cols.length !== Object.keys(schema).length || cols.some((col) => !(col in schema))) {
      return
    }
    replace()
  }

  async function reload() {
    // The view may be torn down, by a re-render or its removal, while the
    // new table is created; teardown() then only deletes the table it holds,
    // so the new one has to be deleted here or it leaks in the shared worker.
    const viewer = perspectiveElement
    if (viewer == null || worker == null) {
      return
    }
    const newTable = await worker.table(model._schema)
    const stale = async () => {
      if (viewer === perspectiveElement) {
        return false
      }
      await newTable.delete().catch(() => {})
      return true
    }
    if (await stale()) {
      return
    }
    await newTable.update(getData())
    if (await stale()) {
      return
    }
    // From here on teardown() deletes the new table and the old one is
    // deleted below, whether or not the viewer survives the restore.
    const oldTable = table
    table = newTable
    try {
      const {migrated: _, ...resolvedStyles} = await styles()
      const name = await newTable.get_name()
      if (viewer === perspectiveElement) {
        await viewer.restore({table: name, ...validConfig(), ...resolvedStyles})
      }
    } catch (e) {
      if (viewer === perspectiveElement) {
        throw e
      }
    }
    await oldTable?.delete().catch(() => {})
  }

  function syncConfig() {
    if (updating || perspectiveElement == null) {
      return true
    }
    const viewer = perspectiveElement
    viewer.save().then((config) => {
      if (viewer !== perspectiveElement) {
        return
      }
      if (config.plugin !== currentPlugin) {
        pluginConfigs.set(currentPlugin, {
          columns: currentConfig.columns,
          columns_config: currentConfig.columns_config,
          plugin_config: currentConfig.plugin_config,
        })
        if (pluginConfigs.has(config.plugin)) {
          const overrides = pluginConfigs.get(config.plugin)
          viewer.restore(overrides).catch(() => {})
          config = {...config, ...overrides}
        }
      }
      currentConfig = config
      currentPlugin = config.plugin
      const props = {}
      for (const key of Object.keys(config)) {
        const option = key === "filter" ? "filters" : key
        let value = config[key]
        if (value === undefined || option === "_schema" || option === "_source" || !(option in data.properties)) {
          continue
        }
        if (option === "plugin") {
          if (!(value in PLUGINS_REVERSE)) {
            continue
          }
          value = PLUGINS_REVERSE[value]
        } else if (option === "theme") {
          if (!(value in THEMES_REVERSE)) {
            continue
          }
          value = THEMES_REVERSE[value]
        } else if (option === "plugin_config" && config.plugin === PLUGINS.datagrid) {
          const mode = value?.edit_mode ?? "READ_ONLY"
          props.editable = mode === "EDIT"
          if (mode !== "EDIT") {
            props.selectable = SELECT_MODES.includes(mode)
          }
        }
        props[option] = value
      }
      updating = true
      try {
        data.setv(props)
      } finally {
        updating = false
      }
    }).catch(() => {})
    return true
  }

  const restore = (update) => () => {
    if (updating) {
      return
    } else if (loaded) {
      queueRestore(update())
    } else {
      Object.assign(missed.config, update())
    }
  }

  model.on("_schema", () => {
    if (loaded) {
      void enqueue(() => reload())
    } else {
      missed.schema = true
    }
  })
  model.on("columns", restore(() => ({columns: getColumns()})))
  model.on("expressions", restore(() => ({expressions: model.expressions ?? {}})))
  model.on("split_by", restore(() => ({split_by: model.split_by ?? []})))
  model.on("group_by", restore(() => ({group_by: model.group_by ?? []})))
  model.on("aggregates", restore(() => ({aggregates: model.aggregates ?? {}})))
  model.on("filters", restore(() => ({filter: model.filters ?? []})))
  model.on("sort", restore(() => ({sort: model.sort ?? []})))
  model.on("settings", restore(() => ({settings: model.settings})))
  model.on("title", restore(() => ({title: model.title})))
  model.on("theme", restore(() => ({theme: THEMES[model.theme]})))
  model.on("plugin", restore(() => ({plugin: pluginName(model.plugin)})))
  model.on(["plugin_config", "columns_config", "selectable", "editable"], restore(() => ({[STYLES]: true})))

  const source = model._source
  const onData = () => setData()
  const onStream = () => {
    if (loaded) {
      replace()
    } else {
      missed.data = true
    }
  }
  const onPatch = () => {
    if (loaded) {
      replace()
    } else {
      missed.data = true
    }
  }
  if (source) {
    source.properties.data.change.connect(onData)
    source.streaming.connect(onStream)
    source.patching.connect(onPatch)
  }

  // Leaking a viewer without calling delete() leaks its wasm memory.
  function teardown() {
    const viewer = perspectiveElement
    const currentTable = table
    loaded = false
    missed = {data: false, schema: false, config: {}}
    perspectiveElement = null
    table = null
    if (source) {
      source.properties.data.change.disconnect(onData)
      source.streaming.disconnect(onStream)
      source.patching.disconnect(onPatch)
    }
    if (viewer != null) {
      if (configListener != null) {
        viewer.removeEventListener("perspective-config-update", configListener)
      }
      if (clickListener != null) {
        viewer.removeEventListener("perspective-click", clickListener)
      }
      if (typeof viewer.delete === "function") {
        viewer.delete().catch(() => {}).then(() => currentTable?.delete()).catch(() => {})
      } else {
        currentTable?.delete().catch(() => {})
      }
    }
    configListener = null
    clickListener = null
  }

  model.on("remove", teardown)

  async function initialize(viewer) {
    await ensureInitialized(model)
    await customElements.whenDefined("perspective-viewer")
    if (viewer !== perspectiveElement) {
      return
    }
    worker = await sharedWorker()
    if (viewer !== perspectiveElement) {
      return
    }
    const newTable = await worker.table(model._schema)
    if (viewer !== perspectiveElement) {
      await newTable.delete().catch(() => {})
      return
    }
    await newTable.update(getData())
    if (viewer !== perspectiveElement) {
      await newTable.delete().catch(() => {})
      return
    }
    table = newTable

    const theme = THEMES[model.theme]
    const themes = [theme, ...Object.values(THEMES).filter((t) => t !== theme)]
    await viewer.resetThemes(themes).catch(() => {})

    await viewer.load(worker)
    try {
      const {migrated, ...resolvedStyles} = await styles()
      await viewer.restore({table: await newTable.get_name(), ...viewerConfig(), ...resolvedStyles})
      if (migrated) {
        await syncStyles()
      }
    } catch (e) {
      console.warn(e)
    }
    if (viewer !== perspectiveElement) {
      return
    }
    currentConfig = await viewer.save()
    currentPlugin = currentConfig.plugin
    configListener = () => syncConfig()
    clickListener = (event) => {
      const {config, column_names, row} = event.detail
      model.send_msg({type: "click", config, column_names, row})
    }
    viewer.addEventListener("perspective-config-update", configListener)
    viewer.addEventListener("perspective-click", clickListener)
    loaded = true
    const caught = missed
    missed = {data: false, schema: false, config: {}}
    if (caught.schema) {
      void enqueue(() => reload())
    } else if (caught.data) {
      setData()
    }
    if (Object.keys(caught.config).length) {
      queueRestore(caught.config)
    }
  }

  initialize(viewerEl).catch((e) => {
    if (viewerEl === perspectiveElement) {
      console.error(e)
    }
  })
}
