#!/usr/bin/env python3
"""Camera effects: one mast, six cameras looking at the same test scene, each with a different effect stack.

    clean          no effects
    fisheye        "lens": barrel distortion, vignette, colour fringes, grey edges
    analog         "interference" analog: snow and torn lines; this script sweeps the level 0 -> 1 -> 0
    digital        "interference" digital: the picture breaks into blocks; same sweep
    fixed snow     "interference" declared at level 0.3 and never changed: the viewer draws the declared level
    fisheye+snow   a stack: lens first, then analog interference

The noise level is the owner's call (ours here): the viewer only draws what we send. Keys while you look at the
mast: N next camera, M auto sweep / manual, K and L lower / raise the level by 0.1 (manual).

    python3 python/examples/18_camera_effects/camera_effects.py [ws://127.0.0.1:9110/]
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, bar, camera, interference, pose, primitive, run, text, url_from_args  # noqa: E402

SWEEP_S = 12.0     # one sweep 0 -> 1 -> 0
LENS = {"type": "lens", "barrel": 0.35, "vignette": 0.5, "chromatic_aberration": 0.006, "edge_desaturation": 0.3}

# (name, effects, does the script drive its level)
CAMERAS = [
    ("clean", [], False),
    ("fisheye", [LENS], False),
    ("analog", [interference(0.0, "analog")], True),
    ("digital", [interference(0.0, "digital")], True),
    ("fixed snow", [interference(0.3, "analog")], False),
    ("fisheye+snow", [LENS, interference(0.0, "analog")], True),
]

MAST = {
    "name": "effects mast", "kind": "prop", "model": primitive("cylinder", [0.25, 0.25, 3.0], "#7f8c8d"),
    "cameras": [camera(n, (0.2, 0, -1.4), 110 if n.startswith("fisheye") else 70,
                       pitch_deg=-8, effects=fx or None) for n, fx, _ in CAMERAS],
    "inputs": [{"action": a, "label": lbl, "key": k} for a, lbl, k in [
        ("next", "Next camera", "N"), ("auto", "Auto sweep / manual", "M"),
        ("less", "Less noise", "K"), ("more", "More noise", "L")]],
}


def scene(g):
    """Something to look at north of the mast: a row of coloured posts (straight lines show the lens) and boxes."""
    colors = ["#e74c3c", "#f1c40f", "#2ecc71", "#3498db", "#9b59b6", "#ecf0f1", "#2c3e50"]
    items = [{"name": f"post {i}", "kind": "prop", "model": primitive("box", [0.4, 0.4, 4.0], colors[i % len(colors)]),
              "pose": pose((14.0, -9.0 + 3.0 * i, g - 2.0))} for i in range(7)]
    items += [{"name": f"box {i}", "kind": "prop", "model": primitive("box", [2.0, 2.0, 2.0], colors[(i + 3) % len(colors)]),
               "pose": pose((8.0 + 4.0 * i, -3.0 + 3.0 * (i % 3), g - 1.0))} for i in range(4)]
    return items


async def main():
    async with World.connect(url_from_args(), name="camera effects") as w:
        [g] = await w.height([(0.0, 0.0)])
        [mast, *_] = await w.spawn([dict(MAST, pose=pose((0.0, 0.0, g - 1.5)))] + scene(g))
        print("camera effects: mast", mast, "- N next camera, M auto/manual, K/L less/more noise; Ctrl+C ends")
        state = {"cam": 0, "auto": True, "level": 0.0, "shown": 0}

        def on_input(m):
            if m.get("state") != "press":
                return
            a = m.get("action")
            if a == "next":
                state["cam"] = (state["cam"] + 1) % len(CAMERAS)
                state["shown"] = 0           # ask the viewer to show it below
            elif a == "auto":
                state["auto"] = not state["auto"]
            elif a in ("less", "more"):
                state["auto"] = False
                state["level"] = min(1.0, max(0.0, state["level"] + (0.1 if a == "more" else -0.1)))
        w.on("input", on_input)

        async for t in w.ticks(10):          # the level a few times a second: viewers forget it after 2 s
            if state["auto"]:
                ph = (t % SWEEP_S) / SWEEP_S
                state["level"] = 2 * ph if ph < 0.5 else 2 * (1 - ph)
            name, fx, driven = CAMERAS[state["cam"]]
            if not state["shown"]:           # a viewer that just joined needs a moment to look at the mast
                state["shown"] = await w.view(mast, name)
            for n, _, d in CAMERAS:
                if d:
                    await w.set_interference(mast, n, state["level"])
            # A caption over every camera of the mast (camera "" = any camera and the third-person view).
            noise = [f for f in fx if f["type"] == "interference"]
            lines = [text(0.03, 0.05, f"camera: {name}", 0.035),
                     text(0.03, 0.10, "effects: " + (" + ".join(f["type"] for f in fx) or "none"), 0.03)]
            if noise:
                lvl = state["level"] if driven else noise[0]["level"]
                how = ("auto sweep" if state["auto"] else "manual, K/L") if driven else "declared, never sent"
                lines += [text(0.03, 0.15, f"{noise[0]['signal']} noise {lvl:.2f}  ({how})", 0.03),
                          bar(0.03, 0.19, 0.25, 0.02, lvl, "#ff8060")]
            await w.hud(mast, lines)


if __name__ == "__main__":
    run(main)
