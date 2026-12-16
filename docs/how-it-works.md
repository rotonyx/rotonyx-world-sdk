# How it works

Six ideas carry the whole system. Each links to the place that describes it fully.

## 1. A session is one world, one clock

A server holds one **session**: a place on Earth (the origin), a clock, the weather and a seed. Positions are metres
**north, east, down** from the origin; time is seconds on the session clock. Everybody who joins gets the same
answers, so two simulators and five viewers agree on where everything is and when.

The clock can be slowed, sped up, paused and stepped by any participant: a test does not have to depend on how fast
the machine is. See [Weather and time](guide/weather-time.md).

## 2. Participants bring entities

A **participant** is a program with a connection. It says hello, then spawns **entities**: a name, a model
(primitive shapes, a glTF file, or parts), optional joints, cameras and a solid shape. An entity belongs to the
participant that made it and leaves with it — unless it was marked persistent.

Read more: [Entities and models](guide/entities.md).

## 3. Three ways to move

<svg class="rtx-diagram" viewBox="0 0 960 250" role="img" aria-label="Three ways an entity moves: static, moved by its owner with pose frames, or moved by the server physics."><rect class="box" x="20" y="30" width="290" height="190" rx="6"/><text class="t" x="34" y="54">Static</text><text class="s" x="34" y="74">it stays where you put it:</text><text class="s" x="34" y="90">a building, a sign, a marker</text><text class="s" x="34" y="106"></text><text class="a" x="34" y="122">"physics": "static"</text><text class="s" x="34" y="138"></text><text class="s" x="34" y="154">you send: the description, once</text><rect class="box" x="335" y="30" width="290" height="190" rx="6"/><text class="t" x="349" y="54">Moved by its owner</text><text class="s" x="349" y="74">your model moves it — an aircraft,</text><text class="s" x="349" y="90">a walker, anything you program</text><text class="s" x="349" y="106"></text><text class="a" x="349" y="122">"physics": "owner"  (the default)</text><text class="s" x="349" y="138"></text><text class="s" x="349" y="154">you send: pose frames, 30–250 a second,</text><text class="s" x="349" y="170">each stamped with session time</text><rect class="core" x="650" y="30" width="290" height="190" rx="6"/><text class="t" x="664" y="54">Moved by the server</text><text class="s" x="664" y="74">gravity, the ground, buildings,</text><text class="s" x="664" y="90">other bodies; wheels for vehicles</text><text class="s" x="664" y="106"></text><text class="a" x="664" y="122">"physics": "server"</text><text class="s" x="664" y="138"></text><text class="s" x="664" y="154">you send: forces, impulses, or a</text><text class="s" x="664" y="170">vehicle's pedals and wheel</text></svg>

Flying machines are always moved by their owner: the world does not know aerodynamics, your model does. Ground
things can go either way — the examples have the same car twice, once on the server's physics and once on its own.

Read more: [Moving things](guide/moving.md), [Bodies the server moves](guide/server-physics.md).

## 4. The world answers questions

A participant that simulates something needs the world's surface. It can ask:

- **height** under a list of points — the ground, or the top of whatever stands there;
- **rays** — the first thing on a segment, with its normal and kind (ground, building, tree, another entity);
- **solids** around its entity — the shapes of buildings, trunks and props, to collide with in its own physics.

Read more: [Asking the world](guide/world-queries.md).

## 5. Cameras belong to entities, the picture to the viewer

An entity may carry **cameras** (a pilot's FPV camera, a cab, a tail view). A viewer attaches to an entity and
switches between its cameras and a third-person view. Keys pressed in the viewer go to the entity's owner, so a
script can be flown from the viewer's keyboard.

Over a camera's view the owner may draw on a **2D canvas**: text, lines, gauges, pictures. That is how an OSD, a
dashboard or a debug overlay appears. The world itself draws nothing of the kind: every participant decides what
its pilot sees.

Read more: [Cameras and input](guide/cameras-input.md), [Drawing on the screen](guide/canvas.md).

## 6. The world comes in three views

<svg class="rtx-diagram" viewBox="0 0 960 230" role="img" aria-label="Three views of the world data: low ships with the program, mid is one download for the whole planet, high comes per territory."><rect class="box" x="20" y="30" width="290" height="170" rx="6"/><text class="t" x="34" y="54">Low view</text><text class="s" x="34" y="74">the whole planet</text><text class="s" x="34" y="90">heights every 30″ (about 900 m)</text><text class="s" x="34" y="106">land cover by climate and guess</text><text class="s" x="34" y="122"></text><text class="a" x="34" y="138">200 MB · comes with the program</text><rect class="box" x="335" y="30" width="290" height="170" rx="6"/><text class="t" x="349" y="54">Mid view</text><text class="s" x="349" y="74">the whole planet</text><text class="s" x="349" y="90">heights every 15″ (about 450 m)</text><text class="s" x="349" y="106">real land cover (forest, field, town)</text><text class="s" x="349" y="122"></text><text class="a" x="349" y="138">1.6 GB · offered at first start</text><rect class="core" x="650" y="30" width="290" height="170" rx="6"/><text class="t" x="664" y="54">High view</text><text class="s" x="664" y="74">territories of 1° × 1°</text><text class="s" x="664" y="90">heights every 30 m, land cover 10 m</text><text class="s" x="664" y="106">roads, rails, water, buildings, trees,</text><text class="s" x="664" y="122">power lines, bridges</text><text class="a" x="664" y="138">4–340 MB each · picked on the map</text><path class="wire" d="M310 115 L335 115"/><polygon class="head" points="335.0,115.0 327.6,118.1 327.6,111.9"/><path class="wire" d="M625 115 L650 115"/><polygon class="head" points="650.0,115.0 642.6,118.1 642.6,111.9"/></svg>

The server always builds from the finest data it has for a place. Nothing is fetched while you fly: data arrives
only when you ask for it in the viewer, and afterwards the world works without a network.

Read more: [World data](components/world-data.md).

## How the pieces talk

| Between | What flows | How |
|---|---|---|
| Participant → server | hello, entity descriptions, requests | JSON text messages |
| Participant → server | poses of its entities, 30–250 times a second | binary pose frames, stamped with session time |
| Server → participant | answers, other participants' entities and poses, contacts, key presses from viewers | JSON and binary frames |
| Server → viewer | the world in chunks (terrain, cover, roads, buildings, trees), entities, poses | binary chunk frames, cached on disk by hash |
| Participant → viewer (through the server) | canvas drawings, camera effects | JSON, forwarded only to viewers looking through that camera |
| Viewer → store | the catalog, the mid view, territories — when the user asks | HTTPS, resumable |

A viewer shows poses a little in the past and interpolates between frames by their time stamps, so motion is smooth
even when frames arrive unevenly.
