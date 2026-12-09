# 04 · Falling crates

The server's **built-in physics**: crates spawned with `"physics": "server"` fall, stack, topple and come to rest,
and the script computes nothing. Compare with example 05, where the script moves its entity itself (own physics).

- A body the server moves needs a solid with **convexes and a mass**: `box_solid(size, mass_kg=25)`.
- `"physics": "server"` on the entity (or `World.connect(..., physics="server")` for all your entities).
- The server publishes their poses; your script reads them in `w.poses` like anyone else's.
- What they land on: the ground, the world's buildings, houses, trees, fences, parked cars — and each other.

## Run

```bash
python3 python/examples/04_falling_crates/crates.py
```

A tower of six crates and a pyramid of six stand 15 m in front of the start point; after 4 s a 180 kg barrel falls
on the tower.

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server
--place LAT,LON` without a window). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set
`ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
