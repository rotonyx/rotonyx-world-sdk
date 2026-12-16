# Quick start

From nothing to your own object in a real place, in about five minutes.

## 1. Get the programs

=== "Linux"

    ```bash
    curl -LO https://data.rotonyx.com/releases/rotonyx-world-0.2.0-linux-x86_64.tar.gz
    tar xzf rotonyx-world-0.2.0-linux-x86_64.tar.gz
    cd rotonyx-world-0.2.0-linux-x86_64
    ./rotonyx-viewer
    ```

    Needs a 64-bit Linux from 2019 or later and a graphics card with Vulkan.

=== "Windows"

    Download
    [rotonyx-world-0.2.0-windows-x86_64.zip](https://data.rotonyx.com/releases/rotonyx-world-0.2.0-windows-x86_64.zip),
    unpack it and start `rotonyx-viewer.exe`.

    Windows 10 or 11 and a graphics card with Vulkan. The programs are not signed yet: Windows may show "unknown
    publisher" — choose **More info**, then **Run anyway**.

The archive is about 270 MB: it carries the low view of the whole planet.

## 2. First start

The world is there at once, in the low view. The viewer offers the **mid view** (finer heights and the real land
cover of the planet, 1.6 GB): take it now or later — you can fly meanwhile.

![The first start](img/shot-offer.jpg)

## 3. Get a territory in the high view

++esc++ → **World data: map of territories**. Pick a blue territory, press **Download**, then **Start here**.

![The map of territories](img/shot-map.jpg)

Now the place has its real roads, buildings and trees:

![A territory in the high view](img/shot-third.jpg)

## 4. Put something into the world

Leave the viewer running. In a terminal:

```bash
pip install rotonyx-world
```

Save this as `hello.py`:

```python
import asyncio
from rotonyx_world import World, pose, primitive, run

async def main():
    async with World.connect("ws://127.0.0.1:9110/", name="hello") as w:
        sp = w.session["spawn"]                              # where viewers start
        n, e = sp["n"] + 12, sp["e"]                         # 12 m north of it
        [ground] = await w.height([(n, e)])
        [ball] = await w.spawn([{"name": "ball",
                                 "model": primitive("sphere", [1, 1, 1], "#ff7030"),
                                 "pose": pose((n, e, ground - 0.5))}])
        print("the ball is entity", ball, "- Ctrl+C removes it")
        await asyncio.Event().wait()                         # it lives as long as the script does

run(main)
```

```bash
python hello.py
```

```text
the ball is entity 1 - Ctrl+C removes it
```

The viewer turns to your ball. Stop the script and the ball leaves with it.

## 5. Make it move, then stop time

Get the examples and run the one that bounces a ball by the session clock:

```bash
git clone https://github.com/rotonyx/rotonyx-world-sdk
python rotonyx-world-sdk/python/examples/23_time_control/time_control.py
```

In the viewer press ++f9++: the session pauses and the ball hangs in the air. ++f10++ moves time on by a step,
++f9++ lets it run again, ++f7++ and ++f8++ slow it down and speed it up.

![A paused session](img/shot-paused.jpg)

## What next

- A car you drive from the viewer's keyboard: `python/examples/08_car_builtin/car.py --manual`.
- A flight controller's simulation in this world: [Bridges](components/bridges.md).
- Write your own participant: [SDK guide](guide/index.md).
- A world without a window for tests: [World server](components/server.md).

!!! tip "Something went wrong?"
    Start the viewer from a terminal: the first line it prints names the version and the graphics card. Send that
    output with a description to
    [the issue tracker](https://github.com/rotonyx/rotonyx-world-sdk/issues).
