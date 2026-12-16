# Cameras and input

## Cameras

A camera sits on an entity (or on one of its nodes) and looks forward:

```python
from rotonyx_world import camera

PLANE = {
    "name": "plane", "kind": "aircraft", "model": ...,
    "cameras": [
        camera("cockpit", pos=(0.6, 0, -0.5), fov_deg=80),
        camera("tail", pos=(-6, 0, -2), fov_deg=60, pitch_deg=-10),      # pitch_deg > 0 looks up
        camera("gear", pos=(0.2, 0, 0.4), fov_deg=100, node="nose_leg"),  # rides on a node
    ],
}
```

`fov_deg` is the vertical field of view. In the viewer ++c++ switches between the entity's camera and the
third-person view, ++bracket-left++ ++bracket-right++ go through its cameras.

## Ask viewers to switch

```python
viewers = await w.view(plane, "cockpit")     # "" = third person; returns how many viewers followed
```

Only viewers already looking at your entities follow; nobody is pulled away from someone else's.

## Who is watching

```python
w.on("watch", lambda m: print(m))            # a viewer started or stopped looking, and through which camera
```

Useful to draw an OSD only while someone looks through the camera it belongs to.

## Camera effects

An effect is part of the camera's description; the viewer draws it for whoever looks through that camera.

```python
from rotonyx_world import camera, interference

camera("fpv", pos=(0.1, 0, -0.03), fov_deg=120, pitch_deg=25,
       effects=[{"type": "lens", "barrel": 0.25, "vignette": 0.3},
                interference(level=0.0, signal="analog")])           # radio noise, declared clean

await w.set_interference(drone, "fpv", 0.4)                           # later: the link got worse
```

The owner alone decides the noise level — from its own radio model, for example. A viewer never adds noise by
itself.

## Keys from the viewer

Declare the actions your entity understands; the viewer shows them and sends them while someone looks at it:

```python
PLANE["inputs"] = [{"action": "pitch_up", "label": "Nose up", "key": "S"},
                   {"action": "pitch_down", "label": "Nose down", "key": "W"},
                   {"action": "reset", "label": "Back to the runway", "key": "R"}]

held = set()

def on_input(m):
    if m.get("action") == "reset" and m["state"] == "press":
        model.reset()
    elif m.get("action"):
        (held.discard if m["state"] == "release" else held.add)(m["action"])

w.on("input", on_input)
```

Keys you did not declare arrive as raw keys (`m["key"]`). For mouse and gamepad:

```python
await w.subscribe(keys=True, mouse=True, gamepad=True)
```

A camera made with `capture_mouse=True` takes the mouse while someone looks through it — a free-look cockpit.

![An arcade aeroplane flown from the viewer's keyboard](../img/shot-plane.jpg)

Next: [Drawing on the screen](canvas.md).
