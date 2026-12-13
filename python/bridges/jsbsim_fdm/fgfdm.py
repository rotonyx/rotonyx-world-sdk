"""The FlightGear "native FDM" packet (FGNetFDM, version 24): what JSBSim sends with
<output type="FLIGHTGEAR" protocol="UDP">, and many other flight models too. Network byte order, 408 bytes.

Written from the packet's public layout; no simulator code is used.
"""
import struct

VERSION = 24
_HEAD = struct.Struct(">II3d6f16f")                    # version, padding, lon, lat, alt, agl..beta, phidot..slip
_ENGINES = struct.Struct(">I4I36f")                    # count, state[4], then 9 arrays of 4: rpm first
_TANKS = struct.Struct(">I4f")
_WHEELS = struct.Struct(">I3I9f")                      # count, weight on wheels[3], position, steer, compression
_TAIL = struct.Struct(">Iif10f")                       # time, warp, visibility, then the surfaces
SIZE = _HEAD.size + _ENGINES.size + _TANKS.size + _WHEELS.size + _TAIL.size
FT = 0.3048


def parse(data):
    """bytes -> dict in SI units and radians (surfaces normalised −1…1, flaps 0…1), or None if it is not a version 24
    packet."""
    if len(data) < SIZE:
        return None
    h = _HEAD.unpack_from(data, 0)
    if h[0] != VERSION:
        return None
    at = _HEAD.size
    eng = _ENGINES.unpack_from(data, at)
    at += _ENGINES.size + _TANKS.size
    wheels = _WHEELS.unpack_from(data, at)
    at += _WHEELS.size
    tail = _TAIL.unpack_from(data, at)
    n_eng, n_wheels = min(eng[0], 4), min(wheels[0], 3)
    return {
        "lon": h[2], "lat": h[3], "alt": h[4],                       # rad, rad, m above sea level
        "agl": h[5], "roll": h[6], "pitch": h[7], "yaw": h[8],       # m, rad
        "airspeed": h[14] * 0.514444,                                # calibrated, m/s
        "climb": h[15] * FT,                                         # m/s up
        "vel": (h[16] * FT, h[17] * FT, h[18] * FT),                 # m/s north, east, down
        "rpm": list(eng[5:5 + n_eng]),
        "on_ground": any(wheels[1:1 + n_wheels]),
        "elevator": tail[3], "left_flap": tail[5], "right_flap": tail[6],
        "left_aileron": tail[7], "right_aileron": tail[8], "rudder": tail[9],
    }


def build(lat, lon, alt, roll=0.0, pitch=0.0, yaw=0.0, agl=0.0, vel=(0.0, 0.0, 0.0), airspeed=0.0, climb=0.0, rpm=0.0,
          elevator=0.0, left_aileron=0.0, right_aileron=0.0, rudder=0.0, flap=0.0, on_ground=False):
    """A packet from SI values (lat, lon in radians): for tests and for feeding the bridge from any program."""
    floats = [0.0] * 16
    floats[3], floats[4] = airspeed / 0.514444, climb / FT
    floats[5:8] = [v / FT for v in vel]
    head = _HEAD.pack(VERSION, 0, lon, lat, alt, agl, roll, pitch, yaw, 0.0, 0.0, *floats)
    engines = _ENGINES.pack(1, 2, 0, 0, 0, rpm, *([0.0] * 35))
    wheels = _WHEELS.pack(3, *([1 if on_ground else 0] * 3), *([0.0] * 9))
    tail = _TAIL.pack(0, 0, 0.0, elevator, 0.0, flap, flap, left_aileron, right_aileron, rudder, 0.0, 0.0, 0.0)
    return head + engines + _TANKS.pack(1, 0.0, 0.0, 0.0, 0.0) + wheels + tail
