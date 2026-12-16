#!/usr/bin/env python3
"""Time control: slow the session down, pause it, step it, let it run again. Everyone in the session shares one
clock: bodies the server moves obey it, and so does any participant that steps its model by session time — like the
ball here, which bounces by `run_clock` and therefore freezes, crawls or races with the session.

    python3 time_control.py                     # a bouncing ball that follows the session clock; prints every change
    python3 time_control.py --rate 0.25         # set the rate (0.05 … 20) and leave
    python3 time_control.py --pause             # pause
    python3 time_control.py --step 0.5          # move a paused session on by half a second
    python3 time_control.py --resume            # run again

Start the ball in one terminal and give the commands from another.
"""
import argparse
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, pose, primitive, run, url_from_args  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--rate", type=float, help="session seconds per real second")
ap.add_argument("--pause", action="store_true")
ap.add_argument("--resume", action="store_true")
ap.add_argument("--step", type=float, help="seconds to move a paused session on")
ap.add_argument("url", nargs="?", default=None)
args = ap.parse_args()


def show(w):
    return f"session time {w.session_time():.2f} s, " + ("paused" if w.paused else f"rate {w.time_rate:g}")


async def main():
    async with World.connect(args.url or url_from_args(), name="time control") as w:
        print("now:", show(w))
        if args.rate is not None or args.pause or args.resume or args.step is not None:
            if args.pause:
                await w.pause()
            if args.step is not None:
                await w.step(args.step)
            if args.resume or args.rate is not None:
                await w.set_time(rate=args.rate, paused=False if args.resume else None)
            print("set:", show(w))
            return
        w.on("time", lambda m: print("changed:", show(w)))
        sp = w.session.get("spawn", {})
        n, e = sp.get("n", 0.0) + 12.0, sp.get("e", 0.0)
        [ground] = await w.height([(n, e)])
        [ball] = await w.spawn([{"name": "ball", "model": primitive("sphere", [1, 1, 1], "#ff7030"),
                                 "pose": pose((n, e, ground - 4.0))}])
        z, vz = ground - 4.0, 0.0              # NED: down is +
        async for t, dt in w.run_clock(60):    # dt is SESSION time: 0 while paused, small when slowed
            vz += 9.81 * dt
            z += vz * dt
            if z > ground - 0.5:               # the ball's radius above the ground
                z, vz = ground - 0.5, -abs(vz) * 0.9
            w.set_pose(ball, (n, e, z))
            await w.send_poses(t)


if __name__ == "__main__":
    run(main)
