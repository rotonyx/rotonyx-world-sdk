# Bridges: outside simulators in a Rotonyx world

A bridge puts an aircraft flown by PX4, ArduPilot or JSBSim into a Rotonyx world. How to run each one, its ports and
options: **https://docs.rotonyx.com/components/bridges**

```bash
pip install "rotonyx-world[all]"
rotonyx-px4-sih            # or rotonyx-ardupilot-sitl, rotonyx-jsbsim; --help explains each
```

| Bridge | Page |
|---|---|
| [PX4 SIH](px4_sih/px4_sih.py) | https://docs.rotonyx.com/components/bridge-px4-sih |
| [ArduPilot SITL](ardupilot_sitl/ardupilot_sitl.py) | https://docs.rotonyx.com/components/bridge-ardupilot-sitl |
| [JSBSim](jsbsim_fdm/jsbsim_bridge.py) | https://docs.rotonyx.com/components/bridge-jsbsim |

## In this folder

- `bridge_common.py`: placement in the world (`--origin`, `--ground`), the drawn models, the OSD.
- `mavlink_bridge.py`: the MAVLink side the PX4 and ArduPilot bridges share (link thread, message rates, the pose
  stream and its time stamps).
- `jsbsim_fdm/fgfdm.py`: reads JSBSim's native FDM packets (version 24) for `--listen`; `fg_output.xml` is the output
  directive that sends them.

From a checkout the bridges run without installing the package: `pip install websockets pymavlink jsbsim`, then
`python3 px4_sih/px4_sih.py`.

**Time.** Every pose goes to the world stamped with the session time it is valid at; viewers draw between them. Sample
times come from the simulator's own stamps where the messages carry them (PX4's `HIL_STATE_QUATERNION`, JSBSim inside
the bridge), mapped to this computer's clock by the least-delayed messages; otherwise (ArduPilot's `SIM_STATE`, native
FDM packets) arrival times are evened out by a slow phase-locked loop. Measured on a live ArduPilot SITL: stamps
20.0 ± 0.2 ms apart, speed between frames within 0.5 % of the reported one. When the pose is the firmware's estimate
(position and attitude in different messages at different rates), the bridge interpolates by itself, 0.08 s behind.

## Test

```bash
python3 python/tests/bridges_test.py     # needs rotonyx-world-server ($ROTONYX_WORLD_SERVER); --no-host: parsing only
```

Synthetic PX4-style and ArduPilot-style MAVLink streams (encoded and decoded by `pymavlink`), native FDM packets and,
when the `jsbsim` package is installed, JSBSim itself; a viewer made with the SDK checks what arrives in the world.

Licences of what you install: `pymavlink` is LGPL-3.0, `jsbsim` is LGPL-2.1-or-later. The bridges only import them;
nothing of theirs is copied here. The firmware (PX4: BSD-3-Clause; ArduPilot: GPL-3.0) is a separate program, talked
to over its network port.
