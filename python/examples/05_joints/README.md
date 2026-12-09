# 05 · Joints: a windmill

A windmill built from primitives on named nodes with three joints:

| Node | Joint | Value |
|---|---|---|
| `head` | hinge about the vertical axis | angle, rad: turns into the session wind |
| `rotor` | spin about the forward axis | rate, rad/s: the viewer turns the blades itself |
| `door_hinge` | hinge about the vertical axis | angle, rad: opens and closes |

- `node(name, pos, parent=, model=, joint=, axis=, quat=)`: a frame with an optional model and joint; children move
  with their parent (the blades with the rotor, the rotor with the head).
- Joint values go in `set_pose(..., joints=[...])` in the order the jointed nodes are listed.
- `w.on("weather", fn)`: the rotor speed follows the session wind. Change it with example 13.

## Run

```bash
python3 python/examples/05_joints/windmill.py
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
