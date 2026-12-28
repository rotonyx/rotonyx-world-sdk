---
title: Bridges for PX4, ArduPilot SITL and JSBSim
description: "Bridges put a PX4, ArduPilot SITL or JSBSim simulation into Rotonyx World: real terrain, houses, trees, an FPV camera with an OSD."
---
# Bridges

Already fly PX4, ArduPilot or JSBSim in simulation? A bridge puts that aircraft into a Rotonyx world: real terrain,
houses, trees, roads around it, an FPV camera with an OSD. Your simulator keeps flying exactly as before; the bridge
only shows where it is.

**One install, three terminals, about a minute.** You need [Rotonyx World](https://world.rotonyx.com) (the viewer
and `rotonyx-world-server` come in its download) and the bridges:

```bash
pip install "rotonyx-world[all]"
```

=== "PX4 SIH"

    ```bash
    # 1. a world (or just start the viewer)
    rotonyx-world-server --place 50.45,30.52
    # 2. the bridge: it prints the line for step 3
    rotonyx-px4-sih
    # 3. PX4, in its source tree, with that line
    make px4_sitl_sih sihsim_quadx
    ```

    Then `commander takeoff` in the PX4 shell. [More about PX4 SIH](bridge-px4-sih.md)

=== "ArduPilot SITL"

    ```bash
    # 1. a world (or just start the viewer)
    rotonyx-world-server --place 50.45,30.52
    # 2. the bridge; --demo takes off and flies a square
    rotonyx-ardupilot-sitl --demo
    # 3. the line the bridge printed
    arducopter --model quad --defaults copter.parm --home …
    ```

    [More about ArduPilot SITL](bridge-ardupilot-sitl.md)

=== "JSBSim"

    ```bash
    # 1. a world (or just start the viewer)
    rotonyx-world-server --place 50.45,30.52
    # 2. that's it: JSBSim runs inside the bridge
    rotonyx-jsbsim
    ```

    A light aeroplane is already flying over the spawn point; fly it with W A S D from the viewer.
    [More about JSBSim](bridge-jsbsim.md)

Open the viewer, press ++c++ until you look through the aircraft's FPV camera:

![An aircraft flown by an outside simulator, seen through its FPV camera with the bridge's OSD](../img/shot-fpv.jpg)

## How it works

```text
  your simulator  ──▶  bridge  ──▶  world  ──▶  viewer(s)
  flies the aircraft   reads the pose,     shows it to everybody
                       draws the OSD
```

- **Nothing to set up.** The bridge finds the world on this computer, tells you how to start the simulator right on
  the world's spawn point, and picks the model (quadcopter, hexacopter, aeroplane, VTOL) from what the simulator
  says it is.
- **Your simulator is not changed.** No plugins, no patches: the bridge listens to what PX4 or ArduPilot already
  send to any ground station, or what JSBSim already outputs. Your ground station keeps working alongside.
- **Everyone sees it.** Other viewers and participants in the same world see your aircraft, and you see theirs.
- **Read it, change it.** Each bridge is one short Python file:
  [python/bridges](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/bridges). The OSD is yours to
  redraw.

## Good to know

- The simulator keeps its own flat ground. The aircraft starts standing on the world's ground; fly far over hills
  and it may float or sink a little. (JSBSim inside the bridge follows the world's ground everywhere.)
- The simulator does not feel buildings, trees or the session's weather: it flies through them.
- The aircraft model is generic, not the exact shape of your airframe.

## Details

??? info "Ports: who listens where"

    Everything runs on one computer with the defaults; you change nothing.

    | Connection | Who opens the port | Default | Change with |
    |---|---|---|---|
    | bridge → world | the world (viewer or server) | TCP 9110 | world address as the first argument, or `ROTONYX_WORLD` |
    | PX4 → bridge | the bridge listens | UDP 14540 | `--connect udpin:0.0.0.0:PORT` |
    | bridge → ArduPilot | ArduPilot listens | TCP 5760 | `--connect tcp:127.0.0.1:PORT` |
    | JSBSim you run → bridge | the bridge listens (only with `--listen`) | UDP port you give | `--listen PORT` |

    Your ground station keeps its usual port: PX4 UDP 14550, ArduPilot TCP 5762.

    The world on another computer: start the server there with `--listen 0.0.0.0` and give its address to the
    bridge, `rotonyx-ardupilot-sitl ws://192.168.1.20:9110/`. Keep the bridge next to the simulator.

??? info "Options every bridge has"

    | Option | Default | What it does |
    |---|---|---|
    | `URL` (first argument) | `$ROTONYX_WORLD`, else `ws://127.0.0.1:9110/` | the world to join |
    | `--origin auto\|geo\|start` | `auto` | `geo`: the simulator's coordinates as they are; `start`: its first position becomes the world's spawn point, wherever it is on Earth; `auto`: `geo` within 30 km of the world's origin, else `start` |
    | `--ground snap\|msl` | `snap` | `snap`: the simulator's ground level is put on the world's ground at the start point; `msl`: altitudes above sea level as they are |
    | `--delay S` | 0 | 0: every sample goes to the world with its own time and viewers draw between them; S > 0: the bridge smooths S seconds behind and sends 60 poses a second |
    | `--name NAME` | the bridge's name | the aircraft's name in the world |
    | `--seconds S` | 0 | stop after S seconds (0: until ++ctrl+c++) |

    Each bridge's page lists its own options too; `--help` on any command prints them all.

??? info "Something does not show up"

    | What you see | What to do |
    |---|---|
    | `the world is gone … is the viewer or the world host running?` | start the viewer or `rotonyx-world-server` first |
    | `waiting for MAVLink on …` and `received: nothing` | the simulator is not running, or sends elsewhere: PX4 on 14540? ArduPilot's 5760 free? |
    | `no position yet (received: HEARTBEAT, …)` | the firmware is still starting or waits for its GPS fix: give it some seconds |
    | `pose from the estimate` | the firmware does not send its simulation truth (an older release): the aircraft moves by the firmware's own estimate, a little less smooth |
    | the aircraft is far from where you expected | the simulator started more than 30 km away, so it was moved to the spawn point; start it with the line the bridge printed |

!!! note "Trademarks"
    PX4, ArduPilot and JSBSim are projects of their own; Rotonyx World supports integration with them and is not
    affiliated with them. The bridges talk to them over their network ports and use `pymavlink` (LGPL-3.0) and
    `jsbsim` (LGPL-2.1-or-later) as installed packages.
