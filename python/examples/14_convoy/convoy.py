#!/usr/bin/env python3
"""A convoy of 20 tanks from one script: each has a driver and a gunner camera; keys 1/2 switch the viewer's camera,
Space fires (printed). The tanks follow a winding road 25 m apart.

    python3 python/examples/14_convoy/convoy.py [--url ws://127.0.0.1:9110/] [--tanks 20] [--seconds 120]
"""
import argparse
import asyncio
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, box_solid, camera, copy, primitive  # noqa: E402

TANK = {
    "name": "tank", "kind": "vehicle", "model": primitive("box", [6.5, 3.4, 2.3], "#4b5320"),
    "nodes": [{"name": "turret", "pos": [0, 0, -1.4], "joint": {"type": "hinge", "axis": [0, 0, 1]}}],
    "cameras": [camera("driver", (2.8, -0.7, -0.9), 75), camera("gunner", (0.8, 0, -0.5), 30, node="turret")],
    "solid": box_solid([6.5, 3.4, 2.3]),
    "inputs": [{"action": "fire", "label": "Fire", "key": "Space"},
               {"action": "seat_1", "label": "Driver", "key": "1"},
               {"action": "seat_2", "label": "Gunner", "key": "2"}],
}


def road(s):
    """Point and heading on the road at distance s (m): a gentle S-curve heading north."""
    n, e = s, 30 * math.sin(s / 80)
    return (n, e, -1.15), math.atan2(30 / 80 * math.cos(s / 80), 1.0)   # z: 1.15 m above the ground (half the hull)


async def main(url, tanks, seconds):
    async with World.connect(url, name="convoy") as w:
        await w.define("tank", TANK)
        ids = await w.spawn([copy("tank", f"T-{i + 1}", road(-25 * i)[0]) for i in range(tanks)])
        print(f"convoy: {len(ids)} tanks, participant {w.participant}")

        async def on_input(ev):
            name = f"T-{ids.index(ev['entity_id']) + 1}" if ev["entity_id"] in ids else ev["entity_id"]
            if ev.get("action") == "fire" and ev["state"] == "press":
                print(f"{name}: fire!")
            elif ev.get("action") in ("seat_1", "seat_2") and ev["state"] == "press":
                await w.view(ev["entity_id"], "driver" if ev["action"] == "seat_1" else "gunner")

        w.on("input", on_input)
        async for t in w.ticks(30):
            if t > seconds:
                break
            places = [road(6.0 * t - 25 * i) for i in range(len(ids))]   # 6 m/s
            ground = await w.height([(p[0], p[1]) for p, _ in places])   # one question for the whole convoy
            for i, (eid, (pos, heading), g) in enumerate(zip(ids, places, ground)):
                w.set_pose(eid, (pos[0], pos[1], g + pos[2]), heading, joints=[0.6 * math.sin(0.3 * t + i)])
            await w.send_poses()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="ws://127.0.0.1:9110/")
    ap.add_argument("--tanks", type=int, default=20)
    ap.add_argument("--seconds", type=float, default=120)
    a = ap.parse_args()
    asyncio.run(main(a.url, a.tanks, a.seconds))
