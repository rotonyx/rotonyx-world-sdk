#!/usr/bin/env python3
"""Drive the car of example 06 yourself, from the viewer's keyboard, anywhere on the map.

    W / Up        gas
    S / Down      brake; when stopped, reverse
    A / D, Left / Right   steer
    Space         handbrake
    R             back to the start

The keys are the car's "inputs": the viewer sends them to us while it looks at the car (C: the driver's seat).
A crash only stops the car: back out with S. The car itself (model, rays, wheels on the ground): car_model.py.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, bar, pose, run, text, url_from_args  # noqa: E402
from car_model import CAR, HZ, Car  # noqa: E402

START = (5.0, 0.0, 0.0)   # n, e (m), heading (rad, 0 = north)

# Action names are unique per entity, so the arrow keys get their own ("gas_2") and on_input folds them together.
KEYS = [("gas", "Gas", "W"), ("gas_2", "Gas", "Up"), ("brake", "Brake / reverse", "S"),
        ("brake_2", "Brake / reverse", "Down"), ("left", "Steer left", "A"), ("left_2", "Steer left", "Left"),
        ("right", "Steer right", "D"), ("right_2", "Steer right", "Right"), ("handbrake", "Handbrake", "Space"),
        ("reset", "Back to the start", "R")]


def controls(keys, car, dt):
    """Your foot and hands: the new speed (m/s, negative = reverse) and steering angle (rad)."""
    k = lambda a: 1.0 if a in keys else 0.0                                     # noqa: E731
    want = 0.6 * (k("right") - k("left"))                                       # full lock 0.6 rad (34°)
    car.steer += max(-1.5 * dt, min(1.5 * dt, want - car.steer))                # the wheel turns at 1.5 rad/s
    v = car.v
    if k("gas"):
        a = 4.0 if v >= 0 else 8.0                                              # gas while rolling back = brake
    elif k("brake"):
        a = -8.0 if v > 0.1 else -2.5                                           # brake, then reverse when stopped
    else:
        a = 0.0
    if abs(v) > 0.05:
        a -= 0.3 * math.copysign(1.0, v) + 0.004 * v * abs(v)                   # rolling resistance, air drag
        if k("handbrake"):
            a -= 10.0 * math.copysign(1.0, v)
    v_new = max(-4.0, min(30.0, v + a * dt))
    if v != 0.0 and (v_new > 0) != (v > 0) and not (k("brake") or k("gas")):
        v_new = 0.0                                                             # friction stops it, not reverses it
    return v_new


async def main():
    async with World.connect(url_from_args(), name="car (you drive)") as w:
        [eid] = await w.spawn([dict(CAR, pose=pose((START[0], START[1], 0.0)),
                                    inputs=[{"action": a, "label": lbl, "key": key} for a, lbl, key in KEYS])])
        keys = set()

        def on_input(m):                                   # held keys: press adds, release removes
            if m.get("action"):
                (keys.discard if m["state"] == "release" else keys.add)(m["action"].removesuffix("_2"))
        w.on("input", on_input)
        print("car is entity", eid, "- drive with W/S/A/D (or the arrows) in the viewer; Ctrl+C ends")

        car, status = Car(eid, *START), ""
        async for t in w.ticks(HZ):
            dt = 1.0 / HZ
            if "reset" in keys:
                keys.discard("reset")
                car = Car(eid, *START)
            hit = await car.obstacle(w, dt)
            v_next = controls(keys, car, dt)
            if hit and v_next != 0.0 and (v_next > 0) == (car.v >= 0):         # moving into it: stop there
                what = hit["kind"] if hit["kind"] != "entity" else f"entity {hit['entity_id']}"
                if abs(car.v) > 3.0:
                    status = f"CRASH into {what} at {abs(car.v) * 3.6:.0f} km/h - back out with S"
                    print(status)
                elif not status.startswith("CRASH"):
                    status = f"{what} in the way"
                car.v = 0.0
            else:
                car.v = v_next
                if abs(car.v) > 0.5:
                    status = "reverse" if car.v < 0 else ""
            car.move(dt)
            await car.settle(w)
            car.pose(w)
            await w.send_poses()
            if int(t * HZ) % 6 == 0:
                await w.hud(eid, [text(0.03, 0.9, f"{abs(car.v) * 3.6:5.1f} km/h", 0.05),
                                  text(0.03, 0.95, status or "W/S gas and brake, A/D steer, Space handbrake, R start",
                                       0.03, "#ff5555" if status.startswith("CRASH") else "#ffffff"),
                                  bar(0.03, 0.82, 0.25, 0.02, min(1.0, abs(car.v) / 25.0))])


run(main)
