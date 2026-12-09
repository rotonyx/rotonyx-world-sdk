# 04 · Moving an object

A cart drives around a 20 m circle on the real ground, facing where it goes.

- `async for t in w.ticks(30)`: a steady 30 Hz loop (`t` = seconds since the start).
- `w.set_pose(id, pos, yaw, vel=...)` remembers a pose; `w.send_poses()` sends all of them in one small binary
  frame. The viewer draws the object a little behind the newest pose and interpolates, so 30 Hz looks smooth.
- `w.height` every tick keeps it on hills.

## Run

```bash
python3 python/examples/04_move/move.py
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
