---
title: "A shared 3D simulation world on real terrain for drones and robots"
description: "Rotonyx World is a shared 3D simulation world of the real Earth. Simulators, scripts and flight-controller SITL (PX4, ArduPilot, JSBSim) join it over an open protocol with a Python and C++ SDK."
---
# Rotonyx World

<p class="rtx-lead">A shared 3D world on real terrain. Your simulator, your script or a flight controller's own
simulation joins it as a <b>participant</b>, puts its machines into it and asks it where the ground and the walls
are. A <b>viewer</b> shows the same world to everyone, through any camera.</p>

![A participant's aeroplane over a downloaded territory: real terrain, river, buildings and trees](img/shot-city.jpg)

## The whole thing in one picture

<svg class="rtx-diagram" viewBox="0 0 960 520" role="img" aria-label="Participants join a world server over the rotonyx/world protocol; viewers look into the same world; the world is built from data files downloaded once from the Rotonyx store."><text class="s" x="22" y="30" text-anchor="start">PARTICIPANTS — programs that put things into the world</text><rect class="box" x="20" y="44" width="260" height="86" rx="6"/><text class="t" x="34" y="68">Your program</text><text class="s" x="34" y="88">a script, a simulator, a test bench</text><text class="a" x="34" y="104">Python SDK · C++ library</text><rect class="box" x="20" y="150" width="260" height="86" rx="6"/><text class="t" x="34" y="174">Bridges</text><text class="s" x="34" y="194">PX4, ArduPilot, JSBSim fly their own</text><text class="s" x="34" y="210">simulation; the bridge shows it here</text><rect class="box" x="20" y="256" width="260" height="86" rx="6"/><text class="t" x="34" y="280">Rotonyx Physics</text><text class="s" x="34" y="300">multirotor flight dynamics with</text><text class="s" x="34" y="316">contact against the world</text><rect class="core" x="370" y="96" width="240" height="246" rx="6"/><text class="t" x="384" y="120">World server</text><text class="s" x="384" y="140">one session: clock, weather,</text><text class="s" x="384" y="156">entities and their poses</text><text class="s" x="384" y="172"></text><text class="s" x="384" y="188">the world itself: terrain, land</text><text class="s" x="384" y="204">cover, roads, buildings, trees —</text><text class="s" x="384" y="220">to draw and to hit</text><text class="s" x="384" y="236"></text><text class="s" x="384" y="252">bodies it moves: crates, cars</text><text class="s" x="384" y="268"></text><text class="s" x="384" y="284">answers: ground height, rays</text><rect class="box" x="700" y="96" width="240" height="110" rx="6"/><text class="t" x="714" y="120">Viewer</text><text class="s" x="714" y="140">looks through any camera;</text><text class="s" x="714" y="156">draws the world and what</text><text class="s" x="714" y="172">participants draw on its canvas</text><rect class="dash" x="700" y="232" width="240" height="110" rx="6"/><text class="t" x="714" y="256" text-anchor="start">MORE VIEWERS</text><text class="s" x="714" y="276" text-anchor="start">on this or other computers:</text><text class="s" x="714" y="292" text-anchor="start">everybody sees one world</text><rect class="box2" x="370" y="410" width="240" height="90" rx="6"/><text class="t" x="384" y="434">World data files</text><text class="s" x="384" y="454">low view: comes with the program</text><text class="s" x="384" y="470">mid view, territories of the high</text><text class="s" x="384" y="486">view: downloaded once</text><rect class="box" x="700" y="410" width="240" height="90" rx="6"/><text class="t" x="714" y="434">Rotonyx store</text><text class="a" x="714" y="454">https://data.rotonyx.com</text><text class="s" x="714" y="470">files by checksum, any mirror</text><path class="wire" d="M280 87 L325 87 L325 150 L370 150"/><polygon class="head" points="370.0,150.0 362.6,153.1 362.6,146.9"/><polygon class="head" points="280.0,87.0 287.4,83.9 287.4,90.1"/><path class="wire" d="M280 193 L325 193 L325 219 L370 219"/><polygon class="head" points="370.0,219.0 362.6,222.1 362.6,215.9"/><polygon class="head" points="280.0,193.0 287.4,189.9 287.4,196.1"/><path class="wire" d="M280 299 L325 299 L325 288 L370 288"/><polygon class="head" points="370.0,288.0 362.6,291.1 362.6,284.9"/><polygon class="head" points="280.0,299.0 287.4,295.9 287.4,302.1"/><text class="a" x="325" y="366" text-anchor="middle">rotonyx/world protocol</text><text class="s" x="325" y="382" text-anchor="middle">WebSocket: JSON + binary pose frames</text><path class="wire" d="M610 150 L700 150"/><polygon class="head" points="700.0,150.0 692.6,153.1 692.6,146.9"/><polygon class="head" points="610.0,150.0 617.4,146.9 617.4,153.1"/><text class="a" x="655" y="138" text-anchor="middle">same protocol</text><text class="s" x="655" y="170" text-anchor="middle">world chunks,</text><text class="s" x="655" y="184" text-anchor="middle">poses, drawings</text><path class="wire2" d="M700 287 L655 287 L655 240 L610 240"/><polygon class="head2" points="610.0,240.0 617.4,236.9 617.4,243.1"/><polygon class="head2" points="700.0,287.0 692.6,290.1 692.6,283.9"/><path class="wire" d="M490 410 L490 342"/><polygon class="head" points="490.0,342.0 493.1,349.4 486.9,349.4"/><path class="wire" d="M700 455 L610 455"/><polygon class="head" points="610.0,455.0 617.4,451.9 617.4,458.1"/><text class="a" x="655" y="446" text-anchor="middle">https</text></svg>

Rotonyx Physics in the picture is a separate program: a
[multirotor flight dynamics model](https://rotonyx.com/physics) built from the drone's real parts, which flies in this
world with Betaflight or ArduPilot SITL in the loop.

- **One protocol.** Everything that joins a world speaks `rotonyx/world` over a WebSocket: short JSON messages and
  binary frames for poses. The SDK, the bridges and the viewer are all ordinary clients of it.
- **The server owns the world.** Terrain, land cover, roads, buildings and trees are built by the server from data
  files. It hands them to viewers to draw and to participants to collide with, and it answers "what is the ground
  here?" and "what does this ray hit?".
- **Participants own their machines.** A participant describes an entity (shape, joints, cameras), then either moves
  it itself by streaming poses, or lets the server move it with its built-in physics.
- **The viewer only draws.** It has no physics of its own and no opinion about what an aircraft is: it draws the
  world, the entities, and whatever each participant draws on the 2D canvas over its camera.
- **One program is enough to start.** The viewer carries a server inside. Start it and a world listens on
  `ws://127.0.0.1:9110/`.

## What you can do with it

| You have | You get |
|---|---|
| A flight model or a vehicle model of your own | A world to fly in: real terrain, obstacles to hit, a picture, cameras |
| PX4, ArduPilot or JSBSim running its own simulation | The same flight shown in a real place, with an FPV camera and an OSD, by a ready bridge |
| A test or a training bench | A world without a window, time you can pause, step and speed up, a fixed seed |
| Several simulators at once | One session: each sees and collides with the others |
| A classroom or a demo | Many viewers on many computers looking into one world |

## What is in the box

<div class="rtx-cards" markdown>
[**World server**<span>The session and the world. Inside the viewer or alone, without a window.</span>](components/server.md)
[**Viewer**<span>The picture: cameras, the map of territories, the settings.</span>](components/viewer.md)
[**SDK**<span>Python package and C++ library: be a participant in a few lines.</span>](components/sdk.md)
[**Bridges**<span>PX4, ArduPilot and JSBSim as participants, ready to run.</span>](components/bridges.md)
[**World data**<span>Low, mid and high view of the planet; what is downloaded and when.</span>](components/world-data.md)
</div>

## Where to go next

- **See it work in five minutes:** [Quick start](quickstart.md).
- **Understand the ideas first:** [How it works](how-it-works.md).
- **Write a participant:** [SDK guide](guide/index.md).
- **Implement the protocol in another language:** [Protocol](protocol.md).

!!! note "Open and closed parts"
    The protocol, the SDK, the bridges and every example are open source (Apache 2.0) in
    [rotonyx/rotonyx-world-sdk](https://github.com/rotonyx/rotonyx-world-sdk). The world server and the viewer are
    free to use and come as programs for Linux and Windows.
