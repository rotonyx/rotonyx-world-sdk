# 23 · Time control

Slow the session down, pause it, move it on by a step, let it run again. A session has one clock for everybody:
the bodies the server moves obey it, a viewer shows a paused world standing still, and a participant that simulates
something follows it by stepping its model with session time — as the bouncing ball of this example does.

- `w.set_time(rate=…, paused=…, step=…)`: only what is given changes; `w.pause()`, `w.resume()`, `w.step(seconds)`.
  The rate is session seconds per real second, 0.05 … 20; a step needs a paused session (up to 10 s).
- `w.time_rate`, `w.paused`, `w.session_time()`: how the clock runs now. `w.on("time", fn)`: every change, from anyone.
- `async for t, dt in w.run_clock(60)`: a simulation loop in session time — nothing while paused, the step's seconds
  after a step, twice the usual `dt` at rate 2. Step the model by `dt`, stamp the poses with `t`.

In the viewer: F9 pauses and goes on, F10 makes one step, F7 / F8 change the rate.

A participant that ignores time control keeps moving at its own pace: the host holds nobody's poses back. For a test
bench this is the point to check first — everything that moves must take its time from the session.

## Run

```bash
python3 python/examples/23_time_control/time_control.py                # the ball; prints every change of the clock
python3 python/examples/23_time_control/time_control.py --rate 0.25    # from another terminal: quarter speed
python3 python/examples/23_time_control/time_control.py --pause
python3 python/examples/23_time_control/time_control.py --step 0.5
python3 python/examples/23_time_control/time_control.py --resume --rate 1
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
