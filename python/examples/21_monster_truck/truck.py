#!/usr/bin/env python3
"""A monster truck on the server's built-in physics, with its suspension seen at work: the server moves the wheels'
joints — each wheel slides on its suspension, turns with the steering and rolls — so the truck visibly swallows
logs and climbs over a row of old cars. The script only presses the pedals (as in example 08) and draws four bars:
how far each wheel hangs.

    python3 truck.py              # drives north over the logs and the cars
    python3 truck.py --manual     # you drive from the viewer: W/S gas / brake and reverse, A/D steer, Space handbrake
    python3 truck.py --at 300,-200    # start 300 m north and 200 m west of where viewers start
"""
import argparse
import asyncio
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, axis_quat, bar, box_solid, node, pose, primitive, run, text  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--manual", action="store_true")
ap.add_argument("--at", default="0,0", help="where it starts: metres north,east of the spawn point")
ap.add_argument("--speed", type=float, default=25.0, help="cruise speed, km/h (auto)")
ap.add_argument("--log", action="store_true", help="print the truck's place and its wheels every second")
ap.add_argument("url", nargs="?", default=None)
args = ap.parse_args()

R, WIDTH, WHEELBASE, TRACK, TRAVEL = 0.85, 0.7, 3.4, 2.6, 0.8
TOP = -(R + 0.45)                       # the top of a suspension, m (down is +): the wheel hangs up to TRAVEL below it
CORNERS = [(x, y) for x in (WHEELBASE / 2, -WHEELBASE / 2) for y in (-TRACK / 2, TRACK / 2)]
LYING = axis_quat((1, 0, 0), math.pi / 2)   # a cylinder stands along z: laid along the axle

# Each wheel is three joints one inside the other, and the server moves all three (the names go into the vehicle):
#   arm  — a slider down the suspension: how far the wheel hangs below its top, m;
#   hub  — a hinge about the vertical: the steering angle;
#   roll — a spin about the axle: the rolling rate (axis to the left, so forward is positive).
def wheel_nodes(k, x, y):
    side = 1 if y > 0 else -1
    return [
        node(f"arm {k}", (x, y, TOP), joint="slider", axis=(0, 0, 1)),
        node(f"shock {k}", (0, -side * 0.55, -0.55), parent=f"arm {k}", quat=None, model=primitive("cylinder", [0.14, 0.14, 1.3], "#c0392b")),
        node(f"axle {k}", (0, -side * 0.45, 0), parent=f"arm {k}", model=primitive("box", [0.16, 0.9, 0.16], "#7f8c8d")),
        node(f"hub {k}", (0, 0, 0), parent=f"arm {k}", joint="hinge", axis=(0, 0, 1)),
        node(f"roll {k}", (0, 0, 0), parent=f"hub {k}", joint="spin", axis=(0, -1, 0)),
        node(f"tyre {k}", (0, 0, 0), parent=f"roll {k}", quat=LYING, model=primitive("cylinder", [2 * R, 2 * R, WIDTH], "#1b1b1b")),
        node(f"rim {k}", (0, 0, 0), parent=f"roll {k}", quat=LYING, model=primitive("cylinder", [R, R, WIDTH + 0.04], "#bdc3c7")),
        # Lugs on the tread: without them a round black tyre does not show that it turns.
        node(f"lug a{k}", (R - 0.02, 0, 0), parent=f"roll {k}", model=primitive("box", [0.10, WIDTH + 0.06, 0.30], "#f1c40f")),
        node(f"lug b{k}", (-(R - 0.02), 0, 0), parent=f"roll {k}", model=primitive("box", [0.10, WIDTH + 0.06, 0.30], "#3d3d3d")),
    ]


VEHICLE = {"wheels": [{"pos": [x, y, TOP], "radius": R, "width": WIDTH, "steer": x > 0, "drive": True, "handbrake": x < 0,
                       "travel_joint": f"arm {k}", "steer_joint": f"hub {k}", "spin_joint": f"roll {k}"} for k, (x, y) in enumerate(CORNERS)],
           # Long, soft, lightly damped suspension: what makes it a monster truck. Try spring_hz 3 and damping 0.9.
           "travel_m": TRAVEL, "spring_hz": 1.2, "damping": 0.35,
           "engine_nm": 2600, "rpm_max": 5500, "brake_nm": 7000, "handbrake_nm": 14000, "steer_max_deg": 28}
KEYS = [("gas", "Gas", "W"), ("gas_2", "Gas", "Up"), ("brake", "Brake / reverse", "S"), ("brake_2", "Brake / reverse", "Down"),
        ("left", "Steer left", "A"), ("left_2", "Steer left", "Left"), ("right", "Steer right", "D"),
        ("right_2", "Steer right", "Right"), ("handbrake", "Handbrake", "Space")]
TRUCK = {
    "name": "monster truck", "kind": "vehicle",
    "nodes": [node("frame", (0, 0, -1.85), model=primitive("box", [4.6, 1.5, 0.35], "#2c3e50")),
              node("body", (0.1, 0, -2.35), model=primitive("box", [4.4, 2.1, 0.7], "#e67e22")),
              node("cabin", (0.1, 0, -3.0), model=primitive("box", [1.9, 1.9, 0.75], "#34495e")),
              node("bonnet", (1.55, 0, -2.78), model=primitive("box", [1.2, 1.9, 0.2], "#d35400")),
              node("roll bar", (-1.0, 0, -3.1), model=primitive("box", [0.12, 2.0, 0.9], "#ecf0f1")),
              node("bumper", (2.35, 0, -1.95), model=primitive("box", [0.2, 2.2, 0.3], "#7f8c8d"))]
             + [n for k, (x, y) in enumerate(CORNERS) for n in wheel_nodes(k, x, y)],
    "solid": box_solid([4.6, 2.1, 1.0], top=-2.7, mass_kg=4200),
    "physics": {"mode": "server", "vehicle": VEHICLE},
    "inputs": [{"action": a, "label": lbl, "key": key} for a, lbl, key in KEYS],
}

# What it drives over. Logs: low solid boxes that do not move, one side then the other, so the axles twist. Old cars:
# boxes with mass on the server's physics — the truck climbs them and shoves them about.
LOG = {"name": "log", "kind": "prop", "nodes": [node("log", (0, 0, -0.2), model=primitive("box", [0.5, 3.2, 0.4], "#8e5a2b"))],
       "solid": box_solid([0.5, 3.2, 0.4], top=-0.4), "physics": {"mode": "static"}}


def old_car(color):
    return {"name": "old car", "kind": "prop",
            "nodes": [node("body", (0, 0, -0.45), model=primitive("box", [4.0, 1.7, 0.7], color)),
                      node("roof", (-0.2, 0, -1.0), model=primitive("box", [2.0, 1.5, 0.45], "#566573"))],
            "solid": box_solid([4.0, 1.7, 1.2], top=-1.2, mass_kg=900),
            "physics": {"mode": "server", "friction": 0.8, "restitution": 0.05}}


async def main():
    url = args.url or os.environ.get("ROTONYX_WORLD", "ws://127.0.0.1:9110/")
    async with World.connect(url, name="monster truck") as w:
        sp = w.session.get("spawn", {"n": 0.0, "e": 0.0})
        dn, de = (float(v) for v in args.at.split(","))
        n0, e0 = sp["n"] + dn, sp["e"] + de
        # The course north of the start: logs every 6 m from 15 m on (left wheels, then right), cars from 55 m,
        # parked side by side across the way.
        logs = [(n0 + 15 + 6 * i, e0 + (1.3 if i % 2 else -1.3)) for i in range(6)]
        cars = [(n0 + 58, e0 + (k - 2) * 2.0) for k in range(5)]
        heights = await w.height([(n0, e0)] + logs + cars)
        g, hl, hc = heights[0], heights[1:1 + len(logs)], heights[1 + len(logs):]
        items = [dict(TRUCK, pose=pose((n0, e0, g - 0.15)))]
        # (An owner's entities have different names.)
        items += [dict(LOG, name=f"log {i + 1}", pose=pose((n, e, h))) for i, ((n, e), h) in enumerate(zip(logs, hl))]
        items += [dict(old_car(c), name=f"old car {i + 1}", pose=pose((n, e, h - 0.05)))
                  for i, ((n, e), h, c) in enumerate(zip(cars, hc, ["#922b21", "#1f618d", "#7d6608", "#196f3d", "#6c3483"]))]
        truck = (await w.spawn(items))[0]
        print("the truck is entity", truck, "-", "you drive (W/S/A/D, Space)" if args.manual else "drives north over logs and cars", "- Ctrl+C ends")
        keys = set()
        w.on("input", lambda m: m.get("action") and (keys.discard if m["state"] == "release" else keys.add)(m["action"].removesuffix("_2")))
        low = [TRAVEL] * 4     # the least a wheel has hung: how far its suspension was pressed in
        async for t in w.ticks(20):
            p = w.poses.get(truck)
            v = p["vel"] if p and p.get("vel") else (0.0, 0.0, 0.0)
            speed = math.hypot(v[0], v[1])
            north = (p["pos"][0] - n0) if p else 0.0
            if args.manual:
                gas, brake = "gas" in keys, "brake" in keys
                await w.request({"type": "drive", "entity_id": truck, "throttle": 1.0 if gas else (-0.6 if brake and speed < 0.5 else 0.0),
                                 "steer": ("right" in keys) - ("left" in keys), "brake": 1.0 if brake and speed >= 0.5 else 0.0,
                                 "handbrake": 1.0 if "handbrake" in keys else 0.0})
            else:
                done = north > 80.0
                await w.request({"type": "drive", "entity_id": truck, "throttle": 0.0 if done else (0.8 if speed < args.speed / 3.6 else 0.0),
                                 "steer": 0.0, "brake": 1.0 if done else 0.0})
            # The joints the server sends, three a wheel in the order of the joint nodes: travel, steer, spin.
            j = list(p["joints"]) if p and p.get("joints") else []
            hang = [j[3 * k] for k in range(4)] if len(j) >= 12 else [TRAVEL / 2] * 4
            low = [min(a, b) for a, b in zip(low, hang)]
            if args.log and int(t * 20) % 20 == 0 and p:
                print(f"{t:5.1f} s  {north:6.1f} m north  {speed * 3.6:5.1f} km/h  up {-(p['pos'][2] - g):5.2f} m  hang " +
                      " ".join(f"{h:.2f}" for h in hang) + (f"  steer {j[1]:+.2f}  spin {j[2]:+.1f}" if len(j) >= 12 else "  (no joints)"))
            if int(t * 20) % 2 == 0:
                hud = [text(0.03, 0.80, f"{speed * 3.6:4.0f} km/h   {north:5.0f} m", 0.04),
                       text(0.03, 0.855, "suspension: pressed in  (front L, front R, rear L, rear R)", 0.022)]
                for k in range(4):
                    pressed = 1.0 - hang[k] / TRAVEL
                    hud.append(bar(0.03 + 0.075 * k, 0.89, 0.065, 0.025, max(0.0, min(1.0, pressed)), "#e74c3c" if pressed > 0.9 else "#2ecc71"))
                await w.hud(truck, hud)
            if not args.manual and north > 80.0 and speed < 0.3:
                print("over the course; the most each suspension was pressed in: " + ", ".join(f"{(TRAVEL - a) * 100:.0f} cm" for a in low))
                await asyncio.sleep(3.0)
                break


run(main)
