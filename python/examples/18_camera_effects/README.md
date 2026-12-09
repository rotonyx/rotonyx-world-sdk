# 18 · Camera effects

One mast, six cameras looking at the same coloured posts and boxes, each with its own effect stack. N switches the
camera; the caption says what is on it.

| Camera | Effects | |
|---|---|---|
| `clean` | none | the plain picture |
| `fisheye` | `lens` | barrel distortion (straight posts bend), vignette, colour fringes, grey edges |
| `analog` | `interference` analog | snow and torn lines; the script sweeps the level 0 → 1 → 0 every 12 s |
| `digital` | `interference` digital | the picture breaks into blocks; same sweep |
| `fixed snow` | `interference` at 0.3 | declared once, never sent: the viewer draws the declared level |
| `fisheye+snow` | `lens`, then `interference` | effects are a stack, applied in order |

## The effects

- **`lens`** — `{"type": "lens", "barrel": 0.35, "vignette": 0.5, "chromatic_aberration": 0.006,
  "edge_desaturation": 0.3}`. Fixed: it is part of the camera. A wide lens wants a wide `fov_deg` (110 here).
- **`interference`** — `interference(level, signal)`: radio-link noise. `level` 0 (clean) … 1 (no picture), `signal`
  `"analog"` (snow) or `"digital"` (blocks). The camera declares it; **the owner** (this script) sets the live level
  with `await w.set_interference(entity, camera, level)` a few times a second. The viewer only draws it, and falls back
  to the declared level after 2 s of silence. A camera without the effect never has noise.

How strong the noise is, and why, is entirely the owner's model: example 17 computes it from a radio budget, the
engine's drone from its 5.8 GHz video link through the world.

Keys while you look at the mast: **N** next camera, **M** auto sweep / manual, **K** / **L** less / more noise
(switches to manual).

## Run

```bash
python3 python/examples/18_camera_effects/camera_effects.py
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server`
without a window). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`.
Ctrl+C ends the script; its entities leave with it.
