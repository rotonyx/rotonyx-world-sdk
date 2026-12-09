#!/usr/bin/env python3
"""Hello, world: put one box on the ground 10 m north of the session origin."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))   # the SDK from this repository
from rotonyx_world import World, pose, primitive, run, url_from_args  # noqa: E402


async def main():
    async with World.connect(url_from_args(), name="hello box") as w:
        print("joined session", w.session["id"], "as participant", w.participant)
        [ground] = await w.height([(10, 0)])          # z of the ground 10 m north (NED: down is +)
        [box] = await w.spawn([{
            "name": "hello box",
            "model": primitive("box", [2, 2, 2], "#e67e22"),   # 2 m cube, orange
            "pose": pose((10, 0, ground - 1)),                 # centre 1 m above the ground
        }])
        print("box is entity", box, "- Ctrl+C removes it")
        await asyncio.Event().wait()                   # stay connected: the box lives as long as we do


run(main)
