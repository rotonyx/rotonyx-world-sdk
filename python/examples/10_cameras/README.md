# 10 · Cameras and views

One script, three entities, five views. The script switches them every 5 s; N switches now.

| Entity | Camera | |
|---|---|---|
| camera tower | `tower cam` | on the jointed head that turns to follow the cart |
| camera tower | `sky cam` | 30 m up, looking straight down (a camera may hang anywhere) |
| cart | `onboard` | wide angle with a `lens` effect: barrel distortion, vignette, colour fringes |
| tripod | `ground cam` | low, at the edge of the circle |
| cart | `""` | the viewer's own third-person view |

- `camera(name, pos, fov_deg, node=, pitch_deg=)` and `effects=[{"type": "lens", "barrel": 0.25, "vignette": 0.45,
  "chromatic_aberration": 0.004}]`.
- `w.view(entity, camera)` asks the viewers that look at one of your entities to show that camera; it returns how
  many did. A viewer that looks elsewhere (another participant's entity, free flight) is never taken over.
- Viewer keys: C (camera / third person), [ and ] (cameras of this entity), Tab (every entity and camera), F (free
  flight and back).

## Run

```bash
python3 python/examples/10_cameras/cameras.py
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
