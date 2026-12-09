#!/usr/bin/env python3
"""A 12 t bulldozer drives north and pushes whatever has a mass (run crates.py first).

Each tick it casts a ray ahead of its blade. A hit tells it what is there: a building or a tree stops it; another
participant's entity comes with its mass_kg. Then the bulldozer works out how hard it pushes (to bring the crate up to
its own speed, at most its engine force times the tick) and sends that impulse to the crate's owner with `push`.
Whether the crate moves is up to its owner (crates.py). The bulldozer watches the crate's pose: a crate that does not
move holds the bulldozer back.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, box_solid, node, pose, primitive, run, text, url_from_args  # noqa: E402

MASS = 12000.0         # kg
FORCE = 90000.0        # N: the most the tracks can push with
SPEED = 2.5            # m/s
BOUNCE = 0.5           # how springy a hit is: light crates fly ahead a little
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
        v, status, harder = 0.0, "driving", 0.0
        async for t in w.ticks(HZ):
            dt = 1.0 / HZ
            v = min(SPEED, v + FORCE / MASS * dt)                  # the engine pulls toward cruise speed
            # Two rays ahead of the blade, 0.25 m and 0.9 m above the ground under it: low crates and tall walls.
            [gb] = await w.height([(n + BLADE, EAST)])
            reach = v * dt + 0.3
            hits = await w.raycasts([((n + BLADE, EAST, gb - h), (n + BLADE + reach, EAST, gb - h)) for h in (0.25, 0.9)],
                                    ignore=[me])
            hit = min((h for h in hits if h["hit"]), key=lambda h: h["distance"], default={"hit": False})
            if hit["hit"] and hit["kind"] in ("building", "house", "tree"):
                v, status, harder = 0.0, f"blocked by a {hit['kind']}", 0.0
            elif hit["hit"] and hit["kind"] == "entity":
                other = hit["entity_id"]
                m = float(hit.get("mass_kg", 1e9))                 # no mass given: treat it as immovable
                seen = w.poses.get(other, {}).get("vel") or (0.0, 0.0, 0.0)
                closing = v - seen[0]                              # how much faster we go than the crate (north)
                touching = hit["distance"] <= v * dt + 0.05            # the blade reaches it this tick
                if seen[0] > 0.8 * SPEED:
                    harder = 0.0                                   # it keeps up: no need to push harder
                if touching and closing > 0.0:
                    # Bring it up to speed, engine permitting. If it did not speed up last time (something behind it,
                    # or it is heavy), push harder: like a driver who gives more throttle until the load moves.
                    j = min(FORCE * dt, max(m * closing * (1.0 + BOUNCE), harder * 1.5))
                    harder = j
                    await w.push(other, (j, 0.0, 0.0), at=hit["at"], by=me)
                    v = max(seen[0], v - j / MASS)                 # what we gave, we lose
                # The blade cannot pass through the crate: at most up to it this tick, then as fast as the crate goes.
                v = min(v, max(seen[0], 0.0) + max(0.0, hit["distance"] - 0.05) / dt)
                if not touching:
                    harder = 0.0
                name = w.entities.get(other, {}).get("name", f"entity {other}")
                status = f"pushing {name} ({m:.0f} kg)" if seen[0] > 0.05 else f"stuck at {name} ({m:.0f} kg)"
            else:
                status, harder = "driving", 0.0
            n += v * dt
            [g] = await w.height([(n, EAST)])
            w.set_pose(me, (n, EAST, g), 0.0, vel=(v, 0.0, 0.0))
            await w.send_poses()
            if int(t * HZ) % 6 == 0:
                await w.hud(me, [text(0.03, 0.9, f"{v:4.1f} m/s", 0.05), text(0.03, 0.95, status, 0.03)])


run(main)
