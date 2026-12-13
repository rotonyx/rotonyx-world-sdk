# 22 · An instrument panel on the 2D canvas

A motor glider circles over the spawn point and draws its own panel for whoever looks through its cockpit camera: an
airspeed dial with a green arc, an attitude indicator, a heading rose that turns under a fixed mark, a variometer and
a badge picture.

![The panel](../../../docs/img/canvas_panel.jpg)

The world knows nothing about panels: it shows the shapes the script sends with `world.canvas(entity, items,
"cockpit", ttl=2.0)` ten times a second. The guide to the canvas is [docs/canvas.md](../../../docs/canvas.md).

What to look at in `panel.py`:

| | |
|---|---|
| `panel()` | the whole panel is **one group** hung on the middle of the bottom edge: inside it every number is a share of the screen height, so the dials are round on any screen |
| `dial()` | `arc` for the scale, `line` for the marks, and the needle as a **group of its own** turned by the value |
| `attitude()` | the horizon and its ladder turn (`rotate=-roll`) and move with the pitch; the aircraft mark stays |
| `rose()` | a group turned by the heading, with each label in a small group so it stands along the ring |
| `badge()` | a picture made in the script and sent inside the drawing as a `data:` source — `image(x, y, src, h=…)` |

## Run

```bash
python3 python/examples/22_canvas/panel.py
```

In the viewer: Tab picks "glider", C switches to its cockpit camera — the panel is drawn only there; the
third-person view stays clean. O hides and shows participants' drawings.

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
