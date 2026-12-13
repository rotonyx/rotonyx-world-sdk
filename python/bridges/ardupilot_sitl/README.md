# Bridge: ArduPilot SITL

ArduPilot's SITL build flies the aircraft with physics built into the same program (`--model quad`, `plane`, …).
This bridge shows that aircraft in a Rotonyx world.

## Run

```bash
pip install websockets pymavlink

# 1. the world: the viewer, or
rotonyx-world-server --place 50.45,30.52

# 2. the bridge; it prints the command that starts the firmware on the world's spawn point.
#    --demo flies a multicopter by itself: arm, take off, a square, for ever
python3 python/bridges/ardupilot_sitl/ardupilot_sitl.py --demo

# 3. the firmware (built for SITL), with the --home the bridge printed, for example
arducopter --model quad --defaults copter.parm --home 50.4500000,30.5200000,120.0,0
```

A SITL firmware waits for a connection on TCP 5760 before it starts; the bridge is that connection. If a ground
station takes 5760, give the bridge the second port: `--connect tcp:127.0.0.1:5762`. Started through
`sim_vehicle.py`, the stream is on UDP instead: `--connect udpin:0.0.0.0:14550`.

Without `--demo`, fly it from a ground station or MAVProxy. In the viewer, C switches to the FPV camera with the
OSD. `--home` far from the world's place also works: the bridge carries the flight over to the world's spawn point
(see [the common README](../README.md)).

Other vehicles: `arduplane --model plane`, `--model hexa`, `--model quadplane`. The model is chosen from the
heartbeat's vehicle type; `--model quad|hexa|plane|vtol` overrides it.

## What is read

The bridge asks for the messages it needs with `MAV_CMD_SET_MESSAGE_INTERVAL`:

| Message | Used for |
|---|---|
| `SIM_STATE` (50 Hz) | the pose: the simulation's true position, attitude quaternion and velocity |
| `SERVO_OUTPUT_RAW` | rotor and propeller speeds: 1000…2000 µs as 0…1, times `--rotor-rad-s` |
| `HEARTBEAT`, `SYS_STATUS`, `BATTERY_STATUS`, `GPS_RAW_INT`, `GLOBAL_POSITION_INT`, `VFR_HUD`, `HOME_POSITION` | the OSD |

`SIM_STATE` has no time stamp; the bridge evens out its arrival times. If it does not come (a real board, an old
firmware), the bridge falls back to `ATTITUDE_QUATERNION` or `ATTITUDE` + `GLOBAL_POSITION_INT` — the firmware's own
estimate — and says so.

## What is not carried over

- The ground: the built-in physics has flat ground at the home altitude; see "The ground" in the common README.
- Collisions with the world, wind and weather of the session: nothing goes back into the firmware.
- Control surfaces of the aeroplanes are not animated.
- Rotor speed is the commanded output times a constant, not the simulated motor speed.
- A simulation with `--speedup` other than 1 (the bridge assumes real time).

## Tested

Live against ArduCopter 4.7 SITL (`--model quad`) with the demo flight, in a flat world and in a real place, and
against a synthetic stream (`python/tests/bridges_test.py`). The plane, hexacopter and quadplane models have not
been flown live.
