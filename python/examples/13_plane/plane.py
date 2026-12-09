#!/usr/bin/env python3
"""A toy aeroplane you fly from the viewer's keyboard (arcade flight, not real aerodynamics).

    W / S          nose down / nose up (like pushing and pulling a stick)
    A / D          roll left / right (it levels its wings by itself when you let go)
    Q / E          rudder left / right
    R              start over
    The throttle is automatic: it holds the cruise speed (climbing takes more, diving less).

The keys are "inputs" of the entity: the viewer sends them to us while it looks at the plane (third person or the
cockpit camera; C switches). The HUD shows speed, height and the throttle the autopilot gives; the cockpit camera
also gets an artificial horizon (a HUD for one camera only). Hit the ground, a building or a tree and it starts over.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import (World, bar, circle, line, node, primitive, run, text, url_from_args,  # noqa: E402
                           yaw_quat)

HZ = 30
G = 9.81
START_AGL = 120.0     # m above the ground at the start
STALL = 16.0          # m/s
CRUISE = 35.0         # m/s, the automatic throttle holds it

PLANE = {
    "name": "toy plane", "kind": "aircraft",
    "nodes": [
        node("fuselage", (0, 0, 0), model=primitive("box", [6.0, 0.8, 0.8], "#ecf0f1")),
        node("wing", (0.3, 0, -0.1), model=primitive("box", [1.4, 9.0, 0.12], "#e74c3c")),
        node("tailplane", (-2.7, 0, -0.1), model=primitive("box", [0.8, 3.0, 0.08], "#e74c3c")),
        node("fin", (-2.7, 0, -0.65), model=primitive("box", [0.9, 0.08, 1.1], "#e74c3c")),
        node("prop", (3.05, 0, 0), joint="spin", axis=(1, 0, 0), model=primitive("box", [0.05, 2.2, 0.15], "#2c3e50")),
    ],
    "cameras": [{"name": "cockpit", "pos": [1.2, 0, -0.65], "fov_deg": 75}],
    "inputs": [{"action": a, "label": lbl, "key": k} for a, lbl, k in [
        ("nose_down", "Nose down", "W"), ("nose_up", "Nose up", "S"),
        ("roll_left", "Roll left", "A"), ("roll_right", "Roll right", "D"),
        ("yaw_left", "Rudder left", "Q"), ("yaw_right", "Rudder right", "E"), ("reset", "Start over", "R")]],
}


class Plane:
    def __init__(self, ground):
        self.n, self.e, self.d = 0.0, 0.0, ground - START_AGL
        self.yaw, self.pitch, self.roll = 0.0, 0.0, 0.0
        self.v, self.throttle = 35.0, 0.6

    def step(self, keys, dt):
        k = lambda a: 1.0 if a in keys else 0.0                                          # noqa: E731
        # Automatic throttle: more when slower than cruise, less when faster (a proportional controller).
        self.throttle = min(1.0, max(0.0, 0.6 + 0.08 * (CRUISE - self.v)))
        # Roll: keys turn it, otherwise it comes back level. Pitch: keys only.
        roll_in = k("roll_right") - k("roll_left")
        self.roll += (math.radians(90) * roll_in if roll_in else -2.0 * self.roll) * dt
        self.roll = max(-1.2, min(1.2, self.roll))
        self.pitch += math.radians(35) * (k("nose_up") - k("nose_down")) * dt
        if self.v < STALL:                                                                # stall: the nose drops
            self.pitch -= math.radians(25) * dt
        self.pitch = max(-1.2, min(1.2, self.pitch))
        # Speed: thrust minus drag, gravity along the path (climbing costs speed, diving gives it).
        self.v += (12.0 * self.throttle - 0.006 * self.v * self.v - G * math.sin(self.pitch)) * dt
        self.v = max(5.0, self.v)
        # A banked plane turns: rate = g * tan(bank) / speed; plus a little rudder.
        self.yaw += (G * math.tan(self.roll) / self.v + math.radians(20) * (k("yaw_right") - k("yaw_left"))) * dt
        c = math.cos(self.pitch)
        step = (self.v * c * math.cos(self.yaw) * dt, self.v * c * math.sin(self.yaw) * dt, -self.v * math.sin(self.pitch) * dt)
        if self.v < STALL:
            step = (step[0], step[1], step[2] + (STALL - self.v) * 0.5 * dt)             # and it sinks
        return step


async def main():
    async with World.connect(url_from_args(), name="toy plane") as w:
        [ground] = await w.height([(0, 0)])
        [me] = await w.spawn([dict(PLANE, pose={"pos": [0, 0, ground - START_AGL]})])
        keys = set()

        def on_input(m):
            if m.get("action") == "reset" and m.get("state") == "press":
                keys.add("reset")
            elif m.get("action"):
                (keys.add if m["state"] != "release" else keys.discard)(m["action"])
        w.on("input", on_input)
        print("plane is entity", me, "- fly with W/S, A/D, Q/E in the viewer; Ctrl+C ends")

        p, crashed_at, status = Plane(ground), None, ""
        async for t in w.ticks(HZ):
            dt = 1.0 / HZ
            if "reset" in keys or (crashed_at is not None and t - crashed_at > 2.0):
                keys.discard("reset")
                p, crashed_at, status = Plane(ground), None, ""
            if crashed_at is None:
                dn, de, dd = p.step(keys, dt)
                # Anything on the way this tick? One ray along the move (a bit longer: the plane is 6 m long).
                ahead = 3.0 / max(math.sqrt(dn * dn + de * de + dd * dd), 1e-6)
                hit = await w.raycast((p.n, p.e, p.d), (p.n + dn * (1 + ahead), p.e + de * (1 + ahead), p.d + dd * (1 + ahead)),
                                      ignore=[me])
                if hit["hit"]:
                    crashed_at, status = t, f"CRASH into {hit['kind']}"
                    print(status)
                else:
                    p.n, p.e, p.d = p.n + dn, p.e + de, p.d + dd
            [gnd] = await w.height([(p.n, p.e)])
            agl = gnd - p.d
            w.set_pose(me, (p.n, p.e, p.d), quat=yaw_quat(p.yaw, p.pitch, p.roll),
                       joints=[0.0 if crashed_at is not None else 20 + 120 * p.throttle])
            await w.send_poses()
            if int(t * HZ) % 3 == 0:                                                     # HUD 10 times a second
                # Artificial horizon: a line through the centre, turned by the roll, moved down as the nose goes up.
                cx, cy = 0.5, 0.5 + 0.6 * p.pitch / 1.2 * 0.5
                dx, dy = 0.15 * math.cos(p.roll), 0.15 * math.sin(p.roll) * 16 / 9
                # Two drawings: the horizon only for the cockpit camera (from behind it would only be in the way),
                # the numbers for any view of the plane (camera "").
                await w.hud(me, [line(cx - dx, cy + dy, cx + dx, cy - dy, "#00ff88", 0.003),
                                 circle(0.5, 0.5, 0.012, "#ffffff")], camera="cockpit")
                hud = [text(0.03, 0.80, f"{p.v * 3.6:4.0f} km/h", 0.045),
                       text(0.03, 0.86, f"{agl:4.0f} m above ground", 0.035),
                       text(0.03, 0.92, f"heading {math.degrees(p.yaw) % 360:03.0f}", 0.03),
                       bar(0.03, 0.74, 0.2, 0.02, p.throttle, "#f39c12"),
                       text(0.97, 0.06, "W/S pitch  A/D roll  Q/E rudder  R restart   (auto throttle)", 0.025, "#cccccc", "right")]
                if p.v < STALL:
                    hud.append(text(0.5, 0.35, "STALL", 0.06, "#ff5555", "center"))
                if status:
                    hud.append(text(0.5, 0.3, status, 0.06, "#ff5555", "center"))
                await w.hud(me, hud)


run(main)
