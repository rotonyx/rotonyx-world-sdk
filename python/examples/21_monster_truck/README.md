# 21 · A monster truck: suspension at work

Example 08's car on the built-in physics, grown up: wheels 1.7 m tall on 0.8 m of soft suspension, four-wheel drive,
4.2 tonnes — and this time **you see the suspension work**. Each wheel is three joints, one inside the other, that
the server moves in the poses it sends:

| Joint | Kind | The server writes |
|---|---|---|
| `arm k` | `slider`, axis down | how far the wheel hangs below the top of its suspension, m |
| `hub k` | `hinge`, axis down | the steering angle, rad (+ = right) |
| `roll k` | `spin`, axis to the left | the rolling rate, rad/s (+ = forward) |

The vehicle's wheels name them (`travel_joint`, `steer_joint`, `spin_joint`); the tyre, the rim, the axle stub and
the shock absorber are models on those nodes. The script still sends only the pedals (`drive`), and reads the
joints back to draw four bars: how far each suspension is pressed in.

The course north of the start: six logs, left wheels then right, so the axles twist; then five old cars parked
across the way — boxes with mass on the server's physics, which the truck climbs and shoves about.

## Run

```bash
python3 python/examples/21_monster_truck/truck.py              # drives over the course by itself
python3 python/examples/21_monster_truck/truck.py --manual     # you drive: W/S, A/D, Space (C: look from the truck)
python3 python/examples/21_monster_truck/truck.py --log        # prints its place and wheels every second
```

You need a running world: the viewer (it hosts one on `ws://127.0.0.1:9110`) or `rotonyx-world-server`.

## Try

- `spring_hz` 3 and `damping` 0.9: a stiff race car's ride on the same wheels — the logs throw it about.
- `travel_m` 0.3: the suspension bottoms out on every log (the bars go red).
- `"drive": x < 0` for rear-wheel drive; `"steer": True` on all four wheels for a crab-walking truck.
