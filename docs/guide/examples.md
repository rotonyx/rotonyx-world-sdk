# Examples

Twenty-three scripts in the repository, each for one task and each with its own README: what it shows, how to run
it, which calls it uses. They run from a checkout, with the package installed or without:

```bash
git clone https://github.com/rotonyx/rotonyx-world-sdk
python rotonyx-world-sdk/python/examples/01_hello_box/hello_box.py
```

**Physics** says who moves the thing: *built-in* — the server; *own* — the script, by streaming poses; *static* —
nobody.

| # | Example | Shows | Physics |
|---|---|---|---|
| 01 | [Hello, box](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/01_hello_box) | connect, ground height, one entity | static |
| 02 | [Shapes and templates](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/02_shapes) | primitives, templates, many entities in one message | static |
| 03 | [A glTF model at a chosen point](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/03_glb_model) | a glTF model at a point (metres or lat/lon), our own GLB written in Python | static |
| 04 | [Falling crates](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/04_falling_crates) | the server moves your crates: gravity, stacks, the world | built-in |
| 05 | [Moving an object](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/05_move) | streaming poses | own |
| 06 | [Joints: a windmill](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/06_joints) | nodes, hinge and spin joints, session wind | own |
| 07 | [Mass and pushes](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/07_push) | server crates, a bulldozer that moves itself, contact messages | crates built-in, bulldozer own |
| 08 | [A car on the built-in physics](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/08_car_builtin) | `drive`: pedals and wheel only, the server does the car; auto and manual | built-in vehicle |
| 09 | [A car with its own physics](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/09_car) | the same car in Python: bicycle model, rays, ground under the wheels, crashes, HUD | own |
| 10 | [Cameras and views](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/10_cameras) | cameras on nodes, lens effect, switching views (all effects: 20) | — |
| 11 | [Drawing on the screen](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/11_hud) | drawing on the screen | — |
| 12 | [A walking man](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/12_walker) | a walking figure: joints, stepping up, walls, jumping | own |
| 13 | [An arcade aeroplane](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/13_plane) | keyboard input, arcade flight, artificial horizon | own |
| 14 | [A scripted circuit](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/14_plane_circuit) | a scripted aircraft with its own flight model | own |
| 15 | [Session weather](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/15_weather) | reading and setting the session weather | — |
| 16 | [A convoy](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/16_convoy) | twenty vehicles from one script | own |
| 17 | [A quarter of your own buildings](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/17_quarter) | solid, persistent buildings | static |
| 18 | [A drone on a path](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/18_drone_path) | a drone flying a formula | own |
| 19 | [A drone's video link](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/19_video_link) | camera noise: the `interference` effect, its level set by the owner | — |
| 20 | [Camera effects](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/20_camera_effects) | every camera effect side by side: lens, analog / digital noise, declared vs live level, a stack | — |
| 21 | [A monster truck](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/21_monster_truck) | suspension seen at work: the server moves each wheel's slider, steering hinge and spin; logs and old cars to drive over | built-in vehicle |
| 22 | [An instrument panel](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/22_canvas) | the 2D canvas: groups, dials, a turning rose, a picture | — |
| 23 | [Time control](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/23_time_control) | pause, step and rate of the session clock; a model that follows it | — |

![A car with its own physics following the ground](../img/shot-car.jpg)

## By what you want to do

| I want to… | Look at |
|---|---|
| put static things into the world | 01, 02, 03, 17 |
| move a thing with my own model | 05, 13, 14, 18 |
| let the server move it | 04, 07, 08, 21 |
| follow the ground, stop at walls | 09, 12 |
| build something with moving parts | 06, 12, 21 |
| add cameras and switch views | 10, 20 |
| be driven from the viewer's keyboard | 08, 09, 13 |
| draw an OSD or a panel | 11, 22 |
| simulate a radio link's picture | 19, 20 |
| drive many entities from one script | 16 |
| control the weather or the clock | 15, 23 |

## Outside simulators

PX4, ArduPilot and JSBSim as participants: [Bridges](../components/bridges.md).
