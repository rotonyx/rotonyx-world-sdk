---
title: ArduPilot SITL in a real-terrain 3D world
description: "Show an ArduPilot SITL aircraft in Rotonyx World: real terrain, buildings and trees around it, an FPV camera and an on-screen display."
---
# ArduPilot SITL

ArduPilot's SITL build flies the aircraft with physics built into the same program (`--model quad`, `plane`, …).
The bridge shows that aircraft in a Rotonyx world, and can even fly it for you.

For a multicopter you can also replace ArduPilot's built-in physics: [Rotonyx Physics](https://rotonyx.com/physics)
is a multirotor flight dynamics model that works with ArduPilot SITL as its external physics and flies in the same
world.

## Run it

You need ArduPilot built for SITL ([ArduPilot's own guide](https://ardupilot.org/dev/docs/building-the-code.html):
`./waf configure --board sitl && ./waf copter` gives `build/sitl/bin/arducopter`).

```bash
pip install "rotonyx-world[mavlink]"
```

**1. A world.** Start the viewer, or a server without a window:

```bash
rotonyx-world-server --place 50.45,30.52
```

**2. The bridge.** `--demo` makes it fly the copter by itself: arm, take off to 15 m, a 60 m square, for ever.

```bash
rotonyx-ardupilot-sitl --demo
```

```text
world: origin 50.500000, 30.500000, 97.9 m; to start the simulator at its spawn point:
    arducopter --model quad --defaults copter.parm --home 50.4500000,30.5200000,120.0,0
waiting for MAVLink on tcp:127.0.0.1:5760 ...
```

**3. ArduPilot** with that line. `copter.parm` is in the ArduPilot tree, `Tools/autotest/default_params/`:

```bash
cd ardupilot
build/sitl/bin/arducopter --model quad --defaults Tools/autotest/default_params/copter.parm \
    --home 50.4500000,30.5200000,120.0,0
```

The aircraft appears, waits for its GPS fix, arms and takes off. In the viewer press ++c++ for the FPV camera.

Without `--demo`, fly it as you always do: MAVProxy or a ground station on TCP 5762.

!!! tip "Started with sim_vehicle.py?"
    `sim_vehicle.py` puts MAVProxy on port 5760 and sends the stream on UDP. Ask MAVProxy for one more output and
    give it to the bridge:

    ```bash
    sim_vehicle.py -v ArduCopter --out udp:127.0.0.1:14560
    rotonyx-ardupilot-sitl --connect udpin:0.0.0.0:14560
    ```

## Other vehicles

`arduplane --model plane --defaults plane.parm`, `arducopter --model hexa`, `arduplane --model quadplane`. The bridge
picks the drawn model from the vehicle type ArduPilot reports: quadcopter, hexacopter, aeroplane or VTOL. `--model`
overrides the choice. `--demo` flies multicopters only.

## Options

| Option | Default | What it does |
|---|---|---|
| `--connect ADDR` | `tcp:127.0.0.1:5760` | where ArduPilot is; `tcp:127.0.0.1:5762` if something else holds 5760; a second instance (`-I 1`) is on 5770 |
| `--demo` | off | fly it: arm in GUIDED, take off, a square, for ever |
| `--demo-height M` | 15 | height of the demo flight, m |
| `--demo-side M` | 60 | side of the demo square, m |
| `--model auto\|quad\|hexa\|plane\|vtol` | `auto` | the drawn model; `auto` by ArduPilot's vehicle type |
| `--rotor-rad-s R` | 700 | how fast a rotor turns on the model at full output, rad/s |

And the [options every bridge has](bridges.md#details): the world's address, `--origin`, `--ground`,
`--delay`, `--name`, `--seconds`.

## What it reads

A SITL ArduPilot waits for a connection on TCP 5760 (its first serial port) before it starts; the bridge is that
connection. It answers as a ground station and asks for the messages it needs (`MAV_CMD_SET_MESSAGE_INTERVAL`).
Without `--demo` it sends ArduPilot no other commands.

| Message | For |
|---|---|
| `SIM_STATE`, 50 Hz | the pose: the simulation's true position, attitude and velocity |
| `SERVO_OUTPUT_RAW` | how fast each rotor turns on the model (1000…2000 µs as 0…1) |
| `HEARTBEAT`, `SYS_STATUS`, `BATTERY_STATUS`, `GPS_RAW_INT`, `GLOBAL_POSITION_INT`, `VFR_HUD`, `HOME_POSITION` | the OSD: mode, armed, battery, GPS, height, speed, home |

The OSD shows ArduPilot's own figures, like an OSD chip on a real aircraft; the pose you see is the simulation truth.
If `SIM_STATE` does not come (an old release), the bridge moves the aircraft by ArduPilot's own estimate and says so.

## Limits

- ArduPilot's built-in physics has flat ground at the home altitude; see [the ground](bridges.md#good-to-know).
- Nothing goes back to ArduPilot: no collisions with the world, no session wind or weather.
- Control surfaces of the aeroplanes do not move on the model; rotor speed is the output command.
- Run it in real time: `--speedup` other than 1 makes the picture wrong.

Tested live with ArduCopter 4.7 (`--model quad`, the demo flight) in a flat world and on real terrain. Plane,
hexacopter and quadplane are covered by the bridge's tests with a synthetic stream.
