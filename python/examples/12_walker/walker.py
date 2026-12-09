#!/usr/bin/env python3
"""A little man built from primitives that you walk around the world from the viewer's keyboard.

Third person (the viewer's view from behind):
    W / S       walk forward / back          Shift   run
    A / D       turn left / right            Space   jump
First person (C: his eyes), like a shooter: the viewer takes the mouse (the "eyes" camera says capture_mouse)
    mouse       turn and look up / down      W / S   forward / back
    A / D       step left / right            Shift   run, Space jump
Leave the eyes (C, Tab, Esc) and the viewer lets the mouse go. We know which view the player is in from the host's
"watch" messages: who looks at our entity and through which camera.

Arms and legs are hinge joints swinging with the stride. He follows the ground, steps up on things lower than his
knee (a kerb, a box) and stands on them, falls off edges, and walls, trees and other participants' solids stop him:
rays at knee and chest height look one step ahead. C shows his eyes' camera.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, box_solid, camera, node, pose, primitive, run, text, url_from_args, yaw_quat  # noqa: E402

HZ = 30
G = 9.81
WALK, RUN, TURN = 1.4, 4.0, math.radians(120)     # m/s, m/s, rad/s
STEP_UP = 0.45                                    # m: higher than this is a wall
JUMP = 3.5                                        # m/s up
MOUSE = 0.0025                                    # rad per pixel of mouse movement

SKIN, SHIRT, TROUSERS = "#f1c27d", "#2e86de", "#34495e"
# Origin at the feet. Limbs hang from their joints (hip, shoulder) so a hinge swings them about the right point.
MAN = {
    "name": "walker", "kind": "person",
    "nodes": [
        node("torso", (0, 0, -1.2), model=primitive("box", [0.25, 0.45, 0.6], SHIRT)),
        node("neck", (0, 0, -1.55), joint="hinge", axis=(0, 1, 0)),               # looks up and down
        node("head", (0, 0, -0.1), parent="neck", model=primitive("sphere", [0.25, 0.25, 0.27], SKIN)),
        node("hip_l", (0, -0.12, -0.9), joint="hinge", axis=(0, 1, 0)),
        node("leg_l", (0, 0, 0.45), parent="hip_l", model=primitive("box", [0.16, 0.16, 0.9], TROUSERS)),
        node("hip_r", (0, 0.12, -0.9), joint="hinge", axis=(0, 1, 0)),
        node("leg_r", (0, 0, 0.45), parent="hip_r", model=primitive("box", [0.16, 0.16, 0.9], TROUSERS)),
        node("shoulder_l", (0, -0.3, -1.45), joint="hinge", axis=(0, 1, 0)),
        node("arm_l", (0, 0, 0.32), parent="shoulder_l", model=primitive("box", [0.12, 0.12, 0.64], SKIN)),
        node("shoulder_r", (0, 0.3, -1.45), joint="hinge", axis=(0, 1, 0)),
        node("arm_r", (0, 0, 0.32), parent="shoulder_r", model=primitive("box", [0.12, 0.12, 0.64], SKIN)),
    ],
    # joint order: neck, hip_l, hip_r, shoulder_l, shoulder_r (positive = forward / up)
    "cameras": [camera("eyes", (0.15, 0, -0.13), 75, node="neck", capture_mouse=True)],
    "solid": box_solid([0.4, 0.5, 1.8], top=-1.8, mass_kg=75),
    "inputs": [{"action": a, "label": lbl, "key": k} for a, lbl, k in [
        ("forward", "Walk", "W"), ("back", "Back", "S"), ("left", "Turn / step left", "A"),
        ("right", "Turn / step right", "D"),
        ("run", "Run", "Shift"), ("jump", "Jump", "Space")]],
}


async def main():
    async with World.connect(url_from_args(), name="walker") as w:
        n, e = 12.0, 3.0                                  # an open lawn near the origin
        [z] = await w.height([(n, e)])
        [me] = await w.spawn([dict(MAN, pose=pose((n, e, z)))])
        # Two things to try in front of him: a 0.3 m platform he steps onto, and a 1.2 m crate that stops him.
        g1, g2 = await w.height([(n + 5, e), (n + 11, e)])
        await w.spawn([{"name": "platform", "model": primitive("box", [3, 3, 0.3], "#95a5a6"),
                        "solid": box_solid([3, 3, 0.3]), "pose": pose((n + 5, e, g1 - 0.15))},
                       {"name": "crate", "model": primitive("box", [1.2, 1.2, 1.2], "#a0522d"),
                        "solid": box_solid([1.2, 1.2, 1.2]), "pose": pose((n + 11, e, g2 - 0.6))}])
        keys, look = set(), {"fps": False, "yaw": 0.0, "pitch": 0.0}

        def on_input(m):
            if m.get("action"):                           # held keys: press adds, release removes
                (keys.discard if m["state"] == "release" else keys.add)(m["action"])
            elif m.get("axis") == "mouse_x":              # mouse (only comes while the eyes have it): turn
                look["yaw"] += m["value"] * MOUSE
            elif m.get("axis") == "mouse_y":              # and look up / down (mouse up = look up)
                look["pitch"] = max(-1.3, min(1.3, look["pitch"] - m["value"] * MOUSE))

        def on_watch(m):                                  # which view the player is in
            if m["entity_id"] == me:
                look["fps"] = m["on"] and m["camera"] == "eyes"
        w.on("input", on_input)
        w.on("watch", on_watch)
        await w.subscribe(mouse=True)                     # raw mouse movement, besides our declared keys
        print("walker is entity", me, "- W/S/A/D, Shift, Space in the viewer (C: his eyes, mouse look); Ctrl+C ends")

        vz, phase, status = 0.0, 0.0, ""
        async for t in w.ticks(HZ):
            dt = 1.0 / HZ
            k = lambda a: 1.0 if a in keys else 0.0                         # noqa: E731
            if look["fps"]:                                                 # shooter: the mouse turns, A/D step aside
                fwd, side = k("forward") - 0.6 * k("back"), 0.8 * (k("right") - k("left"))
            else:                                                           # from behind: A/D turn
                look["yaw"] += TURN * (k("right") - k("left")) * dt
                fwd, side = k("forward") - 0.6 * k("back"), 0.0
                look["pitch"] *= 0.9                                        # the head comes back level
            yaw = look["yaw"]
            speed = (RUN if "run" in keys else WALK) * math.hypot(fwd, side) / max(1.0, math.hypot(fwd, side))
            move = math.atan2(side, fwd) if (fwd or side) else 0.0          # walking direction relative to the body
            mc, ms = math.cos(yaw + move), math.sin(yaw + move)
            dn, de = mc * speed * dt, ms * speed * dt

            # Is the way clear? Rays at knee and chest height, one step (0.4 m) ahead in the walking direction.
            status = ""
            if speed:
                d = 0.4
                hits = await w.raycasts([((n, e, z - h), (n + mc * d, e + ms * d, z - h)) for h in (STEP_UP + 0.05, 1.3)],
                                        ignore=[me])
                hit = next((h for h in hits if h["hit"]), None)
                if hit:
                    dn = de = 0.0
                    status = f"blocked by {hit['kind'] if hit['kind'] != 'entity' else 'entity ' + str(hit['entity_id'])}"

            # What is under the feet there: ground or the top of something (a box, a step, a roof...).
            # (Anything taller than STEP_UP was already stopped by the knee ray, so what is here we can stand on.)
            (below,), _, _ = await w.height([(n + dn, e + de)], objects=True, ignore=[me])
            n, e = n + dn, e + de
            on_ground = z >= below - 0.02
            if on_ground and "jump" in keys:
                vz, on_ground = -JUMP, False                              # NED: up is negative
            if on_ground:
                z, vz = below, 0.0                                        # stand on it (and step up onto it)
            else:
                vz += G * dt                                              # falling
                z = min(z + vz * dt, below)
            # Swing the limbs with the stride; stand still when not moving.
            phase += (abs(speed) * 3.0 * dt) if speed else 0.0
            swing = 0.5 * math.sin(phase) * min(1.0, abs(speed) / WALK) * (-1 if fwd < 0 else 1)
            w.set_pose(me, (n, e, z), yaw, joints=[look["pitch"], swing, -swing, -0.8 * swing, 0.8 * swing])
            await w.send_poses()
            if int(t * HZ) % 6 == 0:
                await w.hud(me, [text(0.03, 0.95, status or ("running" if "run" in keys and speed else
                                                              "walking" if speed else
                                                              "mouse look, W/S/A/D, Shift, Space" if look["fps"] else
                                                              "W/S/A/D, Shift, Space, C: his eyes"),
                                      0.03, "#ff7777" if status else "#ffffff")])


run(main)
