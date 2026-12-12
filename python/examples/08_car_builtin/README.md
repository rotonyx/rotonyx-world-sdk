# 08 · A car on the built-in physics

The script drives, the server does the physics. A car with `"physics": {"mode": "server", "vehicle": {...}}`
is a wheeled vehicle the server simulates: wheels on the ground, suspension, engine and gears, brakes, tyre grip,
and crashes into whatever is solid. The script sends only the driver's controls:

```python
await w.request({"type": "drive", "entity_id": car, "throttle": 0.7, "steer": 0.0, "brake": 0.0, "handbrake": 0.0})
```

throttle −1…1 (below 0: reverse), steer −1…1 (+ = right), brake and handbrake 0…1; they hold until the next `drive`.

Example 09 is the same car with its **own** physics in Python: a bicycle model, rays ahead for obstacles, heights
under the wheels. Read both: here everything below the pedals is the server's.

The vehicle: `wheels` (2…8: `pos` = the top of the suspension in the car's axes, `radius`, `width`, `steer`,
`drive`, `handbrake`), `travel_m`, `spring_hz`, `damping`, `engine_nm`, `rpm_max`, `brake_nm`, `handbrake_nm`,
`steer_max_deg`. The body needs a solid with convexes and `mass_kg`.

## Run

```bash
python3 python/examples/08_car_builtin/car.py              # north at 30 km/h until something stops it
python3 python/examples/08_car_builtin/car.py --manual     # you drive: W/S, A/D, Space (C: driver's seat)
python3 python/examples/08_car_builtin/car.py --at 300,-200
```

The wheels here are drawn fixed to the body, to keep the example short. The server can move them — suspension,
steering and rolling as joints: see example 21, the monster truck.

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server
--place LAT,LON` without a window). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set
`ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
