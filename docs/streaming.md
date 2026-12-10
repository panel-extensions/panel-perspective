# Streaming Perspective

This guide demonstrates how to use `pn.state.add_periodic_callback` to stream live rows into a `Perspective` pane with a configurable rollover window.

```python
import numpy as np
import pandas as pd
import panel as pn
import panel_material_ui as pmui

from panel_perspective import Perspective

pn.extension(sizing_mode="stretch_width")

df = pd.DataFrame(np.random.randn(10, 4), columns=list("ABCD")).cumsum()

rollover = pmui.IntInput(label="Rollover", value=15)
period = pmui.IntInput(label="Period (ms)", value=50, start=10, step=10)
theme = pmui.Select(label="Theme", options=Perspective.param.theme.objects, value="pro")

perspective = Perspective(df, height=400, theme=theme)


def stream():
    data = df.iloc[-1] + np.random.randn(4)
    perspective.stream(data, rollover=rollover.value)


cb = pn.state.add_periodic_callback(stream, period=period.value)
period.param.watch(lambda event: setattr(cb, "period", event.new), "value")

pmui.Column(
    pmui.Row(period, rollover, theme),
    perspective,
).servable()
```

Save this script to `streaming_app.py` and run it with:

```bash
panel serve streaming_app.py
```

`Perspective.stream()` appends new rows incrementally via the underlying Bokeh `ColumnDataSource` rather than re-sending the entire dataset on every update. Setting `rollover` caps the number of retained rows by discarding the oldest rows as new data arrives.
