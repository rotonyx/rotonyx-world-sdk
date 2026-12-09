# 09 · A car: on a path, and driven by you

Two lessons in one folder, one car:

| Script | What it does |
|---|---|
| `car.py` | The car drives itself along a path (pure pursuit), slows in turns, rolls over two speed bumps, and a crash into a building, a tree or a solid entity ends the run (it starts over after 3 s). |
| `drive.py` | You drive it from the viewer's keyboard anywhere on the map: W/S (or Up/Down) gas and brake, S when stopped = reverse, A/D (or Left/Right) steer, Space handbrake, R back to the start. A crash only stops the car: back out with S. |
| `car_model.py` | The car both use: the model and how it meets the world. Not a script to run. |

**The model** (`car_model.py`): primitives on named nodes. The front wheels hang on `hinge` nodes (steering), all four
wheels `spin` (value = v / r). Joint values go in `set_pose(joints=[...])` in the order the jointed nodes are listed.

**How it sees the world**, 30 times a second:

- `w.raycasts([(from, to), ...], ignore=[car])`: three rays from the bumper it moves towards, 0.5 m above the ground.
  A hit tells what it is (`kind`: `building`, `house`, `tree`, `entity`, `ground`). Low things (a kerb, a speed
  bump) are under the rays: the car drives over them. A ray that starts inside something does not count, so a car
  that scraped a trunk with its side can drive out.
- `w.height(points, objects=True, ignore=[car])` under the four wheels: the top of whatever is there (ground, a
  speed bump, a roof). The body stands on the average and tilts to the four: over a 0.24 m speed bump the nose lifts
  5.4° (= atan(0.24 / 2.6 m wheelbase)).
- `drive.py`: the keys are the car's `inputs`; the viewer sends them while it looks at the car. Action names are
  unique per entity, so the arrow keys get their own actions (`gas_2`, ...) that the script folds into one command.
- The HUD (`w.hud`) shows speed and status; C shows the driver's camera.

## Run

```bash
python3 python/examples/09_car/car.py                  # a loop near the origin with two speed bumps
python3 python/examples/09_car/car.py --route north    # straight north until it hits something
python3 python/examples/09_car/car.py --speed 12
python3 python/examples/09_car/car.py --route north --at 3000,-2500   # start 3 km north, 2.5 km west: the server builds the world there
```

```bash
python3 python/examples/09_car/drive.py                # you drive
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
