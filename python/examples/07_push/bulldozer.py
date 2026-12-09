#!/usr/bin/env python3
"""A 12 t bulldozer drives north and pushes the crates (run crates.py first).

The bulldozer moves itself (its own physics: it streams poses). Its solid makes it a body in the server's physics
that pushes the server's crates out of the way, and the server tells it what it hit with "contact" messages (what,
how hard). What a hit does to the bulldozer is its own decision: a building or a tree stops it, and so does anything
heavier than it can push (the 20 t concrete block).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, box_solid, node, pose, primitive, run, text, url_from_args  # noqa: E402

MASS = 12000.0         # kg
SPEED = 2.5            # m/s
TOO_HEAVY = 15000.0    # kg: what the tracks cannot push
HZ = 30
EAST = 0.0
BLADE = 2.6            # m from the middle to the blade

DOZER = {
    "name": "bulldozer", "kind": "vehicle",
    "nodes": [node("body", (0, 0, -1.2), model=primitive("box", [4.0, 2.4, 1.6], "#f39c12")),
              node("cab", (-0.8, 0, -2.4), model=primitive("box", [1.6, 1.6, 1.0], "#2c3e50")),
              node("blade", (2.4, 0, -0.6), model=primitive("box", [0.3, 3.2, 1.2], "#7f8c8d"))],
    "solid": box_solid([5.0, 3.2, 2.8], top=-2.9, mass_kg=MASS),
}


async def main():
    async with World.connect(url_from_args(), name="bulldozer") as w:
        n = 0.0
        [g] = await w.height([(n, EAST)])
        [me] = await w.spawn([dict(DOZER, pose=pose((n, EAST, g)))])
        v, status = SPEED, "driving"
        hits = []
        w.on("contact", hits.append)
        async for t in w.ticks(HZ):
            dt = 1.0 / HZ
            # What the server says we hit since the last tick.
            for h in hits:
                if h.get("other"):
                    other = w.entities.get(h["other"], {})
                    mass = other.get("solid", {}).get("mass_kg", 0.0)
                    status = f"pushing {other.get('name', h['other'])} ({mass:.0f} kg)"
                    if mass > TOO_HEAVY:
                        v, status = 0.0, f"stopped: {other.get('name')} is too heavy ({mass:.0f} kg)"
            hits.clear()
            # Buildings and trees: a ray ahead of the blade (our own physics decides to stop).
            [gb] = await w.height([(n + BLADE, EAST)])
            [hit] = await w.raycasts([((n + BLADE, EAST, gb - 0.9), (n + BLADE + v * dt + 0.3, EAST, gb - 0.9))], ignore=[me])
            if hit["hit"] and hit["kind"] in ("building", "house", "tree", "structure"):
                v, status = 0.0, f"blocked by a {hit['kind']}"
            n += v * dt
            [g] = await w.height([(n, EAST)])
            w.set_pose(me, (n, EAST, g), 0.0, vel=(v, 0.0, 0.0))
            await w.send_poses()
            if int(t * HZ) % 6 == 0:
                await w.hud(me, [text(0.03, 0.9, f"{v:4.1f} m/s", 0.05), text(0.03, 0.95, status, 0.03)])


run(main)
