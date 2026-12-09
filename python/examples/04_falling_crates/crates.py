#!/usr/bin/env python3
"""Falling crates: the server's built-in physics. Nothing here computes a fall, a bounce or a stack: the crates are
spawned with physics "server" (a solid with convexes and a mass), and the server moves them — gravity, the ground,
the world's buildings and trees, each other. The script only watches where they are.

    python3 crates.py            # a tower, a pyramid, and a barrel dropped on the tower
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, box_solid, pose, primitive, run, url_from_args  # noqa: E402


def crate(name, at, size=(1.0, 1.0, 1.0), mass=25.0, color="#b5835a"):
    """A crate the server moves: its solid (shape + mass) is what the physics uses, its model what viewers draw."""
    return {"name": name, "kind": "prop", "model": primitive("box", list(size), color),
            "solid": box_solid(list(size), mass_kg=mass), "physics": "server", "pose": pose(at)}


async def main():
    async with World.connect(url_from_args(), name="falling crates", physics="server") as w:
        sp = w.session.get("spawn", {"n": 0.0, "e": 0.0})
        n0, e0 = sp["n"] + 15.0, sp["e"]                       # 15 m in front of where viewers start
        [g] = await w.height([(n0, e0)])
        items = [crate(f"tower {k + 1}", (n0, e0, g - 0.5 - 1.05 * k - 0.3)) for k in range(6)]
        for row, count in enumerate((3, 2, 1)):                 # a pyramid beside it
            for k in range(count):
                items.append(crate(f"pyramid {row}.{k}", (n0, e0 + 4.0 + 1.05 * k + 0.52 * row, g - 0.5 - 1.05 * row - 0.3)))
        ids = await w.spawn(items)
        names = {i: it["name"] for i, it in zip(ids, items)}
        print(f"{len(ids)} crates; the viewer looks at the first")
        await asyncio.sleep(4.0)
        [barrel] = await w.spawn([crate("barrel", (n0 + 0.3, e0 + 0.2, g - 12.0), size=(0.7, 0.7, 1.0), mass=180.0, color="#2c7fb8")])
        names[barrel] = "barrel"
        print("a 180 kg barrel falls on the tower")
        await asyncio.sleep(6.0)
        for i in ids + [barrel]:
            p = w.poses.get(i)
            if p:
                print(f"{names[i]:>12}: n {p['pos'][0] - n0:+6.2f} e {p['pos'][1] - e0:+6.2f} "
                      f"height {g - p['pos'][2]:5.2f} m")
        print("Ctrl+C ends; the crates leave with the script")
        while True:
            await asyncio.sleep(1.0)


run(main)
