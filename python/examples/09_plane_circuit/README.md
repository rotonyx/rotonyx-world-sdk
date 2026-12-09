# 09 · A scripted circuit

An aeroplane flies a rectangular circuit ("box pattern") by itself: an autopilot follows each leg's
line and turns at the corners in coordinated turns (turn rate = g·tan(bank)/speed, bank up to 30°, rolled in at
15°/s). Four tall posts mark the corners. The HUD shows the leg and the bank.

The flight model lives in the script; the world only draws it. This is how any scripted traffic works: compute the
pose, send it.

## Run

```bash
python3 python/examples/09_plane_circuit/circuit.py
python3 python/examples/09_plane_circuit/circuit.py --long 1500 --short 800 --height 250 --speed 50
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
