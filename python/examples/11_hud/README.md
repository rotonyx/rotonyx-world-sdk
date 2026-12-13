# 11 · Drawing on the screen

A weather station whose HUD shows a clock, temperature and pressure gauges, a live graph and a wind
compass from the session weather.

`w.canvas(entity, items)` (`w.hud` is its old name) draws on the 2D canvas over the view of anyone looking at that
entity; the whole of the canvas — groups, shapes, pictures — is in [docs/canvas.md](../../../docs/canvas.md) and example 22. Positions are shares of the screen
(0..1 from the top-left), text and line sizes are shares of its height, colours are `#rrggbb` or `#rrggbbaa`. Each
call replaces the drawing: send it a few times a second.

| Item | |
|---|---|
| `text(x, y, s, size, colour, align)` | `align`: left, center, right |
| `bar(x, y, w, h, value, colour)` | a gauge, value 0..1 |
| `rect(x, y, w, h, colour, fill)` | a frame or a filled box |
| `line(x, y, x2, y2, colour, width)` | |
| `circle(x, y, r, colour, fill)` | `r` is a share of the screen height |

## Run

```bash
python3 python/examples/11_hud/hud.py
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
