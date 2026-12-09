# Rotonyx World examples (Python)

Small scripts, each for one task, from the simplest to the more involved. Every folder has its own README:
what the example shows, how to run it, and which calls it uses.

| # | Example | Shows |
|---|---|---|
| 01 | [Hello, box](01_hello_box/README.md) | connect, ground height, one entity |
| 02 | [Shapes and templates](02_shapes/README.md) | primitives, templates, many entities in one message |
| 03 | [A glTF model at a chosen point](03_glb_model/README.md) | a glTF model at a point (metres or lat/lon), our own GLB written in Python |
| 04 | [Moving an object](04_move/README.md) | streaming poses |
| 05 | [Joints: a windmill](05_joints/README.md) | nodes, hinge and spin joints, session wind |
| 06 | [A car: on a path, and driven by you](06_car/README.md) | `car.py` drives itself, `drive.py` you drive: steering, wheels, ground, rays, crashes, HUD |
| 07 | [Mass and pushes](07_push/README.md) | mass, push messages, two scripts that interact |
| 08 | [An arcade aeroplane](08_plane/README.md) | keyboard input, arcade flight, artificial horizon |
| 09 | [A scripted circuit](09_plane_circuit/README.md) | a scripted aircraft with its own flight model |
| 10 | [Cameras and views](10_cameras/README.md) | cameras on nodes, lens effect, switching views (all effects: 18) |
| 11 | [Drawing on the screen](11_hud/README.md) | drawing on the screen |
| 12 | [A walking man](12_walker/README.md) | a walking figure: joints, stepping up, walls, jumping |
| 13 | [Session weather](13_weather/README.md) | reading and setting the session weather |
| 14 | [A convoy](14_convoy/README.md) | twenty vehicles from one script |
| 15 | [A quarter of your own buildings](15_quarter/README.md) | solid, persistent buildings |
| 16 | [A drone on a path](16_drone_path/README.md) | a drone flying a formula |
| 17 | [A drone's video link](17_video_link/README.md) | camera noise: the `interference` effect, its level set by the owner |
| 18 | [Camera effects](18_camera_effects/README.md) | every camera effect side by side: lens, analog / digital noise, declared vs live level, a stack |

## Before you start

- Python 3.10+ and the `websockets` package (`pip install websockets`).
- A world: start the viewer (it hosts one on `ws://127.0.0.1:9110`), or `rotonyx-world-server` without a window
  (then the ground is flat and there are no buildings or trees). The scripts take another world's address as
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
