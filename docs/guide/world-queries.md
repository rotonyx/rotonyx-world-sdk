# Asking the world

Your model needs the surface it moves on and the things it can hit. The server answers from the real terrain,
buildings, trees, street furniture — and from other participants' solids.

## Height

```python
[z] = await w.height([(n, e)])                              # the ground; down is +
zs = await w.height([(n + dx, e + dy) for dx, dy in WHEELS])  # many points, one round trip
```

The top of whatever stands there — a roof, a crate, a parked car — and what it is:

```python
down, kinds, ids = await w.height([(n, e)], objects=True, ignore=[my_entity])
# down[0] = -12.4, kinds[0] = "building", ids[0] = the entity's id when it is a participant's
```

`ignore` lists entity ids the answer must not see: usually your own.

## Rays

```python
hit = await w.raycast((n, e, z), (n + 50, e, z), ignore=[my_entity])
if hit["hit"]:
    print(hit["kind"], "at", hit["distance"], "m, normal", hit["normal"])
```

```text
building at 23.4 m, normal [-1.0, 0.0, 0.0]
```

| Field | Meaning |
|---|---|
| `hit` | something is on the segment |
| `at`, `distance` | where, and how far from the start |
| `normal` | the surface's outward direction |
| `kind` | `ground`, `building`, `house`, `tree`, `prop`, `structure`, `pylon`, `entity` |
| `entity_id`, `owner`, `mass_kg` | when it is a participant's entity |

Up to 64 rays in one round trip — the sensors of a car, the feet of a walker:

```python
hits = await w.raycasts([(start, end) for start, end in RAYS], ignore=[my_entity])
```

## A model on the world's surface

A wheeled or legged thing that follows the ground usually needs, per step: the heights under its contact points
(one `height` call) and a few rays ahead (one `raycasts` call). Example 09 is a car built that way; example 12 a
walking man that steps up kerbs and stops at walls.

![A car with its own physics on the world's ground](../img/shot-car.jpg)

## Hitting other things

- **You hit a server-moved body or the world.** Give your entity a solid; the server tells you with a `contact`
  message: `w.on("contact", fn)` — `{entity_id, other, kind, impulse, at}`.
- **You hit another participant's entity.** Only its owner moves it. Tell the owner: `await w.push(entity_id,
  impulse, at)`; it receives a `push` message and decides what its model does.

## How fast is a query

A query is a round trip to the server: well under a millisecond on the same computer, the network's delay
otherwise. Ask for everything a step needs in one call rather than point by point.

!!! note "Where the world is built"
    The server builds the world where participants and viewers are. A query far from anyone — and outside any
    built region — is answered from coarser data or as flat ground. Put your first objects near the session's
    spawn point.

Next: [Bodies the server moves](server-physics.md).
