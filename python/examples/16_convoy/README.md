# 16 · A convoy

Twenty tanks from one script drive a winding road 25 m apart on the real ground, each with a driver
and a gunner camera (keys 1 and 2 switch the viewer's camera with `view`) and a turret on a hinge; Space "fires"
(printed). Many entities, one pose frame and one height question for all of them per tick.

## Run

```bash
python3 python/examples/16_convoy/convoy.py --tanks 20 --seconds 120
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: `--url ws://192.168.1.20:9110/`. Ctrl+C ends the script; its entities leave with it.
