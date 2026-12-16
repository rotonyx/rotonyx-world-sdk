# Bridges

A bridge lets a simulator that already has its own physics take part in a world. The simulator flies the aircraft;
the bridge listens to what it reports and tells the world where the aircraft is. Nothing is sent back into the
simulator's physics.

| Bridge | Simulator | How it listens | Command |
|---|---|---|---|
| PX4 SIH | PX4 with the simulation inside the firmware | MAVLink, UDP 14540 | `rotonyx-px4-sih` |
| ArduPilot SITL | ArduPilot SITL with its built-in physics | MAVLink, TCP 5760 | `rotonyx-ardupilot-sitl` |
| JSBSim | JSBSim inside the bridge, or one you run yourself | in-process, or native FDM packets on UDP | `rotonyx-jsbsim` |

```bash
pip install "rotonyx-world[all]"      # the SDK, the bridges, pymavlink and jsbsim
rotonyx-ardupilot-sitl                # with a viewer running and the simulator started
```

![An aircraft flown by an outside simulator, seen through its FPV camera with the bridge's OSD](../img/shot-fpv.jpg)

## What you get

- The aircraft as an entity: a quadcopter, hexacopter, aeroplane or VTOL model with turning rotors.
- An FPV camera with an OSD the bridge draws itself: mode, battery, height, speed, home, horizon.
- The aircraft placed in the world: at its true coordinates when the simulator starts at the world's place,
  otherwise carried over to the world's spawn point.

## What to know before you rely on it

- **The simulator does not feel the world.** Firmware simulators have flat ground at their start altitude. The
  aircraft stands on the world's ground where it starts; far from there it may float above or sink into the real
  terrain, and it flies through buildings. JSBSim inside the bridge is the exception for terrain: it rolls on the
  world's ground everywhere.
- **The model is generic.** It does not follow the size or shape of the simulated airframe.
- **Time control is not followed yet.** A paused session does not pause the outside simulator.

Each bridge is one small Python program you can read, change and copy; the shared part is described in the
repository: [python/bridges](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/bridges).

!!! note "Trademarks"
    PX4, ArduPilot and JSBSim are projects of their own; Rotonyx World supports integration with them and is not
    affiliated with them. The bridges talk to them over their network ports and use `pymavlink` (LGPL-3.0) and
    `jsbsim` (LGPL-2.1-or-later) as installed packages.
