# 15 · A quarter of your own buildings

Sixteen boxes for houses on the real ground, solid (drones and cars hit them) and `persist`: they stay in
the world after the script leaves, until the world host restarts.

## Run

```bash
python3 python/examples/15_quarter/quarter.py --at 60,40
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: `--url ws://192.168.1.20:9110/`. Ctrl+C ends the script; its entities leave with it.
