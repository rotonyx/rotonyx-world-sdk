# 15 · Session weather

Read the session weather, change it and watch the changes. Everyone in a session gets the same
weather: physics participants (a Rotonyx engine flying a drone in this world) take the wind and the air from it;
viewers and scripts see it too. Each physics participant makes its own turbulence from the level.

- `w.session["weather"]`: `qnh_hpa`, `temperature_c`, `wind_mps` (mean wind at 10 m), `wind_from_deg`, `turbulence`.
- `w.set_weather(**fields)`: only the fields given change; out-of-range values are refused (`WorldError`).
- `w.on("weather", fn)`: every change, from anyone.

Run example 06 (windmill) or 11 (weather station) alongside: they follow the wind.

## Run

```bash
python3 python/examples/15_weather/weather.py                         # print the weather and every change
python3 python/examples/15_weather/weather.py --wind 8 --from 270     # 8 m/s from the west
python3 python/examples/15_weather/weather.py --temp 30 --qnh 1005 --turbulence 2
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
