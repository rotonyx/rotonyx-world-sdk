---
title: PX4 SIH in a real-terrain 3D world
description: "Show a PX4 SIH simulation in Rotonyx World: real terrain, buildings and trees around it, an FPV camera and an on-screen display."
---
# PX4 SIH

PX4 can simulate the aircraft inside the firmware itself (SIH, "simulation in hardware"): no Gazebo, no other
simulator. The bridge shows that aircraft in a Rotonyx world.

## Run it

You need a PX4 source tree that builds for simulation ([PX4's own guide](https://docs.px4.io/main/en/dev_setup/building_px4.html)).

```bash
pip install "rotonyx-world[mavlink]"
```

**1. A world.** Start the viewer, or a server without a window:

```bash
rotonyx-world-server --place 50.45,30.52
```

**2. The bridge.** It prints the exact line to start PX4 on the world's spawn point:

```bash
rotonyx-px4-sih
```

```text
world: origin 50.500000, 30.500000, 97.9 m; to start the simulator at its spawn point:
    PX4_HOME_LAT=50.4500000 PX4_HOME_LON=30.5200000 PX4_HOME_ALT=120.0 make px4_sitl_sih sihsim_quadx
waiting for MAVLink on udpin:0.0.0.0:14540 ...
```

**3. PX4**, in its source tree, with that line. When it is up, the bridge says what it found and the aircraft appears:

```text
px4, quad; pose from the truth (HIL_STATE_QUATERNION)
entity 7 - C in the viewer switches to its FPV camera (the OSD is there); Ctrl+C ends
```

**4. Fly.** In the PX4 shell:

```text
commander takeoff
commander land
```

or from your ground station as usual (it stays on UDP 14550). In the viewer press ++c++ for the FPV camera.

!!! tip "PX4 1.16 and older"
    They have no `px4_sitl_sih` target: use `make px4_sitl sihsim_quadx` with the same `PX4_HOME_*` variables.
    Releases before 1.16 take only latitude and longitude from them; set the altitude in the PX4 shell with
    `param set SIH_LOC_H0 120` and restart PX4. Skip all of it and PX4 starts at its default place: the bridge then
    carries the flight over to the world's spawn point by itself.

## Other airframes

Start PX4 with `sihsim_airplane`, `sihsim_standard_vtol`, `sihsim_xvert` or `sihsim_hex` instead of `sihsim_quadx`.
The bridge picks the drawn model from the vehicle type PX4 reports: quadcopter, hexacopter, aeroplane or VTOL. The
tailsitter is drawn as an aeroplane. `--model` overrides the choice.

## Options

| Option | Default | What it does |
|---|---|---|
| `--connect ADDR` | `udpin:0.0.0.0:14540` | where to listen for PX4; a second PX4 instance (`-i 1`) sends to 14541, and so on |
| `--model auto\|quad\|hexa\|plane\|vtol` | `auto` | the drawn model; `auto` by PX4's vehicle type |
| `--rotor-rad-s R` | 700 | how fast a rotor turns on the model at full motor output, rad/s |

And the [options every bridge has](bridges.md#details): the world's address, `--origin`, `--ground`,
`--delay`, `--name`, `--seconds`.

## What it reads

PX4 sends its MAVLink stream for companion computers to UDP 14540; the bridge listens there, answers as a ground
station and asks for the messages it needs (`MAV_CMD_SET_MESSAGE_INTERVAL`). It sends PX4 no commands besides that.

| Message | For |
|---|---|
| `HIL_STATE_QUATERNION`, 50 Hz | the pose: the simulation's true position, attitude and velocity, with PX4's time stamp |
| `HIL_ACTUATOR_CONTROLS` | how fast each rotor turns on the model |
| `HEARTBEAT`, `SYS_STATUS`, `BATTERY_STATUS`, `GPS_RAW_INT`, `GLOBAL_POSITION_INT`, `VFR_HUD`, `HOME_POSITION` | the OSD: mode, armed, battery, GPS, height, speed, home |

The OSD shows PX4's own figures (its estimated height, its GPS, its battery), like an OSD chip on a real aircraft;
the pose you see is the simulation truth. If PX4 does not send the truth message, the bridge moves the aircraft by
PX4's own estimate and says so.

## Limits

- PX4's ground is flat at its start altitude; see [the ground](bridges.md#good-to-know).
- Nothing goes back to PX4: no collisions with the world, no session wind or weather.
- Control surfaces of the aeroplanes do not move on the model; rotor speed is the motor command, not a simulated
  motor speed.
- PX4 must run in real time (the default).

Tested live with PX4 1.16.0, `sihsim_quadx`: 49 poses a second from the truth message, takeoff and landing on the
world's spawn point. The other airframes are covered by the bridge's tests with a synthetic stream.
