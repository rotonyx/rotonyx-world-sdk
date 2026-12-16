# Your first participant

## Connect and look at the session

```python
import asyncio
from rotonyx_world import World, run, url_from_args

async def main():
    async with World.connect(url_from_args(), name="first") as w:
        print("session", w.session["id"], "- I am participant", w.participant)
        print("origin", w.session["origin"])          # {"lat": 50.5, "lon": 30.5, "alt": 97.9}
        print("spawn", w.session["spawn"])            # where viewers start: {"n", "e", "agl_m", "yaw_deg"}

run(main)
```

```text
session s-1797419567338 - I am participant 2
origin {'lat': 50.5, 'lon': 30.5, 'alt': 97.8984}
spawn {'n': -5565.97, 'e': 1416.16, 'agl_m': 2.0, 'yaw_deg': 0.0}
```

The **origin** is the point on Earth where north, east and down are all zero. The **spawn point** is where a viewer
stands when it has nothing to look at — a good place to put your first object, because that is where people are
looking and where the world is already built.

## Find the ground

The ground is not at zero. Ask:

```python
sp = w.session["spawn"]
n, e = sp["n"] + 12.0, sp["e"]                # 12 m north of the spawn point
[ground] = await w.height([(n, e)])           # z of the ground there; down is +
```

`height` takes many points in one round trip. A degree position turns into metres with
`w.to_ned(lat, lon)` (a flat-earth formula, fine within a few kilometres of the origin).

## Place a thing

```python
from rotonyx_world import pose, primitive

[crate] = await w.spawn([{
    "name": "crate",
    "model": primitive("box", [1.0, 1.0, 1.0], "#b5835a"),    # size forward, right, down, in metres
    "pose": pose((n, e, ground - 0.5), yaw=0.3),             # its centre half a metre above the ground
}])
```

`spawn` takes a list and returns the ids in order. The viewer turns to a new entity when it was looking at nothing.

## Stay

An entity lives while its owner is connected:

```python
await asyncio.Event().wait()      # until Ctrl+C
```

To leave something behind — a building, a marker for others — spawn it with `"persist": True`; it then belongs
to nobody and stays until the server stops.

## Change and remove

```python
await w.update(crate, name="crate (moved)", pose=pose((n + 2, e, ground - 0.5)))
await w.remove([crate])
```

Only the owner may change, move or remove an entity: for someone else's the server answers `not_owner`.

Next: [Entities and models](entities.md).
