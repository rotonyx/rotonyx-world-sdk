# Python calls

Everything public in the module `rotonyx_world` (package `rotonyx-world`). Calls marked *await* are coroutines.
This page is generated from the module's own descriptions.

## `World`

`World.connect(url, name, roles, physics)` is used as `async with World.connect(...) as w:`. Attributes: `w.session`
(the welcome's session: `id`, `origin`, `spawn`, `weather`, `credits`, `rate`, `paused`), `w.participant`,
`w.limits`, `w.entities` (id → description), `w.poses` (id → latest pose of other participants' entities),
`w.time_rate`, `w.paused`.

### Session

| Call | |
|---|---|
| `connect(url='ws://127.0.0.1:9110/', name='python', roles=('publisher',), physics=None)` | physics: who moves your entities that do not say it themselves — "owner" (you stream poses; the default), "server" (the server's built-in physics: gravity, the ground, the world, pushes) or "static" (they stay put). |
| *await* `close()` |  |
| *await* `sync(rounds=5)` | Find the session clock: a few ping round trips, the quickest one counts (its answer sat in the middle of the trip, give or take half of it). Done once when connecting; call it again in a long run if the two computers' clocks drift. Returns the best round trip, s. |
| `session_time(local=None)` | Session time (the host's clock, s) now, or at a moment of this computer's time.monotonic(). Pose frames carry it, so viewers can put every participant's poses on one time line. It follows time control: it stands still while the session is paused and runs at the session's rate. |
| `to_ned(lat, lon, alt=None)` | Degrees (and metres above sea level) -> metres NED from the session origin. Flat-earth approximation: fine within a few kilometres. |
| `on(kind, fn)` | Call fn(message) for every message of this kind: input, action, entities, removed, view, overlay, effect, weather, error, push, solids, watch (who looks at your entity and through which camera), contact (your entity moved by your poses hit a server-moved body or the world: {entity_id, other, kind, impulse, at}), chunks (the index of the region around your interest), chunk (a chunk that arrived, decoded by decode_chunk). fn may be a plain function or a coroutine function (run as its own task, so it may make requests). |
| *await* `request(msg, timeout=5.0)` | Send a message with an id and wait for its answer; an error answer raises WorldError. |
| *await* `send(msg)` | Send a message without waiting for an answer. |

### Entities

| Call | |
|---|---|
| *await* `define(template, entity)` |  |
| *await* `spawn(items)` | Place entities (full descriptions or copy(...) items) all at once; returns their ids in order. |
| *await* `update(entity_id, **fields)` |  |
| *await* `remove(ids)` |  |

### Poses

| Call | |
|---|---|
| `set_pose(entity_id, pos, yaw=0.0, joints=(), vel=None, quat=None)` | Remember the pose of one of your entities; send_poses() sends all of them in one frame. |
| *await* `send_poses(t=None)` | Send the poses set since the last call as one frame. t: the session time they are valid at (default: now; session_time(local) turns a moment of your own clock into it). Viewers draw between frames by these times, so poses sent late or unevenly still move evenly if their times are right. |
| *await* `ticks(hz)` | Yield the time since the first tick, hz times a second (keeps the rate, does not drift). |
| *await* `run_clock(hz, max_dt=0.1)` | A simulation loop that obeys time control: yields (t, dt) in SESSION time about hz times a real second — dt is 0 … max_dt seconds of session time since the last turn (nothing is yielded while the session is paused, a step yields its seconds, a rate of 2 yields twice the usual dt). Step your model by dt and stamp its poses with t: |

### The world

| Call | |
|---|---|
| *await* `height(points, objects=False, ignore=())` | Ground under each (n, e): z NED (down +). objects=True: the top of whatever is there (roof, a box, a car) and returns (down, kinds, entity_ids). ignore: entity ids to look through (e.g. your own car). |
| *await* `raycast(frm, to, ignore=())` | First thing on the segment from -> to (m NED): {hit, at, normal, kind, distance, entity_id[, owner, mass_kg]}. kind: ground, building, house, tree, prop, structure, pylon, entity. |
| *await* `raycasts(rays, ignore=())` | Many rays at once: [(from, to), ...] -> list of hits (one round trip, up to 64). |
| *await* `interest(pos, radius=3000.0)` | Say where you need the world (a viewer: its camera). The server answers with the index of the region around it (handler "chunks"), and again whenever the region changes. |
| *await* `want(hashes)` | Ask for chunks by hash (from a "chunks" index); they arrive as binary frames (handler "chunk"). Returns {"sending", "missing"}. |

### Server-moved bodies

| Call | |
|---|---|
| *await* `force(entity_id, force, torque=(0.0, 0.0, 0.0), at=None, hold_s=0.1)` | Push your server-moved entity: force [n, e, d] N (and torque N·m) held for hold_s seconds (≤ 5) or until the next force. at: the point it acts at (m NED; default the centre of mass). |
| *await* `impulse(entity_id, impulse, at=None)` | A kick to your server-moved entity: impulse [n, e, d] N·s. |
| *await* `velocity(entity_id, vel=None, rate=None)` | Set the velocity of your server-moved entity: vel [n, e, d] m/s, rate [x, y, z] rad/s in its own axes. |
| *await* `push(entity_id, impulse, at=None, by=None)` | Tell the owner of entity_id that it got an impulse (N*s, NED). Only the owner moves it — it gets a "push" message and decides. Returns True if the owner got it. |

### Cameras, input, canvas

| Call | |
|---|---|
| *await* `view(entity_id, camera_name='')` | Ask the viewers that look at your entities to show this camera ("" = third person). |
| *await* `subscribe(keys=False, mouse=False, gamepad=False)` |  |
| *await* `set_interference(entity_id, camera, level, signal=None)` | Live noise level of one camera of your entity (it must have the interference(...) effect): 0 clean .. 1 no picture. You decide it (your radio link, your jammer model); the viewer only draws it. Viewers get it only while they look through that camera: send it a few times a second (it falls back to the camera's declared level after 2 s of silence). signal: None keeps the declared one, or "analog" / "digital". |
| *await* `canvas(entity_id, items, camera='', ttl=0.0)` | Draw on the 2D canvas over the view of whoever looks at your entity: items made by text(...), line(...), polygon(...), image(...), group(...) and the others (docs/canvas.md). camera "" = any camera of the entity and the third-person view; a camera's name = only through that camera. Replaces your previous drawing for that camera; [] clears it. Viewers get it only while they look at the entity, so send it again a few times a second. ttl: seconds after which a viewer drops the drawing if no new one came (0 = it stays). |

### Weather and time

| Call | |
|---|---|
| *await* `set_weather(**weather)` | Weather of the session for every participant: qnh_hpa, temperature_c, wind_mps (mean wind at 10 m), wind_from_deg, turbulence (W20, m/s). Physics participants take it; turbulence itself stays their own. |
| *await* `set_time(rate=None, paused=None, step=None)` | Time control of the session, for every participant: rate (session seconds per real second, 0.05 … 20), paused (True / False), step (seconds to move a paused session on, up to 10). Only what is given changes. Returns the session time after the change. Everyone gets a "time" message (handlers["time"]); a simulation that is a participant must follow it itself — see run_clock(). |
| *await* `pause()` |  |
| *await* `resume(rate=None)` |  |
| *await* `step(seconds)` | Move a paused session on by this many seconds (pauses it first if it runs). |

## Builders

Plain functions that make the pieces of descriptions and drawings.

| Function | |
|---|---|
| `yaw_quat(yaw, pitch=0.0, roll=0.0)` | Quaternion [w, x, y, z] body FRD -> NED from yaw, pitch, roll (rad, ZYX order). |
| `primitive(shape, size, color='#808080')` | Model: box / sphere / cylinder / capsule, size [x, y, z] m in the entity's FRD axes. |
| `box_solid(size, top=None, mass_kg=None, center=(0.0, 0.0))` | Solid of a box for other participants' physics and for rays: size [x, y, z] m in the entity's axes (x forward, y right, z down). top: z of the top face (default -z/2, i.e. the box is centred on the origin). mass_kg: the entity's mass, told to whoever hits it (they decide how hard to push). center: (x, y) offset. |
| `axis_quat(axis, angle)` | Quaternion [w, x, y, z] of a turn by angle (rad) about axis (x forward, y right, z down). |
| `node(name, pos=(0, 0, 0), parent='', model=None, joint=None, axis=(0, 0, 1), quat=None)` | A named frame of an entity: pos in the parent's axes, optional own model (primitive(...) / gltf(...)) and joint ("hinge" angle rad, "slider" m, "spin" rate rad/s) about axis. Joint values go in set_pose(joints=[...]) in the order of the entity's joint nodes. |
| `gltf(path_or_url)` | Model: a glTF/GLB file — a path on the viewer's machine or an http(s) URL. glTF axes (+Y up, -Z forward). |
| `text(x, y, s, size=0.03, color='#ffffff', align='left', font='sans', outline=True)` | Text; (x, y) is the start of its baseline (align: left, center, right — which point of the text x is). font: "sans", "mono", "mono-bold" (a mono character is 0.6 of `size` wide). outline: a dark edge around the letters, readable over any picture. |
| `bar(x, y, w, h, value, color='#2ecc71')` | A frame filled from the left by value 0..1. |
| `rect(x, y, w, h, color='#ffffff', fill=False, width=0.002)` |  |
| `line(x, y, x2, y2, color='#ffffff', width=0.002)` |  |
| `polyline(points, color='#ffffff', width=0.002, closed=False)` | A line through points: [(x, y), ...] or a flat [x, y, x, y, ...]; at most 512 points. |
| `polygon(points, color='#ffffff')` | A filled shape: its outline as points (not self-crossing). |
| `circle(x, y, r, color='#ffffff', fill=False, width=0.002)` |  |
| `arc(x, y, r, start, end, color='#ffffff', width=0.002)` | A part of a circle between two angles, degrees clockwise from "up" (a gauge's scale). |
| `image(x, y, src, w=0.0, h=0.0, color=None)` | A picture with its top-left corner at (x, y). src: a file path on the viewer's computer, or the picture itself as "data:image/png;base64,..." (image_data(path) makes one; also jpeg, webp; at most 4 MB). Give w or h and the other follows the picture's proportions. color tints it (and "#ffffff80" makes it half transparent). |
| `image_data(path)` | A picture file as a data: source for image() — it travels inside the drawing, so keep it small (an icon, a gauge face) or send the drawing that carries it rarely. |
| `group(x, y, items, rotate=0.0, scale=1.0)` | Items in a frame of their own: its origin at (x, y) of the parent, turned `rotate` degrees clockwise and scaled. Inside, x, y and all sizes are shares of the screen HEIGHT — a square stays a square. Anchor a group at a corner (0, 0), (1, 0), (0, 1), (1, 1) or the middle (0.5, 0.5) of the screen and draw around it. |
| `run(main)` | asyncio.run(main()) that stops quietly on Ctrl+C (your entities leave the world with you) and says so in one line when the world closes or is not there. |
| `url_from_args(default='ws://127.0.0.1:9110/')` | World URL from the command line (first argument) or ROTONYX_WORLD, else the local world. |
| `camera(name, pos=(0, 0, 0), fov_deg=60, node='', pitch_deg=0.0, effects=None, capture_mouse=False)` | A camera on an entity: looks along +X (forward); pitch_deg > 0 tilts it up. capture_mouse: looking through it the viewer takes the mouse (hidden cursor, its movement comes to you as input axes mouse_x / mouse_y), like a shooter; subscribe(mouse=True) to get them. |
| `interference(level=0.0, signal='analog')` | Camera effect "interference": radio-link noise on the picture. Put it in camera(effects=[...]) on a camera that can have it (a drone's video link); a camera without it is always clean (a driver's view, a CCTV camera). level 0..1 (0 clean, 1 no picture) is only the start: you, the owner, set the live level with World.set_interference. signal: "analog" (snow, torn lines) or "digital" (the picture breaks into blocks). |
| `pose(pos, yaw=0.0)` |  |
| `copy(template, name, pos=(0, 0, 0), yaw=0.0)` | A spawn item: a copy of a template defined with World.define. |
| `encode_pose_frame(t, poses)` | poses: {entity_id: (pos, quat, joints, vel\|None)} -> bytes (protocol section 6). |
| `decode_pose_frame(b)` | bytes -> (time, {entity_id: {"pos", "quat", "vel", "rate", "joints"}}). |
| `decode_chunk(b)` | A chunk frame -> {"key": (level, i, j), "hash": hex, "seed", "sections": {tag: bytes (inflated)}}. Section layouts: protocol section 9; chunk_heights reads the terrain. |
| `chunk_heights(chunk)` | The terrain of a decoded chunk: rows from south to north of z (NED, m, down +) from the session origin. |

## Errors

`WorldError`: an error answer from the server. `.code` is the protocol's error code — `bad_message`, `bad_pose`,
`not_allowed`, `not_owner`, `unknown_entity`, `unknown_template`, `unknown_type`, `limit`, `unsupported_version` —
and the text says what was wrong.
