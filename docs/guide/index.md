# Before you write

This guide is for developers who want their own program in a world. It uses the Python SDK; the same messages are
in the C++ library and in the [protocol](../protocol.md).

## Set up

```bash
pip install rotonyx-world
```

Python 3.10 or later. You need a world to join: start the viewer (it hosts one on `ws://127.0.0.1:9110/`), or a
server without a window:

```bash
rotonyx-world-server --place 50.45,30.52
```

Every example takes another world's address as its first argument or from the environment:

```bash
python hello.py ws://192.168.1.20:9110/
ROTONYX_WORLD=ws://192.168.1.20:9110/ python hello.py
```

## Conventions

| | |
|---|---|
| **Position** | metres **north, east, down** (NED) from the session origin. Up is negative: 10 m above a ground at `z = 3` is `z = -7`. |
| **An entity's own axes** | **forward, right, down** (FRD). |
| **Angles** | radians, unless the name ends in `_deg`. Yaw 0 looks north; positive turns east (clockwise seen from above). |
| **Attitude** | yaw, or a quaternion `[w, x, y, z]` turning body axes into NED (`yaw_quat(yaw, pitch, roll)`). |
| **Time** | seconds on the session clock: `world.session_time()`. |
| **Colours** | `"#rrggbb"` or `"#rrggbbaa"`. |

## The shape of a participant

```python
from rotonyx_world import World, run, url_from_args

async def main():
    async with World.connect(url_from_args(), name="my simulator") as w:
        ...                       # spawn entities, then loop: ask the world, step your model, send poses

run(main)                         # asyncio.run that ends quietly on Ctrl+C
```

- `World.connect` says hello and learns the session: `w.session` (origin, spawn point, weather, credits),
  `w.participant` (your number), `w.limits`.
- Leaving the `async with` block closes the connection, and **your entities leave with you**.
- A request the server refuses raises `WorldError`; its `.code` is the protocol's error code (`bad_message`,
  `not_owner`, `limit`, …).

## The chapters

1. [Your first participant](first-participant.md) — connect, find the ground, place a thing.
2. [Entities and models](entities.md) — shapes, glTF, nodes and joints, templates, solids.
3. [Moving things](moving.md) — pose frames, rates, the session clock.
4. [Asking the world](world-queries.md) — heights, rays, obstacles.
5. [Bodies the server moves](server-physics.md) — crates, pushes, vehicles.
6. [Cameras and input](cameras-input.md) — cameras, views, keys from the viewer.
7. [Drawing on the screen](canvas.md) — the 2D canvas: an OSD, gauges, a panel.
8. [Weather and time](weather-time.md) — the session's wind and clock.
9. [Examples](examples.md) — all twenty-three, by what they show.
