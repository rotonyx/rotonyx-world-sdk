#!/usr/bin/env python3
"""A drone's video link: the owner of a camera decides how much noise its picture has.

The drone flies out from the operator's van and back, low over the ground. Its FPV camera has the "interference"
effect; this script computes the level from its own radio budget (distance, and whether something stands on the line
from the van's antenna to the drone) and sends it ten times a second. The van's cab camera has no such effect: the
operator's own view is always clean.

    python3 python/examples/19_video_link/video_link.py [ws://127.0.0.1:9110/] [--power-mw 25] [--digital]
"""
import argparse
import asyncio
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, bar, camera, interference, primitive, text, url_from_args  # noqa: E402

FREQ_HZ = 5.8e9           # video transmitter band
SENSITIVITY_DBM = -90.0   # below this the receiver shows no picture
CLEAN_DBM = -70.0         # above this the picture is clean
GAINS_DBI = 2.15 + 2.15   # dipoles on the drone and on the van
BLOCKED_DB = 20.0         # a building or a hill on the line (a rough figure: real loss depends on what it is)
OUT_M = 900.0             # how far the drone flies
SPEED = 15.0              # m/s
AGL = 12.0                # m above the ground under it


def free_space_loss_db(d):
    lam = 3e8 / FREQ_HZ
    return 20 * math.log10(4 * math.pi * max(d, lam) / lam)


async def main(url, power_mw, digital):
    power_dbm = 10 * math.log10(power_mw)
    signal = "digital" if digital else "analog"
    async with World.connect(url, name="video link") as w:
        # The ground along the route once (heights in NED: down +), so the drone keeps its height above it.
        line = [(i * 10.0, 0.0) for i in range(int(OUT_M / 10) + 1)]
        ground = await w.height(line)
        van_ground = (await w.height([(0.0, -6.0)]))[0]
        antenna = (0.0, -6.0, van_ground - 2.6)  # on the van's roof

        van, drone = await w.spawn([
            {"name": "operator van", "kind": "vehicle", "model": primitive("box", [5.0, 2.0, 2.2], "#d9d9d0"),
             "pose": {"pos": [0.0, -6.0, van_ground - 1.1]},
             "cameras": [camera("cab", (1.6, -0.4, -0.5), 70)]},          # no interference: always clean
            {"name": "scout", "kind": "aircraft", "model": primitive("sphere", [0.5, 0.5, 0.2], "#202020"),
             "nodes": [{"name": f"rotor{k}", "joint": {"type": "spin", "axis": [0, 0, -1]}} for k in range(4)],
             "cameras": [camera("fpv", (0.25, 0, 0), 90, pitch_deg=-10, effects=[interference(0.0, signal)])]},
        ])
        print(f"video link: van {van}, drone {drone}; {power_mw:g} mW {signal}", flush=True)

        state = {"pos": (0.0, 0.0, ground[0] - AGL), "level": 0.0, "rssi": 0.0, "blocked": ""}

        async def link():
            # Our radio budget, 10 times a second: free space + one obstacle on the line (a ray from the antenna).
            shown, tick = 0, 0
            while True:
                # A viewer shows our first entity (the van) when it gets it; once a second ask it for the drone's FPV
                # view, until a viewer has obeyed (it then stays free to switch cameras itself).
                if not shown and tick % 10 == 0:
                    shown = await w.view(drone, "fpv")
                tick += 1
                p = state["pos"]
                d = math.dist(antenna, p)
                hit = await w.raycast(antenna, p, ignore=[van, drone])
                blocked = hit["kind"] if hit.get("hit") else ""
                rssi = power_dbm + GAINS_DBI - free_space_loss_db(d) - (BLOCKED_DB if blocked else 0.0)
                quality = min(max((rssi - SENSITIVITY_DBM) / (CLEAN_DBM - SENSITIVITY_DBM), 0.0), 1.0)
                level = (1.0 - quality) ** 1.6
                state.update(level=level, rssi=rssi, blocked=blocked)
                await w.set_interference(drone, "fpv", level)
                await w.hud(drone, [
                    text(0.03, 0.05, f"{d:5.0f} m   {rssi:6.1f} dBm", 0.035),
                    text(0.03, 0.10, f"blocked by {blocked}" if blocked else "line of sight", 0.03,
                         "#ff8060" if blocked else "#c0ffc0"),
                    bar(0.03, 0.15, 0.25, 0.02, level, "#ff8060"),
                ], camera="fpv")
                await asyncio.sleep(0.1)

        task = asyncio.create_task(link())
        try:
            async for t in w.ticks(60):
                # Out and back along the line north, again and again.
                s = (SPEED * t) % (2 * OUT_M)
                n = s if s < OUT_M else 2 * OUT_M - s
                i = min(int(n / 10), len(ground) - 2)
                g = ground[i] + (ground[i + 1] - ground[i]) * (n / 10 - i)
                state["pos"] = (n, 0.0, g - AGL)
                w.set_pose(drone, state["pos"], 0.0 if s < OUT_M else math.pi, joints=[800.0] * 4)
                await w.send_poses()
        finally:
            task.cancel()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("url", nargs="?", default=url_from_args())
    ap.add_argument("--power-mw", type=float, default=25.0, help="video transmitter power (25 mW: snow by ~500 m)")
    ap.add_argument("--digital", action="store_true", help="digital video: blocks instead of snow")
    a = ap.parse_args()
    asyncio.run(main(a.url, a.power_mw, a.digital))
