#!/usr/bin/env python3
"""A quarter of your own buildings: static boxes that stay in the world after the script leaves (persist).

    python3 python/examples/15_quarter/quarter.py [--url ws://127.0.0.1:9110/] [--at 60,40]
"""
import argparse
import asyncio
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, box_solid, pose, primitive  # noqa: E402


async def main(url, n0, e0):
    rnd = random.Random(7)
    async with World.connect(url, name="quarter") as w:
        items = []
        spots = [(n0 + i * 20, e0 + j * 18) for i in range(4) for j in range(4)]
        ground = dict(zip(spots, await w.height(spots)))   # each house stands on the real ground
        for i in range(4):
            for j in range(4):
                h = rnd.choice([6, 9, 12, 18])
                items.append({"name": f"house {i}-{j}", "kind": "building", "persist": True,
                              "model": primitive("box", [12, 10, h], rnd.choice(["#b5a48b", "#9c8f7a", "#c9c1b1"])),
                              "solid": box_solid([12, 10, h]),
                              "pose": pose((n0 + i * 20, e0 + j * 18, ground[(n0 + i * 20, e0 + j * 18)] - h / 2))})
        ids = await w.spawn(items)
        print(f"quarter: {len(ids)} buildings placed, they stay after this script leaves")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="ws://127.0.0.1:9110/")
    ap.add_argument("--at", default="60,40")
    a = ap.parse_args()
    n, e = (float(x) for x in a.at.split(","))
    asyncio.run(main(a.url, n, e))
