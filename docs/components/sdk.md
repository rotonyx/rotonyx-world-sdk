# SDK

The SDK is the open side of Rotonyx World: the protocol and two libraries that speak it. With it your program
becomes a participant.

## Python

```bash
pip install rotonyx-world
```

One module, `rotonyx_world`, on `asyncio`; it needs only the `websockets` package. Ten lines put a box into the
world:

```python
import asyncio
from rotonyx_world import World, pose, primitive, run

async def main():
    async with World.connect("ws://127.0.0.1:9110/", name="hello box") as w:
        [ground] = await w.height([(10, 0)])                    # the ground 10 m north of the origin
        await w.spawn([{"name": "hello box",
                        "model": primitive("box", [2, 2, 2], "#e67e22"),
                        "pose": pose((10, 0, ground - 1))}])    # down is +, so "- 1" is one metre up
        await asyncio.Event().wait()                            # the box lives as long as the script does

run(main)
```

The package also holds `rotonyx_osd` — a pilot's OSD made of canvas items, to use or to copy — and the bridge
commands.

## C++

Two small libraries for CMake projects (C++20):

| Library | What | Needs |
|---|---|---|
| `fdm_world_proto` | Every message and binary frame of the protocol: build, parse, check | nlohmann-json |
| `fdm_world_ws` | A WebSocket client and hub (Linux and Windows) | nothing else |

```cmake
add_subdirectory(rotonyx-world-sdk)
target_link_libraries(my_simulator PRIVATE fdm_world_proto fdm_world_ws)
```

## Any other language

The [protocol](../protocol.md) is the contract. A participant is a WebSocket client that sends JSON and one kind of
binary frame; the Python module is about a thousand lines and a good thing to read next to the specification.

## Examples

Twenty-three scripts, each for one task, from a box to a car with suspension, a walking man, an aeroplane and an
instrument panel: [Examples](../guide/examples.md).

Start here: [SDK guide](../guide/index.md).
