#!/usr/bin/env python3
"""Test of the Python SDK  against a headless host: no window, light for the laptop.

Starts rotonyx-world-server, runs the SDK examples as participants and a "viewer" made with the same SDK (it sends
focus and input like the Godot viewer does), checks what arrives. Exit code 0 = all checks passed.

    python/tests/sdk_test.py [--host-bin PATH]   # default: $ROTONYX_WORLD_SERVER, else ../rotonyx-world/build/debug
"""
import argparse
import asyncio
import json
import os
import re
import subprocess
import sys

import websockets

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "python"))
for _ex in ("14_convoy", "15_quarter", "17_video_link"):   # examples live in their own folders
    sys.path.insert(0, os.path.join(ROOT, "python", "examples", _ex))
import convoy  # noqa: E402
import quarter  # noqa: E402
import video_link  # noqa: E402
from rotonyx_world import World, WorldError, decode_pose_frame  # noqa: E402

ok = True


def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what)
    ok = ok and bool(cond)


async def run(url):
    print("1. a quarter of buildings stays after its script leaves")
    await quarter.main(url, 60, 40)
    async with World.connect(url, name="viewer", roles=["viewer"]) as v:
        await asyncio.sleep(0.2)
        houses = [e for e in v.entities.values() if e.get("kind") == "building"]
        check(len(houses) == 16 and all(e["owner"] == 0 for e in houses), f"16 buildings, owner 0 ({len(houses)})")

    print("2. a convoy of 20 tanks: viewer sees them move, keys reach the script, the script switches the camera")
    frames = []
    views = []
    async with World.connect(url, name="viewer", roles=["viewer"]) as v:
        conv = asyncio.create_task(convoy.main(url, 20, 4.0))
        await asyncio.sleep(0.8)
        tanks = sorted(i for i, e in v.entities.items() if e.get("kind") == "vehicle")
        check(len(tanks) == 20, f"viewer sees 20 tanks ({len(tanks)})")
        v.on("view", lambda m: views.append(m))
        # A second plain viewer counts pose frames (the SDK reader skips binary messages by design).
        async with websockets.connect(url) as raw:
            await raw.send(json.dumps({"type": "hello", "id": 1, "protocol": "rotonyx/world", "version": 1, "roles": ["viewer"]}))
            end = asyncio.get_running_loop().time() + 1.0
            while asyncio.get_running_loop().time() < end:
                try:
                    m = await asyncio.wait_for(raw.recv(), 0.3)
                except asyncio.TimeoutError:
                    continue
                if isinstance(m, bytes):
                    frames.append(decode_pose_frame(m))
        check(len(frames) >= 25, f"~30 pose frames a second ({len(frames)} in 1 s)")
        if frames:
            t, poses = frames[-1]
            check(len(poses) == 20, "each frame carries all 20 tanks")
        # Focus on tank 7, press 2 (seat_2): the script answers with view gunner.
        await v.request({"type": "focus", "entity_id": tanks[6], "camera": ""})
        await v.send({"type": "input", "entity_id": tanks[6], "action": "seat_2", "state": "press"})
        await asyncio.sleep(0.5)
        check(any(m["entity_id"] == tanks[6] and m["camera"] == "gunner" for m in views), "script switched the viewer to T-7 gunner")
        try:
            await v.request({"type": "remove", "entity_ids": [tanks[0]]})
            check(False, "a viewer cannot remove a tank")
        except WorldError as e:
            check(e.code == "not_owner", "WorldError not_owner for removing someone else's tank")
        await conv
        await asyncio.sleep(0.3)
        check(not any(e.get("kind") == "vehicle" for e in v.entities.values()), "the convoy left with its script")
        print("3. physics queries on the flat host")
        down = await v.height([(0, 0), (100, 50)])
        check(down == [0.0, 0.0], "height: flat ground")
        hit = await v.raycast((0, 0, -10), (0, 20, 10))
        check(hit["hit"] and abs(hit["at"][1] - 10) < 1e-9, "raycast hits the ground plane")

    print("4. camera noise is decided by the owner: grows with distance, none on a camera without it")
    async with World.connect(url, name="viewer", roles=["viewer"]) as v:
        script = asyncio.create_task(video_link.main(url, 25.0, False))
        await asyncio.sleep(0.8)
        drone = next(i for i, e in v.entities.items() if e.get("name") == "scout")
        van = next(i for i, e in v.entities.items() if e.get("name") == "operator van")
        fx = v.entities[drone]["cameras"][0]["effects"]
        check(fx == [{"type": "interference", "level": 0.0, "signal": "analog"}], "the FPV camera declares interference")
        check("effects" not in v.entities[van]["cameras"][0], "the van's cab camera has no noise effect")
        levels = []
        v.on("effect", lambda m: levels.append((asyncio.get_running_loop().time(), m)))
        await v.request({"type": "focus", "entity_id": van, "camera": "cab"})
        await asyncio.sleep(0.5)
        check(not levels, "looking through the cab: no noise messages at all")
        await v.request({"type": "focus", "entity_id": drone, "camera": "fpv"})
        await asyncio.sleep(1.0)
        near = [m["params"]["level"] for _, m in levels]
        await asyncio.sleep(25.0)   # 15 m/s: ~400 m further out
        far = [m["params"]["level"] for _, m in levels][-5:]
        check(near and all(m["effect"] == "interference" and m["camera"] == "fpv" for _, m in levels), "levels come for fpv")
        check(near and far and max(near) < 0.05 < min(far), f"clean near the van ({max(near or [1]):.3f}), snow far out ({min(far or [0]):.3f})")
        script.cancel()
        try:
            await script
        except asyncio.CancelledError:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host-bin", default=os.environ.get("ROTONYX_WORLD_SERVER") or os.path.join(
        ROOT, "..", "rotonyx-world", "build", "debug", "apps", "world_server", "rotonyx-world-server"))
    a = ap.parse_args()
    host = subprocess.Popen([a.host_bin, "--port", "0", "--status", "0"], stdout=subprocess.PIPE, text=True)
    try:
        m = re.search(r"ws://([\d.]+):(\d+)/", host.stdout.readline())
        url = f"ws://{m.group(1)}:{m.group(2)}/"
        print("host:", url)
        asyncio.run(run(url))
    finally:
        host.terminate()
        host.wait(5)
    print("ALL OK" if ok else "SOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
