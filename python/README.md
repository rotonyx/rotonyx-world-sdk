# rotonyx-world

Python SDK of **Rotonyx World**: a shared 3D world on real terrain. A world server builds the world (terrain, land
cover, roads, buildings, trees) from open map data; any program joins it as a participant — places entities, streams
their poses, hangs cameras on them, asks the world for ground and obstacles, draws on a 2D canvas over its cameras.
The viewer shows the world through any camera.

```bash
pip install rotonyx-world            # the SDK: module rotonyx_world (needs only `websockets`)
pip install "rotonyx-world[all]"     # plus what the simulator bridges need (pymavlink, jsbsim)
```

```python
from rotonyx_world import World, pose, primitive, run, url_from_args

async def main():
    async with World.connect(url_from_args(), name="hello box") as w:
        [ground] = await w.height([(10, 0)])           # z of the ground 10 m north (NED: down is +)
        await w.spawn([{
            "name": "hello box",
            "model": primitive("box", [2, 2, 2], "#e67e22"),
            "pose": pose((10, 0, ground - 1)),
        }])
        await asyncio.Event().wait()                   # the box lives as long as we stay connected

import asyncio
run(main)
```

A world must be running: the viewer (it has a world inside) or `rotonyx-world-server`. Both are free and come as
binaries in the releases of <https://github.com/rotonyx/rotonyx-world-sdk>; examples, the protocol and the canvas
guide are in that repository.

## Simulators you already use

| Command | What appears in the world | Extra |
|---|---|---|
| `rotonyx-px4-sih` | PX4 flying its built-in simulation (SIH) | `rotonyx-world[mavlink]` |
| `rotonyx-ardupilot-sitl` | ArduPilot SITL (copter, plane) | `rotonyx-world[mavlink]` |
| `rotonyx-jsbsim` | a JSBSim aircraft, run inside the bridge or streamed from outside | `rotonyx-world[jsbsim]` |

Each takes the world's address as its first argument (default `ws://127.0.0.1:9110/` or `$ROTONYX_WORLD`) and
explains the rest with `--help`.

## Licence

Apache License 2.0. "Rotonyx" is a trademark. Map data shown by the world has its own licences and attribution; the
server tells every participant in `welcome.session.credits`.
