# Bridge: JSBSim

A JSBSim aircraft — a four-seat light aeroplane (`c172p`) by default — flies in a Rotonyx world. Two ways:

## 1. JSBSim inside the bridge

```bash
pip install websockets jsbsim
python3 python/bridges/jsbsim_fdm/jsbsim_bridge.py                  # in the air above the world's spawn point
python3 python/bridges/jsbsim_fdm/jsbsim_bridge.py --start ground   # at rest on the world's ground there
```

JSBSim starts at the world's spawn point (its latitude, longitude and ground height come from the world, so there is
nothing to set up) and runs in real time inside the script. Four times a second the bridge asks the world for the
ground height under the aircraft and gives it to JSBSim as its terrain elevation: the wheels roll on the world's
ground wherever you go.

Keys, in the viewer, while you look at the aircraft (C switches to the pilot's seat with the OSD):

| Key | Hold on (the start in the air) | Hold off |
|---|---|---|
| H | hold off | hold on |
| A / D | bank into a turn; let go and it holds the new heading | stick left / right |
| W / S | descend / climb; let go and it holds the new height | stick forward / back |
| Down / Up | slower / faster (70…126 kt) | throttle |
| Q / E | | rudder |
| G | flaps, one notch more (after full: up) | the same |
| B | wheel brakes on / off | the same |
| R | start over | the same |

The hold is a small autopilot in the script (bank to heading, elevator to climb rate, throttle to airspeed), so the
aeroplane flies by itself until you touch it. `--aircraft NAME` loads another JSBSim aircraft; the drawn model and
the hold's gains stay those of a light aeroplane.

## 2. A JSBSim you run yourself

```bash
python3 python/bridges/jsbsim_fdm/jsbsim_bridge.py --listen 5550
JSBSim --script=scripts/c1723.xml --realtime --logdirectivefile=python/bridges/jsbsim_fdm/fg_output.xml
```

`fg_output.xml` is one line: `<output name="127.0.0.1" type="FLIGHTGEAR" protocol="UDP" port="5550" rate="60"/>`.
JSBSim then sends its state as "native FDM" packets (version 24, 408 bytes; `fgfdm.py` reads them) and the bridge
draws it. Any other program that sends this packet works the same way. The script or your own program flies the
aircraft; the keys do nothing here.

The aircraft appears at its coordinates if JSBSim starts within 30 km of the world's origin, otherwise its first
position becomes the world's spawn point; its ground level (altitude less height above ground, both in the packet)
is put on the world's ground at the start (`--origin`, `--ground`: see [the common README](../README.md)).

## What is sent to the world

Position, attitude and velocity; propeller speed from the engine's rpm; elevator, rudder, ailerons and flaps from
their normalised positions (hinge joints); the OSD for the pilot's camera. JSBSim has no GPS receiver, battery or
flight modes, so on the OSD the coordinates are the true ones (shown as a 12-satellite fix), there is no battery
line and the mode line says who flies (`HOLD`, `MANUAL`, `EXTERNAL`). The column on the left adds indicated
airspeed, vertical speed, throttle, rpm, flaps, fuel and the height above the world's ground.

## What is not carried over

- Buildings, trees and other participants: JSBSim does not feel them (in-process it feels the world's ground only,
  as a level surface at the height under the aircraft; with `--listen` its ground is its own).
- The session's wind and weather.
- Wheels and their legs do not move on the model.
- With `--listen`, time: the packets carry no usable clock, so the bridge assumes real time (`--realtime`) and
  stamps each packet with its arrival time, evened out. In-process, poses carry JSBSim's own time.

## Tested

In-process: `python/tests/bridges_test.py` flies the hold, a turn from the keys and a ground start, and checks in a
world that the height above ground JSBSim reports is the height above the world's ground (also flown over real
terrain). `--listen`: against a stand-alone JSBSim running `scripts/c1723.xml` in real time, and against synthetic
packets in the test.
