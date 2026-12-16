# Bridges: outside simulators in a Rotonyx world

A bridge lets a simulator that has its own physics take part in a world. The simulator flies the aircraft; the
bridge listens to what it reports and tells the world where the aircraft is (an entity moved by its owner's poses,
like examples 13 and 14). Nothing is sent back into the simulator's physics. Each bridge is one small program you
can read, change and copy.

| Bridge | Simulator | How it listens | Needs |
|---|---|---|---|
| [PX4 SIH](px4_sih/README.md) | PX4 with the simulation inside the firmware (`sihsim_quadx`, `sihsim_airplane`, …) | MAVLink, UDP 14540 | `pymavlink` |
| [ArduPilot SITL](ardupilot_sitl/README.md) | ArduPilot SITL with its built-in physics (`--model quad`, `plane`, …) | MAVLink, TCP 5760 | `pymavlink` |
| [JSBSim](jsbsim_fdm/README.md) | JSBSim: inside the bridge, or one you run yourself | in-process, or native FDM packets on UDP | `jsbsim` (in-process only) |

The two MAVLink bridges share `mavlink_bridge.py`; all three share `bridge_common.py` (placement, smoothing, models,
OSD). `python/tests/bridges_test.py` tests all of it without any simulator.

```bash
pip install "rotonyx-world[all]"            # the SDK, the bridges as commands, pymavlink and jsbsim
rotonyx-px4-sih                             # or rotonyx-ardupilot-sitl, rotonyx-jsbsim; --help explains each

pip install websockets pymavlink jsbsim     # or from a checkout: only what the bridge you run uses
python3 px4_sih/px4_sih.py
```

Licences of what you install: `pymavlink` is LGPL-3.0, `jsbsim` is LGPL-2.1-or-later (its aircraft data comes with
it). The bridges only import them; nothing of theirs is copied here. The firmware (PX4: BSD-3-Clause; ArduPilot:
GPL-3.0) is a separate program, talked to over its network port.

You need a running world: the viewer (it hosts one on `ws://127.0.0.1:9110`) or `rotonyx-world-server --place
LAT,LON` without a window. Every bridge takes another world's address as an argument or from `ROTONYX_WORLD`.

## What every bridge does

**Where the aircraft is.** The world has an origin on Earth (`session.origin` in its welcome) and a spawn point.
The simulator has its own start location.

- Start the simulator at the world's place and the aircraft appears at its true coordinates (`--origin geo`). Each
  bridge prints, when it starts, the exact command that puts the simulator on the world's spawn point.
- Leave the simulator wherever it starts by default and the bridge carries the flight over: the simulator's first
  position becomes the world's spawn point (`--origin start`).
- The default, `--origin auto`, picks the first when the simulator is within 30 km of the world's origin.

Positions use the same flat-earth formula as the SDK's `World.to_ned`, so a bridge and a script agree on where a
coordinate is; it is an approximation, fine within a few kilometres of the origin.

**The ground.** This is where a simulator and the world disagree, and the bridge cannot hide it:

- The firmware simulators (PX4 SIH, ArduPilot's built-in physics) and a JSBSim you run yourself have **flat ground
  at their start altitude, everywhere**. The world has real terrain, buildings and trees. By default (`--ground
  snap`) the bridge shifts the aircraft vertically so that the simulator's ground level sits on the world's ground
  at the start point: it stands on what you see there. Fly away and land, and it will float above or sink into the
  world's ground by the difference in terrain height between the two points. `--ground msl` keeps altitudes above
  sea level untouched instead.
- The OSD shows `AGL … m world`: the height above the world's ground under the aircraft, asked from the world twice
  a second. Compare it with the simulator's own height to see the gap.
- The simulator does not feel the world: the aircraft flies through buildings, trees and other participants.
- JSBSim inside the bridge is the exception for terrain: it takes the world's ground height under the aircraft as
  its own terrain, so its wheels roll on the world's ground everywhere (the ground only: not roofs or trees).

**A smooth picture.** Every pose frame carries the session time it is valid at, and viewers draw between frames
by those times. So a bridge does not resample anything: each sample goes to the world as it comes, stamped with its
own time on the session clock (the SDK finds that clock with `ping` when it connects; `World.session_time`). Sample
times come from the simulator's own stamps where the messages carry them, mapped to this computer's clock by the
least-delayed messages; where they do not (ArduPilot's `SIM_STATE`, native FDM packets), the arrival times are
evened out by a slow phase-locked loop. MAVLink positions come in steps of 11 mm; the reported velocity fills in
between them. Measured against a live ArduPilot SITL: time stamps 20.0 ± 0.2 ms apart, speed between frames within
0.5 % of the reported one. All of this assumes the simulator runs in real time.

When the pose is the firmware's own estimate (position and attitude in different messages at different rates), or
with `--delay S`, the bridge interpolates by itself, S seconds behind the stream, and sends 60 poses a second.

**The model.** Built from the SDK's primitive parts: a quadcopter, a hexacopter, a small aeroplane, a VTOL
aeroplane (MAVLink bridges, chosen by the vehicle type in the firmware's heartbeat or `--model`), a four-seat
high-wing aeroplane with moving elevator, rudder, ailerons and flaps (JSBSim). Rotors and propellers are `spin`
joints driven by the simulator's actuator outputs or engine speed. The model does not follow the real size or shape
of the simulated airframe.

**The OSD.** Every model has a camera called `fpv` (C in the viewer switches to it). Looking through it you get a
pilot's OSD; the third-person view stays clean. **The bridge draws it itself**: the world has no OSD, only a 2D
canvas every participant may draw on ([docs/canvas.md](../../docs/canvas.md)). `python/rotonyx_osd` is the drawing —
text, lines and groups, about 200 lines — and `bridge_common.show_osd` sends it ten times a second for that camera
only. Change it freely: it is your OSD. It shows the flight mode and armed state, battery voltage (pack and per
cell), current and used capacity, height above the start, climb arrow, ground speed, flight timer, satellites and
coordinates, distance and direction home, a compass strip and an artificial horizon from the aircraft's attitude —
and a column of the bridge's own rows on the left: throttle, airspeed, vertical speed, GPS fix type and HDOP, engine
speed, flaps, fuel, `AGL … m world`, where the pose comes from. What a simulator does not have is not drawn (JSBSim
has no battery line).

The MAVLink bridges show the firmware's own figures (its estimated height and speed, its GPS, its battery), like an
OSD chip on the aircraft would; the pose that is drawn is the simulation truth.

## Test

```bash
python3 python/tests/bridges_test.py     # needs rotonyx-world-server ($ROTONYX_WORLD_SERVER); --no-host: parsing only
```

Synthetic PX4-style and ArduPilot-style MAVLink streams (encoded and decoded by `pymavlink`), native FDM packets and,
when the `jsbsim` package is installed, JSBSim itself; a viewer made with the SDK checks what arrives in the world.
