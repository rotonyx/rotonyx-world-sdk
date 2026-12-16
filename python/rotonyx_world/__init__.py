"""Rotonyx World Python SDK: be a participant of a Rotonyx World session (protocol v1, docs/world-protocol.md).

    import asyncio
    from rotonyx_world import World, primitive, camera

    async def main():
        async with World.connect("ws://127.0.0.1:9110/", name="my script") as w:
            [box_id] = await w.spawn([{"name": "box", "model": primitive("box", [2, 1, 1], "#c0392b"),
                                       "pose": {"pos": [10, 0, -0.5]}}])
            async for t in w.ticks(30):          # 30 Hz until cancelled
                w.set_pose(box_id, (10 + t, 0, -0.5))
                await w.send_poses()             # one binary frame with every pose set since the last call

    asyncio.run(main())

Coordinates: metres NED (north, east, down) from the session origin; yaw in radians (0 = north, clockwise seen from
above). Requires the `websockets` package.
"""
import asyncio
import json
import math
import os
import struct
import time
import zlib

import websockets
import websockets.exceptions  # not loaded by "import websockets" alone in new versions

__version__ = "0.2.0"    # of this package (pip), = the world release it goes with; VERSION below is the protocol's

PROTOCOL = "rotonyx/world"
VERSION = 1
POSE_MAGIC = 0x50575452
CHUNK_MAGIC = 0x43575452   # 'RTWC': a chunk of the world (protocol section 9)


class WorldError(Exception):
    """An error message from the host: .code is the protocol error code (bad_message, not_owner, limit, ...)."""

    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code


def yaw_quat(yaw, pitch=0.0, roll=0.0):
    """Quaternion [w, x, y, z] body FRD -> NED from yaw, pitch, roll (rad, ZYX order)."""
    cy, sy = math.cos(yaw / 2), math.sin(yaw / 2)
    cp, sp = math.cos(pitch / 2), math.sin(pitch / 2)
    cr, sr = math.cos(roll / 2), math.sin(roll / 2)
    return [cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy]


def primitive(shape, size, color="#808080"):
    """Model: box / sphere / cylinder / capsule, size [x, y, z] m in the entity's FRD axes."""
    return {"primitive": {"shape": shape, "size": list(size), "color": color}}


def box_solid(size, top=None, mass_kg=None, center=(0.0, 0.0)):
    """Solid of a box for other participants' physics and for rays: size [x, y, z] m in the entity's axes
    (x forward, y right, z down). top: z of the top face (default -z/2, i.e. the box is centred on the origin).
    mass_kg: the entity's mass, told to whoever hits it (they decide how hard to push). center: (x, y) offset."""
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2]
    cx, cy = center
    zt = -hz / 2 if top is None else top
    s = {"convexes": [[[1, 0, 0, cx + hx], [-1, 0, 0, -cx + hx], [0, 1, 0, cy + hy], [0, -1, 0, -cy + hy],
                       [0, 0, 1, zt + hz], [0, 0, -1, -zt]]]}
    if mass_kg is not None:
        s["mass_kg"] = mass_kg
    return s


def axis_quat(axis, angle):
    """Quaternion [w, x, y, z] of a turn by angle (rad) about axis (x forward, y right, z down)."""
    n = math.sqrt(sum(a * a for a in axis)) or 1.0
    s = math.sin(angle / 2) / n
    return [math.cos(angle / 2), axis[0] * s, axis[1] * s, axis[2] * s]


def node(name, pos=(0, 0, 0), parent="", model=None, joint=None, axis=(0, 0, 1), quat=None):
    """A named frame of an entity: pos in the parent's axes, optional own model (primitive(...) / gltf(...)) and joint
    ("hinge" angle rad, "slider" m, "spin" rate rad/s) about axis. Joint values go in set_pose(joints=[...]) in the
    order of the entity's joint nodes."""
    n = {"name": name, "pos": list(pos)}
    if parent:
        n["parent"] = parent
    if quat is not None:
        n["quat"] = list(quat)
    if model is not None:
        n["model"] = model
    if joint and joint != "fixed":
        n["joint"] = {"type": joint, "axis": list(axis)}
    return n


def gltf(path_or_url):
    """Model: a glTF/GLB file — a path on the viewer's machine or an http(s) URL. glTF axes (+Y up, -Z forward)."""
    if path_or_url.startswith(("http://", "https://", "file://", "res://")):
        return {"gltf": path_or_url}
    return {"gltf": os.path.abspath(path_or_url)}


# ---- the 2D canvas over the view (overlay kind "canvas"; docs/canvas.md) ----
# Your own drawing for whoever looks at your entity: an OSD, gauges, a cockpit. The world draws nothing of this kind
# by itself. At the top level x and y are shares of the screen (0..1, x right, y down); sizes, widths and radii are
# shares of the screen HEIGHT. Inside a group() everything is in shares of the screen height from the group's origin,
# so a drawing keeps its shape on any screen. Colours: "#rrggbb" or "#rrggbbaa". Items are drawn in their order.

def text(x, y, s, size=0.03, color="#ffffff", align="left", font="sans", outline=True):
    """Text; (x, y) is the start of its baseline (align: left, center, right — which point of the text x is).
    font: "sans", "mono", "mono-bold" (a mono character is 0.6 of `size` wide). outline: a dark edge around the
    letters, readable over any picture."""
    it = {"type": "text", "x": x, "y": y, "text": str(s), "size": size, "color": color, "align": align}
    if font != "sans":
        it["font"] = font
    if not outline:
        it["outline"] = False
    return it


def bar(x, y, w, h, value, color="#2ecc71"):
    """A frame filled from the left by value 0..1."""
    return {"type": "bar", "x": x, "y": y, "w": w, "h": h, "value": value, "color": color}


def rect(x, y, w, h, color="#ffffff", fill=False, width=0.002):
    return {"type": "rect", "x": x, "y": y, "w": w, "h": h, "color": color, "fill": fill, "width": width}


def line(x, y, x2, y2, color="#ffffff", width=0.002):
    return {"type": "line", "x": x, "y": y, "x2": x2, "y2": y2, "color": color, "width": width}


def polyline(points, color="#ffffff", width=0.002, closed=False):
    """A line through points: [(x, y), ...] or a flat [x, y, x, y, ...]; at most 512 points."""
    return {"type": "polyline", "points": _flat(points), "color": color, "width": width, "closed": closed}


def polygon(points, color="#ffffff"):
    """A filled shape: its outline as points (not self-crossing)."""
    return {"type": "polygon", "points": _flat(points), "color": color}


def circle(x, y, r, color="#ffffff", fill=False, width=0.002):
    return {"type": "circle", "x": x, "y": y, "r": r, "color": color, "fill": fill, "width": width}


def arc(x, y, r, start, end, color="#ffffff", width=0.002):
    """A part of a circle between two angles, degrees clockwise from "up" (a gauge's scale)."""
    return {"type": "arc", "x": x, "y": y, "r": r, "from": start, "to": end, "color": color, "width": width}


def image(x, y, src, w=0.0, h=0.0, color=None):
    """A picture with its top-left corner at (x, y). src: a file path on the viewer's computer, or the picture itself
    as "data:image/png;base64,..." (image_data(path) makes one; also jpeg, webp; at most 4 MB). Give w or h and the
    other follows the picture's proportions. color tints it (and "#ffffff80" makes it half transparent)."""
    it = {"type": "image", "x": x, "y": y, "src": src, "w": w, "h": h}
    if color is not None:
        it["color"] = color
    return it


def image_data(path):
    """A picture file as a data: source for image() — it travels inside the drawing, so keep it small (an icon, a
    gauge face) or send the drawing that carries it rarely."""
    import base64
    kind = {"png": "png", "jpg": "jpeg", "jpeg": "jpeg", "webp": "webp"}[os.path.splitext(path)[1][1:].lower()]
    with open(path, "rb") as f:
        return f"data:image/{kind};base64," + base64.b64encode(f.read()).decode()


def group(x, y, items, rotate=0.0, scale=1.0):
    """Items in a frame of their own: its origin at (x, y) of the parent, turned `rotate` degrees clockwise and
    scaled. Inside, x, y and all sizes are shares of the screen HEIGHT — a square stays a square. Anchor a group at a
    corner (0, 0), (1, 0), (0, 1), (1, 1) or the middle (0.5, 0.5) of the screen and draw around it."""
    it = {"type": "group", "x": x, "y": y, "items": list(items)}
    if rotate:
        it["rotate"] = rotate
    if scale != 1.0:
        it["scale"] = scale
    return it


def _flat(points):
    points = list(points)
    if points and isinstance(points[0], (tuple, list)):
        return [float(v) for p in points for v in p[:2]]
    return [float(v) for v in points]


def run(main):
    """asyncio.run(main()) that stops quietly on Ctrl+C (your entities leave the world with you) and says so in one
    line when the world closes or is not there."""
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nbye")
    except (websockets.exceptions.ConnectionClosed, ConnectionRefusedError, OSError) as e:
        print(f"the world is gone ({type(e).__name__}): is the viewer or the world host running?")


def url_from_args(default="ws://127.0.0.1:9110/"):
    """World URL from the command line (first argument) or ROTONYX_WORLD, else the local world."""
    import sys
    args = [a for a in sys.argv[1:] if a.startswith("ws://") or a.startswith("wss://")]
    return args[0] if args else os.environ.get("ROTONYX_WORLD", default)


def camera(name, pos=(0, 0, 0), fov_deg=60, node="", pitch_deg=0.0, effects=None, capture_mouse=False):
    """A camera on an entity: looks along +X (forward); pitch_deg > 0 tilts it up. capture_mouse: looking through it
    the viewer takes the mouse (hidden cursor, its movement comes to you as input axes mouse_x / mouse_y), like a
    shooter; subscribe(mouse=True) to get them."""
    p = math.radians(pitch_deg)
    c = {"name": name, "pos": list(pos), "quat": [math.cos(p / 2), 0.0, math.sin(p / 2), 0.0], "fov_deg": fov_deg}
    if node:
        c["node"] = node
    if effects:
        c["effects"] = effects
    if capture_mouse:
        c["capture_mouse"] = True
    return c


def interference(level=0.0, signal="analog"):
    """Camera effect "interference": radio-link noise on the picture. Put it in camera(effects=[...]) on a camera
    that can have it (a drone's video link); a camera without it is always clean (a driver's view, a CCTV camera).
    level 0..1 (0 clean, 1 no picture) is only the start: you, the owner, set the live level with
    World.set_interference. signal: "analog" (snow, torn lines) or "digital" (the picture breaks into blocks)."""
    return {"type": "interference", "level": level, "signal": signal}


def pose(pos, yaw=0.0):
    return {"pos": list(pos), "quat": yaw_quat(yaw)}


def copy(template, name, pos=(0, 0, 0), yaw=0.0):
    """A spawn item: a copy of a template defined with World.define."""
    return {"template": template, "name": name, "pose": pose(pos, yaw)}


class World:
    """One participant connection. Use `async with World.connect(...)`."""

    def __init__(self, url, name, roles):
        self.url, self.name, self.roles = url, name, roles
        self.ws = None
        self.participant = 0
        self.session = {}
        self.limits = {}
        self.entities = {}          # every entity of the session: id -> description (with owner)
        self.handlers = {"input": [], "action": [], "entities": [], "removed": [], "view": [], "overlay": [],
                         "effect": [], "weather": [], "time": [], "error": [], "push": [], "solids": [], "watch": [],
                         "chunks": [], "chunk": [], "contact": []}
        self.poses = {}             # other participants' entities: id -> latest {"t", "pos", "quat", "vel", "rate", "joints"}
        self._next = 0
        self._waiting = {}
        self._reader = None
        self._poses = {}            # id -> (pos, quat, joints, vel)
        self._t0 = time.perf_counter()
        self._clock = None          # session time - time.perf_counter(), from sync()
        self._tick_at = None        # the moment (time.perf_counter()) the current turn of ticks() stands for
        self._time_at = None        # (session time, time.perf_counter()) of the last word of time control
        self.time_rate = 1.0        # session seconds per real second
        self.paused = False         # session time stands still
        self._tasks = set()         # running coroutine handlers (kept so they are not garbage-collected)

    @classmethod
    def connect(cls, url="ws://127.0.0.1:9110/", name="python", roles=("publisher",), physics=None):
        """physics: who moves your entities that do not say it themselves — "owner" (you stream poses; the default),
        "server" (the server's built-in physics: gravity, the ground, the world, pushes) or "static" (they stay put)."""
        w = cls(url, name, list(roles))
        w._physics = physics
        return w

    async def __aenter__(self):
        self.ws = await websockets.connect(self.url, max_size=16 << 20)
        self._reader = asyncio.create_task(self._read())
        hello = {"type": "hello", "protocol": PROTOCOL, "version": VERSION, "name": self.name, "roles": self.roles}
        if getattr(self, "_physics", None):
            hello["version"] = 2
            hello["physics"] = self._physics
        w = await self.request(hello)
        self.participant = w["participant"]
        self.session = w["session"]
        self.limits = w["limits"]
        self.time_rate, self.paused = float(self.session.get("rate", 1.0)), bool(self.session.get("paused", False))
        try:
            await self.sync()
        except (WorldError, asyncio.TimeoutError):
            pass                            # a host without ping: pose frames keep this script's own clock
        return self

    async def __aexit__(self, *exc):
        await self.close()

    async def close(self):
        if self._reader:
            self._reader.cancel()
        if self.ws:
            await self.ws.close()

    # ---- the session clock ----

    async def sync(self, rounds=5):
        """Find the session clock: a few ping round trips, the quickest one counts (its answer sat in the middle of
        the trip, give or take half of it). Done once when connecting; call it again in a long run if the two
        computers' clocks drift. Returns the best round trip, s."""
        best = None
        for _ in range(rounds):
            t0 = time.perf_counter()
            m = await self.request({"type": "ping", "t": t0}, timeout=2.0)
            t1 = time.perf_counter()
            if best is None or t1 - t0 < best:
                best, self._clock = t1 - t0, float(m["time"]) - (t0 + t1) / 2
                if self.paused or self.time_rate != 1.0:   # not a plain offset: session time now, running at the rate
                    self._time_at = (float(m["time"]) + (0.0 if self.paused else (t1 - t0) / 2 * self.time_rate), t1)
        return best

    def session_time(self, local=None):
        """Session time (the host's clock, s) now, or at a moment of this computer's time.perf_counter() — the clock
        the SDK keeps time by: on Windows time.monotonic() moves in steps of 15.6 ms, and poses stamped by it jerk. Pose frames
        carry it, so viewers can put every participant's poses on one time line. It follows time control: it stands
        still while the session is paused and runs at the session's rate."""
        t = time.perf_counter() if local is None else local
        if self._time_at is not None:   # time control spoke: session time s0 at local l0, running at `rate` since
            s0, l0 = self._time_at
            return s0 + (0.0 if self.paused else (t - l0) * self.time_rate)
        return t + self._clock if self._clock is not None else t - self._t0

    # ---- time control ----

    async def set_time(self, rate=None, paused=None, step=None):
        """Time control of the session, for every participant: rate (session seconds per real second, 0.05 … 20),
        paused (True / False), step (seconds to move a paused session on, up to 10). Only what is given changes.
        Returns the session time after the change. Everyone gets a "time" message (handlers["time"]); a simulation
        that is a participant must follow it itself — see run_clock()."""
        m = {"type": "time"}
        if rate is not None:
            m["rate"] = float(rate)
        if paused is not None:
            m["paused"] = bool(paused)
        if step is not None:
            m["step"] = float(step)
        r = await self.request(m)
        self._take_time(r)
        return float(r.get("time", self.session_time()))

    async def pause(self):
        return await self.set_time(paused=True)

    async def resume(self, rate=None):
        return await self.set_time(paused=False, rate=rate)

    async def step(self, seconds):
        """Move a paused session on by this many seconds (pauses it first if it runs)."""
        if not self.paused:
            await self.set_time(paused=True)
        return await self.set_time(step=seconds)

    def _take_time(self, m):
        if "time" not in m or "rate" not in m:
            return
        self._time_at = (float(m["time"]), time.perf_counter())
        self.time_rate, self.paused = float(m["rate"]), bool(m.get("paused", False))

    async def run_clock(self, hz, max_dt=0.1):
        """A simulation loop that obeys time control: yields (t, dt) in SESSION time about hz times a real second —
        dt is 0 … max_dt seconds of session time since the last turn (nothing is yielded while the session is paused,
        a step yields its seconds, a rate of 2 yields twice the usual dt). Step your model by dt and stamp its poses
        with t:

            async for t, dt in world.run_clock(60):
                model.step(dt)
                world.set_pose(entity, model.pos)
                await world.send_poses(t)
        """
        last = self.session_time()
        while True:
            await asyncio.sleep(1.0 / hz)
            now = self.session_time()
            dt = now - last
            if dt <= 0.0:
                continue
            while dt > 1e-9:                # a long step or a stall: in pieces a model can take
                part = min(dt, max_dt)
                last += part
                dt -= part
                yield last, part

    def to_ned(self, lat, lon, alt=None):
        """Degrees (and metres above sea level) -> metres NED from the session origin. Flat-earth approximation: fine
        within a few kilometres."""
        o = self.session["origin"]
        n = math.radians(lat - o["lat"]) * 6371000.0
        e = math.radians(lon - o["lon"]) * 6371000.0 * math.cos(math.radians(o["lat"]))
        return (n, e, 0.0 if alt is None else o.get("alt", 0.0) - alt)

    # ---- messages ----

    def on(self, kind, fn):
        """Call fn(message) for every message of this kind: input, action, entities, removed, view, overlay,
        effect, weather, error, push, solids, watch (who looks at your entity and through which camera), contact (your
        entity moved by your poses hit a server-moved body or the world: {entity_id, other, kind, impulse, at}), chunks (the
        index of the region around your interest), chunk (a chunk that arrived, decoded by decode_chunk). fn may be a
        plain function or a coroutine function (run as its own task, so it may make requests)."""
        self.handlers[kind].append(fn)
        return fn

    async def request(self, msg, timeout=5.0):
        """Send a message with an id and wait for its answer; an error answer raises WorldError."""
        self._next += 1
        rid = self._next
        fut = asyncio.get_running_loop().create_future()
        self._waiting[rid] = fut
        await self.ws.send(json.dumps(dict(msg, id=rid)))
        try:
            m = await asyncio.wait_for(fut, timeout)
        finally:
            self._waiting.pop(rid, None)
        if m.get("type") == "error":
            raise WorldError(m.get("code"), m.get("message"))
        return m

    # ---- bodies the server moves (protocol section 10) ----

    async def force(self, entity_id, force, torque=(0.0, 0.0, 0.0), at=None, hold_s=0.1):
        """Push your server-moved entity: force [n, e, d] N (and torque N·m) held for hold_s seconds (≤ 5) or until the
        next force. at: the point it acts at (m NED; default the centre of mass)."""
        msg = {"type": "force", "entity_id": entity_id, "force": list(force), "torque": list(torque), "hold_s": hold_s}
        if at is not None:
            msg["at"] = list(at)
        await self.request(msg)

    async def impulse(self, entity_id, impulse, at=None):
        """A kick to your server-moved entity: impulse [n, e, d] N·s."""
        msg = {"type": "impulse", "entity_id": entity_id, "impulse": list(impulse)}
        if at is not None:
            msg["at"] = list(at)
        await self.request(msg)

    async def velocity(self, entity_id, vel=None, rate=None):
        """Set the velocity of your server-moved entity: vel [n, e, d] m/s, rate [x, y, z] rad/s in its own axes."""
        msg = {"type": "velocity", "entity_id": entity_id}
        if vel is not None:
            msg["vel"] = list(vel)
        if rate is not None:
            msg["rate"] = list(rate)
        await self.request(msg)

    # ---- the world in chunks (protocol section 9) ----

    async def interest(self, pos, radius=3000.0):
        """Say where you need the world (a viewer: its camera). The server answers with the index of the region
        around it (handler "chunks"), and again whenever the region changes."""
        await self.request({"type": "interest", "pos": list(pos), "radius": radius})

    async def want(self, hashes):
        """Ask for chunks by hash (from a "chunks" index); they arrive as binary frames (handler "chunk").
        Returns {"sending", "missing"}."""
        return await self.request({"type": "want", "hashes": list(hashes)})

    async def send(self, msg):
        """Send a message without waiting for an answer."""
        await self.ws.send(json.dumps(msg))

    async def _read(self):
        async for m in self.ws:
            if isinstance(m, bytes):
                try:
                    if len(m) >= 4 and struct.unpack_from("<I", m)[0] == CHUNK_MAGIC:
                        c = decode_chunk(m)
                        for fn in self.handlers["chunk"]:
                            fn(c)
                    else:
                        t, poses = decode_pose_frame(m)
                        for e in poses.values():
                            e["t"] = t                     # the session time the pose is valid at
                        self.poses.update(poses)
                except (ValueError, struct.error, zlib.error):
                    pass
                continue
            j = json.loads(m)
            re = j.get("re")
            if re in self._waiting and not self._waiting[re].done():
                self._waiting[re].set_result(j)
                continue
            t = j.get("type")
            if t == "entities":
                for e in j["entities"]:
                    self.entities[e["entity_id"]] = e
            elif t == "removed":
                for i in j["entity_ids"]:
                    self.entities.pop(i, None)
            elif t == "time":
                self._take_time(j)
            for fn in self.handlers.get(t, []):
                r = fn(j)
                if asyncio.iscoroutine(r):
                    # Its own task: a handler may make requests (view, raycast...), and their answers come through
                    # this very loop, which must not wait for the handler.
                    task = asyncio.create_task(r)
                    self._tasks.add(task)
                    task.add_done_callback(self._tasks.discard)

    # ---- entities ----

    async def define(self, template, entity):
        await self.request({"type": "define", "template": template, "entity": entity})

    async def spawn(self, items):
        """Place entities (full descriptions or copy(...) items) all at once; returns their ids in order."""
        r = await self.request({"type": "spawn", "entities": list(items)})
        return r["entity_ids"]

    async def update(self, entity_id, **fields):
        await self.request({"type": "update", "entities": [dict(fields, entity_id=entity_id)]})

    async def remove(self, ids):
        await self.request({"type": "remove", "entity_ids": list(ids)})

    async def subscribe(self, keys=False, mouse=False, gamepad=False):
        await self.request({"type": "subscribe", "keys": keys, "mouse": mouse, "gamepad": gamepad})

    async def view(self, entity_id, camera_name=""):
        """Ask the viewers that look at your entities to show this camera ("" = third person)."""
        r = await self.request({"type": "view", "entity_id": entity_id, "camera": camera_name})
        return r.get("viewers", 0)

    async def set_weather(self, **weather):
        """Weather of the session for every participant: qnh_hpa, temperature_c, wind_mps (mean wind at 10 m),
        wind_from_deg, turbulence (W20, m/s). Physics participants take it; turbulence itself stays their own."""
        await self.request({"type": "weather", "weather": weather})

    async def height(self, points, objects=False, ignore=()):
        """Ground under each (n, e): z NED (down +). objects=True: the top of whatever is there (roof, a box, a car)
        and returns (down, kinds, entity_ids). ignore: entity ids to look through (e.g. your own car)."""
        msg = {"type": "height", "points": [list(p) for p in points]}
        if objects:
            msg["objects"] = True
        if ignore:
            msg["ignore"] = list(ignore)
        r = await self.request(msg)
        return (r["down"], r["kind"], r["entity_id"]) if objects else r["down"]

    async def raycast(self, frm, to, ignore=()):
        """First thing on the segment from -> to (m NED): {hit, at, normal, kind, distance, entity_id[, owner,
        mass_kg]}. kind: ground, building, house, tree, prop, structure, pylon, entity."""
        msg = {"type": "raycast", "from": list(frm), "to": list(to)}
        if ignore:
            msg["ignore"] = list(ignore)
        return await self.request(msg)

    async def raycasts(self, rays, ignore=()):
        """Many rays at once: [(from, to), ...] -> list of hits (one round trip, up to 64)."""
        msg = {"type": "raycast", "rays": [[list(a), list(b)] for a, b in rays]}
        if ignore:
            msg["ignore"] = list(ignore)
        return (await self.request(msg))["hits"]

    async def push(self, entity_id, impulse, at=None, by=None):
        """Tell the owner of entity_id that it got an impulse (N*s, NED). Only the owner moves it — it gets a "push"
        message and decides. Returns True if the owner got it."""
        msg = {"type": "push", "entity_id": entity_id, "impulse": list(impulse)}
        if at is not None:
            msg["at"] = list(at)
        if by is not None:
            msg["by"] = by
        return (await self.request(msg))["delivered"]

    async def set_interference(self, entity_id, camera, level, signal=None):
        """Live noise level of one camera of your entity (it must have the interference(...) effect): 0 clean ..
        1 no picture. You decide it (your radio link, your jammer model); the viewer only draws it. Viewers get it
        only while they look through that camera: send it a few times a second (it falls back to the camera's
        declared level after 2 s of silence). signal: None keeps the declared one, or "analog" / "digital"."""
        params = {"level": max(0.0, min(1.0, float(level)))}
        if signal is not None:
            params["signal"] = signal
        await self.send({"type": "effect", "entity_id": entity_id, "camera": camera, "effect": "interference",
                         "params": params})

    async def canvas(self, entity_id, items, camera="", ttl=0.0):
        """Draw on the 2D canvas over the view of whoever looks at your entity: items made by text(...), line(...),
        polygon(...), image(...), group(...) and the others (docs/canvas.md). camera "" = any camera of the entity
        and the third-person view; a camera's name = only through that camera. Replaces your previous drawing for
        that camera; [] clears it. Viewers get it only while they look at the entity, so send it again a few times a
        second. ttl: seconds after which a viewer drops the drawing if no new one came (0 = it stays)."""
        data = {"items": list(items)}
        if ttl > 0.0:
            data["ttl"] = ttl
        await self.send({"type": "overlay", "entity_id": entity_id, "camera": camera, "kind": "canvas", "data": data})

    async def hud(self, entity_id, items, camera=""):
        """The old name of canvas()."""
        await self.canvas(entity_id, items, camera)

    # ---- poses ----

    def set_pose(self, entity_id, pos, yaw=0.0, joints=(), vel=None, quat=None):
        """Remember the pose of one of your entities; send_poses() sends all of them in one frame."""
        self._poses[entity_id] = (tuple(pos), tuple(quat or yaw_quat(yaw)), tuple(joints), vel)

    async def send_poses(self, t=None):
        """Send the poses set since the last call as one frame. t: the session time they are valid at; default: the
        moment of the current turn inside ticks(), else now (session_time(local) turns a moment of your own clock
        into it). Viewers draw between frames by these times, so poses sent late or unevenly still move evenly if
        their times are right."""
        if not self._poses:
            return
        if t is None:   # inside ticks(): the turn's own moment (unless the loop is far behind); else now
            at = self._tick_at
            t = self.session_time(at if at is not None and abs(time.perf_counter() - at) < 0.25 else None)
        await self.ws.send(encode_pose_frame(t, self._poses))
        self._poses = {}

    async def ticks(self, hz):
        """A loop hz times a second for a model stepped by a fixed dt = 1 / hz: yields the time since the first
        turn, k / hz — exactly, whatever the system's timers do. A turn may start late (Windows wakes a sleeping
        program only every 15.6 ms), so it stands for its own moment, not for "now": send_poses() inside the loop
        stamps the poses with the turn's moment, and viewers, which draw by those stamps, see even motion. The rate
        is kept without drift; after a stall the loop catches up."""
        t0 = time.perf_counter()
        k = 0
        try:
            while True:
                self._tick_at = t0 + k / hz
                yield k / hz
                k += 1
                await asyncio.sleep(max(0.0, t0 + k / hz - time.perf_counter()))
        finally:
            self._tick_at = None


def encode_pose_frame(t, poses):
    """poses: {entity_id: (pos, quat, joints, vel|None)} -> bytes (protocol section 6)."""
    out = struct.pack("<IHHd", POSE_MAGIC, VERSION, len(poses), t)
    for eid, (pos, quat, joints, vel) in poses.items():
        out += struct.pack("<IHH3d4f", eid, 1 if vel else 0, len(joints), *pos, *quat)
        if vel:
            out += struct.pack("<3f", *vel)
        if joints:
            out += struct.pack(f"<{len(joints)}f", *joints)
    return out


def decode_pose_frame(b):
    """bytes -> (time, {entity_id: {"pos", "quat", "vel", "rate", "joints"}})."""
    magic, ver, count, t = struct.unpack_from("<IHHd", b, 0)
    if magic != POSE_MAGIC or ver != VERSION:
        raise ValueError("not a pose frame v1")
    at, out = 16, {}
    for _ in range(count):
        eid, flags, nj = struct.unpack_from("<IHH", b, at)
        pos = struct.unpack_from("<3d", b, at + 8)
        quat = struct.unpack_from("<4f", b, at + 32)
        at += 48
        e = {"pos": pos, "quat": quat, "vel": None, "rate": None}
        if flags & 1:
            e["vel"] = struct.unpack_from("<3f", b, at)
            at += 12
        if flags & 2:
            e["rate"] = struct.unpack_from("<3f", b, at)
            at += 12
        e["joints"] = struct.unpack_from(f"<{nj}f", b, at)
        at += 4 * nj
        out[eid] = e
    return t, out


def decode_chunk(b):
    """A chunk frame -> {"key": (level, i, j), "hash": hex, "seed", "sections": {tag: bytes (inflated)}}.
    Section layouts: protocol section 9; chunk_heights reads the terrain."""
    magic, ver, level, count, i, j, seed = struct.unpack_from("<IHBBiiQ", b, 0)
    if magic != CHUNK_MAGIC or ver != 1:
        raise ValueError("not a chunk frame v1")
    out = {"key": (level, i, j), "hash": b[24:40].hex(), "seed": seed, "sections": {}}
    at = 40
    for _ in range(count):
        tag, flags, fmt, n = struct.unpack_from("<4sHHI", b, at)
        at += 12
        body = bytes(b[at:at + n])
        at += n
        out["sections"][tag.decode()] = zlib.decompress(body) if flags & 1 else body
    return out


def chunk_heights(chunk):
    """The terrain of a decoded chunk: rows from south to north of z (NED, m, down +) from the session origin."""
    body = chunk["sections"]["HGT "]
    n, _ = struct.unpack_from("<HH", body, 0)
    z = struct.unpack_from(f"<{n * n}d", body, 4)
    return [list(z[r * n:(r + 1) * n]) for r in range(n)]
