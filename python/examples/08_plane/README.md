# 08 · An arcade aeroplane

A toy aeroplane you fly from the viewer's keyboard: W/S pitch (like a stick: W = nose down), A/D roll,
Q/E rudder, R start over. The throttle is automatic: it holds 35 m/s, giving more in a climb and less in a dive. Arcade physics: speed from thrust and drag, climbing costs speed, a banked plane
turns, below 16 m/s it stalls. One ray along the move each tick: the ground, a building or a tree ends the flight.

- Keys are the entity's `inputs` (`{"action", "label", "key"}`). The viewer sends `input` events to the owner while
  it looks at the entity; `w.on("input", fn)` gets `{action, state: press|release}`.
- Two HUDs: speed and height for any view of the plane (`hud(me, items)`), the artificial horizon (`line`,
  `circle`) only for the cockpit camera (`hud(me, items, camera="cockpit")`). C switches to the cockpit.

## Run

```bash
python3 python/examples/08_plane/plane.py
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
