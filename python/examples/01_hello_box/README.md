# 01 · Hello, box

Connect to a world, find the ground and put one box on it.

- `World.connect(url, name)`: join the session; `w.session` has its id, origin and weather.
- `w.height([(n, e)])`: the ground under a point, as z NED (metres, **down** is positive).
- `w.spawn([...])`: place entities; each gets an id. A `pose` in the description places it; a still entity never
  needs to send poses.

Coordinates are metres north, east and down from the session origin. The viewer looks at the first entity a
script places (third-person view); the mouse orbits, the wheel zooms.

## Run

```bash
python3 python/examples/01_hello_box/hello_box.py
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
