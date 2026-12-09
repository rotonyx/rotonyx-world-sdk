#!/usr/bin/env python3
"""Drawing on the screen: a weather station whose HUD shows a clock, a wind compass, gauges and a live graph.

A HUD belongs to an entity: whoever looks at it (any of its cameras or the third-person view) sees the drawing.
Coordinates are shares of the screen, 0..1 from the top-left corner; sizes of text and lines are shares of the
screen height. Each hud() call replaces the whole drawing; send it a few times a second.

    text(x, y, "...", size, colour, align)    bar(x, y, w, h, value 0..1, colour)
    rect(x, y, w, h, colour, fill)            line(x, y, x2, y2, colour, width)
    circle(x, y, r, colour, fill)
"""
import math
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, bar, circle, line, node, pose, primitive, rect, run, text, url_from_args  # noqa: E402

STATION = {
    "name": "weather station", "kind": "prop",
    "nodes": [node("pole", (0, 0, -1.5), model=primitive("cylinder", [0.1, 0.1, 3.0], "#bdc3c7")),
              node("box", (0, 0, -1.2), model=primitive("box", [0.4, 0.3, 0.5], "#ecf0f1")),
              node("vane", (0, 0, -3.1), joint="hinge", axis=(0, 0, 1),
                   model=primitive("box", [0.8, 0.05, 0.25], "#e74c3c"))],
}


def compass(cx, cy, r, wind_from_deg, wind_mps):
    """A ring with N/E/S/W and an arrow showing where the wind blows to. Screen y goes down; x is squeezed by the
    screen's aspect so the ring stays round (16:9 assumed)."""
    ax = 9 / 16
    out = [circle(cx, cy, r, "#ffffff", width=0.003)]
    for label, deg in (("N", 0), ("E", 90), ("S", 180), ("W", 270)):
        a = math.radians(deg)
        out.append(text(cx + 1.25 * r * math.sin(a) * ax, cy - 1.25 * r * math.cos(a) + 0.01, label, 0.025, "#cccccc", "center"))
    to = math.radians(wind_from_deg + 180)                     # the arrow points where the air goes
    tip = (cx + 0.9 * r * math.sin(to) * ax, cy - 0.9 * r * math.cos(to))
    tail = (cx - 0.9 * r * math.sin(to) * ax, cy + 0.9 * r * math.cos(to))
    out.append(line(*tail, *tip, "#f1c40f", 0.005))
    out.append(circle(*tip, 0.012, "#f1c40f", fill=True))       # the arrow's head
    out.append(text(cx, cy + r + 0.05, f"{wind_mps:.1f} m/s from {wind_from_deg:03.0f}", 0.025, "#ffffff", "center"))
    return out


def graph(x, y, w, h, values, lo, hi, color):
    """A polyline of the last values inside a frame."""
    out = [rect(x, y, w, h, "#ffffff80")]
    pts = [(x + w * i / max(len(values) - 1, 1), y + h * (1 - (v - lo) / (hi - lo))) for i, v in enumerate(values)]
    out += [line(*a, *b, color, 0.003) for a, b in zip(pts, pts[1:])]
    return out


async def main():
    async with World.connect(url_from_args(), name="weather station") as w:
        [g] = await w.height([(12, 6)])
        [me] = await w.spawn([dict(STATION, pose=pose((12, 6, g)))])
        weather = dict(w.session.get("weather", {}))
        w.on("weather", lambda m: weather.update(m["weather"]))
        print("weather station is entity", me, "- Ctrl+C removes it")
        history = []
        async for t in w.ticks(10):
            # A made-up sensor: temperature that wobbles around the session's, to have something to plot.
            temp = float(weather.get("temperature_c", 15.0)) + 1.5 * math.sin(t / 3) + 0.3 * math.sin(t * 2.1)
            history = (history + [temp])[-80:]
            wind, frm = float(weather.get("wind_mps", 0.0)), float(weather.get("wind_from_deg", 0.0))
            w.set_pose(me, (12, 6, g), 0.0, joints=[math.radians(frm + 180)])   # the vane points downwind
            await w.send_poses()
            hud = [rect(0.02, 0.23, 0.34, 0.5, "#00000080", fill=True),
                   text(0.04, 0.28, "WEATHER STATION", 0.035, "#f1c40f"),
                   text(0.04, 0.33, time.strftime("%H:%M:%S") + f"   session {t:6.1f} s", 0.025),
                   text(0.04, 0.39, f"temperature {temp:5.1f} C", 0.03),
                   bar(0.04, 0.41, 0.28, 0.018, (temp + 10) / 50, "#e67e22"),
                   text(0.04, 0.47, f"pressure {float(weather.get('qnh_hpa', 1013.25)):7.1f} hPa", 0.03),
                   bar(0.04, 0.49, 0.28, 0.018, (float(weather.get("qnh_hpa", 1013.25)) - 950) / 100, "#3498db"),
                   *graph(0.04, 0.53, 0.28, 0.17, history, min(history) - 0.5, max(history) + 0.5, "#e67e22"),
                   *compass(0.86, 0.2, 0.09, frm, wind),
                   line(0.49, 0.5, 0.51, 0.5, "#ffffff"), line(0.5, 0.48, 0.5, 0.52, "#ffffff")]   # a crosshair
            await w.hud(me, hud)


run(main)
