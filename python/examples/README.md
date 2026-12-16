# Rotonyx World examples (Python)

Small scripts, each for one task, from the simplest to the more involved. Every folder has its own README:
what the example shows, how to run it, and which calls it uses.

| # | Example | Shows | Physics |
|---|---|---|---|
| 01 | [Hello, box](01_hello_box/README.md) | connect, ground height, one entity | static |
| 02 | [Shapes and templates](02_shapes/README.md) | primitives, templates, many entities in one message | static |
| 03 | [A glTF model at a chosen point](03_glb_model/README.md) | a glTF model at a point (metres or lat/lon), our own GLB written in Python | static |
| 04 | [Falling crates](04_falling_crates/README.md) | the server moves your crates: gravity, stacks, the world | built-in |
| 05 | [Moving an object](05_move/README.md) | streaming poses | own |
| 06 | [Joints: a windmill](06_joints/README.md) | nodes, hinge and spin joints, session wind | own |
| 07 | [Mass and pushes](07_push/README.md) | server crates, a bulldozer that moves itself, contact messages | crates built-in, bulldozer own |
| 08 | [A car on the built-in physics](08_car_builtin/README.md) | `drive`: pedals and wheel only, the server does the car; auto and manual | built-in vehicle |
| 09 | [A car with its own physics](09_car/README.md) | the same car in Python: bicycle model, rays, ground under the wheels, crashes, HUD | own |
| 10 | [Cameras and views](10_cameras/README.md) | cameras on nodes, lens effect, switching views (all effects: 20) | — |
| 11 | [Drawing on the screen](11_hud/README.md) | drawing on the screen | — |
| 12 | [A walking man](12_walker/README.md) | a walking figure: joints, stepping up, walls, jumping | own |
| 13 | [An arcade aeroplane](13_plane/README.md) | keyboard input, arcade flight, artificial horizon | own |
| 14 | [A scripted circuit](14_plane_circuit/README.md) | a scripted aircraft with its own flight model | own |
| 15 | [Session weather](15_weather/README.md) | reading and setting the session weather | — |
| 16 | [A convoy](16_convoy/README.md) | twenty vehicles from one script | own |
| 17 | [A quarter of your own buildings](17_quarter/README.md) | solid, persistent buildings | static |
| 18 | [A drone on a path](18_drone_path/README.md) | a drone flying a formula | own |
| 19 | [A drone's video link](19_video_link/README.md) | camera noise: the `interference` effect, its level set by the owner | — |
| 20 | [Camera effects](20_camera_effects/README.md) | every camera effect side by side: lens, analog / digital noise, declared vs live level, a stack | — |
| 21 | [A monster truck](21_monster_truck/README.md) | suspension seen at work: the server moves each wheel's slider, steering hinge and spin; logs and old cars to drive over | built-in vehicle |
| 22 | [An instrument panel](22_canvas/README.md) | the 2D canvas: groups, dials, a turning rose, a picture | — |
| 23 | [Time control](23_time_control/README.md) | pause, step and rate of the session clock; a model that follows it | — |

Outside simulators in the world — a flight stack or flight model with its own physics, shown through a bridge:

| Bridge | Shows | Physics |
|---|---|---|
| [PX4 SIH](../bridges/px4_sih/README.md) | PX4 flying its simulation inside the firmware: MAVLink truth -> an entity, rotors, an FPV OSD | the firmware's |
| [ArduPilot SITL](../bridges/ardupilot_sitl/README.md) | ArduPilot SITL with its built-in physics, the same way; a demo flight without a ground station | the firmware's |
| [JSBSim](../bridges/jsbsim_fdm/README.md) | a light aeroplane on JSBSim, flown from the viewer's keys, rolling on the world's ground; or a JSBSim you run yourself | JSBSim's |

What they share (placing the simulator in the world, the ground, smoothing, the OSD): [bridges/README.md](../bridges/README.md).

**Physics**: *built-in* — the server moves the entity (gravity, the ground, the world, other bodies, pushes); you
spawn it with `"physics": "server"` and send at most forces or a vehicle's controls. *Own* — your script moves it by
streaming poses: anything that moves the way you program it (a plane, a walking man). *Static* — it stays put. A car
can be either (08 and 09); flying machines are always your own physics.

## Before you start

- Python 3.10+ and the `websockets` package (`pip install websockets`).
- A world: start the viewer (it hosts one on `ws://127.0.0.1:9110`), or `rotonyx-world-server` without a window
  (`--place LAT,LON` for the real world; without it the ground is flat and there are no buildings or trees). The scripts take another world's address as
  an argument (`ws://host:9110/`) or from `ROTONYX_WORLD`.
- The scripts import the SDK from this repository (`python/rotonyx_world`); nothing to install.

## Coordinates

Metres **north, east, down** (NED) from the session origin; heights are negative upwards. An entity's own axes are
**forward, right, down** (FRD). Angles in radians, unless a name says `_deg`. Yaw 0 looks north, positive turns
east (clockwise seen from above).

## What the world tells a script

| Call | Answer |
|---|---|
| `height(points)` | ground under each point |
| `height(points, objects=True)` | the top of whatever is there: ground, roof, a box; and what it is |
| `raycast(a, b)` / `raycasts([...])` | the first thing on a segment: where, its normal, kind (`ground`, `building`, `house`, `tree`, `prop`, `structure`, `pylon`, `entity`), entity id and mass |

The world answers with its real terrain, buildings, houses, trees (trees as trunks, bushes whole), street props
(fences, lamps, parked cars), structures (bridges, chimneys, towers) and pylons — the viewer's world, or a server
without a window started with `--place LAT,LON`; a server without a place answers with flat ground. Participants'
entities with a `solid` are seen too. The protocol: `docs/protocol.md`.
