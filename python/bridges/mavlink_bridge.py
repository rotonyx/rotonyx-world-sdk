"""A flight stack that simulates itself joins a Rotonyx world: its MAVLink stream moves a world entity.

Shared by the PX4 SIH and ArduPilot SITL bridges (px4_sih/, ardupilot_sitl/): the firmware flies its own built-in
physics; the bridge listens to what it reports and tells the world where the aircraft is. Nothing goes back into the
firmware's physics.

What is read:

    pose (simulation truth)   SIM_STATE (ArduPilot), HIL_STATE_QUATERNION (PX4)
    pose (fallback)           ATTITUDE_QUATERNION or ATTITUDE + GLOBAL_POSITION_INT: the firmware's own estimate
    rotors and propeller      HIL_ACTUATOR_CONTROLS, ACTUATOR_OUTPUT_STATUS, SERVO_OUTPUT_RAW
    OSD                       HEARTBEAT, SYS_STATUS, BATTERY_STATUS, GPS_RAW_INT, GLOBAL_POSITION_INT, VFR_HUD,
                              HOME_POSITION

Needs the `pymavlink` package (LGPL-3.0; `pip install pymavlink`), imported only when a connection is opened:
MavState below reads any object with get_type() and the message's fields.
"""
import argparse
import asyncio
import math
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import bridge_common as bc  # noqa: E402
from rotonyx_world import World, run, yaw_quat  # noqa: E402
from rotonyx_osd import data as osd_body  # noqa: E402

HZ = 60                       # poses a second to the world
ARMED = 128                   # HEARTBEAT.base_mode: MAV_MODE_FLAG_SAFETY_ARMED
AUTOPILOTS = {3: "ardupilot", 12: "px4"}
# MAV_TYPE -> the model drawn. Anything else is drawn as a quadcopter, and the bridge says so.
MODELS = {1: "plane", 2: "quad", 13: "hexa", 19: "plane", 20: "vtol", 21: "vtol", 22: "vtol"}
GPS_FIX = {0: "NO GPS", 1: "NO FIX", 2: "2D", 3: "3D", 4: "DGPS", 5: "RTK FLT", 6: "RTK"}

# Message id -> wanted rate, Hz: asked from the firmware with MAV_CMD_SET_MESSAGE_INTERVAL (what it does not have it
# refuses, which is fine).
WANTED = {108: 50, 115: 50, 31: 50, 30: 50, 33: 25, 32: 10, 93: 25, 375: 25, 36: 25, 74: 10, 24: 5, 1: 2, 147: 2, 242: 0.5}


# PX4's flight modes as its heartbeat numbers them: main mode in bits 16–23 of custom_mode, the automatic ones' sub
# mode in bits 24–31.
PX4_MAIN = {1: "MANUAL", 2: "ALTITUDE", 3: "POSITION", 5: "ACRO", 6: "OFFBOARD", 7: "STABILIZED"}
PX4_AUTO = {1: "READY", 2: "TAKEOFF", 3: "HOLD", 4: "MISSION", 5: "RETURN", 6: "LAND", 8: "FOLLOW", 9: "PREC LAND",
            10: "VTOL TAKEOFF"}


def px4_mode(custom_mode):
    main, sub = (custom_mode >> 16) & 0xFF, (custom_mode >> 24) & 0xFF
    return PX4_AUTO.get(sub, "AUTO") if main == 4 else PX4_MAIN.get(main, f"MODE {main}")


class MavState:
    """Everything the bridge knows from the stream. handle(message, arrival time) from the reader; the tracks and
    fields are read by the publisher (guard both with `lock` when they run in different threads)."""

    def __init__(self, mode_name=None):
        self.lock = threading.Lock()
        self.mode_name = mode_name          # HEARTBEAT -> flight mode text (pymavlink knows both firmwares' tables)
        self.autopilot, self.vehicle_type = "", None
        self.source = ""                    # "truth" | "estimate"
        self.source_message = ""
        self.pos = bc.Track(bc.vec_lerp)    # (lat deg, lon deg, alt m above sea level, vn, ve, vd m/s)
        self.att = bc.Track(bc.quat_nlerp)  # [w, x, y, z] body FRD -> NED
        self._clock_us, self._clock_ms, self._arrival = bc.StampClock(), bc.StampClock(), bc.ArrivalClock()
        self._quat_messages, self._fine = False, bc.FinePosition()
        self.controls, self.pwm = [], []    # actuator outputs: normalised (0..1 motors, -1..1 surfaces), microseconds
        self.armed, self.mode, self.armed_since, self.armed_time = False, "", None, 0.0
        self.volts, self.amps, self.mah, self.cells = 0.0, 0.0, 0.0, 0
        self.gps = None                     # {sats, fix, fix_type, lat, lon, hdop}
        self.est = None                     # the firmware's own position: {lat, lon, alt, rel_alt, speed, climb, heading}
        self.vfr = None                     # {airspeed, groundspeed, throttle, climb}
        self.home = None                    # (lat, lon, alt)
        self.local = None                   # LOCAL_POSITION_NED (x, y, z)
        self.counts = {}

    # -- pose --

    def _truth(self, name):
        if self.source != "truth":
            self.pos.t.clear(), self.pos.v.clear(), self.att.t.clear(), self.att.v.clear()
            self.source, self.source_message = "truth", name

    def handle(self, m, now):
        t = m.get_type()
        self.counts[t] = self.counts.get(t, 0) + 1
        if t == "SIM_STATE":
            # No time stamp in the message: the sample time is the arrival time, evened out.
            self._truth(t)
            now = self._arrival.local(now)
            lat = m.lat_int * 1e-7 if m.lat_int else m.lat * 1e-7
            lon = m.lon_int * 1e-7 if m.lon_int else m.lon * 1e-7
            lat, lon = self._fine.update(now, lat, lon, m.vn, m.ve)
            self.pos.add(now, (lat, lon, m.alt, m.vn, m.ve, m.vd))
            self.att.add(now, bc.quat_norm((m.q1, m.q2, m.q3, m.q4)))
        elif t == "HIL_STATE_QUATERNION":
            self._truth(t)
            at = self._clock_us.local(m.time_usec * 1e-6, now)
            lat, lon = self._fine.update(at, m.lat * 1e-7, m.lon * 1e-7, m.vx * 0.01, m.vy * 0.01)
            self.pos.add(at, (lat, lon, m.alt * 1e-3, m.vx * 0.01, m.vy * 0.01, m.vz * 0.01))
            self.att.add(at, bc.quat_norm(tuple(m.attitude_quaternion)))
        elif t == "GLOBAL_POSITION_INT":
            self.est = {"lat": m.lat * 1e-7, "lon": m.lon * 1e-7, "alt": m.alt * 1e-3, "rel_alt": m.relative_alt * 1e-3,
                        "speed": math.hypot(m.vx, m.vy) * 0.01, "climb": -m.vz * 0.01,
                        "heading": None if m.hdg == 65535 else m.hdg * 0.01}
            if self.source != "truth" and (m.lat or m.lon):
                self.source, self.source_message = "estimate", "GLOBAL_POSITION_INT"
                self.pos.add(self._clock_ms.local(m.time_boot_ms * 1e-3, now),
                             (m.lat * 1e-7, m.lon * 1e-7, m.alt * 1e-3, m.vx * 0.01, m.vy * 0.01, m.vz * 0.01))
        elif t == "ATTITUDE_QUATERNION":
            self._quat_messages = True
            if self.source != "truth":
                self.att.add(self._clock_ms.local(m.time_boot_ms * 1e-3, now), bc.quat_norm((m.q1, m.q2, m.q3, m.q4)))
        elif t == "ATTITUDE":
            if self.source != "truth" and not self._quat_messages:
                self.att.add(self._clock_ms.local(m.time_boot_ms * 1e-3, now), tuple(yaw_quat(m.yaw, m.pitch, m.roll)))
        elif t == "LOCAL_POSITION_NED":
            self.local = (m.x, m.y, m.z)
        # -- actuators --
        elif t == "HIL_ACTUATOR_CONTROLS":
            self.controls = list(m.controls)
        elif t == "ACTUATOR_OUTPUT_STATUS":
            v = list(m.actuator)[:max(0, min(32, m.active))]
            if v and max(abs(x) for x in v) > 500.0:
                self.pwm = v
            elif v and not self.counts.get("HIL_ACTUATOR_CONTROLS"):
                self.controls = v
        elif t == "SERVO_OUTPUT_RAW":
            if getattr(m, "port", 0) == 0:
                self.pwm = [getattr(m, f"servo{i}_raw", 0) for i in range(1, 17)]
        # -- OSD --
        elif t == "HEARTBEAT":
            if m.autopilot == 8 or m.type in (6, 18, 26, 27):          # a ground station, a gimbal, a camera: not the vehicle
                return
            self.autopilot = AUTOPILOTS.get(m.autopilot, "other")
            self.vehicle_type = m.type
            armed = bool(m.base_mode & ARMED)
            if armed and not self.armed:
                self.armed_since = now
            self.armed = armed
            if m.autopilot == 12:
                self.mode = px4_mode(m.custom_mode)
            elif self.mode_name:
                self.mode = str(self.mode_name(m))
        elif t == "SYS_STATUS":
            if m.voltage_battery not in (0, 65535):
                self.volts = m.voltage_battery * 1e-3
                self.cells = self.cells or bc.cell_count(self.volts)
            if m.current_battery >= 0:
                self.amps = m.current_battery * 0.01
        elif t == "BATTERY_STATUS":
            if getattr(m, "id", 0) == 0 and m.current_consumed >= 0:
                self.mah = float(m.current_consumed)
        elif t == "GPS_RAW_INT":
            self.gps = {"fix_type": m.fix_type, "fix": m.fix_type >= 3, "lat": m.lat * 1e-7, "lon": m.lon * 1e-7,
                        "sats": 0 if m.satellites_visible == 255 else m.satellites_visible,
                        "hdop": None if m.eph == 65535 else m.eph * 0.01,
                        "fix_ever": m.fix_type >= 3 or bool(self.gps and self.gps["fix_ever"])}
        elif t == "VFR_HUD":
            self.vfr = {"airspeed": m.airspeed, "groundspeed": m.groundspeed, "throttle": m.throttle, "climb": m.climb}
        elif t == "HOME_POSITION":
            self.home = (m.latitude * 1e-7, m.longitude * 1e-7, m.altitude * 1e-3)
        if self.armed and self.armed_since is not None:
            self.armed_time = now - self.armed_since

    # -- what the publisher asks --

    def output(self, channel, surface=False):
        """Actuator output of a channel (0 = the first): motors 0…1, surfaces −1…1; 0 when not reported."""
        if channel < len(self.controls) and self.counts.get("HIL_ACTUATOR_CONTROLS", 0) + self.counts.get("ACTUATOR_OUTPUT_STATUS", 0):
            v = self.controls[channel]
            return max(-1.0, min(1.0, v)) if surface else max(0.0, min(1.0, v))
        if channel < len(self.pwm) and self.pwm[channel] > 0:
            us = self.pwm[channel]
            return max(-1.0, min(1.0, (us - 1500.0) / 500.0)) if surface else max(0.0, min(1.0, (us - 1000.0) / 1000.0))
        return 0.0

    def sim_ground_alt(self, alt):
        """The simulator's ground level under a first position at `alt`: the aircraft's own altitude while it is
        disarmed (it stands on it), else the altitude less the firmware's height above home."""
        if self.armed and self.est is not None:
            return alt - self.est["rel_alt"]
        return alt

    def osd(self, truth_pos, ground_alt, lines=(), warnings=()):
        """The OSD body from the firmware's own figures, like its OSD chip would show; where it reports none (no
        GLOBAL_POSITION_INT yet) the simulation truth stands in. lines: rows added after the bridge's own."""
        lat, lon, alt, vn, ve, vd = truth_pos
        e, v = self.est, self.vfr
        home = None
        if self.home is not None:
            home = bc.home_vector(self.home[0], self.home[1], e["lat"] if e else lat, e["lon"] if e else lon)
        climb = v["climb"] if v else (e["climb"] if e else -vd)
        rows = []
        if v:
            rows.append(f"THR {v['throttle']:3.0f}%")
            if self.vehicle_type in (1, 19, 20, 21, 22):
                rows.append(f"AS  {v['airspeed'] * 3.6:3.0f} km/h")
        rows.append(f"VS {climb:+5.1f} m/s")
        if self.gps:
            hd = "" if self.gps["hdop"] is None else f"  HDOP {self.gps['hdop']:.1f}"
            rows.append(f"GPS {GPS_FIX.get(self.gps['fix_type'], 'RTK')}{hd}")
        return osd_body(
            armed=self.armed, mode=self.mode or "?", armed_time=self.armed_time,
            vbat=self.volts if self.cells else None, cells=self.cells,
            amps=self.amps if self.cells else None, mah=self.mah,
            alt=e["rel_alt"] if e else alt - ground_alt, climb=climb,
            speed=v["groundspeed"] if v else (e["speed"] if e else math.hypot(vn, ve)),
            gps=self.gps, home=home, lines=rows + list(lines), warnings=warnings)


def choose_model(kind, autopilot, name):
    """(entity, [(output channel, spin sign)] per joint, ground clearance m) of a model: quad, hexa, plane or vtol."""
    if kind == "hexa":
        entity, signs, clear = bc.multirotor(name, bc.HEXA_X_PX4 if autopilot == "px4" else bc.HEXA_X_ARDUPILOT, arm=0.32)
        channels = range(6)
    elif kind == "plane":
        entity, signs, clear = bc.plane(name)
        channels = [3 if autopilot == "px4" else 2]                         # the throttle output
    elif kind == "vtol":
        entity, signs, clear = bc.plane(name, lift_rotors=[(x, y, s) for (x, y), (_, s) in
                                                           zip([(0.45, 0.5), (-0.45, -0.5), (0.45, -0.5), (-0.45, 0.5)], bc.QUAD_X)])
        channels = [7, 0, 1, 2, 3] if autopilot == "px4" else [2, 4, 5, 6, 7]   # forward motor, then the four lifting
    else:
        entity, signs, clear = bc.multirotor(name, bc.QUAD_X)
        channels = range(4)
    return entity, list(zip(channels, signs)), clear


# ---- the link to the firmware (its own thread: pymavlink blocks) ----

class Link(threading.Thread):
    def __init__(self, connect, state, demo=None):
        super().__init__(daemon=True)
        self.connect, self.state, self.demo = connect, state, demo
        self.stop = threading.Event()
        self.error = ""

    def run(self):
        os.environ.setdefault("MAVLINK20", "1")           # ids above 255 (ACTUATOR_OUTPUT_STATUS) need MAVLink 2
        try:
            from pymavlink import mavutil
        except ImportError:
            self.error = "the pymavlink package is missing: pip install pymavlink"
            return
        self.state.mode_name = mavutil.mode_string_v10
        mav = None
        asked = beat = 0.0
        while not self.stop.is_set():
            try:
                if mav is None:
                    mav = mavutil.mavlink_connection(self.connect, source_system=254, source_component=190)
                m = mav.recv_match(blocking=True, timeout=0.2)
                now = time.perf_counter()
                if m is not None and m.get_type() != "BAD_DATA" and m.get_srcComponent() in (0, 1):
                    with self.state.lock:
                        self.state.handle(m, now)
                    if not mav.target_system and m.get_type() == "HEARTBEAT" and self.state.autopilot:
                        mav.target_system, mav.target_component = m.get_srcSystem(), m.get_srcComponent()
                if now - beat > 1.0:                      # we are a ground station to it: links stream to one that talks
                    beat = now
                    mav.mav.heartbeat_send(mavutil.mavlink.MAV_TYPE_GCS, mavutil.mavlink.MAV_AUTOPILOT_INVALID, 0, 0, 0)
                if mav.target_system and now - asked > (5.0 if not self.state.source else 30.0):
                    asked = now
                    for msg_id, hz in WANTED.items():
                        mav.mav.command_long_send(mav.target_system, mav.target_component,
                                                  mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, 0,
                                                  msg_id, 1e6 / hz, 0, 0, 0, 0, 0)
                if self.demo and mav.target_system:
                    self.demo(mav, mavutil, self.state, now)
            except (OSError, EOFError) as e:              # the firmware is not up yet, or went away: try again
                self.error = f"{type(e).__name__}: {e}"
                mav = None
                time.sleep(1.0)
            else:
                self.error = ""


# ---- the publisher ----

def arguments(description, connect, extra=None):
    ap = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?", default=None, help="the world, default ws://127.0.0.1:9110/ or $ROTONYX_WORLD")
    ap.add_argument("--connect", default=connect, help=f"MAVLink address in pymavlink's form (default {connect})")
    ap.add_argument("--model", choices=["auto", "quad", "hexa", "plane", "vtol"], default="auto",
                    help="what to draw (auto: by the vehicle type in the firmware's heartbeat)")
    ap.add_argument("--origin", choices=["auto", "geo", "start"], default="auto",
                    help="geo: by latitude and longitude; start: the first position becomes the world's spawn point; "
                         "auto: geo within 30 km of the world's origin")
    ap.add_argument("--ground", choices=["snap", "msl"], default="snap",
                    help="snap: the simulator's ground level is put on the world's ground at the start point; "
                         "msl: altitudes above sea level as they are")
    ap.add_argument("--delay", type=float, default=None, metavar="S",
                    help="send 60 poses a second interpolated this far behind the stream, instead of passing each "
                         "sample on with its own time (default: only for the firmware's estimate, 0.08)")
    ap.add_argument("--rotor-rad-s", type=float, default=700.0, help="rotor speed drawn at full output, rad/s")
    ap.add_argument("--name", default=None, help="the entity's name")
    ap.add_argument("--seconds", type=float, default=0.0, help="stop after this long (0 = until Ctrl+C)")
    if extra:
        extra(ap)
    return ap


async def bridge(args, title, start_hint, demo=None, report=None):
    """Connect both sides and publish until stopped. start_hint(lat, lon, alt) -> the command that starts the
    simulator at that place. report: a dict that gets figures of the run (tests)."""
    from rotonyx_world import url_from_args
    state = MavState()
    link = Link(args.connect, state, demo)
    link.start()
    try:
        async with World.connect(args.url or url_from_args(), name=title) as w:
            place = bc.Placement(w.session, args.origin, args.ground)
            o = w.session["origin"]
            [spawn_down] = await w.height([place.spawn])
            lat, lon = bc.geo_at(o["lat"], o["lon"], *place.spawn)
            print(f"world: origin {o['lat']:.6f}, {o['lon']:.6f}, {o.get('alt', 0.0):.1f} m; to start the simulator at "
                  f"its spawn point:\n    {start_hint(lat, lon, o.get('alt', 0.0) - spawn_down)}")
            print(f"waiting for MAVLink on {args.connect} ...")
            waited = 0
            while True:
                with state.lock:
                    first = state.pos.v[-1] if len(state.pos) and len(state.att) else None
                if first is not None:
                    break
                await asyncio.sleep(0.25)
                waited += 1
                if waited % 20 == 0:
                    with state.lock:
                        seen = ", ".join(sorted(state.counts)) or "nothing"
                    print(f"  no position yet ({link.error or 'received: ' + seen})")
            for _ in range(30):                            # the heartbeat (firmware, vehicle type) comes once a second
                if state.autopilot:
                    break
                await asyncio.sleep(0.1)
            with state.lock:
                kind = args.model if args.model != "auto" else MODELS.get(state.vehicle_type)
                autopilot, source = state.autopilot, f"{state.source} ({state.source_message})"
                ground_alt = state.sim_ground_alt(first[2])
            if kind is None:
                print(f"vehicle type {state.vehicle_type} has no model here: drawn as a quadcopter (see --model)")
                kind = "quad"
            n, e = place.start(first[0], first[1])
            [down] = await w.height([(n, e)])
            place.ground(ground_alt, down)
            print(f"{autopilot or 'unknown firmware'}, {kind}; pose from the {source}")
            print(place.note)
            if source.startswith("estimate"):
                print("  the simulation truth is not in the stream: this is the firmware's own estimate (GPS and "
                      "attitude filter errors included)")
            entity, joints, clearance = choose_model(kind, autopilot, args.name or title)
            p0 = place.ned(*first[:3])
            [me] = await w.spawn([dict(entity, pose={"pos": [p0[0], p0[1], p0[2] - clearance]})])
            print("entity", me, "- C in the viewer switches to its FPV camera (the OSD is there); Ctrl+C ends")

            # Truth samples go on as they come, each stamped with its own time on the session clock: the viewer
            # interpolates between them. The estimate (position and attitude in different messages at different
            # rates) is interpolated here, a little behind, and sent 60 times a second.
            delay = args.delay if args.delay is not None else (0.0 if source.startswith("truth") else 0.08)
            agl, last, osd_at, height_at, sent = 0.0, None, 0.0, -1.0, 0
            async for t in w.ticks(HZ if delay > 0.0 else 2 * HZ):
                now = time.perf_counter()
                with state.lock:
                    at = now - delay if delay > 0.0 else state.pos.t[-1]
                    p, q = state.pos.at(at), state.att.at(at)
                    rates = [state.output(ch) * args.rotor_rad_s * sign for ch, sign in joints]
                    fresh = now - state.pos.t[-1]
                n, e, d = place.ned(*p[:3])
                if at != last:
                    last, sent = at, sent + 1
                    w.set_pose(me, (n, e, d - clearance), quat=q, joints=rates, vel=p[3:6])
                    await w.send_poses(w.session_time(at))
                if t - height_at >= 0.5:                   # the world's ground under the aircraft, twice a second
                    height_at = t
                    [down] = await w.height([(n, e)])
                    agl = down - d
                if t - osd_at >= 0.1:
                    osd_at = t
                    with state.lock:
                        body = state.osd(p, ground_alt, [f"AGL {agl:4.0f} m world", f"{autopilot.upper()} {source.split()[0]}"],
                                         ["NO DATA"] if fresh > 1.0 else [])
                    await bc.show_osd(w, me, body, q, bc.fpv_fov(entity))
                    if report is not None:
                        report.update(entity=me, pos=(n, e, d), quat=q, joints=rates, agl=agl, source=source, kind=kind,
                                      sent=sent, osd=body, place=place, delay=delay)
                if args.seconds and t > args.seconds:
                    break
    finally:
        link.stop.set()


def main(args, title, start_hint, demo=None):
    run(lambda: bridge(args, title, start_hint, demo))
