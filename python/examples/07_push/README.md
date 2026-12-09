# 07 · Mass and pushes

Who moves whom. `crates.py` owns three crates with mass (an 8 kg box, a 120 kg barrel, a 20 t
concrete block); `bulldozer.py` (12 t) drives north and pushes them.

- An entity's mass goes in its solid: `box_solid(size, mass_kg=120)`. Rays that hit it report `mass_kg`.
- Only the owner moves an entity. The pusher sends `w.push(entity, impulse, at=, by=)`; the host hands it to the
  owner as a `push` message, and the owner decides (`w.on("push", fn)`): here the crates get impulse/mass of speed,
  slide to a stop on friction, carry each other along when they touch, and the block's static friction holds
  against anything the bulldozer can do.
- The bulldozer watches the crates' poses (`w.poses`: everyone else's latest pose and velocity): a crate that does
  not move holds it back. It pushes harder until the load moves or its engine runs out.

The result: the box flies ahead, then the bulldozer pushes box and barrel together, and all three stop at the
block.

## Run

Two terminals: the crates first, then the bulldozer.

```bash
python3 python/examples/07_push/crates.py
```

```bash
python3 python/examples/07_push/bulldozer.py
```

The viewer looks at the first crate; press Tab and pick the bulldozer to ride along.

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
