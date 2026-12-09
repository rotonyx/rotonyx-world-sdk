#!/usr/bin/env python3
"""A scripted aeroplane flies a rectangular circuit ("box pattern") by itself, with its own simple flight model.

The autopilot holds height and speed and, at each corner, banks into a coordinated turn: turn rate = g*tan(bank)/v,
bank at most 30 degrees, rolled in and out at 15 degrees a second. Four tall posts on the ground mark the corners.

    python3 circuit.py                    # 1000 x 600 m at 150 m, 35 m/s
    python3 circuit.py --long 900 --short 400 --height 200 --speed 50
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, copy, node, primitive, run, text, url_from_args, yaw_quat  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--long", type=float, default=1000.0, help="m, the north-south legs")
ap.add_argument("--short", type=float, default=600.0, help="m, the east-west legs")
ap.add_argument("--height", type=float, default=150.0, help="m above the origin's ground")
ap.add_argument("--speed", type=float, default=35.0, help="m/s")
ap.add_argument("url", nargs="?", default=None)
args = ap.parse_args()

HZ = 30
G = 9.81
MAX_BANK, ROLL_RATE = math.radians(30), math.radians(15)

PLANE = {
    "name": "circuit plane", "kind": "aircraft",
    "nodes": [
        node("fuselage", (0, 0, 0), model=primitive("box", [6.0, 0.8, 0.8], "#f1c40f")),
        node("wing", (0.3, 0, -0.1), model=primitive("box", [1.4, 9.0, 0.12], "#2980b9")),
        node("tailplane", (-2.7, 0, -0.1), model=primitive("box", [0.8, 3.0, 0.08], "#2980b9")),
        node("fin", (-2.7, 0, -0.65), model=primitive("box", [0.9, 0.08, 1.1], "#2980b9")),
        node("prop", (3.05, 0, 0), joint="spin", axis=(1, 0, 0), model=primitive("box", [0.05, 2.2, 0.15], "#2c3e50")),
    ],
    "cameras": [{"name": "cockpit", "pos": [1.2, 0, -0.65], "fov_deg": 75}],
}

# The circuit: corners clockwise seen from above, starting at the south-west corner flying north.
LEGS = ["upwind", "crosswind", "downwind", "base"]


async def main():
    corners = [(0.0, 0.0), (args.long, 0.0), (args.long, args.short), (0.0, args.short)]
    async with World.connect(args.url or url_from_args(), name="circuit") as w:
        ground = await w.height(corners)
        alt = ground[0] - args.height                                   # z NED of the circuit
        [me] = await w.spawn([dict(PLANE, pose={"pos": [-200, 0, alt]})])   # first: the viewer looks at it
        await w.define("post", {"name": "post", "model": primitive("cylinder", [1.0, 1.0, 30.0], "#e67e22")})
        await w.spawn([copy("post", f"corner {k + 1}", (n, e, g - 15.0)) for k, ((n, e), g) in enumerate(zip(corners, ground))])
        print("plane is entity", me, "- Ctrl+C ends")

        n, e, yaw, bank, leg = -200.0, 0.0, 0.0, 0.0, 0        # start 200 m before the first corner, heading north
        async for t in w.ticks(HZ):
            dt = 1.0 / HZ
            # Follow the line of this leg: aim at a point 150 m ahead on it. Start the next leg one turn radius before
            # the corner, so the turn ends on the new line.
            (an, ae), (bn, be) = corners[leg], corners[(leg + 1) % 4]
            length = math.hypot(bn - an, be - ae)
            un, ue = (bn - an) / length, (be - ae) / length                # along the leg
            along = (n - an) * un + (e - ae) * ue
            radius = args.speed ** 2 / (G * math.tan(MAX_BANK))
            if along > length - radius:
                leg = (leg + 1) % 4
                continue
            cross = -(n - an) * ue + (e - ae) * un                         # m right of the line
            want_yaw = math.atan2(ue, un) - math.atan2(cross, 150.0)
            err = math.remainder(want_yaw - yaw, 2 * math.pi)
            want = max(-MAX_BANK, min(MAX_BANK, 2.0 * err))
            bank += max(-ROLL_RATE * dt, min(ROLL_RATE * dt, want - bank))
            yaw += G * math.tan(bank) / args.speed * dt                # coordinated turn
            n += args.speed * math.cos(yaw) * dt
            e += args.speed * math.sin(yaw) * dt
            w.set_pose(me, (n, e, alt), quat=yaw_quat(yaw, 0.03, bank), joints=[120.0],
                       vel=(args.speed * math.cos(yaw), args.speed * math.sin(yaw), 0.0))
            await w.send_poses()
            if int(t * HZ) % 6 == 0:
                await w.hud(me, [text(0.03, 0.86, f"{LEGS[leg]} leg", 0.045),
                                 text(0.03, 0.92, f"bank {math.degrees(bank):+5.1f}   heading {math.degrees(yaw) % 360:03.0f}", 0.03)])


run(main)
