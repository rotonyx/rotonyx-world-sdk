# 02 · Shapes and templates

Every primitive (box, sphere, cylinder, capsule) in a row, and a ring of 24 posts placed with one
message.

- `primitive(shape, [x, y, z], colour)`: sizes along the entity's forward, right and down axes.
- `w.define("post", {...})` describes a template once; `copy("post", name, pos)` items in one `spawn` place many
  cheaply. A cylinder and a capsule stand along their z axis.
- `w.height(points)` takes many points at once: one round trip for the whole ring.

## Run

```bash
python3 python/examples/02_shapes/shapes.py
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
