#!/usr/bin/env python3
"""Test of the simulator bridges (python/bridges) without any simulator: synthetic streams in, the world's view out.

Part 1 needs nothing but the code: placement, interpolation, the native FDM packet, MAVLink parsing (PX4-style
truth, ArduPilot-style truth, a stream with estimates only) from frames encoded and decoded by pymavlink.
Part 2 starts rotonyx-world-server and runs each bridge against a fake simulator on UDP, with a viewer made with
the SDK looking through the FPV camera: poses must flow and follow the fake flight, the OSD must come for that
camera only. JSBSim inside the script is tested when the `jsbsim` package is there.

    python/tests/bridges_test.py [--host-bin PATH] [--no-host]     # exit code 0 = all checks passed
"""
import argparse
import asyncio
import math
import os
import random
import re
import socket
import subprocess
import sys
import threading
import time

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
for _p in ("python", "python/bridges", "python/bridges/jsbsim_fdm"):
    sys.path.insert(0, os.path.join(ROOT, _p))
os.environ.setdefault("MAVLINK20", "1")
import bridge_common as bc  # noqa: E402
import fgfdm  # noqa: E402
import jsbsim_bridge  # noqa: E402
import mavlink_bridge  # noqa: E402
from rotonyx_world import World, decode_pose_frame, yaw_quat  # noqa: E402

try:
    from pymavlink import mavutil
    from pymavlink.dialects.v20 import ardupilotmega as mav2
except ImportError:
    mavutil = mav2 = None
try:
    import jsbsim  # noqa: F401
    HAVE_JSBSIM = True
except ImportError:
    HAVE_JSBSIM = False

ok = True
FAR = (-35.363262, 149.165237, 584.0)   # a simulator left at some default home, far from the world's place


def check(cond, what):
    global ok
    print(("  ok    " if cond else "  FAIL  ") + what)
    ok = ok and bool(cond)


# ---- a fake flight: north at 5 m/s, 10 m up, turning its nose 20 degrees a second ----

def fake_pose(t, home):
    lat, lon = bc.geo_at(home[0], home[1], 5.0 * t, 0.0)
    return lat, lon, home[2] + 10.0, yaw_quat(math.radians(20.0 * t), 0.05, 0.1)


def px4_messages(m, t, home, armed=True):
    """What PX4 in SIH mode says at time t (s): truth and actuators every call, the rest once a second."""
    lat, lon, alt, q = fake_pose(t, home)
    out = [m.MAVLink_hil_state_quaternion_message(int(t * 1e6) + 5_000_000, q, 0, 0, math.radians(20), int(lat * 1e7),
                                                  int(lon * 1e7), int(alt * 1000), 500, 0, 0, 0, 0, 0, 0, 0),
           m.MAVLink_hil_actuator_controls_message(int(t * 1e6), [0.5, 0.6, 0.7, 0.8] + [0.0] * 12, 129, 0)]
    if int(t * 50) % 50 == 0:
        out += [m.MAVLink_heartbeat_message(2, 12, 29 | (128 if armed else 0), 0x00030000, 4, 3),   # quad, PX4, position mode
                m.MAVLink_sys_status_message(0, 0, 0, 0, 16200, 1250, 90, 0, 0, 0, 0, 0, 0),
                m.MAVLink_battery_status_message(0, 1, 1, 300, [4050] * 4 + [65535] * 6, 1250, 321, -1, 90),
                m.MAVLink_gps_raw_int_message(int(t * 1e6), 3, int(lat * 1e7), int(lon * 1e7), int(alt * 1000), 80, 120,
                                              500, 0, 14),
                m.MAVLink_global_position_int_message(int(t * 1e3), int(lat * 1e7), int(lon * 1e7), int(alt * 1000),
                                                      9800, 498, 0, -20, 0),
                m.MAVLink_vfr_hud_message(5.1, 4.98, 0, 55, alt, 0.2),
                m.MAVLink_home_position_message(int(home[0] * 1e7), int(home[1] * 1e7), int(home[2] * 1000), 0, 0, 0,
                                                [1, 0, 0, 0], 0, 0, 0)]
    return out


def ardupilot_messages(m, t, home):
    lat, lon, alt, q = fake_pose(t, home)
    out = [m.MAVLink_sim_state_message(q[0], q[1], q[2], q[3], 0, 0, 0, 0, 0, 0, 0, 0, 0, lat * 1e7, lon * 1e7, alt,
                                       0, 0, 5.0, 0.0, 0.0, int(lat * 1e7), int(lon * 1e7)),
           m.MAVLink_servo_output_raw_message(int(t * 1e6), 0, 1500, 1600, 1700, 1800, 0, 0, 0, 0)]
    if int(t * 50) % 50 == 0:
        out += [m.MAVLink_heartbeat_message(2, 3, 89 | 128, 4, 4, 3),                               # quad, GUIDED
                m.MAVLink_sys_status_message(0, 0, 0, 0, 12400, 2100, 80, 0, 0, 0, 0, 0, 0),
                m.MAVLink_gps_raw_int_message(int(t * 1e6), 6, int(lat * 1e7), int(lon * 1e7), int(alt * 1000), 121, 200,
                                              500, 0, 10),
                m.MAVLink_global_position_int_message(int(t * 1e3), int(lat * 1e7), int(lon * 1e7), int(alt * 1000),
                                                      10000, 500, 0, 0, 0)]
    return out


def through_the_wire(messages):
    """Encode with one MAVLink endpoint, decode with another: the bytes a firmware would send."""
    tx, rx = mav2.MAVLink(None, srcSystem=1, srcComponent=1), mav2.MAVLink(None)
    rx.robust_parsing = True
    return [d for msg in messages for d in (rx.parse_buffer(msg.pack(tx)) or [])]


# ---- part 1: no world, no simulator ----

def test_common():
    print("1. placement and interpolation")
    lat, lon = bc.geo_at(55.75, 37.61, 1234.0, -567.0)
    n, e = bc.geo_offset(55.75, 37.61, lat, lon)
    check(abs(n - 1234.0) < 1e-6 and abs(e + 567.0) < 1e-6, "metres -> degrees -> metres comes back")
    tr = bc.Track(bc.vec_lerp)
    for k in range(5):
        tr.add(k * 0.02, (k * 1.0,))
    check(abs(tr.at(0.05)[0] - 2.5) < 1e-9, "a track interpolates between samples")
    check(tr.at(-1.0)[0] == 0.0 and tr.at(9.0)[0] == 4.0, "and never extrapolates past its ends")
    tr.add(0.03, (99.0,))
    check(tr.at(0.08)[0] == 4.0, "a sample older than the newest is dropped")
    ck = bc.StampClock()
    locals_ = [ck.local(100.0 + k * 0.02, 5.0 + k * 0.02 + random.Random(k).uniform(0.0, 0.015)) for k in range(200)]
    steps = [b - a for a, b in zip(locals_[20:], locals_[21:])]
    check(max(abs(s - 0.02) for s in steps) < 0.002, f"stamps keep their spacing under 15 ms arrival jitter ({max(steps):.4f} s)")
    ac, rnd = bc.ArrivalClock(), random.Random(3)
    locals_ = [ac.local(7.0 + k * 0.02 + rnd.gauss(0.0, 0.003)) for k in range(400)]
    steps = [b - a for a, b in zip(locals_[150:], locals_[151:])]
    check(max(abs(s - 0.02) for s in steps) < 0.0012, f"a stream without stamps: 3 ms arrival jitter evened out to "
          f"{max(abs(s - 0.02) for s in steps) * 1000:.2f} ms")
    late = ac.local(7.0 + 400 * 0.02 + 1.0)
    check(abs(late - (7.0 + 400 * 0.02 + 1.0)) < 1e-9, "and a gap starts it afresh")
    fine, worst, jerk = bc.FinePosition(), 0.0, 0.0
    prev = None
    for k in range(300):                                  # 0.3 m/s north-east: 6 mm a sample, reported in 11 mm steps
        lat, lon = bc.geo_at(55.75, 37.61, 0.3 * k * 0.02, 0.3 * k * 0.02)
        got = fine.update(k * 0.02, round(lat * 1e7) * 1e-7, round(lon * 1e7) * 1e-7, 0.3, 0.3)
        if k > 50:
            worst = max(worst, math.hypot(*bc.geo_offset(lat, lon, *got)))
            jerk = max(jerk, abs(math.hypot(*bc.geo_offset(*prev, *got)) - 0.3 * 0.02 * math.sqrt(2)))
        prev = got
    check(worst < 0.008 and jerk < 0.0015, f"positions in 11 mm steps made continuous: {worst * 1000:.1f} mm off, "
          f"steps even within {jerk * 1000:.2f} mm")
    session = {"origin": {"lat": 55.75, "lon": 37.61, "alt": 150.0}, "spawn": {"n": 40.0, "e": -30.0}}
    p = bc.Placement(session, "auto", "snap")
    check(p.start(55.7501, 37.6102) != (40.0, -30.0) and p.origin_used == "geo", "near the world's origin: placed by coordinates")
    p.ground(152.0, -7.0)                       # the simulator's ground at 152 m, the world's at 157 m
    check(abs(p.ned(55.7501, 37.6102, 152.0)[2] + 7.0) < 1e-9, "snap: the simulator's ground level lands on the world's ground")
    p = bc.Placement(session, "auto", "msl")
    check(p.start(*FAR[:2]) == (40.0, -30.0) and p.origin_used == "start", "far away: the first position becomes the spawn point")
    p.ground(488.0, 0.0)
    n, e, d = p.ned(*bc.geo_at(FAR[0], FAR[1], 100.0, 50.0), 500.0)
    check(abs(n - 140.0) < 0.01 and abs(e - 20.0) < 0.01 and abs(d + 350.0) < 1e-9, "and the flight is carried over relative to it; msl keeps altitudes")
    r, pt, y = bc.quat_euler(yaw_quat(1.0, 0.2, -0.3))
    check(abs(r + 0.3) < 1e-9 and abs(pt - 0.2) < 1e-9 and abs(y - 1.0) < 1e-9, "quaternion -> roll, pitch, yaw")
    for kind, ap, count in (("quad", "px4", 4), ("hexa", "px4", 6), ("hexa", "ardupilot", 6), ("plane", "px4", 1), ("vtol", "ardupilot", 5)):
        entity, joints, clear = mavlink_bridge.choose_model(kind, ap, "x")
        nj = sum(1 for nd in entity["nodes"] if "joint" in nd)
        check(nj == len(joints) == count and any(c["name"] == bc.FPV for c in entity["cameras"]) and clear > 0,
              f"model {kind} ({ap}): {nj} joints, an FPV camera")
    la = bc.light_aircraft("x")
    check(sum(1 for nd in la["nodes"] if "joint" in nd) == 7 == len(jsbsim_bridge.joints(
        {"rpm": 2300, "elevator": 0.1, "rudder": 0, "left_aileron": 0, "right_aileron": 0, "flap": 0})), "light aircraft: 7 joints")


def test_fgfdm():
    print("2. the native FDM packet")
    b = fgfdm.build(math.radians(55.75), math.radians(37.61), 450.0, roll=0.1, pitch=0.05, yaw=1.5, agl=300.0,
                    vel=(30.0, 40.0, -2.0), airspeed=50.0, climb=2.0, rpm=2300.0, elevator=-0.2, left_aileron=0.3,
                    right_aileron=-0.3, rudder=0.1, flap=0.33)
    s = fgfdm.parse(b)
    check(len(b) == fgfdm.SIZE == 408, "408 bytes")
    check(s and abs(math.degrees(s["lat"]) - 55.75) < 1e-9 and abs(s["alt"] - 450.0) < 1e-9 and abs(s["yaw"] - 1.5) < 1e-6
          and abs(s["vel"][1] - 40.0) < 1e-4 and abs(s["rpm"][0] - 2300.0) < 1e-3 and abs(s["left_flap"] - 0.33) < 1e-6
          and abs(s["elevator"] + 0.2) < 1e-6 and abs(s["rudder"] - 0.1) < 1e-6 and abs(s["airspeed"] - 50.0) < 1e-3,
          "position, attitude, velocity, engine and surfaces come back")
    check(fgfdm.parse(b[:100]) is None and fgfdm.parse(b"\0\0\0\x19" + b[4:]) is None, "a short packet or another version is refused")


def test_mavlink():
    print("3. MAVLink streams (encoded and decoded by pymavlink)")
    if mav2 is None:
        print("  skipped: no pymavlink")
        return
    # PX4-style: stamped truth, 50 Hz, arriving up to 15 ms late.
    st = mavlink_bridge.MavState(mavutil.mode_string_v10)
    rnd = random.Random(1)
    for k in range(150):
        t = k * 0.02
        for msg in through_the_wire(px4_messages(mav2, t, FAR)):
            st.handle(msg, 1000.0 + t + rnd.uniform(0.0, 0.015))
    check(st.autopilot == "px4" and st.vehicle_type == 2 and st.source == "truth" and st.source_message == "HIL_STATE_QUATERNION",
          f"PX4: truth from HIL_STATE_QUATERNION ({st.autopilot}, type {st.vehicle_type})")
    ns = [bc.geo_offset(FAR[0], FAR[1], *st.pos.at(1001.0 + k / 60.0)[:2])[0] for k in range(60)]
    steps = [b - a for a, b in zip(ns, ns[1:])]
    check(max(abs(s - 5.0 / 60.0) for s in steps) < 0.004, f"position steps even at 60 Hz in spite of the jitter "
          f"({min(steps) * 1000:.1f}…{max(steps) * 1000:.1f} mm, ideal 83.3)")
    yaws = [bc.quat_euler(st.att.at(1001.0 + k / 60.0))[2] for k in range(60)]
    ysteps = [math.degrees(math.remainder(b - a, 2 * math.pi)) for a, b in zip(yaws, yaws[1:])]
    check(max(abs(s - 20.0 / 60.0) for s in ysteps) < 0.03, f"attitude too ({min(ysteps):.3f}…{max(ysteps):.3f} deg, ideal 0.333)")
    check([round(st.output(c), 2) for c in range(4)] == [0.5, 0.6, 0.7, 0.8], "motor outputs from HIL_ACTUATOR_CONTROLS")
    o = st.osd(st.pos.v[-1], FAR[2], ["AGL   10 m world"])["osd"]
    lines = o["lines"]
    check(o["armed"] and o["mode"] == "POSITION" and mavlink_bridge.px4_mode(0x05040000) == "RETURN", f"OSD: armed, mode {o['mode']}")
    check(abs(o["vbat"] - 16.2) < 1e-6 and abs(o["cell"] - 4.05) < 1e-6 and abs(o["amps"] - 12.5) < 1e-6 and o["mah"] == 321,
          f"OSD: battery {o['vbat']} V, {o['cell']:.2f} V a cell, {o['amps']} A, {o['mah']} mAh")
    check(abs(o["alt"] - 9.8) < 1e-6 and abs(o["speed"] - 4.98) < 1e-4 and abs(o["climb"] - 0.2) < 1e-6, "OSD: height, speed, climb as the firmware reports them")
    check(o["gps"]["present"] and o["gps"]["fix"] and o["gps"]["sats"] == 14 and abs(o["gps"]["lat"] - st.pos.v[-1][0]) < 1e-4,
          "OSD: GPS fix, 14 satellites, coordinates")
    dist = 5.0 * (int(149 * 0.02 * 50) // 50)
    check(o["home"]["set"] and abs(o["home"]["distance"] - dist) < 0.5 and abs(o["home"]["direction_deg"] - 180.0) < 1.0,
          f"OSD: home {o['home']['distance']:.1f} m behind (bearing {o['home']['direction_deg']:.0f})")
    check(lines[0] == "THR  55%" and any("HDOP 0.8" in s for s in lines) and lines[-1] == "AGL   10 m world", f"OSD lines: {lines}")
    bare = mavlink_bridge.MavState().osd((0.0, 0.0, 10.0, 0.0, 0.0, 0.0), 0.0)["osd"]
    check("vbat" not in bare and "amps" not in bare and not bare["gps"]["present"], "no battery or GPS reported: no battery or GPS on the OSD")

    # ArduPilot-style: truth without stamps, PWM outputs.
    st = mavlink_bridge.MavState(mavutil.mode_string_v10)
    for k in range(100):
        for msg in through_the_wire(ardupilot_messages(mav2, k * 0.02, (55.75, 37.61, 150.0))):
            st.handle(msg, 50.0 + k * 0.02)
    check(st.autopilot == "ardupilot" and st.source_message == "SIM_STATE" and st.mode == "GUIDED", f"ArduPilot: truth from SIM_STATE, mode {st.mode}")
    lat, lon, alt, vn = st.pos.at(51.0)[:4]
    n, e = bc.geo_offset(55.75, 37.61, lat, lon)
    check(abs(n - 5.0) < 0.01 and abs(e) < 0.01 and abs(alt - 160.0) < 1e-6 and abs(vn - 5.0) < 1e-6, f"position 1 s in: {n:.2f} m north")
    check([round(st.output(c), 2) for c in range(4)] == [0.5, 0.6, 0.7, 0.8], "motor outputs from SERVO_OUTPUT_RAW")
    check(st.cells == 3 and st.osd(st.pos.v[-1], 150.0)["osd"]["gps"]["sats"] == 10, "OSD: a 3-cell pack, 10 satellites")

    # No truth in the stream: the firmware's own estimate is used, and truth takes over when it comes.
    st = mavlink_bridge.MavState()
    tx = mav2
    for k in range(50):
        t = k * 0.02
        lat, lon, alt, q = fake_pose(t, FAR)
        r, p, y = bc.quat_euler(q)
        for msg in through_the_wire([tx.MAVLink_attitude_message(int(t * 1e3), r, p, y, 0, 0, 0),
                                     tx.MAVLink_global_position_int_message(int(t * 1e3), int(lat * 1e7), int(lon * 1e7),
                                                                            int(alt * 1000), 10000, 500, 0, 0, 0)]):
            st.handle(msg, 10.0 + t)
    q = st.att.at(10.5)
    check(st.source == "estimate" and len(st.pos) == 50 and abs(bc.quat_euler(q)[2] - math.radians(10.0)) < 1e-3,
          "estimates only: pose from ATTITUDE + GLOBAL_POSITION_INT")
    for msg in through_the_wire(px4_messages(mav2, 1.0, FAR)):
        st.handle(msg, 11.0)
    check(st.source == "truth" and len(st.pos) == 1, "truth appears: the estimate is dropped")


# ---- part 2: a world, fake simulators, a viewer ----

async def watch(url, name, seconds, look=True):
    """Look at the entity `name` through its FPV camera (or in third person) and return what came."""
    got = {"frames": [], "osd": [], "hud": [], "entity": None}
    async with World.connect(url, name="viewer", roles=["viewer"]) as v:
        # The bridge's own OSD is a drawing on the 2D canvas for the FPV camera; "hud" = anything drawn for other views.
        v.on("overlay", lambda m: got["osd" if m.get("kind") == "canvas" and m.get("camera") == bc.FPV else "hud"].append(m))
        for _ in range(100):
            ids = [i for i, e in v.entities.items() if e.get("name") == name]
            if ids:
                break
            await asyncio.sleep(0.1)
        if not ids:
            return got
        got["entity"] = v.entities[ids[0]]
        await v.request({"type": "focus", "entity_id": ids[0], "camera": bc.FPV if look else ""})
        end = time.monotonic() + seconds
        last = None
        while time.monotonic() < end:
            await asyncio.sleep(0.004)
            p = v.poses.get(ids[0])
            if p is not None and p is not last:
                last = p
                got["frames"].append((time.monotonic(), p))
                got["clock"] = v.session_time() - p["t"]      # how far behind the session clock the newest pose is
    return got


def fake_sender(port, make, stop):
    """A fake firmware: MAVLink frames to UDP 127.0.0.1:port, 50 Hz."""
    tx = mav2.MAVLink(None, srcSystem=1, srcComponent=1)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    t0 = time.monotonic()
    k = 0
    while not stop.is_set():
        t = k * 0.02
        for msg in make(mav2, t):
            sock.sendto(msg.pack(tx), ("127.0.0.1", port))
        k += 1
        time.sleep(max(0.0, t0 + k * 0.02 - time.monotonic()))


def free_udp_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def texts(overlay):
    """Every text of a canvas drawing, groups included."""
    out = []

    def walk(items):
        for it in items:
            if it.get("type") == "text":
                out.append(it["text"])
            walk(it.get("items", []))
    walk(overlay["data"]["items"])
    return out


def check_view(got, third, title, joints, speed, even=0.03):
    e = got["entity"]
    check(e is not None and any(c["name"] == bc.FPV for c in e.get("cameras", [])), f"{title}: the viewer sees the entity with an FPV camera")
    if e is None:
        return
    fr = got["frames"]
    rate = (len(fr) - 1) / (fr[-1][0] - fr[0][0]) if len(fr) > 2 else 0.0
    check(45.0 < rate < 70.0, f"{title}: poses at {rate:.0f} Hz")
    check(-0.02 < got.get("clock", 9.0) < 0.15, f"{title}: stamped with session time ({got.get('clock', 9.0) * 1000:.0f} ms behind the viewer's clock)")
    by_stamp = [math.dist(a["pos"], b["pos"]) / (b["t"] - a["t"]) for (_, a), (_, b) in zip(fr[len(fr) // 4:], fr[len(fr) // 4 + 1:]) if b["t"] > a["t"]]
    if by_stamp and speed > 1.0:
        mean = sum(by_stamp) / len(by_stamp)
        spread = max(abs(x - mean) for x in by_stamp) / mean
        check(spread < even, f"{title}: by its time stamps the motion is even within {spread * 100:.1f} %")
    if len(fr) > 2:
        (ta, a), (tb, b) = fr[len(fr) // 4], fr[-1]
        v = math.dist(a["pos"], b["pos"]) / (tb - ta)
        check(abs(v - speed) < 0.15 * speed + 0.3, f"{title}: it moves at {v:.2f} m/s (the flight: {speed:.1f})")
        check(len(b["joints"]) == joints, f"{title}: {len(b['joints'])} joint values")
    check(len(got["osd"]) >= 10 and all(m["camera"] == bc.FPV for m in got["osd"]) and not got["hud"]
          and any(x.startswith("AGL") for x in texts(got["osd"][-1])) and got["osd"][-1]["data"].get("ttl") == 2.0,
          f"{title}: OSD drawn on the canvas of the FPV camera ({len(got['osd'])} drawings in view), with the owner's lines")
    check(not third["osd"] and not third["hud"], f"{title}: nothing drawn in third person")


async def test_world(url):
    if mav2 is not None:
        print("4. PX4-style stream -> the world (far from the world's origin: carried over to the spawn point)")
        for title, make, speed, source in (
                ("PX4 SIH", lambda m, t: px4_messages(m, t, FAR), 5.0, "HIL_STATE_QUATERNION"),
                ("ArduPilot SITL", None, 5.0, "SIM_STATE")):
            port, stop, report = free_udp_port(), threading.Event(), {}
            if make is None:
                print("5. ArduPilot-style stream -> the world (at the world's place: by coordinates)")
                async with World.connect(url, name="probe") as w:
                    o = w.session["origin"]
                home = (*bc.geo_at(o["lat"], o["lon"], 200.0, 100.0), o.get("alt", 0.0))
                make = lambda m, t: ardupilot_messages(m, t, home)                         # noqa: E731
            th = threading.Thread(target=fake_sender, args=(port, make, stop), daemon=True)
            th.start()
            args = mavlink_bridge.arguments("", f"udpin:127.0.0.1:{port}").parse_args([url, "--seconds", "7", "--name", title])
            br = asyncio.create_task(mavlink_bridge.bridge(args, title, lambda *a: "(test)", report=report))
            got = await watch(url, title, 3.0)
            third = await watch(url, title, 1.0, look=False)
            await br
            stop.set()
            check(source in report.get("source", ""), f"{title}: pose from {report.get('source')}")
            check_view(got, third, title, 4, speed)
            if got["osd"]:
                o = report["osd"]["osd"]
                drawn = " ".join(texts(got["osd"][-1]))
                check(o["mode"] in drawn and "ALT %.1f" % o["alt"] in drawn and "SAT %d" % o["gps"]["sats"] in drawn,
                      f"{title}: the drawing shows what the bridge knows ({o['mode']}, ALT {o['alt']:.1f}, SAT {o['gps']['sats']})")
                check(o["armed"] and o["gps"]["fix"] and o["vbat"] > 10 and o["alt"] is not None and report.get("delay") == 0.0, f"{title}: OSD says {o['mode']}, "
                      f"{o['vbat']:.1f} V, {o['gps']['sats']} sats, alt {o['alt']:.1f} m, {o['speed']:.1f} m/s")
            pl = report.get("place")
            if title == "PX4 SIH":
                check(pl and pl.origin_used == "start", "PX4 SIH: started far away, flown from the world's spawn point")
            else:
                n, e, _ = report["pos"]
                check(pl and pl.origin_used == "geo" and abs(e - 100.0) < 0.5 and 200.0 < n < 260.0, f"ArduPilot SITL: at its coordinates ({n:.0f} m N, {e:.0f} m E)")
    else:
        print("4-5. skipped: no pymavlink")

    print("6. native FDM packets -> the world (a JSBSim running elsewhere)")
    port, stop, report = free_udp_port(), threading.Event(), {}

    def fg_sender():
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        t0, k = time.monotonic(), 0
        while not stop.is_set():
            t = k / 60.0
            lat, lon = bc.geo_at(40.0, -105.0, 50.0 * t, 0.0)
            sock.sendto(fgfdm.build(math.radians(lat), math.radians(lon), 1900.0, yaw=0.0, agl=300.0, vel=(50.0, 0.0, 0.0),
                                    airspeed=48.0, rpm=2300.0, elevator=-0.1, flap=0.33), ("127.0.0.1", port))
            k += 1
            time.sleep(max(0.0, t0 + k / 60.0 - time.monotonic()))
    threading.Thread(target=fg_sender, daemon=True).start()
    args = jsbsim_bridge.arguments().parse_args([url, "--listen", str(port), "--seconds", "7", "--name", "fg"])
    br = asyncio.create_task(jsbsim_bridge.bridge(args, report))
    got = await watch(url, "fg", 3.0)
    third = await watch(url, "fg", 1.0, look=False)
    await br
    stop.set()
    check_view(got, third, "native FDM", 7, 50.0)
    if got["frames"]:
        j = got["frames"][-1][1]["joints"]
        check(abs(j[0] - 2300 * 2 * math.pi / 60) < 0.1 and j[1] < 0 and j[5] > 0.1, f"native FDM: propeller {j[0]:.0f} rad/s, elevator up, flaps down")
    check(abs(report.get("world_agl", 0.0) - 300.0) < 1.0, f"native FDM: its 300 m above ground is 300 m above the world's ground ({report.get('world_agl', 0):.1f})")

    print("7. JSBSim inside the bridge")
    if not HAVE_JSBSIM:
        print("  skipped: no jsbsim package")
        return
    report = {}
    args = jsbsim_bridge.arguments().parse_args([url, "--seconds", "8", "--name", "c172"])
    br = asyncio.create_task(jsbsim_bridge.bridge(args, report))
    got = await watch(url, "c172", 2.0)
    # Keys like the viewer sends them: D held for two seconds banks it into a turn.
    async with World.connect(url, name="viewer", roles=["viewer"]) as v:
        await asyncio.sleep(0.3)
        [eid] = [i for i, e in v.entities.items() if e.get("name") == "c172"]
        await v.request({"type": "focus", "entity_id": eid, "camera": bc.FPV})
        await v.send({"type": "input", "entity_id": eid, "action": "stick_right", "state": "press", "value": 1})
        await asyncio.sleep(2.5)
        roll = bc.quat_euler(report["state"]["quat"])[0]
        await v.send({"type": "input", "entity_id": eid, "action": "stick_right", "state": "release", "value": 0})
    third = await watch(url, "c172", 1.0, look=False)
    await br
    check_view(got, third, "JSBSim", 7, 95 * bc.KT)
    s = report["state"]
    check(math.degrees(roll) > 12.0, f"JSBSim: the D key banks it ({math.degrees(roll):.0f} deg)")
    check(abs(report["world_agl"] - s["agl"]) < 1.0 and 250.0 < s["agl"] < 350.0,
          f"JSBSim: its height above ground ({s['agl']:.0f} m) is the height above the world's ground ({report['world_agl']:.0f} m)")
    o = report["osd"]["osd"]
    check(o["mode"] == "HOLD" and o["armed"] and 40 < o["speed"] < 60 and o["gps"]["fix"] and "vbat" not in o, f"JSBSim: OSD says {o['mode']}, {o['speed']:.0f} m/s, alt {o['alt']:.0f} m")


def test_jsbsim_flight():
    print("8. JSBSim: the hold flies, the ground holds")
    if not HAVE_JSBSIM:
        print("  skipped: no jsbsim package")
        return
    f = jsbsim_bridge.Flight("c172p", 55.75, 37.61, 150.0, 90.0, "air")
    for _ in range(60 * 30):
        f.step(set(), 1 / 60)
    s = f.state()
    check(abs(s["alt"] - 450.0) < 3.0 and abs(s["airspeed"] / bc.KT - 95.0) < 3.0, f"30 s of hold: {s['alt']:.1f} m, {s['airspeed'] / bc.KT:.1f} kt")
    for _ in range(60 * 20):
        f.step({"stick_right"}, 1 / 60)
    for _ in range(60 * 20):
        f.step(set(), 1 / 60)
    r, _, y = bc.quat_euler(f.state()["quat"])
    check(abs(math.degrees(y) - 180.0) < 25.0 and abs(math.degrees(r)) < 3.0 and abs(f.state()["alt"] - 450.0) < 5.0,
          f"a 20 s turn to the right, then level again on {math.degrees(y) % 360:.0f} degrees")
    g = jsbsim_bridge.Flight("c172p", 55.75, 37.61, 150.0, 0.0, "ground")
    for _ in range(60 * 8):
        g.step(set(), 1 / 60)
    s = g.state()
    check(s["on_ground"] and 1.0 < s["agl"] < 1.6 and math.hypot(*s["vel"]) < 0.1, f"ground start: at rest on its wheels, origin {s['agl']:.2f} m up")
    g.set_terrain(140.0)
    for _ in range(60 * 6):
        g.step(set(), 1 / 60)
    s = g.state()
    check(s["on_ground"] and abs(s["alt"] - s["agl"] - 140.0) < 0.01 and s["agl"] < 1.6, f"the world's ground 10 m lower: it drops onto it ({s['alt']:.1f} m)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host-bin", default=os.environ.get("ROTONYX_WORLD_SERVER") or os.path.join(
        ROOT, "..", "rotonyx-world", "build", "debug", "apps", "world_server", "rotonyx-world-server"))
    ap.add_argument("--no-host", action="store_true", help="part 1 only")
    a = ap.parse_args()
    test_common()
    test_fgfdm()
    test_mavlink()
    test_jsbsim_flight()
    if not a.no_host:
        host = subprocess.Popen([a.host_bin, "--port", "0", "--status", "0"], stdout=subprocess.PIPE, text=True)
        try:
            m = re.search(r"ws://([\d.]+):(\d+)/", host.stdout.readline())
            url = f"ws://{m.group(1)}:{m.group(2)}/"
            print("host:", url)
            asyncio.run(test_world(url))
        finally:
            host.terminate()
            host.wait(5)
    print("ALL OK" if ok else "SOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
