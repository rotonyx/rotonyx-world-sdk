#!/usr/bin/env python3
"""Crates with mass on the server's built-in physics. Run this first, then bulldozer.py in another terminal.

The crates are spawned with physics "server": the server moves them — gravity, friction on the ground, each other,
and whatever pushes them (the bulldozer's blade, another participant's push message). This script has no physics
code at all; compare with how much the crates had to compute when they moved themselves (example 09 does that for a
car).
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, box_solid, pose, primitive, run, url_from_args  # noqa: E402

CRATES = [   # name, size [x, y, z] m, mass kg, colour, north m
    ("cardboard box", [0.6, 0.6, 0.6], 8, "#c8a165", 14),
    ("barrel", [0.7, 0.7, 1.0], 120, "#2c7fb8", 24),
    ("concrete block", [1.5, 3.0, 1.2], 20000, "#9e9e9e", 36),
]
EAST = 0.0


async def main():
    async with World.connect(url_from_args(), name="crates", physics="server") as w:
        ground = await w.height([(n, EAST) for *_, n in CRATES])
        items = [{"name": name, "kind": "prop", "model": primitive("box", size, color), "solid": box_solid(size, mass_kg=mass),
                  "pose": pose((n, EAST, g - size[2] / 2))} for (name, size, mass, color, n), g in zip(CRATES, ground)]
        for eid, (name, _, mass, *_) in zip(await w.spawn(items), CRATES):
            print(f"{name}: entity {eid}, {mass} kg")
        print("the server moves them now; Ctrl+C ends")
        while True:
            await asyncio.sleep(1.0)


run(main)
