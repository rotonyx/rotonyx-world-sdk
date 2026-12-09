# 17 · A drone's video link: who decides the noise

A drone flies out from the operator's van to 900 m and back, 12 m above the ground. Look through its FPV camera:
the picture gets snowy as it goes away and when a building or a hill stands between the van and the drone. Switch
to the van's `cab` camera (`]`): clean, always.

Noise on a camera picture is a **camera effect**, `interference`, and its level is decided by **the owner of the
entity**, not by the viewer:

- the camera declares it: `camera("fpv", ..., effects=[interference(0.0, "analog")])`. A camera without it never
  has noise: a driver's view, a CCTV camera, a gun sight;
- the owner sends the live level: `await w.set_interference(drone, "fpv", level)` (0 clean … 1 no picture), a few
  times a second. Viewers draw exactly that. After 2 s without a level the camera falls back to its declared one;
- `"analog"`: snow and torn lines; `"digital"`: the picture breaks into blocks (`--digital`).

This script has its own simple radio budget: transmitter power + antenna gains − free-space loss at 5.8 GHz, and
20 dB more when a ray from the van's antenna to the drone hits something (`w.raycast`). The received power between
−90 dBm (no picture) and −70 dBm (clean) gives the quality; the level is `(1 − quality)^1.6`. A real link model
(diffraction over the edge, walls) is up to you: the engine's own drone does it with its radio model.

## Run

```bash
python3 python/examples/17_video_link/video_link.py
python3 python/examples/17_video_link/video_link.py --power-mw 200 --digital
```

`--power-mw` is the video transmitter power (25 mW: snow from about 500 m). You need a running world: start the
viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window; without
`--place` the ground is flat, no buildings, so only distance counts). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set
`ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
