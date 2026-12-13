# Bridge: PX4 SIH

PX4 can simulate the aircraft inside the firmware itself ("simulation in hardware", SIH): no outside simulator is
needed. This bridge shows that aircraft in a Rotonyx world.

## Run

```bash
pip install websockets pymavlink

# 1. the world: the viewer, or
rotonyx-world-server --place 50.45,30.52

# 2. the bridge; it prints the command that starts PX4 on the world's spawn point
python3 python/bridges/px4_sih/px4_sih.py

# 3. PX4, in its source tree, with the line the bridge printed, for example
PX4_HOME_LAT=50.4500000 PX4_HOME_LON=30.5200000 PX4_HOME_ALT=120.0 make px4_sitl_sih sihsim_quadx
```

Older PX4 releases build it with `make px4_sitl sihsim_quadx`, and take only the latitude and longitude from the
environment: set the altitude in the PX4 shell (`param set SIH_LOC_H0 120`) and restart it. Without any of this PX4
starts at its default location and the bridge carries the flight over to the world's spawn point (see
[the common README](../README.md)).

Fly it from the PX4 shell (`commander takeoff`, `commander land`) or a ground station on UDP 14550. In the viewer, C
switches to the FPV camera with the OSD.

Other airframes: `sihsim_airplane`, `sihsim_standard_vtol`, `sihsim_xvert`, `sihsim_hex`. The model is chosen from
the heartbeat's vehicle type; `--model quad|hexa|plane|vtol` overrides it.

## What is read

The bridge listens on PX4's API link (it sends to UDP 14540; `--connect udpin:0.0.0.0:14540`) and asks for the
messages it needs with `MAV_CMD_SET_MESSAGE_INTERVAL`:

| Message | Used for |
|---|---|
| `HIL_STATE_QUATERNION` (50 Hz) | the pose: the simulation's true position, attitude and velocity, with the simulator's time stamp |
| `HIL_ACTUATOR_CONTROLS` | rotor and propeller speeds: motor outputs 0…1, times `--rotor-rad-s` |
| `HEARTBEAT`, `SYS_STATUS`, `BATTERY_STATUS`, `GPS_RAW_INT`, `GLOBAL_POSITION_INT`, `VFR_HUD`, `HOME_POSITION` | the OSD |

If the truth message does not come, the bridge falls back to `ATTITUDE_QUATERNION` + `GLOBAL_POSITION_INT` — the
firmware's own estimate, GPS and filter errors included — and says so.

## What is not carried over

- The ground: PX4's is flat at the start altitude; see "The ground" in the common README.
- Collisions with the world, wind and weather of the session: nothing goes back into PX4.
- Control surfaces of the aeroplanes are not animated; the tailsitter is drawn as a plain aeroplane.
- Rotor speed is the commanded output times a constant, not the simulated motor speed.
- A simulation faster or slower than real time (the bridge assumes real time).

## Tested

Live against PX4 1.16.0 (`make px4_sitl`, airframe `sihsim_quadx`) on a world server built from data files: the pose
came from the truth message (`HIL_STATE_QUATERNION`) at 49 poses a second, the home position from the environment
put the aircraft on the world's spawn point with the two ground levels equal, `commander takeoff` and `commander
land` showed as a climb of 3 m with the four rotors turning and a landing, and the OSD reached the FPV camera.
Release 1.16.0 has no `px4_sitl_sih` target yet: use `make px4_sitl sihsim_quadx`; it takes the altitude from
`PX4_HOME_ALT` too. Without the interactive shell:

```bash
PX4_HOME_LAT=… PX4_HOME_LON=… PX4_HOME_ALT=… PX4_SYS_AUTOSTART=10040 PX4_SIM_MODEL=sihsim_quadx \
    ./build/px4_sitl_default/bin/px4 -d          # in the PX4 source tree, after `make px4_sitl`
./build/px4_sitl_default/bin/px4-commander takeoff
```

The other airframes (aeroplane, VTOL, tailsitter, hexacopter) and other PX4 releases were not run; the synthetic
stream of `python/tests/bridges_test.py` covers the message handling. A shallow clone of PX4 fails its version step
(no NuttX tags): `git -C platforms/nuttx/NuttX/nuttx tag nuttx-10.3.0` gets the build through.
