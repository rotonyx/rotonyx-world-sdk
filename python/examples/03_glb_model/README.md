# 03 · A glTF model at a chosen point

Place a 3D model (GLB/glTF) on the ground at a point given in metres or in latitude/longitude, turned
to a heading, with a solid box so other participants collide with it.

`make_model.py` writes `tower.glb`, a small watch tower made of boxes in plain Python: a model of our own, free of
third-party licences. Any GLB from Blender etc. works the same way (`--model my.glb`). `place_model.py` makes the
tower on its first run.

- `gltf(path_or_url)`: a file on the viewer's machine or an http(s) URL. glTF axes: +Y up, -Z forward; the model's
  origin goes to the entity's position (here: its foot on the ground).
- `w.to_ned(lat, lon)`: degrees to metres from the session origin.
- `box_solid([x, y, z], top=-z)`: a box from the foot up, for collisions (physics, rays).

## Run

```bash
python3 python/examples/03_glb_model/place_model.py --at 40,-10 --yaw 30
python3 python/examples/03_glb_model/place_model.py --geo 50.5335,30.5978
python3 python/examples/03_glb_model/place_model.py --model my.glb --solid 3,3,6
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
