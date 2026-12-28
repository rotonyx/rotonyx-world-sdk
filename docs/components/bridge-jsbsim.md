---
title: JSBSim in a real-terrain 3D world
description: "Fly a JSBSim aircraft in Rotonyx World: the flight dynamics run in the bridge, the world gives real terrain and a picture."
---
# JSBSim

The quickest way to fly in a world: JSBSim runs inside the bridge, so there is nothing else to build or start. A
four-seat light aeroplane appears over the spawn point and flies itself until you take over.

## Run it

```bash
pip install "rotonyx-world[jsbsim]"
rotonyx-world-server --place 50.45,30.52      # or just start the viewer
rotonyx-jsbsim
```

That's all. JSBSim starts 300 m above the world's spawn point at 95 knots, on a small autopilot that holds heading,
height and speed. It takes the world's ground under it as its own terrain, so you can land anywhere you see ground.

To start on the ground instead, standing still:

```bash
rotonyx-jsbsim --start ground
```

## Fly it

Keys work in the viewer while you look at the aircraft (++c++ switches to the pilot's seat with the OSD):

| Key | With the hold on (the air start) | With the hold off |
|---|---|---|
| ++h++ | hold off | hold on |
| ++a++ / ++d++ | bank into a turn; let go and it keeps the new heading | stick left / right |
| ++w++ / ++s++ | descend / climb; let go and it keeps the new height | stick forward / back |
| ++down++ / ++up++ | slower / faster (70…126 kt) | throttle |
| ++q++ / ++e++ | | rudder |
| ++g++ | flaps one notch more (after full: up) | the same |
| ++b++ | wheel brakes on / off | the same |
| ++r++ | start over | the same |

## Options

| Option | Default | What it does |
|---|---|---|
| `--aircraft NAME` | `c172p` | any aircraft from JSBSim's library; the drawn model and the hold's tuning stay those of a light aeroplane |
| `--start air\|ground` | `air` | in the air on the hold, or at rest on the ground |
| `--agl M` | 300 | height above the ground at an air start, m |
| `--speed KT` | 95 | speed at an air start, knots |
| `--heading DEG` | the spawn point's | which way it points at the start |
| `--listen PORT` | — | do not run JSBSim here: take its state from a JSBSim you run yourself (below) |

And the world's address, `--name`, `--seconds` like [every bridge](bridges.md#details).

## A JSBSim you run yourself

Already have your own JSBSim scripts or a program built on JSBSim? Let it send its state to the bridge:

```bash
rotonyx-jsbsim --listen 5550
```

Make an output file for JSBSim, `rotonyx_out.xml`:

```xml
<output name="127.0.0.1" type="FLIGHTGEAR" protocol="UDP" port="5550" rate="60"/>
```

and run your JSBSim with it, in real time:

```bash
JSBSim --script=scripts/c1723.xml --realtime --logdirectivefile=rotonyx_out.xml
```

The bridge draws what JSBSim sends ("native FDM" packets, version 24). Any program that sends this packet works the
same way. Your script or program flies the aircraft; the keys do nothing here. With `--listen` the options
`--origin`, `--ground` and `--delay` apply as described for [every bridge](bridges.md#details), and JSBSim keeps
its own flat ground.

## What the world gets

Position, attitude and velocity; propeller speed from the engine rpm; elevator, rudder, ailerons and flaps moving on
the model; the OSD on the pilot's camera with coordinates, height, airspeed, vertical speed, throttle, rpm, flaps,
fuel and the height above the world's ground. JSBSim has no battery or flight modes, so the OSD shows who flies
(`HOLD`, `MANUAL`, `EXTERNAL`) instead.

## Limits

- JSBSim inside the bridge feels the world's ground only, as a level surface at the height under the aircraft: not
  roofs, trees or other participants. With `--listen`, its ground is its own.
- The session's wind and weather are not passed to JSBSim.
- The wheels and their legs do not move on the model.
