# Bodies the server moves

Give an entity a solid, a mass and `"physics": "server"`, and the server's physics takes it: gravity, the terrain,
buildings, trees, and every other body. You get its poses back like anyone else's.

## Crates

```python
from rotonyx_world import World, box_solid, pose, primitive

def crate(name, at, size=(1.0, 1.0, 1.0), mass=25.0):
    return {"name": name, "kind": "prop",
            "model": primitive("box", list(size), "#b5835a"),      # what viewers draw
            "solid": box_solid(list(size), mass_kg=mass),          # what the physics uses
            "physics": "server", "pose": pose(at)}

async with World.connect(url, name="crates", physics="server") as w:
    sp = w.session["spawn"]
    n, e = sp["n"] + 15, sp["e"]
    [g] = await w.height([(n, e)])
    tower = await w.spawn([crate(f"crate {k}", (n, e, g - 0.8 - 1.05 * k)) for k in range(6)])
```

## Push them

```python
await w.impulse(tower[0], (0, 400, 0))                         # a kick east, N·s
await w.force(tower[1], (0, 0, -600), hold_s=0.5)              # 600 N upwards for half a second
await w.velocity(tower[2], vel=(3, 0, 0), rate=(0, 0, 1.0))    # set its speed and spin outright
```

`w.poses[tower[0]]` then shows where it went.

## Vehicles

A server-moved entity may be a wheeled vehicle: you describe the wheels, the server does suspension, tyres and
engine, and you only press the pedals.

```python
WHEEL_R = 0.33
VEHICLE = {"wheels": [{"pos": [x, y, -0.5], "radius": WHEEL_R, "width": 0.25,
                       "steer": x > 0, "drive": x < 0, "handbrake": x < 0}
                      for x in (1.3, -1.3) for y in (-0.8, 0.8)]}
[car] = await w.spawn([{"name": "car", "kind": "vehicle",
                        "model": primitive("box", [4.2, 1.8, 1.2], "#c0392b"),
                        "solid": box_solid([4.2, 1.8, 1.2], mass_kg=1300),
                        "physics": {"mode": "server", "vehicle": VEHICLE},
                        "pose": pose((n, e, g - 1.0))}])

await w.request({"type": "drive", "entity_id": car, "throttle": 0.6, "steer": 0.2, "brake": 0.0})
```

Send `drive` a few times a second; the server holds the last one. Example 08 is this car (driven by the script or
from the viewer's keys), example 21 a monster truck whose suspension you can watch.

![A monster truck on the server's vehicle physics, with its suspension drawn on the canvas](../img/shot-truck.jpg)

## When your own entity meets a server body

An entity you move yourself (an aircraft, a bulldozer) pushes server bodies out of its way when it has a solid, and
you learn about it:

```python
w.on("contact", lambda m: print("hit", m["kind"], m["other"], "with", m["impulse"], "N·s"))
```

## Time control

Server bodies obey the session clock: paused, they stand; at rate 0.25 they fall in slow motion; a step moves them
by exactly that time.

Next: [Cameras and input](cameras-input.md).
