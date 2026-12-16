# Moving things

<svg class="rtx-diagram" viewBox="0 0 960 250" role="img" aria-label="Three ways an entity moves: static, moved by its owner with pose frames, or moved by the server physics."><rect class="box" x="20" y="30" width="290" height="190" rx="6"/><text class="t" x="34" y="54">Static</text><text class="s" x="34" y="74">it stays where you put it:</text><text class="s" x="34" y="90">a building, a sign, a marker</text><text class="s" x="34" y="106"></text><text class="a" x="34" y="122">"physics": "static"</text><text class="s" x="34" y="138"></text><text class="s" x="34" y="154">you send: the description, once</text><rect class="box" x="335" y="30" width="290" height="190" rx="6"/><text class="t" x="349" y="54">Moved by its owner</text><text class="s" x="349" y="74">your model moves it — an aircraft,</text><text class="s" x="349" y="90">a walker, anything you program</text><text class="s" x="349" y="106"></text><text class="a" x="349" y="122">"physics": "owner"  (the default)</text><text class="s" x="349" y="138"></text><text class="s" x="349" y="154">you send: pose frames, 30–250 a second,</text><text class="s" x="349" y="170">each stamped with session time</text><rect class="core" x="650" y="30" width="290" height="190" rx="6"/><text class="t" x="664" y="54">Moved by the server</text><text class="s" x="664" y="74">gravity, the ground, buildings,</text><text class="s" x="664" y="90">other bodies; wheels for vehicles</text><text class="s" x="664" y="106"></text><text class="a" x="664" y="122">"physics": "server"</text><text class="s" x="664" y="138"></text><text class="s" x="664" y="154">you send: forces, impulses, or a</text><text class="s" x="664" y="170">vehicle's pedals and wheel</text></svg>

This chapter is about the middle one: your model computes where the entity is, and you tell the world.

## The loop

```python
import math

async for t in w.ticks(30):                       # 30 times a second, without drift
    n = 20 * math.cos(0.25 * t)
    e = 20 * math.sin(0.25 * t)
    [ground] = await w.height([(n, e)])
    yaw = 0.25 * t + math.pi / 2
    vel = (-5 * math.sin(0.25 * t), 5 * math.cos(0.25 * t), 0.0)
    w.set_pose(cart, (n, e, ground - 0.5), yaw, vel=vel)
    await w.send_poses()                          # every pose set since the last call, in one frame
```

- `set_pose(entity, pos, yaw=…, quat=…, joints=…, vel=…)` remembers a pose; `send_poses()` sends all remembered
  poses as one binary frame.
- Give `quat=[w, x, y, z]` for a full attitude (`yaw_quat(yaw, pitch, roll)` builds one); `yaw` alone keeps the
  entity level.
- `vel` (m/s NED) is optional; other participants' physics uses it when they collide with you.

## How often

Anything from a few to 250 frames a second (`w.limits["max_pose_rate_hz"]`). Thirty is enough for a vehicle, sixty
for an aircraft seen through its own camera. More frames do not make the picture smoother — time stamps do.

## Time stamps make it smooth

Every frame carries the **session time its poses are valid at**. A viewer draws a little in the past and
interpolates between frames by those times, so frames that arrive late or unevenly still move evenly — if their
times are right.

```python
await w.send_poses()            # inside ticks(): the moment that turn stands for; elsewhere: now
await w.send_poses(t)           # the session time you say: right when your model has its own time
```

`ticks(hz)` is made for a model stepped by a fixed `dt = 1 / hz`: each turn stands for exactly `k / hz` seconds,
and the poses you send in it carry that moment — even when the turn itself started a few milliseconds late. This
matters on Windows, where a sleeping program is woken only every 15.6 ms: stamped with "now", a model stepped by
a fixed `dt` would jerk back and forth along its path.

If your model produces a state for a moment of your own clock, turn that moment into session time:

```python
t_session = w.session_time(time.perf_counter())   # or of any earlier moment of that clock
```

The SDK finds the session clock with a few `ping` round trips when it connects; `await w.sync()` repeats it in a
long run.

## Follow the session clock

A session can be paused, stepped and run at another rate ([Weather and time](weather-time.md)). A model that should
obey steps by **session** time instead of its own:

```python
async for t, dt in w.run_clock(60):      # dt: session seconds since the last turn
    model.step(dt)                       # nothing while paused; the step's seconds after a step
    w.set_pose(entity, model.pos, quat=model.quat)
    await w.send_poses(t)
```

## Other participants' poses

`w.poses[entity_id]` holds the last pose received for every entity of the session (`pos`, `quat`, `vel`,
`joints`), and `w.entities[entity_id]` its description. The server sends you the poses of everyone but yourself.

Next: [Asking the world](world-queries.md).
