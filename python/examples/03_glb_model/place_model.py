#!/usr/bin/env python3
"""Place a glTF/GLB model at a chosen point: metres from the origin or latitude/longitude, turned to a heading.

    python3 place_model.py                        # tower.glb 25 m east of the origin
    python3 place_model.py --at 40,-10 --yaw 30   # 40 m north, 10 m west, turned 30 degrees
    python3 place_model.py --geo 50.5335,30.5978  # at a latitude/longitude
    python3 place_model.py --model my.glb --solid 3,3,6
"""
import argparse
import asyncio
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, box_solid, gltf, pose, run, url_from_args  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))

ap = argparse.ArgumentParser()
ap.add_argument("--model", default=os.path.join(HERE, "tower.glb"), help="GLB/glTF file (path on the viewer's machine) or URL")
ap.add_argument("--at", default="0,25", help="north,east in metres from the session origin")
ap.add_argument("--geo", default="", help="lat,lon in degrees (instead of --at)")
ap.add_argument("--yaw", type=float, default=0.0, help="heading in degrees (0 = the model's forward looks north)")
ap.add_argument("--solid", default="3,3,9", help="size of the solid box for collisions, forward,right,height m ('' = none)")
ap.add_argument("url", nargs="?", default=None)
args = ap.parse_args()


async def main():
    if args.model == os.path.join(HERE, "tower.glb") and not os.path.exists(args.model):
        import make_model                                  # first run: build our own model
        make_model.write_glb(make_model.tower(), args.model)
    async with World.connect(args.url or url_from_args(), name="place model") as w:
        if args.geo:
            lat, lon = (float(v) for v in args.geo.split(","))
            n, e, _ = w.to_ned(lat, lon)
        else:
            n, e = (float(v) for v in args.at.split(","))
        [ground] = await w.height([(n, e)])                # the model's origin is its foot: put it on the ground
        entity = {"name": os.path.basename(args.model), "kind": "building", "model": gltf(args.model),
                  "pose": pose((n, e, ground), math.radians(args.yaw))}
        if args.solid:
            sx, sy, sz = (float(v) for v in args.solid.split(","))
            entity["solid"] = box_solid([sx, sy, sz], top=-sz)   # from the foot (z = 0) up to sz m
        [eid] = await w.spawn([entity])
        print(f"entity {eid} at N {n:.1f} E {e:.1f}, ground {ground:.2f} m (NED) - Ctrl+C removes it")
        await asyncio.Event().wait()


run(main)
