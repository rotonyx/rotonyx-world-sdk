#!/usr/bin/env python3
"""Cameras: one script, three entities, five views, switched by the script (every 5 s) or by you (key N).

    tower    a mast in the middle of a circle; its head turns to follow the cart, and its camera turns with it
             (a camera on a jointed node); a second camera on top looks straight down
    cart     drives around the mast; an onboard camera with a wide-angle lens effect (barrel, vignette)
    tripod   a low camera at the edge of the circle

`view(entity, camera)` asks the viewers that are looking at one of our entities to show that camera ("" = the
viewer's own third-person view). The viewer keys still work: C (camera / third person), [ and ] (this entity's
cameras), Tab (every entity and camera), F (free flight and back).
"""
import asyncio
import itertools
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, camera, node, pose, primitive, run, text, url_from_args  # noqa: E402

CENTER, RADIUS, SPEED, HZ = (30.0, 0.0), 15.0, 4.0, 30
LENS = {"type": "lens", "barrel": 0.25, "vignette": 0.45, "chromatic_aberration": 0.004}
NEXT = [{"action": "next", "label": "Next camera", "key": "N"}]

TOWER = {
    "name": "camera tower", "kind": "building",
    "nodes": [node("mast", (0, 0, -4), model=primitive("cylinder", [0.3, 0.3, 8.0], "#7f8c8d")),
              node("head", (0, 0, -8), joint="hinge", axis=(0, 0, 1), model=primitive("box", [0.6, 0.4, 0.4], "#2c3e50"))],
    "cameras": [camera("tower cam", (0.4, 0, 0), 40, node="head", pitch_deg=-25),
                camera("sky cam", (0, 0, -30), 70, pitch_deg=-89.9)],   # a camera may hang anywhere: 30 m up
    "inputs": NEXT,
}
CART = {
    "name": "cart", "kind": "vehicle", "model": primitive("box", [2.4, 1.4, 1.0], "#16a085"),
    "cameras": [dict(camera("onboard", (1.3, 0, -0.6), 100, pitch_deg=-5), effects=[LENS])],
    "inputs": NEXT,
}
TRIPOD = {
    "name": "tripod", "kind": "prop", "model": primitive("cylinder", [0.2, 0.2, 1.2], "#34495e"),
    "cameras": [camera("ground cam", (0.15, 0, -0.6), 50, pitch_deg=5)],
    "inputs": NEXT,
}


async def main():
    async with World.connect(url_from_args(), name="cameras") as w:
        tn, te = CENTER
        tripod_at = (tn - RADIUS - 6, te)
        g_tower, g_tripod = await w.height([CENTER, tripod_at])
        tower, cart, tripod = await w.spawn([dict(TOWER, pose=pose((tn, te, g_tower))),
                                             dict(CART, pose=pose((tn + RADIUS, te, g_tower - 0.5))),
                                             dict(TRIPOD, pose=pose((*tripod_at, g_tripod - 0.6)))])
        views = itertools.cycle([(tower, "tower cam"), (cart, "onboard"), (tripod, "ground cam"),
                                 (tower, "sky cam"), (cart, "")])
        current = next(views)
        switch_at = 5.0

        names = {tower: "camera tower", cart: "cart", tripod: "tripod"}

        async def show(v):
            viewers = await w.view(*v)                 # how many viewers obeyed (those looking at our entities)
            print(f"showing {names[v[0]]} / {v[1] or 'third person'} on {viewers} viewer(s)")

        pressed = []
        w.on("input", lambda m: pressed.append(1) if m.get("action") == "next" and m.get("state") == "press" else None)
        await asyncio.sleep(1.0)                       # let the viewers pick up our entities and look at one
        await show(current)
        async for t in w.ticks(HZ):
            if pressed or t >= switch_at:              # every 5 s, or when someone presses N
                pressed.clear()
                current, switch_at = next(views), t + 5.0
                await show(current)
            a = SPEED / RADIUS * t
            n, e = tn + RADIUS * math.cos(a), te + RADIUS * math.sin(a)
            [g] = await w.height([(n, e)])
            w.set_pose(cart, (n, e, g - 0.5), a + math.pi / 2)
            # The tower head turns to the cart (relative to the tower, which faces north).
            w.set_pose(tower, (tn, te, g_tower), 0.0, joints=[math.atan2(e - te, n - tn)])
            await w.send_poses()
            if int(t * HZ) % 6 == 0:
                label = f"{current[1] or 'third person'}   (N - next camera)"
                for eid in (tower, cart, tripod):
                    await w.hud(eid, [text(0.5, 0.95, label, 0.035, "#ffffff", "center")])


run(main)
