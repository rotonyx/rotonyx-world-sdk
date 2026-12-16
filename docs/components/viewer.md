# Viewer

![The viewer starting](../img/shot-loading.jpg){ width="49%" } ![The same world a moment later, looking at a participant's aeroplane](../img/shot-plane.jpg){ width="49%" }

The viewer is the window into a world: it draws the terrain, buildings and trees the server sends, the entities of
every participant, and each participant's drawings over its camera.

## Looking around

| Key | What it does |
|---|---|
| ++tab++ | List of the session's entities and their cameras; arrows and ++enter++ to pick |
| ++c++ | The entity's own camera ↔ third-person view |
| ++bracket-left++ ++bracket-right++ | Previous / next camera of the entity |
| ++f++ | Observer: detach and fly freely (++w++ ++a++ ++s++ ++d++, ++q++ ++z++, mouse drag, wheel); click an entity to attach |
| ++esc++ | Menu: settings, the map of territories, quit |
| ++f9++ ++f10++ ++f7++ ++f8++ | Session time: pause / go on, one step, slower, faster |
| ++o++ ++i++ | Participants' drawings on / off; the service panel on / off |

Any other key, while you look at a participant's entity, goes to that participant — that is how a script is driven
from the viewer's keyboard.

## Through a camera

![Looking through an entity's FPV camera with its owner's OSD drawn on the canvas](../img/shot-fpv.jpg)

A camera belongs to an entity and comes with its lens (field of view, distortion) and effects (radio noise whose
level the owner sets). What is drawn over the picture — an OSD, gauges, a panel — is drawn by the owner on the 2D
canvas. The viewer adds nothing of its own.

## The map of territories

![The map of territories: what is on the disk, what can be downloaded](../img/shot-map.jpg)

++esc++ → **World data: map of territories**. Green territories are on this disk, blue ones can be downloaded. Pick
one, download it, press **Start here**. The mid view of the whole planet is a row above the list. Downloads go on
from where they stopped if the connection breaks or the viewer closes.

## Settings

![The settings menu](../img/shot-menu.jpg)

Everything in the ++esc++ menu is applied at once and kept in one file. Rows that cost frames say how much, so you
can trade picture for speed on a weaker graphics card: 3D resolution, draw distance, detail, shadows, trees
(simple or detailed), texture quality.

The line at the bottom right names whose data is on the screen; a click opens the full list with licences.

## Many viewers

A viewer can join a server that runs elsewhere instead of starting its own: ++esc++ → **Server** → *Someone
else's*, or from the command line:

```bash
rotonyx-viewer -- --connect 192.168.1.20:9110
```

Every viewer picks its own camera; all of them see the same world at the same moment.

Keys, settings and files: [Viewer keys and settings](../reference/viewer.md).
