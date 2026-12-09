#!/usr/bin/env python3
"""Move an object: a cart drives around a 20 m circle on the ground, facing where it goes.

Poses go 30 times a second in one small binary frame. The viewer draws the cart a little behind the newest pose and
interpolates between poses, so 30 Hz looks smooth.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, primitive, run, url_from_args  # noqa: E402

CENTER = (20.0, 0.0)   # m north, east
RADIUS = 20.0          # m
SPEED = 5.0            # m/s
HALF_HEIGHT = 0.5      # the cart is 1 m tall: its centre is 0.5 m above the ground


async def main():
    async with World.connect(url_from_args(), name="moving cart") as w:
        [cart] = await w.spawn([{"name": "cart", "model": primitive("box", [2.4, 1.4, 1.0], "#16a085")}])
        print("cart is entity", cart, "- Ctrl+C stops it")
        async for t in w.ticks(30):                    # 30 times a second
            a = SPEED / RADIUS * t                     # angle on the circle, rad
            n = CENTER[0] + RADIUS * math.cos(a)
            e = CENTER[1] + RADIUS * math.sin(a)
            [ground] = await w.height([(n, e)])        # follow the real ground
            yaw = a + math.pi / 2                      # tangent of the circle: we go counter-clockwise seen from below
            vel = (-SPEED * math.sin(a), SPEED * math.cos(a), 0.0)
            w.set_pose(cart, (n, e, ground - HALF_HEIGHT), yaw, vel=vel)
            await w.send_poses()


run(main)
