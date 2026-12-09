#!/usr/bin/env python3
"""Session weather: read it, change it, watch it change. Everyone in the session gets the same weather: physics
participants (a Rotonyx engine flying a drone here) take the wind and the air, viewers and scripts see it too.

    python3 weather.py                         # print the weather and every change
    python3 weather.py --wind 8 --from 270     # set the mean wind at 10 m: 8 m/s from the west
    python3 weather.py --temp 30 --qnh 1005 --turbulence 2

Run example 05 (windmill) or 11 (weather station) alongside: they follow the wind.
"""
import argparse
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import World, WorldError, run, url_from_args  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--wind", type=float, help="m/s, mean wind 10 m above the ground")
ap.add_argument("--from", dest="frm", type=float, help="degrees, where the wind blows from (0 = north, 90 = east)")
ap.add_argument("--temp", type=float, help="degrees C at the ground")
ap.add_argument("--qnh", type=float, help="hPa, sea-level pressure")
ap.add_argument("--turbulence", type=float, help="m/s, turbulence level (each physics makes its own gusts)")
ap.add_argument("url", nargs="?", default=None)
args = ap.parse_args()


def show(wx):
    return (f"wind {wx.get('wind_mps', 0):.1f} m/s from {wx.get('wind_from_deg', 0):.0f} deg, "
            f"{wx.get('temperature_c', 15):.1f} C, QNH {wx.get('qnh_hpa', 1013.25):.1f} hPa, "
            f"turbulence {wx.get('turbulence', 0):.1f}")


async def main():
    async with World.connect(args.url or url_from_args(), name="weather") as w:
        print("now:", show(w.session.get("weather", {})))
        w.on("weather", lambda m: print("changed:", show(m["weather"])))
        change = {k: v for k, v in {"wind_mps": args.wind, "wind_from_deg": args.frm, "temperature_c": args.temp,
                                    "qnh_hpa": args.qnh, "turbulence": args.turbulence}.items() if v is not None}
        if change:
            try:
                await w.set_weather(**change)          # only the fields you give change
            except WorldError as e:
                print("refused:", e)                   # out of range, e.g. wind over 60 m/s
        print("watching the weather - Ctrl+C ends")
        await asyncio.Event().wait()


run(main)
