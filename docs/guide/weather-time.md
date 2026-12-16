# Weather and time

Two things every participant of a session shares.

## Weather

```python
wx = w.session["weather"]
# {"qnh_hpa": 1013.25, "temperature_c": 15.0, "wind_mps": 0.0, "wind_from_deg": 0.0, "turbulence": 0.0}

await w.set_weather(wind_mps=8, wind_from_deg=270)      # 8 m/s from the west; only what you name changes
w.on("weather", lambda m: model.set_wind(m["weather"]))   # every change, from anyone
```

`wind_mps` is the mean wind 10 m above the ground; `turbulence` a level each physics participant makes its own
gusts from. Values out of range are refused with `WorldError`.

## Time control

The session clock can run at another rate, stand still, and be stepped.

```python
await w.set_time(rate=0.25)        # quarter speed (0.05 … 20)
await w.pause()
await w.step(0.5)                  # half a second on, still paused (up to 10 s a step)
await w.resume(rate=1.0)

w.time_rate, w.paused, w.session_time()        # how the clock runs now
w.on("time", lambda m: print("clock changed", m))
```

In the viewer: ++f9++ pause / go on, ++f10++ one step, ++f7++ slower, ++f8++ faster.

![A paused session: the ball hangs in the air](../img/shot-paused.jpg)

### What obeys

| | |
|---|---|
| Session time, and the stamps on every pose frame | always |
| Bodies the server moves | always |
| The viewer's picture of them | always |
| **Your model** | when it steps by session time — `run_clock` |
| The bridges and outside simulators | not yet |

### A model that obeys

```python
z, vz = ground - 4.0, 0.0
async for t, dt in w.run_clock(60):        # (session time, seconds of it since the last turn)
    vz += 9.81 * dt
    z += vz * dt
    if z > ground - 0.5:
        z, vz = ground - 0.5, -abs(vz) * 0.9
    w.set_pose(ball, (n, e, z))
    await w.send_poses(t)
```

While the session is paused the loop yields nothing; after `step(0.5)` it yields half a second in pieces of at
most 0.1 s; at rate 2 every `dt` is twice as long. The server holds nobody's poses back: a participant that keeps
its own pace keeps moving, so for a test bench this is the first thing to get right.

### For tests

```python
await w.pause()
for _ in range(600):               # ten simulated seconds, as fast as the machine goes
    await w.step(1 / 60)
    check(w.poses[crate])
```

Next: [Examples](examples.md).
