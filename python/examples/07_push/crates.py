#!/usr/bin/env python3
"""Crates with mass. Run this first, then bulldozer.py in another terminal.

Only an entity's owner may move it. When someone bumps into a crate, the world host passes their "push" (an impulse,
N*s) to us, and we decide what it does: the crate gains impulse/mass of speed and then slides to a stop on the ground
(friction). Push hard enough and it flies, a light push hardly moves a heavy one, and the 20 t block does not move
at all: static friction (mu * m * g) is more than any push the bulldozer can make.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, box_solid, pose, primitive, run, url_from_args  # noqa: E402

G, MU = 9.81, 0.5        # m/s², friction of a crate on grass
HZ = 30

CRATES = [   # name, size [x, y, z] m, mass kg, colour, north m
    ("cardboard box", [0.6, 0.6, 0.6], 8, "#c8a165", 14),
    ("barrel", [0.7, 0.7, 1.0], 120, "#2c7fb8", 24),
    ("concrete block", [1.5, 3.0, 1.2], 20000, "#9e9e9e", 36),
]
EAST = 0.0


def bump_crates(crates, margin=0.0):
    """Our crates hit each other too (they are all ours, so we settle it here): boxes that overlap are pushed apart
    along the axis where they overlap least, and both get the common speed along it (a dead, plastic hit), unless
    friction holds the heavier one: a crate that cannot move it simply stops."""
    for i, a in enumerate(crates):
        for b in crates[i + 1:]:
            pn = (a["size"][0] + b["size"][0]) / 2 + margin - abs(a["n"] - b["n"])
            pe = (a["size"][1] + b["size"][1]) / 2 + margin - abs(a["e"] - b["e"])
            if pn <= 0 or pe <= 0:
                continue
            axis, depth = ("n", pn) if pn < pe else ("e", pe)
            sign = 1.0 if b[axis] > a[axis] else -1.0           # from a towards b
            va, vb = a["v" + axis], b["v" + axis]
            if (vb - va) * sign >= 0:                           # already moving apart
                continue
            common = (a["m"] * va + b["m"] * vb) / (a["m"] + b["m"])
            a["v" + axis] = b["v" + axis] = common
            share_a = b["m"] / (a["m"] + b["m"])                # lighter crate moves more when separated
            depth = max(0.0, depth - margin)                    # only a real overlap is pushed apart
            a[axis] -= sign * depth * share_a
            b[axis] += sign * depth * (1.0 - share_a)
            if abs(common) * (a["m"] + b["m"]) * HZ < MU * max(a["m"], b["m"]) * G:
                a["v" + axis] = b["v" + axis] = 0.0             # the heavy one does not budge: both stop


async def main():
    async with World.connect(url_from_args(), name="crates") as w:
        ground = await w.height([(n, EAST) for *_, n in CRATES])
        items, state = [], {}
        for (name, size, mass, color, n), g in zip(CRATES, ground):
            items.append({"name": name, "kind": "prop", "model": primitive("box", size, color),
                          "solid": box_solid(size, mass_kg=mass), "pose": pose((n, EAST, g - size[2] / 2))})
        ids = await w.spawn(items)
        for eid, (name, size, mass, _, n), g in zip(ids, CRATES, ground):
            state[eid] = {"name": name, "m": mass, "size": size, "h": size[2], "n": n, "e": EAST, "vn": 0.0, "ve": 0.0,
                          "yaw": 0.0}
            print(f"{name}: entity {eid}, {mass} kg")

        def chain(first, dn, de):
            """The pushed crate and every crate it presses on (touching it in the push direction, and so on)."""
            group, todo = [first], [first]
            while todo:
                a = todo.pop()
                for b in state.values():
                    if b in group:
                        continue
                    gap_n = abs(a["n"] - b["n"]) - (a["size"][0] + b["size"][0]) / 2
                    gap_e = abs(a["e"] - b["e"]) - (a["size"][1] + b["size"][1]) / 2
                    ahead = (b["n"] - a["n"]) * dn + (b["e"] - a["e"]) * de > 0
                    if gap_n < 0.05 and gap_e < 0.05 and ahead:
                        group.append(b)
                        todo.append(b)
            return group

        def on_push(msg):
            c = state.get(msg["entity_id"])
            if c is None:
                return
            jn, je, _ = msg["impulse"]
            j = math.hypot(jn, je)
            if j <= 0.0:
                return
            group = chain(c, jn / j, je / j)
            mass = sum(x["m"] for x in group)
            # Static friction holds the group unless the push beats mu*m*g during one tick (the pusher's force).
            if all(math.hypot(x["vn"], x["ve"]) < 0.01 for x in group) and j * HZ < MU * mass * G:
                return
            for x in group:                      # the push moves the whole chain together
                x["vn"] += jn / mass
                x["ve"] += je / mass
            names = " + ".join(x["name"] for x in group)
            print(f"{names}: pushed {j:.0f} N*s by participant {msg['from']} -> {math.hypot(c['vn'], c['ve']):.2f} m/s")

        w.on("push", on_push)
        print("waiting for pushes - run bulldozer.py; Ctrl+C removes the crates")
        async for _ in w.ticks(HZ):
            dt = 1.0 / HZ
            crates = list(state.values())
            bump_crates(crates, margin=0.05)          # touching crates share a push before anyone moves
            for c in crates:
                speed = math.hypot(c["vn"], c["ve"])
                if speed > 0.0:                       # sliding: friction takes mu*g of speed every second
                    k = max(0.0, speed - MU * G * dt) / speed
                    c["vn"] *= k
                    c["ve"] *= k
                    c["n"] += c["vn"] * dt
                    c["e"] += c["ve"] * dt
            bump_crates(crates)                       # and a fast one that ran into another is stopped there
            down = await w.height([(c["n"], c["e"]) for c in state.values()])
            for (eid, c), g in zip(state.items(), down):
                w.set_pose(eid, (c["n"], c["e"], g - c["h"] / 2), c["yaw"], vel=(c["vn"], c["ve"], 0.0))
            await w.send_poses()


run(main)
