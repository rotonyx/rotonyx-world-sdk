#!/usr/bin/env python3
"""The 2D canvas: a motor glider circles over the spawn point and draws its own instrument panel for whoever looks
through its cockpit camera — an airspeed dial, an attitude indicator, a heading rose, a variometer and a badge
picture. Nothing of this is known to the world: it only shows the shapes this script sends.

What it shows of the canvas (docs/canvas.md):

    group(x, y, items, rotate, scale)   a drawing in its own frame, in shares of the screen height: it keeps its
                                        shape on any screen, and turns as one piece (needles, the horizon, the rose)
    arc, circle, line, polyline, polygon, rect, text, image

In the viewer: Tab to pick "glider", C for its cockpit camera (the panel is drawn only there).
"""
import base64
import math
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import (World, arc, camera, circle, group, image, line, node, polygon, polyline, primitive, rect,  # noqa: E402
                           run, text, url_from_args, yaw_quat)

GLIDER = {
    "name": "glider", "kind": "aircraft",
    "nodes": [node("body", (0, 0, 0), model=primitive("box", [5.0, 0.6, 0.7], "#ecf0f1")),
              node("wing", (0.3, 0, -0.3), model=primitive("box", [0.9, 14.0, 0.08], "#ecf0f1")),
              node("tail", (-2.4, 0, -0.6), model=primitive("box", [0.6, 2.6, 0.06], "#e74c3c")),
              node("fin", (-2.4, 0, -0.9), model=primitive("box", [0.7, 0.06, 0.9], "#e74c3c"))],
    "cameras": [camera("cockpit", (1.2, 0, -0.55), fov_deg=70)],
}
PANEL, FACE, WHITE, DIM, AMBER, GREEN, RED = "#1b1e23f2", "#0d0f12", "#ffffff", "#aab2bd", "#ffc740", "#2ecc71", "#ff5240"


def badge():
    """A small picture made here (a roundel, 48 x 48 PNG) to show image(): it travels inside the drawing as a data:
    source. A file on the viewer's computer works too: image(x, y, "/path/to/picture.png")."""
    n, rows = 48, b""
    for y in range(n):
        rows += b"\0"
        for x in range(n):
            d = math.hypot(x - n / 2 + 0.5, y - n / 2 + 0.5)
            rows += bytes((255, 199, 64, 255) if d < 9 else (27, 30, 35, 255) if d < 16 else (236, 240, 241, 255) if d < 23 else (0, 0, 0, 0))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode()


def dial(cx, cy, r, value, lo, hi, label, unit, marks, green=None):
    """A round gauge: a scale of 270° (from 7 o'clock clockwise to 5 o'clock), a needle, the figure under it. All in
    the units of the group it is put in."""
    def angle(v):
        return -135.0 + 270.0 * (max(lo, min(hi, v)) - lo) / (hi - lo)       # degrees clockwise from "up"
    items = [circle(cx, cy, r, FACE, fill=True), circle(cx, cy, r, DIM, width=0.003), arc(cx, cy, r * 0.86, -135, 135, WHITE, 0.004)]
    if green:
        items.append(arc(cx, cy, r * 0.93, angle(green[0]), angle(green[1]), GREEN, 0.008))
    for m in marks:
        a = math.radians(angle(m))
        s, c = math.sin(a), -math.cos(a)
        items.append(line(cx + s * r * 0.74, cy + c * r * 0.74, cx + s * r * 0.86, cy + c * r * 0.86, WHITE, 0.004))
        items.append(text(cx + s * r * 0.58, cy + c * r * 0.58 + r * 0.06, "%g" % m, r * 0.17, DIM, "center", outline=False))
    # The needle is a group of its own, turned as one piece.
    items.append(group(cx, cy, [polygon([(-r * 0.03, r * 0.12), (0, -r * 0.8), (r * 0.03, r * 0.12)], AMBER)], rotate=angle(value)))
    items += [circle(cx, cy, r * 0.06, DIM, fill=True),
              text(cx, cy + r * 0.48, "%.0f" % value, r * 0.26, WHITE, "center", "mono-bold", outline=False),
              text(cx, cy + r * 0.68, unit, r * 0.14, DIM, "center", outline=False),
              text(cx, cy - r * 1.12, label, r * 0.16, DIM, "center")]
    return items


def attitude(cx, cy, r, roll_deg, pitch_deg):
    """An attitude indicator without clipping: the horizon line and the pitch ladder turn inside a ring; the fixed
    aircraft mark stays level."""
    per_deg = r / 35.0
    y = max(-r * 0.75, min(r * 0.75, pitch_deg * per_deg))
    ladder = [line(-r * 0.92, y, r * 0.92, y, WHITE, 0.005)]
    for deg in (-20, -10, 10, 20):
        if abs(y - deg * per_deg) < r * 0.8:
            ladder.append(line(-r * 0.25, y - deg * per_deg, r * 0.25, y - deg * per_deg, DIM, 0.003))
    return [circle(cx, cy, r, "#27425a", fill=True), group(cx, cy, ladder, rotate=-roll_deg), circle(cx, cy, r, DIM, width=0.003),
            polyline([(cx - r * 0.5, cy), (cx - r * 0.15, cy), (cx, cy + r * 0.12), (cx + r * 0.15, cy), (cx + r * 0.5, cy)], AMBER, 0.006),
            polygon([(cx, cy - r), (cx - r * 0.06, cy - r * 0.86), (cx + r * 0.06, cy - r * 0.86)], AMBER),
            text(cx, cy - r * 1.12, "ATTITUDE", r * 0.16, DIM, "center")]


def rose(cx, cy, r, heading_deg):
    """A heading rose that turns under a fixed mark."""
    turning = [circle(0, 0, r, FACE, fill=True)]
    for deg in range(0, 360, 30):
        a = math.radians(deg)
        s, c = math.sin(a), -math.cos(a)
        turning.append(line(s * r * 0.82, c * r * 0.82, s * r * 0.95, c * r * 0.95, WHITE, 0.004))
        label = {0: "N", 90: "E", 180: "S", 270: "W"}.get(deg, str(deg // 10))
        # Each label is its own small group so it stands upright along the ring.
        turning.append(group(s * r * 0.64, c * r * 0.64, [text(0, r * 0.07, label, r * 0.2, AMBER if deg == 0 else WHITE, "center", outline=False)],
                             rotate=deg))
    return [group(cx, cy, turning, rotate=-heading_deg), circle(cx, cy, r, DIM, width=0.003),
            polygon([(cx, cy - r * 0.78), (cx - r * 0.07, cy - r * 1.0), (cx + r * 0.07, cy - r * 1.0)], AMBER),
            text(cx, cy + r * 0.1, "%03.0f" % (heading_deg % 360), r * 0.3, WHITE, "center", "mono-bold", outline=False),
            text(cx, cy - r * 1.12, "HEADING", r * 0.16, DIM, "center")]


def panel(speed_kmh, roll_deg, pitch_deg, heading_deg, climb, alt, logo):
    """The whole panel: one group hung on the bottom middle of the screen, 0.36 of the screen height tall."""
    r = 0.105
    vario = max(-1.0, min(1.0, climb / 5.0))
    items = [rect(-0.62, -0.36, 1.24, 0.36, PANEL, fill=True), line(-0.62, -0.36, 0.62, -0.36, DIM, 0.003)]
    items += dial(-0.42, -0.165, r, speed_kmh, 40, 200, "AIRSPEED", "km/h", (40, 80, 120, 160, 200), green=(70, 150))
    items += attitude(-0.14, -0.165, r, roll_deg, pitch_deg)
    items += rose(0.14, -0.165, r, heading_deg)
    # The variometer: a bar from the middle up (green) or down (red), and the altitude as a number.
    x, top, h = 0.36, -0.27, 0.21
    items += [rect(x, top, 0.03, h, FACE, fill=True), rect(x, top, 0.03, h, DIM, width=0.002),
              rect(x, top + h / 2 - max(vario, 0) * h / 2, 0.03, abs(vario) * h / 2, GREEN if vario >= 0 else RED, fill=True),
              line(x - 0.008, top + h / 2, x + 0.038, top + h / 2, WHITE, 0.003),
              text(x + 0.015, top - 0.02, "VARIO", 0.017, DIM, "center"),
              text(x + 0.05, top + h / 2 + 0.008, "%+.1f m/s" % climb, 0.022, WHITE, "left", "mono"),
              text(x + 0.05, top + 0.03, "ALT", 0.017, DIM), text(x + 0.05, top + 0.065, "%.0f m" % alt, 0.03, WHITE, "left", "mono-bold"),
              image(0.52, -0.1, logo, h=0.07)]
    return group(0.5, 1.0, items)


async def main():
    async with World.connect(url_from_args(), name="glider") as w:
        [g] = await w.height([(0, 0)])
        [me] = await w.spawn([dict(GLIDER, pose={"pos": [0, 150, g - 120]})])
        logo = badge()
        print("glider is entity", me, "- Tab picks it in the viewer, C switches to its cockpit camera; Ctrl+C removes it")
        radius, speed = 220.0, 32.0                                # a circle of 220 m at 115 km/h
        bank = math.degrees(math.atan(speed * speed / (9.81 * radius)))
        async for t in w.ticks(30):
            a = speed / radius * t
            wave = 12.0 * math.sin(t / 7.0)                         # it rises and sinks in the thermals
            climb = 12.0 / 7.0 * math.cos(t / 7.0)
            pitch = math.degrees(math.atan2(climb, speed))
            heading = math.degrees(a) + 90.0
            q = yaw_quat(math.radians(heading), math.radians(pitch), math.radians(bank))
            w.set_pose(me, (radius * math.sin(a), -radius * math.cos(a) + 150 - radius, g - 120 - wave), quat=q)
            await w.send_poses()
            if int(t * 30) % 3 == 0:                                # the panel ten times a second, for the cockpit camera only
                await w.canvas(me, [panel(speed * 3.6 + 6 * math.sin(t / 3), bank, pitch, heading, climb, 120 + wave, logo)], "cockpit", ttl=2.0)


if __name__ == "__main__":
    run(main)
