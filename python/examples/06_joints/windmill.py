#!/usr/bin/env python3
"""Joints: a windmill built from primitives on named nodes.

    head   hinge about the vertical axis   turns the rotor into the session wind (slowly, like a real one)
    rotor  spin about the forward axis     value = rate, rad/s: the viewer turns the blades itself
    door   hinge about the vertical axis   opens and closes every few seconds

Joint values go in set_pose(joints=[...]) in the order the joint nodes are listed. The rotor speed follows the
session wind: change it with example 15 (weather) and watch.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, axis_quat, box_solid, node, pose, primitive, run, url_from_args  # noqa: E402

TOWER_H = 12.0   # m

MILL = {
    "name": "windmill", "kind": "building",
    "nodes": [
        node("tower", (0, 0, -TOWER_H / 2), model=primitive("cylinder", [3.0, 3.0, TOWER_H], "#d5c4a1")),
        node("head", (0, 0, -TOWER_H), joint="hinge", axis=(0, 0, 1),
             model=primitive("box", [3.0, 2.0, 2.0], "#7f5539")),
        node("rotor", (1.8, 0, 0), parent="head", joint="spin", axis=(1, 0, 0),
             model=primitive("sphere", [0.8, 0.8, 0.8], "#3d2b1f")),
        # three blades: frames turned 0/120/240 degrees about the rotor axis, each with a long thin box
        *[node(f"blade{k}", (0, 0, 0), parent="rotor", quat=axis_quat((1, 0, 0), k * 2 * math.pi / 3)) for k in range(3)],
        *[node(f"sail{k}", (0, 0, -3.5), parent=f"blade{k}", model=primitive("box", [0.15, 1.2, 6.0], "#f5f0e1"))
          for k in range(3)],
        node("door_hinge", (1.5, -0.6, -1.1), joint="hinge", axis=(0, 0, 1)),
        node("door", (0, 0.6, 0), parent="door_hinge", model=primitive("box", [0.1, 1.2, 2.2], "#5c3d2e")),
    ],
    "solid": {"convexes": box_solid([3.0, 3.0, TOWER_H], top=-TOWER_H)["convexes"], "mass_kg": 50000},
}


async def main():
    async with World.connect(url_from_args(), name="windmill") as w:
        [ground] = await w.height([(30, -15)])
        [mill] = await w.spawn([dict(MILL, pose=pose((30, -15, ground)))])
        weather = dict(w.session.get("weather", {}))
        w.on("weather", lambda m: weather.update(m["weather"]))   # the session wind can change at any time
        print("windmill is entity", mill, "- wind", weather.get("wind_mps"), "m/s - Ctrl+C removes it")
        head = 0.0
        async for t in w.ticks(20):
            wind = float(weather.get("wind_mps", 0.0))
            # The rotor faces into the wind: wind_from_deg is where it blows from (0 = from the north).
            want = math.radians(float(weather.get("wind_from_deg", 0.0)))
            head += max(-0.01, min(0.01, math.remainder(want - head, 2 * math.pi)))   # 0.2 rad/s at most
            rotor = 0.3 + 0.25 * wind                  # rad/s: a slow turn even in calm air (for the show)
            door = 1.4 * max(0.0, math.sin(t * 0.8))   # open 80 degrees, then close
            w.set_pose(mill, (30, -15, ground), 0.0, joints=[head, rotor, door])
            await w.send_poses()


run(main)
