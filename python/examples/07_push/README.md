# 07 · Mass and pushes

Built-in and own physics meeting. `crates.py` spawns three crates the **server** moves (an 8 kg box, a 120 kg
barrel, a 20 t concrete block); `bulldozer.py` (12 t) moves **itself** and drives north into them.

- The crates: `"physics": "server"` with a solid of convexes and `mass_kg`. The script has no physics code: the
  server does gravity, friction, the crates against each other and against the blade.
- The bulldozer streams poses (own physics). Its solid makes it a body the server's crates bump into: it pushes them,
  it is not pushed back. The server tells it what it hit: `w.on("contact", fn)` gets `{entity_id, other, kind,
  impulse, at}`. What a hit does to the bulldozer is its own decision: it stops at the 20 t block (too heavy for its
  tracks) and at buildings and trees (a ray ahead of the blade).
- Anyone can push a server crate with `w.push(entity, impulse)`: the server applies it, nobody else is asked.

## Run

Two terminals: the crates first, then the bulldozer.

```bash
python3 python/examples/07_push/crates.py
```

```bash
python3 python/examples/07_push/bulldozer.py
```

The viewer looks at the first crate; press Tab and pick the bulldozer to ride along.

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server
--place LAT,LON` without a window). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set
`ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
