#!/usr/bin/env python3
"""A drone that flies a figure eight at 30 m with a camera: the simplest "my own aircraft" from a script.

    python3 python/examples/18_drone_path/drone_path.py [--url ws://127.0.0.1:9110/] [--seconds 60]
"""
import argparse
import asyncio
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, camera, primitive  # noqa: E402


async def main(url, seconds):
    async with World.connect(url, name="drone path") as w:
        [d] = await w.spawn([{"name": "scout", "kind": "aircraft", "model": primitive("sphere", [0.6, 0.6, 0.25], "#222222"),
                              "nodes": [{"name": f"rotor{k}", "joint": {"type": "spin", "axis": [0, 0, -1]}} for k in range(4)],
                              "cameras": [camera("nose", (0.3, 0, 0), 90, pitch_deg=-30)]}])
        print("drone path: entity", d)
        async for t in w.ticks(60):
            if t > seconds:
                break
            a = 0.25 * t
            n, e = 60 * math.sin(a), 30 * math.sin(2 * a)
            heading = math.atan2(60 * math.cos(2 * a), 60 * math.cos(a))
            w.set_pose(d, (n, e, -30.0), heading, joints=[900.0] * 4)
            await w.send_poses()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="ws://127.0.0.1:9110/")
    ap.add_argument("--seconds", type=float, default=60)
    a = ap.parse_args()
    asyncio.run(main(a.url, a.seconds))
