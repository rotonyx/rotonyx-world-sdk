#!/usr/bin/env python3
"""A car built from primitives drives itself along a path: front wheels steer, all wheels roll, the body follows the
ground and tilts over speed bumps. Buildings, trees and other participants' solid objects stop it (a crash), and
it starts over. To drive it yourself: drive.py. The car itself (model, rays, wheels on the ground): car_model.py.

    python3 car.py                  # a loop near the origin with two speed bumps
    python3 car.py --route north    # straight north until it hits something
    python3 car.py --speed 12
    python3 car.py --route north --at 3000,-2500   # the same, starting 3 km north and 2.5 km west of the origin
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, bar, box_solid, pose, primitive, run, text, url_from_args  # noqa: E402
from car_model import CAR, HZ, WHEELBASE, Car  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--route", choices=["loop", "north"], default="loop")
ap.add_argument("--speed", type=float, default=7.0, help="cruise speed, m/s")
ap.add_argument("--at", default="0,0", help="where the route starts: metres north,east of the session origin")
ap.add_argument("url", nargs="?", default=None)
args = ap.parse_args()


def route():
    """The path as points (n, e) and whether it is a loop, shifted to --at."""
    dn, de = (float(v) for v in args.at.split(","))
    if args.route == "north":
        return [(dn + n, de) for n in range(0, 600, 5)], False
    return [(dn + 25 + 22 * math.cos(a), de + 14 * math.sin(a)) for a in (2 * math.pi * k / 90 for k in range(90))], True


def pursue(pts, loop, car, k):
    """Pure pursuit: aim at the path point ~7 m ahead; returns (steering angle, next point index, finished)."""
    while True:
        tn, te = pts[k % len(pts)]
        if math.hypot(tn - car.n, te - car.e) > 7.0:
            break
        k += 1
        if not loop and k >= len(pts):
            return 0.0, k, True
    alpha = math.remainder(math.atan2(te - car.e, tn - car.n) - car.heading, 2 * math.pi)
    steer = math.atan2(2 * WHEELBASE * math.sin(alpha), math.hypot(tn - car.n, te - car.e))
    return max(-0.6, min(0.6, steer)), k, False


async def speed_bumps(w):
    """Two speed bumps across the straight sides of the loop: our own entities, so our rays and heights see them."""
    bumps = []
    for a in (math.pi / 2, 3 * math.pi / 2):
        dn, de = (float(v) for v in args.at.split(","))
        n, e = dn + 25 + 22 * math.cos(a), de + 14 * math.sin(a)
        heading = math.atan2(14 * math.cos(a), -22 * math.sin(a))
        [g] = await w.height([(n, e)])
        bumps.append({"name": f"speed bump {len(bumps) + 1}", "kind": "prop",
                      "model": primitive("box", [0.6, 5.0, 0.24], "#f1c40f"),
                      "solid": box_solid([0.6, 5.0, 0.24]), "pose": pose((n, e, g), heading)})
    await w.spawn(bumps)


async def main():
    pts, loop = route()
    start = (*pts[0], math.atan2(pts[1][1] - pts[0][1], pts[1][0] - pts[0][0]))
    async with World.connect(args.url or url_from_args(), name="car") as w:
        [eid] = await w.spawn([dict(CAR, pose=pose((pts[0][0], pts[0][1], 0.0)))])   # first: the viewer looks at it
        if loop:
            await speed_bumps(w)
        print("car is entity", eid, "- route", args.route, "- Ctrl+C stops it")
        car, k, restart_at, status = Car(eid, *start), 1, 0.0, "driving"
        async for t in w.ticks(HZ):
            dt = 1.0 / HZ
            hit = await car.obstacle(w, dt)
            if restart_at and t < restart_at:          # after a crash or at the end: wait 3 s, then start over
                car.v = 0.0
            elif restart_at:
                car, k, restart_at, status = Car(eid, *start), 1, 0.0, "driving"
                continue
            elif hit:
                what = hit["kind"] if hit["kind"] != "entity" else f"entity {hit['entity_id']}"
                status, restart_at, car.v = f"CRASH into {what} at {car.v * 3.6:.0f} km/h", t + 3.0, 0.0
                print(status)
            else:
                car.steer, k, done = pursue(pts, loop, car, k)
                if done:
                    status, restart_at, car.v = "end of the route", t + 3.0, 0.0
                else:
                    want = args.speed * (1.0 - 0.6 * abs(car.steer) / 0.6)              # slower in tight turns
                    car.v += max(-6.0 * dt, min(3.0 * dt, want - car.v))                 # 3 m/s² up, 6 m/s² down
                    car.move(dt)
            await car.settle(w)
            car.pose(w)
            await w.send_poses()
            if int(t * HZ) % 6 == 0:                   # the HUD 5 times a second
                await w.hud(eid, [text(0.03, 0.9, f"{car.v * 3.6:5.1f} km/h", 0.05),
                                  text(0.03, 0.95, status, 0.03, "#ff5555" if "CRASH" in status else "#ffffff"),
                                  bar(0.03, 0.82, 0.25, 0.02, min(1.0, car.v / max(args.speed, 1.0)))])


run(main)
