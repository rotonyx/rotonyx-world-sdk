# Rotonyx World protocol, version 2 (draft)

Status: draft. Version 2 adds the world in chunks from the server (section 9) and bodies the server moves (section
10). Everything new is new messages and optional fields, so a version 2 server accepts version 1 participants
(`hello.version` 1 or 2) and a version 1 participant simply never asks for chunks. Frozen by
`cpp/tests/test_world_proto.cpp`; the C++ reference is `cpp/proto` (`fdm_world_proto`, depends on nlohmann-json
only); the Python reference is `python/rotonyx_world`.

## 1. Words

| Word | Meaning |
|---|---|
| **World host** (server) | The process that holds a session: participants, entities, their poses, time, place, weather, and (version 2) the world itself: terrain, map, buildings, trees as data and as solids. Runs inside the viewer or alone, without a window. |
| **Participant** | Any program connected to a host: a viewer, a physics engine, a script. It has roles, not a type. |
| **Role** | `publisher` (places entities, streams their poses), `viewer` (draws, looks through cameras), `physics` (asks the world for ground and obstacles), `observer` (reads only). |
| **Entity** | A thing a participant placed in the world. Exactly one owner. Only the owner changes or removes it. |
| **Template** | An entity description sent once (`define`) and spawned many times by name. |
| **Camera** | A view point on an entity: node, offset, field of view, effect stack, the owner's 2D drawing. Every entity also has a third-person view that belongs to the viewer and is not described here. |
| **Focus** | The entity (and camera) a viewer is looking through. Input goes to the focus entity's owner only. |
| **Session** | One run of a host: origin on Earth, clock, world seed. A host restart is a new session. |

## 2. Transport

- One WebSocket per participant, default port **9110**, path `/`.
- **Text frames** carry one JSON message each. **Binary frames** carry pose frames (section 6).
- Every JSON message has `"type"`. A request may carry `"id"` (unsigned integer chosen by the sender); the answer to it
  carries `"re"` with the same number. Messages without `id` get no `result` (errors are still sent, without `re`).
- Unknown message types are answered with error `unknown_type`; unknown fields are ignored (forward compatibility).
- Units are SI. Positions: metres **NED** (north, east, down) from the session origin, as doubles. Orientation:
  quaternion `[w, x, y, z]` rotating body **FRD** (forward, right, down) into NED. Human-facing angles carry their unit
  in the name (`fov_deg`, `yaw_deg`). Time: session seconds (host clock), double.

## 3. Session start

```
participant -> host   {"type":"hello","id":1,"protocol":"rotonyx/world","version":1,"name":"tank script",
                       "roles":["publisher"], "physics":"owner"}
host -> participant   {"type":"welcome","re":1,"participant":7,"session":{...},"limits":{...}}
```

`hello.physics` (version 2, optional): the mode of this participant's entities that do not name their own —
`owner` (default, as in version 1), `server` or `static` (section 10).

`session`:

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Session id; changes on host restart. |
| `origin` | {lat, lon, alt} | Degrees, degrees, metres above sea level of NED (0, 0, 0). |
| `time` | number | Session time now, s. |
| `rate` | number | Session seconds per real second (time control, section 8.1); 1 unless someone changed it. Missing = 1. |
| `paused` | boolean | Session time stands still. Missing = false. |
| `world_seed` | integer | Seed of placement (trees, houses, props) and of moving traffic. |
| `data_version` | string | Version of the open-data set. Equal seed + equal data version = equal world. |
| `weather` | object | See section 8. |
| `spawn` | {n, e, agl_m, yaw_deg} | Version 2. Where a viewer stands until its own script or user moves the camera: metres NED, height above the ground, heading from north. |
| `chunks` | {size_m, far_size_m} | Version 2. The chunk grid (section 9): the reference server says 960 and 3840 m. |
| `credits` | [{layer, text, license}] | Version 2. Where the world's data comes from. A viewer keeps every `text` on screen. |

`limits`: `max_entities` (session), `max_message_bytes`, `max_joints` (per entity), `max_cameras` (per entity),
`max_pose_rate_hz`. A request over a limit is refused with error `limit`, never dropped silently.

Errors: `{"type":"error","re":1,"code":"unsupported_version","message":"..."}`. Codes: `bad_message`,
`unknown_type`, `unsupported_version`, `not_owner`, `unknown_entity`, `unknown_template`, `limit`, `not_allowed`,
`bad_pose`.

`ping {t}` → `pong {re, t, time}`: the participant's own clock `t` echoed back plus the session time. Participants
stamp their poses with session time estimated from these round trips.

## 4. Entities

### 4.1 Description (`rotonyx/entity` v1)

```json
{
  "name": "T-1", "kind": "vehicle",
  "model": {"gltf": "https://example.org/tank.glb"},
  "nodes": [
    {"name": "turret", "parent": "", "pos": [0, 0, -1.8], "joint": {"type": "hinge", "axis": [0, 0, 1]}},
    {"name": "gun", "parent": "turret", "pos": [1.5, 0, -0.3], "joint": {"type": "hinge", "axis": [0, 1, 0]}}
  ],
  "cameras": [
    {"name": "gunner", "node": "gun", "pos": [0.4, 0, -0.2], "fov_deg": 25, "effects": [{"type": "thermal"}]},
    {"name": "driver", "pos": [2.0, -0.5, -1.0], "fov_deg": 70}
  ],
  "inputs": [
    {"action": "fire", "label": "Fire", "key": "Space"},
    {"action": "turret", "label": "Turret", "axis": "mouse_x"}
  ],
  "solid": {"convexes": [[[1,0,0,3], [-1,0,0,3], [0,1,0,1.6], [0,-1,0,1.6], [0,0,1,1.2], [0,0,-1,1.2]]]},
  "pose": {"pos": [120, -40, 0], "quat": [1, 0, 0, 0]},
  "persist": false
}
```

| Field | Meaning |
|---|---|
| `name` | Display name, unique among the owner's entities. |
| `label` | Name shown over the entity in viewers that show names (a viewer setting: off, only the one in view, all). Missing: `name`; `""`: never a label. |
| `kind` | Free label: `aircraft`, `vehicle`, `building`, `prop`… The viewer may use it for defaults (key maps per kind). |
| `model` | Exactly one of: `gltf` (URL or `asset:<sha256>`), `primitive` (`{"shape": "box"|"sphere"|"cylinder"|"capsule", "size": [x, y, z], "color": "#rrggbb"}`), `parts` (the engine's `rotonyx/aircraft` parts: `{id, mesh, position, rotation, mirror_x, rotor}`) with `library` `{local_path, url}` — where the meshes are (same machine / HTTP prefix). Mesh axes follow glTF; the viewer converts. |
| `nodes` | Named frames in the model. `parent` empty = entity root. `pos`/`quat` relative to the parent (FRD). `joint.type`: `fixed`, `hinge` (value = angle, rad), `slider` (m), `spin` (value = rate, rad/s; the viewer integrates the angle). `axis` in the node frame. A node may carry its own `model` (`gltf` or `primitive`, same form as the entity's): a car built of primitives, its wheels on spinning nodes under steering hinges. |
| `cameras` | `name`, optional `node` (default root), `capture_mouse` (looking through it the viewer takes the mouse like a shooter: the cursor is hidden and its movement goes to the owner as `mouse_x`/`mouse_y` axes; the mouse is let go when the view changes, the menu opens or the window loses focus), `pos`/`quat` in that frame (camera looks along +X of FRD), `fov_deg` (vertical), `near`, `far`, `effects` (ordered stack: `lens`, `interference`, `thermal`, `night`, `noise`; each `{type, …params}`; a viewer skips unknown effects and says so). `interference` = radio-link noise on the picture, `{level: 0…1, signal: "analog"|"digital"}` (both optional: 0, analog); a camera without it is always clean; its live level comes from the owner (`effect`, section 5). |
| `inputs` | Actions with default bindings (`key` or `axis`). The viewer shows them as hints and lets the user rebind them. |
| `solid` | What other participants' physics and rays can hit: one shape of the game link solids format (`convexes` as planes `[nx, ny, nz, d]`, outward normals, inside n·p ≤ d; `capsules`; `foliage`) in the entity's axes, origin at the entity origin. Optional `mass_kg`: the entity's mass, reported to whoever hits it (section 7). Rays see `convexes` only. Optional. |
| `pose` | Initial pose. Static entities never stream a pose. |
| `persist` | `true`: the entity stays when its owner leaves. Default `false`: removed with the owner. |
| `physics` | Version 2. Who moves the entity: `"static"`, `"server"`, `"owner"`, or `{mode, friction, restitution}` (μ 0…2, default 0.6; 0…1, default 0.2). Missing: the mode from the owner's `hello`. `server` needs a `solid` with `convexes` and `mass_kg` (section 10). |

Limits from `welcome` apply: nodes with joints ≤ `max_joints`, cameras ≤ `max_cameras`.

### 4.2 Messages

| Message | Direction | Body | Answer |
|---|---|---|---|
| `define` | participant → host | `{template: "<name>", entity: {...}}` | `result` |
| `spawn` | participant → host | `{entities: [ {...} | {template, name, pose} ]}` | `result {entity_ids: [...]}` in the same order |
| `update` | participant → host | `{entities: [{entity_id, ...fields to replace}]}` | `result` |
| `remove` | participant → host | `{entity_ids: [...]}` | `result` |
| `entities` | host → all | `{entities: [{entity_id, owner, ...full description}]}` — new or changed | — |
| `removed` | host → all | `{entity_ids: [...]}` | — |

A participant may own any number of entities. `update` replaces whole top-level fields (`cameras` replaces the list).

## 5. Cameras, view and input

| Message | Direction | Body |
|---|---|---|
| `focus` | viewer → host | `{entity_id, camera}` — what this viewer looks through now (`entity_id` 0 = observer mode, `camera` `""` = third-person view). |
| `view` | owner → host → viewers | `{entity_id, camera}` — the owner asks to show this camera of its own entity. Viewers obey only while their focus is on an entity of that owner. |
| `subscribe` | participant → host | `{keys: bool, mouse: bool, gamepad: bool}` — raw input wanted in addition to declared actions. |
| `input` | viewer → host → owner | `{entity_id, viewer, action \| key \| axis, state: "press"|"release"|"repeat", value}`; mouse movement comes once a frame as axes `mouse_x`/`mouse_y` (pixels) while the viewer looks through one of the entity's cameras, to an owner subscribed with `mouse: true` |
| `overlay` | owner → host → viewers | `{entity_id, camera, kind, data}` — the owner's own drawing over that camera (`camera` `""` = any camera of the entity and the third-person view). The kind is `canvas` (below; `hud` is its old name and means the same). Viewers get it only while they look at the entity: owners resend it a few times a second. A viewer skips kinds it does not know. |
| `effect` | owner → host → viewers | `{entity_id, camera, effect, params}` — live parameters of an effect the camera declares (`effect` = its `type`). The host refuses (`bad_message`) a camera or effect that is not declared and bad values (`interference`: `level` 0…1, `signal` analog/digital; missing fields come from the declaration, the host forwards them complete). Like overlays: viewers get it only while they look through that camera; owners resend it a few times a second; after 2 s without it a viewer falls back to the declared parameters. |
| `action` | viewer → host → owner | `{entity_id, action}` — a menu action on the entity (e.g. `reset`). |
| `watch` | host → owner | `{viewer, entity_id, camera, on}` — a viewer started looking at your entity or changed its camera (`on: true`; `camera` `""` = third person), or stopped looking at it (`on: false`: another entity, free flight, gone). A script can tell first person from third. |

**Camera noise (`interference`).** Noise belongs to the camera, and its level is decided by the entity's owner, never
by the viewer: the owner knows its own link (the engine's drone: its 5.8 GHz video budget from the pilot through the
ground profile and the buildings and entities on the line, taken with `height` + `objects`; a script: whatever model
it likes). The viewer draws exactly that level (analog: snow and torn lines over the picture and the analog OSD;
digital: the picture breaks into blocks, the goggles' OSD stays on top). A camera without the effect never gets noise:
a driver's view, a CCTV camera. Someone else's jammer does not set the level directly: it is a world fact the owner
takes into its link (a later version).

**The 2D canvas (`canvas` overlay):** `data: {items: [...], ttl}` replaces the owner's whole drawing for that camera
(`[]` clears it); with `ttl` (seconds) a viewer drops the drawing that long after the last one came. **The world draws
no OSD, gauge or panel of its own: every participant draws what its pilot needs** — a copter one OSD, an aeroplane
another, a cockpit — and the viewer only shows the shapes. `docs/canvas.md` is the guide.

Items are drawn in their order. At the top level `x`, `y` are shares of the screen (0…1, x right, y down from the
top-left); `size`, `width` and `r` are shares of the screen **height**. Inside a `group` every position and size is a
share of the screen height from the group's origin. Colours are `#rrggbb` or `#rrggbbaa`.

| Item | Fields |
|---|---|
| `text` | `x, y` (the start of the baseline), `text`, `size`, `color`, `align` left / center / right, `font` sans (default) / mono / mono-bold, `outline` (a dark edge, default true) |
| `line` | `x, y, x2, y2, color, width` |
| `polyline` | `points` `[x, y, x, y, …]` (≤ 512 points), `color`, `width`, `closed` |
| `polygon` | `points` (the outline of a filled shape, not self-crossing), `color` |
| `rect` | `x, y, w, h, color, fill, width` |
| `circle` | `x, y, r, color, fill, width` |
| `arc` | `x, y, r, from, to` (degrees clockwise from "up"), `color`, `width` |
| `bar` | `x, y, w, h, value` 0…1, `color` — a frame filled from the left |
| `image` | `x, y` (top-left), `src`, `w`, `h` (one may be 0: proportions kept), `color` (tint). `src`: a file path on the viewer's computer, or `data:image/png;base64,…` (also jpeg, webp; ≤ 4 MB) |
| `group` | `x, y` (its origin, in the parent's units), `rotate` (degrees clockwise), `scale`, `items` |

Unknown item types and fields are skipped; a viewer draws at most 2,000 items of one drawing.

Input reaches the owner of the focus entity only, and never the viewer's own keys (C, [, ], Tab, F, Esc, O, I) or the
observer mode keys. `viewer` is the participant id of the viewer that produced the event.

## 6. Pose frames (binary)

Little-endian, packed. One frame carries the poses of many entities of one owner at one moment.

```
header (16 bytes)
  u32  magic      'RTWP' (0x50575452)
  u16  version    1
  u16  count      entities in the frame
  f64  time       session time, s
entry (repeated count times)
  u32  entity_id
  u16  flags      bit 0: velocity present; bit 1: angular rate present
  u16  joints     number of joint values (≤ max_joints)
  f64  pos[3]     m, NED
  f32  quat[4]    w, x, y, z (body FRD -> NED), unit within 1e-3
  f32  vel[3]     m/s NED                 if flag bit 0
  f32  rate[3]    rad/s body FRD          if flag bit 1
  f32  joint[n]   in the order of the entity's joint nodes
```

Owners send frames to the host; the host checks ownership and forwards them to viewers unchanged. Viewers draw the
pose behind the newest frame (interpolate, never extrapolate). `time` is the session time the poses are valid at
(section 3, `ping`): it may lie a little in the past (a bridge passing on a simulator's samples stamps them with the
sample's own time), and frames need not be evenly spaced. A viewer should still keep one clock offset per owner, so
a participant that stamps frames with a clock of its own moves evenly too. Non-finite numbers or a quaternion off unit length make
the whole frame invalid (`bad_pose`).

## 7. World queries

Any participant may ask. The server's world answers: real terrain, buildings, houses, trees (a tree as its trunk, a
bush as a whole), street props (fences, lamps, parked cars), structures (bridges, chimneys, towers) and pylons; crowns
and wires are not solid. A server inside the viewer uses the viewer's world; a server without a window builds its own
when it has a place, and moves its region to where the questions are asked. A server without a world has flat ground
at z = 0 (`flat: true` in `height` answers).
Participants' entities with a `solid` are seen too, at their latest pose. `ignore: [entity ids]` looks through
those entities (your own vehicle); `ignore_own: true` through all of yours.

| Message | Body | Answer |
|---|---|---|
| `height` | `{points: [[n, e], ...], objects?, ignore?}` (≤ 1000 points) | `result {down: [...], flat}` — ground under each point, m NED (down +). With `objects: true`: the top of whatever is there (roof, a box, a car), plus `kind: [...]` and `entity_id: [...]` per point. |
| `raycast` | `{from: [n,e,d], to: [n,e,d], ignore?}` or `{rays: [[from, to], ...]}` (≤ 64) | A hit `{hit, at, normal, kind, distance, entity_id[, owner, mass_kg]}` — or `{hits: [...]}` for `rays`. `kind`: `ground`, `building`, `house`, `tree`, `prop`, `structure`, `pylon`, `entity`; `entity_id` 0 for the world. A miss is `{hit: false}`. Rays longer than 2 km are cut to 2 km. |
| `ground` | `{at?, entity_id?, radius?}` (default 2000 m) | `result {ground: {n0, e0, step, size, down}}` — the server's height nodes around `at` (`[n, e]`: where the participant is about to put its entity, e.g. the session's spawn point), else around the entity (or the origin), m NED, rows north, at most 257 nodes a side (a radius over ~1.9 km at 15 m steps is cut). A server without a world: `not_allowed` (the ground is flat at z = 0). |
| `solids` | `{entity_id, radius, on: bool, world?: bool}` | Subscription; the answer says `{world: true}` when the world's own objects come too. The host sends `{type: "solids", update: {...}}` in the game link solids format — `shapes` once, `add` `{id, shape, at, yaw}` when an object moves (entities ≤ 20 a second, the world as the subscriber moves, ≤ 5 a second), `remove` when it leaves the radius. Your own entities are never sent. `world: true`: trees (trunk, branches, crown), houses, buildings, street props, structures and pylons around the entity — their ids are the world's ids XOR `0x5A5A000000000000`, far from entity ids. |

**Pushes.** Only an entity's owner moves it. A participant that hits someone else's entity tells the owner:

| Message | Direction | Body | Answer |
|---|---|---|---|
| `push` | participant → host → owner | `{entity_id, impulse: [n, e, d] (N·s), at?: [n, e, d], by?: entity_id}`; the owner receives it with `from` (participant id) | `result {delivered}` — false if the owner left or it is your own entity |

The owner decides what the impulse does (a heavy entity may not move at all). The pusher learns the mass from
`raycast` (`mass_kg`) and the entity's motion from its pose frames.

## 8. Weather

`weather` (in `welcome`, and as a message `{type: "weather", weather: {...}}` when it changes): `{qnh_hpa,
temperature_c, wind_mps, wind_from_deg, turbulence}` — mean wind at 10 m above ground and the turbulence level (W20,
m/s). Turbulence itself is computed by each physics participant on its own. Any participant may set it in version 1:
`{type: "weather", id, weather: {...only the fields to change}}` → `result`; values out of range are refused with
`bad_message`. A physics participant in a session takes the session's weather and does not let its own interface change
it.

### 8.1 Time control

The session clock can run slower or faster than real time, stand still, and be moved on by a step while it stands —
for tests that must not depend on the speed of the machine, for teaching, for looking at a moment closely.

`{type: "time", id, rate?, paused?, step?}` → `result {time, rate, paused}`; only the fields given change:

| Field | Meaning |
|---|---|
| `rate` | Session seconds per real second, 0.05 … 20. |
| `paused` | `true`: session time stands still. `false`: it runs again at `rate`. |
| `step` | Seconds (above 0, up to 10) to move a **paused** session on; `not_allowed` while it runs. |

Any participant may send it (as with the weather, version 1 has no rights). After every change the host tells
everybody `{type: "time", time, rate, paused}`: the session time at that moment and how it runs from there. `welcome`
carries the same in `session.time`, `session.rate`, `session.paused`, and `pong.time` is always the session time, so a
participant can keep the clock as "time `T` at my moment `L`, since then × `rate`".

What follows it: session time itself (pose frames are stamped with it, so a viewer shows a paused world as still),
and the bodies the server moves (section 10: they stop, run slower or faster, or make exactly the step). **A
participant that simulates something follows it on its own** — it steps its model by the session time that passed
and sends nothing new while the session stands; the Python SDK has `run_clock(hz)` for that. A participant that
ignores time control keeps moving at its own pace: the host does not hold anyone's poses back.

## 9. The world in chunks (version 2)

The server builds the world from its data (terrain, land cover, map lines and areas, buildings, landmarks) and hands
it to participants as **chunks**: squares of the session's NED grid. Level 0: `size_m` (1 km), everything; level 1:
`far_size_m` (4 km), coarse terrain and land cover for the horizon. Chunk `[level, i, j]` covers north `i·size …
(i+1)·size`, east `j·size … (j+1)·size`. A chunk with the same hash has the same bytes for everybody: a viewer keeps
chunks on disk by hash and asks only for what it does not have.

| Message | Direction | Body |
|---|---|---|
| `interest` | participant → server | `{pos: [n, e, d], radius, far_radius?}` — where this participant needs the world (a viewer: its camera, ≤ 4 a second or on a jump). Radius ≤ 20 km, far ≤ 50 km. Physics participants need not send it: the server follows their entities. |
| `chunks` | server → participant | `{region: {i0, j0, count, n, e, size_m, rev}, chunks: [{key: [level, i, j], hash, bytes}]}` — the region around the interest: `count × count` chunks from `(i0, j0)`, centred at (`n`, `e`). `hash` is 32 hex digits. Sent after `interest` and again whenever the region changes (a new `rev`); the reference server lists the 8 × 8 chunks around the interest (the inner part of its region there). With the far ground (level 1) the same list carries its chunks too and the message has `far: {i0, j0, count, size_m}`: `count × count` level 1 chunks from (`i0`, `j0`), the reference server 12 × 12 of 3840 m. |
| `want` | participant → server | `{hashes: [...]}` (≤ 256) — send these chunks. The result says `{sending, missing}` (a hash of a region that has changed meanwhile is missing: the new index is on its way); then the binary chunk frames follow, nearest to the interest first. |

**Chunk frame** (binary, little-endian), told from pose frames by the magic:

```
header (40 bytes)
  u32  magic      'RTWC' (0x43575452)
  u16  version    1
  u8   level      0 or 1
  u8   sections   count
  i32  i, j       chunk key
  u64  world_seed
  u8   hash[16]
section (repeated)
  u32  tag        four letters: 'HGT ', 'CLS ', 'KOPP', 'LINE', 'AREA', 'BLDG', 'GRND', 'HOUS', 'PROP', 'POWR', 'STRC'
  u16  flags      bit 0: deflate (zlib)
  u16  format     version of this section's layout
  u32  bytes      length that follows
```

A section appears at most once; unknown tags are skipped. Sections are deflated (flag bit 0). Layouts, format 2
(little-endian; `f32`/`f64` are IEEE; values are the server's own numbers, never rounded for transport):

- **The grid.** The reference server uses `size_m` 960 (64 height nodes of 15 m, 192 land cover nodes of 5 m). It
  builds the world in regions of 10 × 10 chunks centred on a grid point and cuts only the inner 8 × 8. Every rule of
  the world is local (within a chunk of the place), so **a chunk is the same bytes whichever region it was cut from**:
  a viewer caches chunks by hash and keeps them as the region moves. It assembles 8 × 8 chunks centred on a grid point;
  lists are put in one canonical order (by content), and a line or an area found in several chunks is kept once.
- The session origin of the reference server is a point of a 0.1° lattice, and the place it was started for is the
  `spawn` point. So every session around one place has the same frame and the same chunks.
- `HGT ` terrain: `u16 n, u16 0`, then `n × n` `f64`: z of the ground (NED, m, down +) from the session origin's
  altitude. Rows from the chunk's south edge to its north edge, nodes from west to east, both edges included (the
  neighbours share them).
- `CLS ` land cover: `u16 n, u16 div`, then `n × n` `u8` classes at the cover nodes (step = height step / div), same
  order and shared edges (10 trees, 20 shrubs, 30 grass, 40 cropland, 50 built-up, 51 built-up with mapped buildings,
  60 bare, 70 snow, 80 water, 90 wetland, 95 mangroves, 100 moss; 0 unknown).
- `KOPP` climate: `u16 n, u16 every`, then `n × n` `u8` Köppen–Geiger classes at every `every`-th height node
  (the reference server: every 16, 240 m; `n` 5), same order and shared edges. Classes as in the Köppen–Geiger maps of
  Beck et al. 2023: 0 sea or unknown, 1 Af, 2 Am, 3 Aw, 4 BWh, 5 BWk, 6 BSh, 7 BSk, 8–10 Cs a–c, 11–13 Cw a–c,
  14–16 Cf a–c, 17–20 Ds a–d, 21–24 Dw a–d, 25–28 Df a–d, 29 ET, 30 EF. The climate picks the plants and ground
  colours of a place (which trees the placement rule puts there). A chunk without it is temperate.
- **Level 1 (the far ground).** A chunk of `far_size_m` (3840 m) carries only `HGT ` (`u16 65, u16 0`, then 65 × 65
  **`f32`** z down, 60 m apart) and `CLS ` (`u16 65, u16 1`, then 65 × 65 `u8` classes at the same nodes), same order
  and shared edges, optionally `KOPP` (`u16 5, u16 16`: a climate class every 16 nodes, 960 m), and optionally `FARB` — far buildings (`u16 65, u16 3`, then 3 bytes a node: the share of the ground under roofs 0…255, the mean and the highest building's height as codes, metres = 600 · (code / 255)²; mean code 1 with share 0 = known, nothing built; the section is absent over open country) for drawing towns past the ring of real buildings; and optionally `FBOX` — the far skyline (`u32 count`, then 20 bytes a building of 25 m and more whose middle is in the chunk: `f32 n, e, down` of the middle of its foot, `u16 length, width, height` in quarter metres, `u8 yaw` — the length's direction in π/256 steps from north towards east, `u8 look` — bits 0–1: 0 any, 1 flats, 2 offices and shops, 3 industry; the rest its own tone). Coarse heights and land cover to ±23 km for drawing the horizon; nothing to collide with.
- `LINE` roads, rails, streams, bridge lines: `u32 count`, then per line `u8 kind, u8 lanes, u8 oneway,
  u8 bridge, u8 service, u8 0, u16 0, f32 width_m, u32 m, m × f32` (points n, e, … m NED). Kinds: 1 asphalt, 2 dirt,
  3 path, 4 rail, 5 stream, 8 highway, 9 bridge. A line is in every chunk its bounding box touches.
- `AREA` water areas: `u32 count`, then per area `u32 rings`, per ring `u32 m, m × f32` (n, e …; even-odd).
  In every chunk its box touches.
- `BLDG` buildings: `u32 count`, then per building `f32 height_m, f32 min_height_m, u8 imagery, u8 church,
  u8 use, u8 0` (use = what the map says the building is: 0 not said, 1 house, 2 apartments, 3 garage, 4 shed, 5 barn,
  6 industrial, 7 commercial, 8 church, 9 hangar, 10 greenhouse, 11 roof on posts, 12 public, 13 station, 14 temple), rings as in `AREA` (outer ring first, then courtyards). In the chunk of its centroid. The viewer stands it on
  the terrain itself (base = lowest corner, top = mean ground − height).
- `GRND` ground areas with their own surface (optional): `u32 count`, then per area `u8 kind (10 car park, 11 pitch,
  12 pool), u8 variant (car park: the direction of its rows in eighths of a half turn from east towards north; pitch:
  the sport — 1 football, 2 tennis, 3 basketball, 4 baseball, 5 running track, 6 other hard, 7 other grass), u16 0`,
  rings as in `AREA`. In every chunk its box touches. The viewer draws them into its road raster under the water and
  the lines.
- `PROP` street props: `u32 count`, then `u8 type (0 car, 1 lamp, 2 fence), u8 style, u16 0, f32 n, e, z,
  yaw, tone, size`.
- `POWR` power line objects (a span with all its wires, or a tower): `u32 count`, then `u64 id, f64 base
  n, e, z, f64 radius, f64 top, u32 tubes`, per tube `u8 kind (0 wire, 1 steel, 2 wood), f64 a n, e, z, f64 b n, e, z,
  f64 radius`.
- `STRC` structures (bridges, chimneys, towers, domes): `u32 count`, then `u64 id, f64 base n, e, z,
  f64 radius, f64 top, u32 convexes` (per convex `u32 planes`, per plane `f64 nx, ny, nz, d, u8 inner`), `u32 verts`
  (per vertex `f64 p n, e, z, f64 normal n, e, z, f32 u, v, a, b`), `u32 m, m × u32` triangle indices. Then bridge
  decks: `u32 count`, per deck a line as in `LINE`, `u32 m, m × f64` surface height
  up per point, `u8 ramp`.
- `STAT` railway stations: `u32 count`, per station `f32 n, e`; then platforms: `u32 count`, per platform
  `u32 m, m × f32`.

**Trees are never sent**: their placement is a rule (a hash of the place, the seed, the land cover and the climate), the same on
the server (for solids) and in the viewer (for drawing).

## 10. Bodies the server moves (version 2)

| Mode | Who moves it |
|---|---|
| `static` | Nobody: it stays where it was placed. |
| `server` | The server: gravity, the ground and the world, other bodies, pushes. It publishes the poses itself; viewers see no difference. |
| `owner` | The owner streams poses (version 1 behaviour). For the server it is kinematic: it pushes `server` bodies and does not bounce off them. |

| Message | Direction | Body |
|---|---|---|
| `force` | owner → server | `{entity_id, force: [n,e,d] N, torque?: [n,e,d] N·m, at?: [n,e,d], hold_s?}` — held for `hold_s` (default 0.1, ≤ 5 s) or until the next `force`. |
| `impulse` | owner → server | `{entity_id, impulse: [n,e,d] N·s, at?}` |
| `velocity` | owner → server | `{entity_id, vel?: [n,e,d] m/s, rate?: [x,y,z] rad/s FRD}` — at least one. |
| `contact` | server → owner | `{entity_id, other, kind, impulse, at, time}` — your `owner` entity hit something (`other` 0 = the world; `kind` as in raycasts plus `prop`); you decide what it does. |

| `drive` | owner → server | `{entity_id, throttle: −1…1 (below 0: reverse), steer: −1…1 (+ right), brake: 0…1, handbrake: 0…1}` — the controls of your server-driven vehicle, held until the next `drive`. |

**A wheeled vehicle the server drives**: `physics: {mode: "server", vehicle: {...}}` with `wheels` (2…8, each `{pos:
[x, y, z] the top of its suspension in the entity's axes, radius, width, steer, drive, handbrake}`), and optionally
`travel_m` (0.25), `spring_hz` (1.5), `damping` (0.5), `engine_nm` (400), `rpm_max` (6000), `brake_nm` (1500),
`handbrake_nm` (4000), `steer_max_deg` (35). The server does the wheels on the ground and the world, the suspension,
the engine and gears, the brakes and tyre grip. A wheel may name joint nodes of the entity that the server then moves
in the poses it sends (all optional): `travel_joint` — a `slider`: how far the wheel hangs below the top of its
suspension, m; `steer_joint` — a `hinge`: the steering angle, rad, + = right about the down axis; `spin_joint` — a
`spin`: the rolling rate, rad/s, + = forward (give the node the axis `[0, -1, 0]`). Put the wheel's model on those
nodes and it rides its suspension, steers and rolls. Flying machines are never driven by the server: they are their
owner's physics.

What the server's bodies collide with: the ground, the world's solid objects (buildings, houses, trees, fences, lamps,
parked cars, structures, pylons), `static` entities, other `server` bodies, and `owner` bodies (which push and are not
pushed). A `contact` is sent to the owner of an `owner` entity when it touches a `server` body or the world; its
impulse is an estimate (closing speed × effective mass).

`force`, `impulse` and `velocity` work only on your own `server` entities (else `not_allowed`). A pose frame for a
`server` entity is a teleport (a reset). `update` with a new `physics` switches the mode (picked a crate up: `owner`;
put it down: `server`). `push` (section 7) on a `server` entity is applied by the server; the owner is not asked.
