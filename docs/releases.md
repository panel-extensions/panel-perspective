# Release Notes

## Version 0.1.0

Initial release of `panel-perspective`, taking over the `Perspective` pane that previously shipped in Panel core as `pn.pane.Perspective`.

The pane preserves the public API and behavior of `pn.pane.Perspective`. The frontend has been reimplemented on Panel's `JSComponent` as an ahead-of-time compiled ESM bundle wrapping `@perspective-dev` 5.12.0, with local static WebAssembly and theme CSS assets served directly by Panel and Jupyter and automatic inline WASM embedding for offline static HTML exports. See [Migrating from Panel](migration.md) for migration notes.
