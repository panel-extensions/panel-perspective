# Streaming Perspective

Use `pn.state.add_periodic_callback` to add a row every 50 ms. Change the rollover value to control how many rows the viewer keeps.

```python
import numpy as np
import pandas as pd
import panel as pn
import panel_material_ui as pmui

from panel_perspective import Perspective

pn.extension(sizing_mode="stretch_width")

df = pd.DataFrame(np.random.randn(10, 4), columns=list("ABCD")).cumsum()

rollover = pmui.IntInput(label="Rollover", value=15, start=1)
period = pmui.IntInput(label="Period (ms)", value=50, start=10, step=10)
theme = pmui.Select(label="Theme", options=Perspective.param.theme.objects, value="pro")

perspective = Perspective(df, height=400, theme=theme)


def stream():
    data = perspective.object.iloc[-1] + np.random.randn(4)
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

`Perspective.stream()` normally sends only the new rows. If you reduce `rollover` below the current row count, the next update replaces the table with the most recent rows.
