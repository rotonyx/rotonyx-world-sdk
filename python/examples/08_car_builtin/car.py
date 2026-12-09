#!/usr/bin/env python3
"""A car on the server's built-in physics: the script only presses the pedals and turns the wheel ("drive"); the
server does the rest — wheels on the ground, suspension, engine and gears, brakes, tyre grip, and crashes into
buildings, trees, fences, parked cars and other bodies. Compare with example 09: the same car with its own physics
in Python (a bicycle model, rays for obstacles, heights for the wheels).

    python3 car.py              # drives north at 30 km/h until something stops it
    python3 car.py --manual     # you drive from the viewer: W/S (or the arrows) gas / brake and reverse,
                                # A/D steer, Space handbrake (look through the car: C)
    python3 car.py --at 300,-200    # start 300 m north and 200 m west of where viewers start
"""
import argparse
import asyncio
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, box_solid, node, pose, primitive, run, text  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--manual", action="store_true")
ap.add_argument("--at", default="0,0", help="where it starts: metres north,east of the spawn point")
ap.add_argument("--speed", type=float, default=30.0, help="cruise speed, km/h (auto)")
ap.add_argument("url", nargs="?", default=None)
args = ap.parse_args()

WHEEL_R, WHEELBASE, TRACK = 0.35, 2.6, 1.5

# The car for the server: a box body (1.3 t), four wheels at the top of their suspension (m in the car's axes:
# forward, right, down), front wheels steer, rear wheels drive and hold the handbrake.
VEHICLE = {"wheels": [{"pos": [x, y, -0.5], "radius": WHEEL_R, "width": 0.25, "steer": x > 0, "drive": x < 0, "handbrake": x < 0}
                      for x in (WHEELBASE / 2, -WHEELBASE / 2) for y in (-TRACK / 2, TRACK / 2)],
           "travel_m": 0.3, "engine_nm": 350, "rpm_max": 6000, "brake_nm": 1500, "steer_max_deg": 35}
KEYS = [("gas", "Gas", "W"), ("gas_2", "Gas", "Up"), ("brake", "Brake / reverse", "S"), ("brake_2", "Brake / reverse", "Down"),
        ("left", "Steer left", "A"), ("left_2", "Steer left", "Left"), ("right", "Steer right", "D"),
        ("right_2", "Steer right", "Right"), ("handbrake", "Handbrake", "Space")]
CAR = {
    "name": "car (built-in physics)", "kind": "vehicle",
    "nodes": [node("body", (0, 0, -0.85), model=primitive("box", [4.0, 1.8, 0.6], "#27ae60")),
              node("cabin", (-0.3, 0, -1.45), model=primitive("box", [2.0, 1.6, 0.6], "#34495e"))]
             + [node(f"wheel {k}", (x, y, -WHEEL_R), model=primitive("cylinder", [2 * WHEEL_R, 2 * WHEEL_R, 0.25], "#222222"))
                for k, (x, y) in enumerate((x, y) for x in (WHEELBASE / 2, -WHEELBASE / 2) for y in (-TRACK / 2, TRACK / 2))],
    "solid": box_solid([4.0, 1.8, 1.2], top=-1.6, mass_kg=1300),
    "physics": {"mode": "server", "vehicle": VEHICLE},
    "inputs": [{"action": a, "label": lbl, "key": key} for a, lbl, key in KEYS],
}


async def main():
    url = args.url or os.environ.get("ROTONYX_WORLD", "ws://127.0.0.1:9110/")
    async with World.connect(url, name="car on built-in physics") as w:
        sp = w.session.get("spawn", {"n": 0.0, "e": 0.0})
        dn, de = (float(v) for v in args.at.split(","))
        n0, e0 = sp["n"] + dn, sp["e"] + de
        [g] = await w.height([(n0, e0)])
        [car] = await w.spawn([dict(CAR, pose=pose((n0, e0, g - 0.1)))])
        print("car is entity", car, "-", "you drive (W/S/A/D, Space)" if args.manual else "drives north", "- Ctrl+C ends")
        keys = set()
        w.on("input", lambda m: m.get("action") and (keys.discard if m["state"] == "release" else keys.add)(m["action"].removesuffix("_2")))
        top, status, stopped_at = 0.0, "", None
        async for t in w.ticks(20):
            p = w.poses.get(car)
            v = p["vel"] if p and p.get("vel") else (0.0, 0.0, 0.0)
            speed = math.hypot(v[0], v[1])
            if args.manual:
                gas, brake = "gas" in keys, "brake" in keys
                throttle = 1.0 if gas else (-0.6 if brake and speed < 0.5 else 0.0)
                await w.request({"type": "drive", "entity_id": car, "throttle": throttle,
                                 "steer": ("right" in keys) - ("left" in keys), "brake": 1.0 if brake and speed >= 0.5 else 0.0,
                                 "handbrake": 1.0 if "handbrake" in keys else 0.0})
            elif stopped_at is None:
                throttle = 0.7 if speed < args.speed / 3.6 else 0.0
                await w.request({"type": "drive", "entity_id": car, "throttle": throttle, "steer": 0.0, "brake": 0.0})
                top = max(top, speed)
                if t > 2.0 and top > 3.0 and speed < 0.3 * top:   # it was going and something stopped it
                    # What is in front: rays from the bonnet along the car's heading (from its pose, not its speed — it
                    # has stopped) at three heights.
                    qw, qx, qy, qz = p["quat"]
                    yaw = math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))
                    c, s_ = math.cos(yaw), math.sin(yaw)
                    a0 = (p["pos"][0] + 1.0 * c, p["pos"][1] + 1.0 * s_)
                    hits = await w.raycasts([((a0[0], a0[1], p["pos"][2] - h), (a0[0] + 4.0 * c, a0[1] + 4.0 * s_, p["pos"][2] - h))
                                             for h in (0.4, 0.9, 1.4)], ignore=[car])
                    hit = min((h for h in hits if h["hit"]), key=lambda h: h["distance"], default=None)
                    what = hit["kind"] if hit else "something"
                    status = f"CRASH into {what} at {top * 3.6:.0f} km/h, {p['pos'][0] - n0:.0f} m north"
                    print(status)
                    stopped_at = t
                    await w.request({"type": "drive", "entity_id": car, "throttle": 0.0, "steer": 0.0, "brake": 1.0})
            if int(t * 20) % 4 == 0:
                await w.hud(car, [text(0.03, 0.9, f"{speed * 3.6:4.0f} km/h", 0.05), text(0.03, 0.95, status, 0.03)])


run(main)
