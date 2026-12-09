# 16 · A drone on a path

A drone (one box) flies a figure eight 30 m up with a nose camera tilted 30° down; its four rotor
joints spin (frames without models here, to keep it short: example 05 shows models on jointed nodes). The simplest "my own aircraft" from a script: the flight is a formula, the world draws it.

## Run

```bash
python3 python/examples/16_drone_path/drone_path.py --seconds 60
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: `--url ws://192.168.1.20:9110/`. Ctrl+C ends the script; its entities leave with it.
