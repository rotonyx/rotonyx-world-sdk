#!/usr/bin/env python3
"""Every primitive shape, and many copies of one template placed with a single message."""
import asyncio
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, copy, pose, primitive, run, url_from_args  # noqa: E402

SHAPES = [  # shape, size [forward, right, down] m, colour
    ("box", [2, 1, 1], "#c0392b"),
    ("sphere", [1.5, 1.5, 1.5], "#2980b9"),
    ("cylinder", [1, 1, 2], "#27ae60"),     # a cylinder stands along its z axis (down)
    ("capsule", [0.8, 0.8, 2.2], "#8e44ad"),
]


async def main():
    async with World.connect(url_from_args(), name="shapes") as w:
        # 1. Four shapes in a row, 4 m apart, 15 m north. Each sits on the ground: centre = ground - half height.
        points = [(15, -6 + 4 * k) for k in range(len(SHAPES))]
        ground = await w.height(points)
        items = []
        for (shape, size, color), (n, e), g in zip(SHAPES, points, ground):
            items.append({"name": shape, "model": primitive(shape, size, color), "pose": pose((n, e, g - size[2] / 2))})
        ids = await w.spawn(items)
        print("shapes:", dict(zip([s[0] for s in SHAPES], ids)))

        # 2. A template is described once, then copied by name: cheap to send, same look.
        await w.define("post", {"name": "post", "model": primitive("cylinder", [0.3, 0.3, 1.5], "#f1c40f")})
        ring = [(15 + 10 * math.cos(a), 10 * math.sin(a)) for a in (2 * math.pi * k / 24 for k in range(24))]
        ground = await w.height(ring)
        posts = await w.spawn([copy("post", f"post {k}", (n, e, g - 0.75)) for k, ((n, e), g) in enumerate(zip(ring, ground))])
        print(len(posts), "posts in one spawn message - Ctrl+C removes everything")
        await asyncio.Event().wait()


run(main)
