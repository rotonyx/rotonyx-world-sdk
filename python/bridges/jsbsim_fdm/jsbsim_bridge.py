#!/usr/bin/env python3
"""A JSBSim aircraft (a four-seat light aeroplane by default) flies in a Rotonyx world.

    python3 jsbsim_bridge.py                     # JSBSim runs inside this script (pip install jsbsim)
    python3 jsbsim_bridge.py --start ground      # ...from standstill on the world's ground
    python3 jsbsim_bridge.py --listen 5550       # ...or a JSBSim you run yourself sends its state here

Inside this script JSBSim starts at the world's spawn point and takes the world's ground height under the aircraft
as its terrain. Keys in the viewer (while you look at the aircraft):

    H              hold on/off. On (the start): it holds heading, height and speed by itself;
                   A / D bank it into a turn, W / S descend / climb, Down / Up slower / faster
    off:           W / S stick forward / back, A / D stick left / right, Q / E rudder, Down / Up throttle
    G              flaps, one notch more (after full: up)        B   wheel brakes on/off
    R              start over

Details: https://docs.rotonyx.com/components/bridge-jsbsim
"""
import argparse
import asyncio
import math
import os
import socket
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
import bridge_common as bc  # noqa: E402
import fgfdm  # noqa: E402
from rotonyx_world import World, run, url_from_args, yaw_quat  # noqa: E402
from rotonyx_osd import data as osd_body  # noqa: E402

HZ = 60
FT, KT = bc.FT, bc.KT
# The most each surface of the drawn model turns, rad (the stream carries them normalised).
ELEVATOR, AILERON, RUDDER, FLAP = math.radians(25), math.radians(18), math.radians(17), math.radians(30)
KEYS = [("stick_forward", "Nose down / descend", "W"), ("stick_back", "Nose up / climb", "S"),
        ("stick_left", "Roll / turn left", "A"), ("stick_right", "Roll / turn right", "D"),
        ("rudder_left", "Rudder left", "Q"), ("rudder_right", "Rudder right", "E"),
        ("more", "Throttle / speed up", "Up"), ("less", "Throttle / speed down", "Down"),
        ("hold", "Hold on / off", "H"), ("flaps", "Flaps", "G"), ("brakes", "Brakes", "B"), ("reset", "Start over", "R")]


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


class Flight:
    """JSBSim inside this process: one aircraft, stepped in real time. All figures out of it are SI."""

    def __init__(self, aircraft, lat, lon, ground_alt, heading_deg, start, agl=300.0, speed_kt=95.0):
        import jsbsim
        self.args = (aircraft, lat, lon, ground_alt, heading_deg, start, agl, speed_kt)
        fdm = self.fdm = jsbsim.FGFDMExec(None)
        fdm.set_debug_level(0)
        if not fdm.load_model(aircraft):
            raise SystemExit(f"JSBSim has no aircraft '{aircraft}'")
        fdm.set_dt(1.0 / 120.0)
        air = start == "air"
        fdm["ic/lat-geod-deg"], fdm["ic/long-gc-deg"] = lat, lon
        fdm["ic/terrain-elevation-ft"] = ground_alt / FT
        fdm["ic/h-agl-ft"] = (agl if air else 1.5) / FT
        fdm["ic/psi-true-deg"] = heading_deg
        fdm["ic/vc-kts"] = speed_kt if air else 0.0
        fdm["fcs/mixture-cmd-norm"] = 0.9
        fdm.run_ic()
        fdm["propulsion/set-running"] = -1                       # every engine running
        self.hold = air
        self.brakes = not air
        self.flaps = 0.0
        self.throttle = 0.0
        if air:
            try:
                fdm["simulation/do_simple_trim"] = 1            # straight and level at this speed
            except Exception:                                    # no trim found: the hold flies it out anyway
                fdm["fcs/throttle-cmd-norm"] = 0.7
            self.throttle = fdm["fcs/throttle-cmd-norm"]
        self.trim_aileron = fdm["fcs/aileron-cmd-norm"]
        self.stick = [0.0, 0.0, 0.0]                             # the pilot's elevator, aileron, rudder, −1…1
        self.want_heading, self.want_alt, self.want_speed = math.radians(heading_deg), ground_alt + agl, speed_kt * KT
        self._e_int, self._t_int, self.trim_elevator = 0.0, self.throttle, 0.0
        self.time, self._owed = 0.0, 0.0

    def restart(self):
        self.__init__(*self.args)

    def set_terrain(self, alt):
        """The world's ground under the aircraft, m above sea level: JSBSim's wheels stand on it."""
        self.fdm["position/terrain-elevation-asl-ft"] = alt / FT

    def step(self, keys, dt):
        """Fly dt seconds. keys: the set of actions held down now."""
        f = self.fdm
        k = lambda a: 1.0 if a in keys else 0.0                                              # noqa: E731
        pitch_in, roll_in = k("stick_back") - k("stick_forward"), k("stick_right") - k("stick_left")
        updown = k("more") - k("less")
        roll, yaw = f["attitude/phi-rad"], f["attitude/psi-rad"]
        alt, climb, speed = f["position/h-sl-ft"] * FT, f["velocities/h-dot-fps"] * FT, f["velocities/vc-kts"] * KT
        if self.hold:
            # Roll: the keys ask for a bank, otherwise the bank that turns to the wanted heading.
            if roll_in:
                want_roll, self.want_heading = math.radians(25) * roll_in, yaw
            else:
                want_roll = clamp(1.2 * math.remainder(self.want_heading - yaw, 2 * math.pi), -0.44, 0.44)
            aileron = self.trim_aileron + 1.0 * (want_roll - roll) - 0.2 * f["velocities/p-rad_sec"]
            # Height: the keys ask for a climb rate, otherwise the rate that brings it back to the wanted height.
            if pitch_in:
                want_climb, self.want_alt = 4.0 * pitch_in, alt
            else:
                want_climb = clamp(0.25 * (self.want_alt - alt), -4.0, 4.0)
            want_climb -= 0.5 * max(0.0, self.want_speed - speed - 3.0)       # too slow: speed first, height after
            err = climb - want_climb                                    # + : too fast upwards -> stick forward
            self._e_int = clamp(self._e_int + 0.02 * err * dt, -1.0, 1.0)
            elevator = self._e_int + 0.04 * err + 0.25 * f["velocities/q-rad_sec"]
            self.want_speed = clamp(self.want_speed + 5.0 * updown * dt, 36.0, 65.0)
            self._t_int = clamp(self._t_int + 0.01 * (self.want_speed - speed) * dt, 0.0, 1.0)
            self.throttle = clamp(self._t_int + 0.06 * (self.want_speed - speed), 0.0, 1.0)
            self.trim_elevator = elevator
            rudder = 0.0
        else:
            # By hand: a key moves the stick towards its stop, letting go centres it.
            for i, want in enumerate((-pitch_in, roll_in, k("rudder_right") - k("rudder_left"))):
                self.stick[i] += clamp(want - self.stick[i], -2.5 * dt, 2.5 * dt)
            elevator, aileron, rudder = self.trim_elevator + 0.6 * self.stick[0], self.trim_aileron + 0.4 * self.stick[1], self.stick[2]
            self.throttle = clamp(self.throttle + 0.4 * updown * dt, 0.0, 1.0)
            self.want_heading, self.want_alt, self.want_speed = yaw, alt, clamp(speed, 36.0, 65.0)
        f["fcs/elevator-cmd-norm"], f["fcs/aileron-cmd-norm"] = clamp(elevator, -1, 1), clamp(aileron, -1, 1)
        f["fcs/rudder-cmd-norm"], f["fcs/throttle-cmd-norm"] = rudder, self.throttle
        f["fcs/flap-cmd-norm"] = self.flaps
        for b in ("left", "right"):
            f[f"fcs/{b}-brake-cmd-norm"] = 1.0 if self.brakes else 0.0
        self._owed += dt                                  # whole 1/120 s steps; the rest is carried to the next call
        steps = int(self._owed * 120.0 + 1e-9)
        for _ in range(steps):
            f.run()
        self._owed -= steps / 120.0
        self.time += steps / 120.0

    def press(self, action):
        if action == "hold":
            self.hold = not self.hold
            self._e_int, self._t_int = self.trim_elevator, self.throttle     # the hold takes over from where the pilot is
        elif action == "flaps":
            self.flaps = 0.0 if self.flaps > 0.99 else self.flaps + 1.0 / 3.0
        elif action == "brakes":
            self.brakes = not self.brakes

    def state(self):
        f = self.fdm
        return {"lat": f["position/lat-geod-deg"], "lon": f["position/long-gc-deg"], "alt": f["position/h-sl-ft"] * FT,
                "agl": f["position/h-agl-ft"] * FT,
                "quat": tuple(yaw_quat(f["attitude/psi-rad"], f["attitude/theta-rad"], f["attitude/phi-rad"])),
                "vel": (f["velocities/v-north-fps"] * FT, f["velocities/v-east-fps"] * FT, f["velocities/v-down-fps"] * FT),
                "airspeed": f["velocities/vc-kts"] * KT, "climb": f["velocities/h-dot-fps"] * FT,
                "rpm": f["propulsion/engine/propeller-rpm"], "throttle": f["fcs/throttle-pos-norm"],
                "elevator": f["fcs/elevator-pos-norm"], "rudder": f["fcs/rudder-pos-norm"],
                "left_aileron": f["fcs/left-aileron-pos-norm"], "right_aileron": -f["fcs/right-aileron-pos-norm"],
                "flap": f["fcs/flap-pos-norm"], "on_ground": f["gear/unit[1]/WOW"] > 0.5,
                "fuel_kg": f["propulsion/total-fuel-lbs"] * 0.4536, "running": f["propulsion/engine/set-running"] > 0.5}


class Listener(threading.Thread):
    """A JSBSim somewhere else sends FlightGear native FDM packets to our UDP port. Samples are kept with their
    arrival times and drawn a little behind, interpolated."""

    def __init__(self, port, bind="0.0.0.0"):
        super().__init__(daemon=True)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((bind, port))
        self.sock.settimeout(0.5)
        self.lock = threading.Lock()
        self.pos, self.att = bc.Track(bc.vec_lerp), bc.Track(bc.quat_nlerp)
        self.last, self.bad, self.stop, self.clock = None, 0, threading.Event(), bc.ArrivalClock()

    def feed(self, data, now):
        s = fgfdm.parse(data)
        if s is None:
            self.bad += 1
            return
        with self.lock:
            now = self.clock.local(now)                   # the packets carry no usable time: arrival, evened out
            self.pos.add(now, (math.degrees(s["lat"]), math.degrees(s["lon"]), s["alt"], *s["vel"]))
            self.att.add(now, tuple(yaw_quat(s["yaw"], s["pitch"], s["roll"])))
            self.last = s

    def run(self):
        while not self.stop.is_set():
            try:
                data, _ = self.sock.recvfrom(2048)
            except socket.timeout:
                continue
            self.feed(data, time.perf_counter())

    def state(self, at=None):
        """The state at a moment of this computer's clock (interpolated), or the newest sample; "t" is its time."""
        with self.lock:
            if not len(self.pos):
                return None
            at = self.pos.t[-1] if at is None else at
            p, q, s = self.pos.at(at), self.att.at(at), self.last
            return dict(s, t=at, lat=p[0], lon=p[1], alt=p[2], vel=p[3:6], quat=q, rpm=s["rpm"][0] if s["rpm"] else 0.0,
                        flap=s["left_flap"], throttle=None, fuel_kg=None, running=bool(s["rpm"] and s["rpm"][0] > 50),
                        age=time.perf_counter() - self.pos.t[-1])


def joints(s):
    """Joint values of bridge_common.light_aircraft from a state."""
    return [s["rpm"] * 2 * math.pi / 60.0, s["elevator"] * ELEVATOR, s["rudder"] * RUDDER,
            s["left_aileron"] * AILERON, s["right_aileron"] * AILERON, s["flap"] * FLAP, s["flap"] * FLAP]


def osd(s, flight, start, armed_time, world_agl):
    """The OSD of the pilot's camera. JSBSim has no GPS receiver, battery or flight modes of its own: the position is
    the true one (shown as a 12-satellite fix), there is no battery line, the mode line says who flies."""
    mode = "EXTERNAL" if flight is None else ("HOLD" if flight.hold else "MANUAL")
    lines = [f"IAS {s['airspeed'] / KT:3.0f} kt", f"VS {s['climb']:+5.1f} m/s"]
    if s["throttle"] is not None:
        lines.append(f"THR {s['throttle'] * 100:3.0f}%")
    lines += [f"RPM {s['rpm']:4.0f}", f"FLAPS {s['flap'] * 100:3.0f}%"]
    if s["fuel_kg"] is not None:
        lines.append(f"FUEL {s['fuel_kg']:3.0f} kg")
    lines.append(f"AGL {world_agl:4.0f} m world")
    if flight is not None:
        if flight.hold:
            lines.append(f"HOLD {math.degrees(flight.want_heading) % 360:03.0f}  {flight.want_alt - start[2]:.0f} m  "
                         f"{flight.want_speed / KT:.0f} kt")
        if flight.brakes:
            lines.append("BRAKES")
    warn = "NO DATA" if s.get("age", 0.0) > 1.0 else ("STALL" if not s["on_ground"] and s["airspeed"] < 44 * KT and flight else "")
    return osd_body(armed=s["running"], mode=mode, alt=s["alt"] - start[2], climb=s["climb"],
                    speed=math.hypot(s["vel"][0], s["vel"][1]), armed_time=armed_time,
                    gps={"sats": 12, "fix": True, "lat": s["lat"], "lon": s["lon"]},
                    home=bc.home_vector(start[0], start[1], s["lat"], s["lon"]), lines=lines,
                    warnings=[warn] if warn else [])


async def bridge(args, report=None):
    async with World.connect(args.url or url_from_args(), name="JSBSim") as w:
        o = w.session["origin"]
        sp = w.session.get("spawn") or {}
        spawn = (float(sp.get("n", 0.0)), float(sp.get("e", 0.0)))
        heading = args.heading if args.heading is not None else float(sp.get("yaw_deg", 0.0))
        [down] = await w.height([spawn])
        lat0, lon0 = bc.geo_at(o["lat"], o["lon"], *spawn)
        ground_alt = o.get("alt", 0.0) - down
        flight = listener = None
        if args.listen:
            listener = Listener(args.listen)
            listener.start()
            place = bc.Placement(w.session, args.origin, args.ground)
            print(f"world: origin {o['lat']:.6f}, {o['lon']:.6f}; its spawn point is {lat0:.6f}, {lon0:.6f}, ground "
                  f"{ground_alt:.1f} m above sea level: start JSBSim there")
            print(f"waiting for native FDM packets on UDP {args.listen} ...")
            while (s := listener.state()) is None:
                await asyncio.sleep(0.25)
            n, e = place.start(s["lat"], s["lon"])
            [down] = await w.height([(n, e)])
            place.ground(s["alt"] - s["agl"], down)
            print(place.note)
        else:
            try:
                flight = Flight(args.aircraft, lat0, lon0, ground_alt, heading, args.start, args.agl, args.speed)
            except ImportError:
                raise SystemExit("the jsbsim package is missing: pip install jsbsim   (or use --listen PORT)")
            place = bc.Placement(w.session, "geo", "msl")
            place.start(lat0, lon0)
            place.ground(ground_alt, down)
            s = flight.state()
            print(f"JSBSim {args.aircraft} at the world's spawn point {lat0:.6f}, {lon0:.6f}, ground {ground_alt:.1f} m; "
                  f"{'in the air, holding' if args.start == 'air' else 'on the ground, brakes on (B), throttle Up'}")
        start = (s["lat"], s["lon"], s["alt"] if s["on_ground"] else s["alt"] - s["agl"])   # heights on the OSD: from here
        entity = dict(bc.light_aircraft(args.name), inputs=[] if listener else [
            {"action": a, "label": label, "key": key} for a, label, key in KEYS])
        [me] = await w.spawn([dict(entity, pose={"pos": list(place.ned(s["lat"], s["lon"], s["alt"])), "quat": list(s["quat"])})])
        print("entity", me, "- C in the viewer switches to the pilot's seat (the OSD is there); Ctrl+C ends")

        keys = set()

        def on_input(m):
            a = m.get("action")
            if not a or flight is None:
                return
            if m.get("state") == "press" and a in ("hold", "flaps", "brakes"):
                flight.press(a)
            elif m.get("state") == "press" and a == "reset":
                keys.add("reset")
            elif a not in ("hold", "flaps", "brakes", "reset"):
                (keys.add if m["state"] != "release" else keys.discard)(a)
        w.on("input", on_input)

        # With --listen each packet goes on as it comes, stamped with its own time on the session clock (the viewer
        # interpolates between them); --delay interpolates here instead and sends 60 poses a second.
        direct = listener is not None and args.delay <= 0.0
        world_agl, flying_since, t_last, last, osd_at, height_at, epoch = 0.0, None, None, None, 0.0, -1.0, None
        async for t in w.ticks(2 * HZ if direct else HZ):
            if flight is not None:
                if "reset" in keys:
                    keys.discard("reset")
                    flight.restart()
                dt = 1.0 / HZ if t_last is None else min(t - t_last, 0.1)
                # The pose's time is JSBSim's own time on the session clock: it runs with ours, in 1/120 s steps.
                epoch = epoch + dt if epoch is not None and abs(w.session_time() - epoch - dt) < 0.05 else w.session_time()
                flight.step(keys, dt)
                t_last = t
                s = flight.state()
                stamp = epoch - flight._owed
            else:
                s = listener.state(None if direct else time.perf_counter() - args.delay) or s
                stamp = w.session_time(s["t"])
            n, e, d = place.ned(s["lat"], s["lon"], s["alt"])
            if flight is not None or s["t"] != last:
                last = s.get("t")
                w.set_pose(me, (n, e, d), quat=s["quat"], joints=joints(s), vel=s["vel"])
                await w.send_poses(stamp)
            if t - height_at >= 0.25:                            # the world's ground under the aircraft, 4 Hz
                height_at = t
                [down] = await w.height([(n, e)])
                world_agl = down - d
                if flight is not None:
                    flight.set_terrain(o.get("alt", 0.0) - down)
            if t - osd_at >= 0.1:
                osd_at = t
                if s["running"] and flying_since is None:
                    flying_since = t
                body = osd(s, flight, start, t - flying_since if flying_since is not None else 0.0, world_agl)
                await bc.show_osd(w, me, body, s["quat"], bc.fpv_fov(entity))
                if report is not None:
                    report.update(entity=me, state=s, pos=(n, e, d), osd=body, world_agl=world_agl, flight=flight, place=place)
            if args.seconds and t > args.seconds:
                break
        if listener:
            listener.stop.set()


def arguments():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?", default=None, help="the world, default ws://127.0.0.1:9110/ or $ROTONYX_WORLD")
    ap.add_argument("--aircraft", default="c172p", help="a JSBSim aircraft name (the drawn model stays a light aeroplane)")
    ap.add_argument("--start", choices=["air", "ground"], default="air")
    ap.add_argument("--agl", type=float, default=300.0, help="m above the ground at an air start")
    ap.add_argument("--speed", type=float, default=95.0, help="knots at an air start")
    ap.add_argument("--heading", type=float, default=None, help="degrees (default: the spawn point's)")
    ap.add_argument("--listen", type=int, default=0, metavar="PORT",
                    help="do not run JSBSim here: take native FDM packets (version 24) on this UDP port")
    ap.add_argument("--origin", choices=["auto", "geo", "start"], default="auto", help="with --listen: see the docs")
    ap.add_argument("--ground", choices=["snap", "msl"], default="snap", help="with --listen: see the docs")
    ap.add_argument("--delay", type=float, default=0.0, metavar="S",
                    help="with --listen: send 60 poses a second interpolated this far behind the stream, instead of "
                         "passing each packet on with its own time")
    ap.add_argument("--name", default="JSBSim aircraft")
    ap.add_argument("--seconds", type=float, default=0.0, help="stop after this long (0 = until Ctrl+C)")
    return ap


def cli():
    """The command rotonyx-jsbsim of the installed package."""
    args = arguments().parse_args()
    run(lambda: bridge(args))


if __name__ == "__main__":
    cli()
