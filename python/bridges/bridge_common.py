"""What every bridge needs: where the simulator's aircraft is in the world, a smooth pose from samples that arrive
with jitter, entity models built from primitives, and the FPV camera's OSD.

A bridge is a participant with its own physics: the outside simulator moves the aircraft, the bridge only tells the
world where it is. Nothing here imports a simulator's package.
"""
import bisect
import math
import os
import sys
from collections import deque

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from rotonyx_world import camera, node, primitive, text  # noqa: E402

EARTH_R = 6371000.0     # m, the sphere the SDK's World.to_ned uses
FT = 0.3048             # m in a foot
KT = 0.514444           # m/s in a knot
FPV = "fpv"             # the camera every bridge entity has; the OSD is drawn for it alone


# ---- geometry ----

def quat_norm(q):
    n = math.sqrt(sum(c * c for c in q)) or 1.0
    return tuple(c / n for c in q)


def quat_nlerp(a, b, k):
    """Between two attitudes, the short way round; fine for the few degrees between two samples."""
    if sum(x * y for x, y in zip(a, b)) < 0.0:
        b = tuple(-c for c in b)
    return quat_norm(tuple(x + (y - x) * k for x, y in zip(a, b)))


def quat_euler(q):
    """[w, x, y, z] body FRD -> NED to (roll, pitch, yaw), rad."""
    w, x, y, z = q
    roll = math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    pitch = math.asin(max(-1.0, min(1.0, 2 * (w * y - z * x))))
    yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return roll, pitch, yaw


def vec_lerp(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def geo_offset(lat0, lon0, lat, lon):
    """Metres (north, east) from (lat0, lon0) to (lat, lon), degrees. The same flat-earth sphere as World.to_ned:
    good within a few kilometres."""
    return (math.radians(lat - lat0) * EARTH_R,
            math.radians(lon - lon0) * EARTH_R * math.cos(math.radians(lat0)))


def geo_at(lat0, lon0, north, east):
    """The reverse: degrees of the point north, east metres from (lat0, lon0)."""
    return (lat0 + math.degrees(north / EARTH_R),
            lon0 + math.degrees(east / (EARTH_R * math.cos(math.radians(lat0)))))


# ---- smooth poses from samples ----

class Track:
    """Samples (time, value) in, the value at any time out, interpolated between the two samples around it and held
    at the ends: never extrapolated, so a late sample cannot throw the aircraft forward and back."""

    def __init__(self, lerp, keep=256):
        self.lerp = lerp
        self.t = deque(maxlen=keep)
        self.v = deque(maxlen=keep)

    def add(self, t, value):
        if self.t and t <= self.t[-1]:
            return                                    # out of order or a repeat: the newer one stays
        self.t.append(t)
        self.v.append(value)

    def __len__(self):
        return len(self.t)

    def at(self, t):
        if not self.t:
            return None
        i = bisect.bisect_right(self.t, t)
        if i == 0:
            return self.v[0]
        if i == len(self.t):
            return self.v[-1]
        t0, t1 = self.t[i - 1], self.t[i]
        return self.lerp(self.v[i - 1], self.v[i], (t - t0) / (t1 - t0))


class StampClock:
    """Simulator time stamps -> this computer's clock. Messages arrive late by a varying amount; the least-delayed
    ones show the true offset, so the offset follows the minimum of (arrival - stamp) and creeps up slowly to follow
    clock drift. Works while the simulator runs in real time."""

    def __init__(self, creep=0.00002):
        self.offset = None
        self.creep = creep

    def local(self, stamp, arrival):
        d = arrival - stamp
        if self.offset is None or d < self.offset or d > self.offset + 1.0:   # a jump = the simulator restarted
            self.offset = d
        else:
            self.offset = min(d, self.offset + self.creep)
        return stamp + self.offset


class ArrivalClock:
    """Sample times for a stream without time stamps that is sent at an even rate: the arrival times with their
    jitter taken out. It follows the stream's period and phase slowly (a phase-locked loop) and starts afresh after
    a gap."""

    def __init__(self, gain=0.05):
        self.t = self.period = None
        self.gain = gain

    def local(self, arrival):
        if self.t is None or self.period is None or abs(arrival - self.t - self.period) > 2.5 * self.period:
            self.period = None if self.t is None else min(max(arrival - self.t, 0.002), 0.2)   # first two: as they come
            self.t = arrival
            return arrival
        err = arrival - (self.t + self.period)
        self.t += self.period + self.gain * err
        self.period += 0.1 * self.gain * err
        return self.t


class FinePosition:
    """Latitude and longitude that come in steps of 1e-7 degree (11 mm: MAVLink's integers) made continuous: the
    reported velocity carries the position between samples, the reported position pulls it back (time constant about
    ten samples), so slow flight does not move in jerks. A jump of more than 5 m is taken as it is."""

    def __init__(self, gain=0.1):
        self.t = None
        self.gain = gain

    def update(self, t, lat, lon, vn, ve):
        if self.t is None or not 0.0 < t - self.t < 0.5:
            self.t, self.lat, self.lon = t, lat, lon
            return lat, lon
        dn, de = vn * (t - self.t), ve * (t - self.t)
        self.t = t
        self.lat, self.lon = geo_at(self.lat, self.lon, dn, de)
        n, e = geo_offset(self.lat, self.lon, lat, lon)
        if math.hypot(n, e) > 5.0:
            self.lat, self.lon = lat, lon
        else:
            self.lat, self.lon = geo_at(self.lat, self.lon, self.gain * n, self.gain * e)
        return self.lat, self.lon


# ---- where the simulator's aircraft is in the world ----

class Placement:
    """Maps the simulator's latitude, longitude and altitude to metres NED of the session.

    origin   "geo": by coordinates (the simulator was started at the world's place);
             "start": the simulator's first position becomes `spawn` (it may be anywhere on Earth), the flight is
             carried over relative to it;
             "auto": geo when the first position is within 30 km of the session origin, else start.
    ground   "snap": the simulator's ground level (its home altitude) is put on the world's ground at the start
             point, so the aircraft stands on what you see; "msl": altitudes above sea level as they are.
    """

    def __init__(self, session, origin="auto", ground="snap"):
        self.o = session["origin"]
        sp = session.get("spawn") or {}
        self.spawn = (float(sp.get("n", 0.0)), float(sp.get("e", 0.0)))
        self.origin_mode, self.ground_mode = origin, ground
        self.ready = False
        self.note = ""

    def start(self, lat, lon):
        """The simulator's first position, degrees -> the start point (n, e) in the world. Ask the world for its
        ground there and call ground()."""
        n, e = geo_offset(self.o["lat"], self.o["lon"], lat, lon)
        mode = self.origin_mode
        if mode == "auto":
            mode = "geo" if math.hypot(n, e) < 30000.0 else "start"
        if mode == "geo":
            self.ref, self.at = (self.o["lat"], self.o["lon"]), (0.0, 0.0)
        else:
            self.ref, self.at = (lat, lon), self.spawn
            n, e = self.spawn
        self.origin_used, self.start_ne = mode, (n, e)
        return n, e

    def ground(self, sim_ground_alt, world_down):
        """sim_ground_alt: the simulator's ground level at the start, m above sea level. world_down: the world's
        ground z there (NED, down +), from World.height."""
        world_alt = self.o.get("alt", 0.0) - world_down                 # the world's ground there, m above sea level
        self.ground_gap = world_alt - sim_ground_alt                    # + : the world's ground is higher
        self.lift = self.ground_gap if self.ground_mode == "snap" else 0.0
        self.ready = True
        n, e = self.start_ne
        self.note = (f"origin by {'coordinates' if self.origin_used == 'geo' else 'start point'}: start at {n:.0f} m N, "
                     f"{e:.0f} m E; ground there: world {world_alt:.1f} m, simulator {sim_ground_alt:.1f} m above sea "
                     f"level ({'shifted by' if self.ground_mode == 'snap' else 'not shifted, gap'} {self.ground_gap:+.1f} m)")

    def ned(self, lat, lon, alt):
        n, e = geo_offset(self.ref[0], self.ref[1], lat, lon)
        return (self.at[0] + n, self.at[1] + e, self.o.get("alt", 0.0) - (alt + self.lift))


# ---- entity models from primitives (axes: x forward, y right, z down) ----

def _rotor(name, pos, spin, radius, color):
    """A rotor on a spin joint about the vertical: two crossed blades, so the turning is seen. spin +1 = clockwise
    seen from above (positive about z down)."""
    d = 2 * radius
    return [node(name, pos, joint="spin", axis=(0, 0, 1), model=primitive("box", [d, 0.12 * d, 0.01], color)),
            node(name + " blade", (0, 0, 0), parent=name, model=primitive("box", [0.12 * d, d, 0.01], color))]


def multirotor(name, rotors, arm=0.25, prop=0.13, color="#2c3e50"):
    """A multicopter. rotors: [(angle from the nose, clockwise seen from above, degrees; spin +1 cw / -1 ccw)] in the
    firmware's motor order — the joints are in the same order. Returns (entity, spin signs, how far the skids are
    below the origin, m)."""
    nodes = [node("body", (0, 0, 0), model=primitive("box", [0.9 * arm, 0.5 * arm, 0.22 * arm], color)),
             node("nose", (0.5 * arm, 0, 0), model=primitive("box", [0.16 * arm, 0.3 * arm, 0.12 * arm], "#e74c3c")),
             node("skid left", (0, -0.35 * arm, 0.3 * arm), model=primitive("box", [0.9 * arm, 0.03, 0.03], "#7f8c8d")),
             node("skid right", (0, 0.35 * arm, 0.3 * arm), model=primitive("box", [0.9 * arm, 0.03, 0.03], "#7f8c8d"))]
    signs = []
    for k, (deg, spin) in enumerate(rotors):
        a = math.radians(deg)
        x, y = arm * math.cos(a), arm * math.sin(a)
        nodes.append(node(f"arm {k + 1}", (x / 2, y / 2, 0), quat=[math.cos(a / 2), 0, 0, math.sin(a / 2)],
                          model=primitive("box", [arm, 0.035, 0.03], "#7f8c8d")))
        nodes += _rotor(f"rotor {k + 1}", (x, y, -0.06), spin, prop, "#27ae60" if x > 0 else "#ecf0f1")
        signs.append(spin)
    return ({"name": name, "kind": "aircraft", "nodes": nodes,
             "cameras": [camera(FPV, (0.55 * arm, 0, -0.03), fov_deg=100, pitch_deg=20),
                         camera("down", (0, 0, 0.1), fov_deg=80, pitch_deg=-90)]}, signs, 0.3 * arm + 0.015)


# Motor order, position (degrees clockwise from the nose) and spin of the frames the firmware's own physics flies.
QUAD_X = [(45, -1), (-135, -1), (-45, 1), (135, 1)]                                   # both firmwares
HEXA_X_ARDUPILOT = [(90, 1), (-90, -1), (-30, 1), (150, -1), (30, -1), (-150, 1)]
HEXA_X_PX4 = [(30, -1), (90, 1), (150, -1), (-150, 1), (-90, -1), (-30, 1)]


def plane(name, span=2.2, color="#f1c40f", lift_rotors=()):
    """A small aeroplane with a tractor propeller (joint 0, spin about the nose axis). lift_rotors: a VTOL's lifting
    rotors [(x, y, spin)], joints 1…"""
    k = span / 9.0
    nodes = [node("fuselage", (0, 0, 0), model=primitive("box", [6.0 * k, 0.8 * k, 0.8 * k], color)),
             node("wing", (0.3 * k, 0, -0.45 * k), model=primitive("box", [1.4 * k, span, 0.12 * k], "#2980b9")),
             node("tailplane", (-2.7 * k, 0, -0.1 * k), model=primitive("box", [0.8 * k, 3.0 * k, 0.08 * k], "#2980b9")),
             node("fin", (-2.7 * k, 0, -0.65 * k), model=primitive("box", [0.9 * k, 0.08 * k, 1.1 * k], "#2980b9")),
             node("prop", (3.05 * k, 0, 0), joint="spin", axis=(1, 0, 0),
                  model=primitive("box", [0.05 * k, 2.2 * k, 0.15 * k], "#2c3e50"))]
    signs = [1]
    for i, (x, y, spin) in enumerate(lift_rotors):
        nodes += _rotor(f"lift rotor {i + 1}", (x, y, -0.5 * k), spin, 0.9 * k, "#ecf0f1")
        signs.append(spin)
    return ({"name": name, "kind": "aircraft", "nodes": nodes,
             "cameras": [camera(FPV, (3.2 * k, 0, -0.2 * k), fov_deg=90)]}, signs, 0.4 * k)


def light_aircraft(name):
    """A four-seat high-wing aeroplane (11 m span) with moving surfaces. Joints, in order: propeller (spin, rad/s),
    elevator, rudder, left aileron, right aileron, left flap, right flap (hinges, rad; + = trailing edge down, rudder
    + = trailing edge left)."""
    white, trim, dark = "#ecf0f1", "#c0392b", "#2c3e50"
    hinge_y, hinge_z = dict(joint="hinge", axis=(0, 1, 0)), dict(joint="hinge", axis=(0, 0, 1))
    nodes = [
        node("cabin", (0.2, 0, 0), model=primitive("box", [3.2, 1.1, 1.25], white)),
        node("cowling", (2.2, 0, 0.15), model=primitive("box", [1.0, 0.95, 0.85], trim)),
        node("tail cone", (-2.9, 0, -0.1), model=primitive("box", [3.2, 0.45, 0.55], white)),
        node("wing", (0.3, 0, -0.72), model=primitive("box", [1.5, 11.0, 0.16], white)),
        node("strut left", (0.35, -1.6, -0.1), quat=[math.cos(0.33), math.sin(0.33), 0, 0],
             model=primitive("box", [0.08, 2.6, 0.04], dark)),
        node("strut right", (0.35, 1.6, -0.1), quat=[math.cos(0.33), -math.sin(0.33), 0, 0],
             model=primitive("box", [0.08, 2.6, 0.04], dark)),
        node("tailplane", (-4.2, 0, -0.15), model=primitive("box", [0.7, 3.4, 0.07], white)),
        node("fin", (-4.2, 0, -0.95), model=primitive("box", [0.9, 0.07, 1.5], trim)),
        node("nose wheel", (1.9, 0, 1.12), model=primitive("sphere", [0.4, 0.14, 0.4], dark)),
        node("nose leg", (1.9, 0, 0.8), model=primitive("box", [0.05, 0.05, 0.6], dark)),
        node("wheel left", (0.2, -1.25, 1.12), model=primitive("sphere", [0.42, 0.15, 0.42], dark)),
        node("wheel right", (0.2, 1.25, 1.12), model=primitive("sphere", [0.42, 0.15, 0.42], dark)),
        node("axle", (0.2, 0, 1.0), model=primitive("box", [0.08, 2.5, 0.05], dark)),
        # Joints, in the order of light_aircraft's docstring.
        node("prop", (2.78, 0, 0.1), joint="spin", axis=(1, 0, 0), model=primitive("box", [0.06, 1.9, 0.16], dark)),
        node("elevator hinge", (-4.55, 0, -0.15), **hinge_y),
        node("rudder hinge", (-4.65, 0, -0.95), **hinge_z),
        node("aileron hinge left", (-0.45, -4.1, -0.72), **hinge_y),
        node("aileron hinge right", (-0.45, 4.1, -0.72), **hinge_y),
        node("flap hinge left", (-0.45, -1.7, -0.72), **hinge_y),
        node("flap hinge right", (-0.45, 1.7, -0.72), **hinge_y),
        node("elevator", (-0.25, 0, 0), parent="elevator hinge", model=primitive("box", [0.5, 3.4, 0.05], trim)),
        node("rudder", (-0.25, 0, 0), parent="rudder hinge", model=primitive("box", [0.5, 0.05, 1.5], white)),
        node("aileron left", (-0.2, 0, 0), parent="aileron hinge left", model=primitive("box", [0.4, 2.6, 0.06], trim)),
        node("aileron right", (-0.2, 0, 0), parent="aileron hinge right", model=primitive("box", [0.4, 2.6, 0.06], trim)),
        node("flap left", (-0.2, 0, 0), parent="flap hinge left", model=primitive("box", [0.4, 2.2, 0.06], white)),
        node("flap right", (-0.2, 0, 0), parent="flap hinge right", model=primitive("box", [0.4, 2.2, 0.06], white)),
    ]
    return {"name": name, "kind": "aircraft", "nodes": nodes,
            "cameras": [camera(FPV, (0.9, -0.25, -0.35), fov_deg=75),            # the pilot's seat
                        camera("tail", (-4.3, 0, -1.9), fov_deg=70, pitch_deg=-8)]}


# ---- the FPV camera's OSD ----

def osd_body(*, armed, mode, alt=None, climb=None, speed=None, vbat=0.0, cells=0, amps=0.0, mah=0.0, armed_time=0.0,
             gps=None, home=None):
    """Body of an `osd` overlay (format rotonyx/osd v2: what a pilot's goggles show). alt m above the start, climb m/s
    up, speed m/s over the ground; None draws a dash. gps: {sats, fix, lat, lon} or None (no receiver). home:
    (distance m, bearing to it in degrees from north) or None (not set). The viewer adds the compass strip and the
    horizon from the pose itself."""
    g = {"present": False}
    if gps is not None:
        g = {"present": True, "healthy": True, "sats": int(gps.get("sats", 0)), "fix": bool(gps.get("fix")),
             "fix_ever": bool(gps.get("fix_ever", gps.get("fix"))), "lat": gps.get("lat", 0.0), "lon": gps.get("lon", 0.0)}
    h = {"set": False}
    if home is not None:
        h = {"set": True, "distance": home[0], "direction_deg": home[1]}
    return {"format": "rotonyx/osd", "version": 2,
            "osd": {"armed": bool(armed), "mode": mode, "selected_mode": "" if armed else mode,
                    "vbat": vbat, "cell": vbat / cells if cells else 0.0, "amps": amps, "mah": mah,
                    "armed_time": armed_time, "alt": alt, "climb": climb, "speed": speed,
                    "battery_present": True, "powered": True, "nav_source": "fc", "gps": g, "home": h}}


def osd_extras(lines, warning=""):
    """What the goggles picture has no place for (throttle, airspeed, world height...), as `hud` items: a column on
    the left edge, between the mode line above and the GPS lines below. Send it for the FPV camera only."""
    items = [text(0.028, 0.34 + 0.042 * i, s, 0.028, "#e6e9ec") for i, s in enumerate(lines)]
    if warning:
        items.append(text(0.5, 0.62, warning, 0.04, "#ff5040", "center"))
    return items


def home_vector(home_lat, home_lon, lat, lon):
    """(distance m, bearing degrees from north) from (lat, lon) to home."""
    n, e = geo_offset(lat, lon, home_lat, home_lon)
    return math.hypot(n, e), math.degrees(math.atan2(e, n)) % 360.0


def cell_count(volts):
    """Lithium cells in series guessed from the pack voltage seen first (a full cell is 4.2 V), like an OSD does."""
    return max(1, math.ceil(volts / 4.3)) if volts > 2.0 else 0


async def send_osd(w, entity_id, body, extras):
    """The goggles picture and the extra column, both for the FPV camera only: third person stays clean."""
    await w.send({"type": "overlay", "entity_id": entity_id, "camera": FPV, "kind": "osd", "data": body})
    await w.hud(entity_id, extras, camera=FPV)
