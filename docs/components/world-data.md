# World data

The world is built from files on your disk. They come in three views; the server uses the finest it has for each
place.

<svg class="rtx-diagram" viewBox="0 0 960 230" role="img" aria-label="Three views of the world data: low ships with the program, mid is one download for the whole planet, high comes per territory."><rect class="box" x="20" y="30" width="290" height="170" rx="6"/><text class="t" x="34" y="54">Low view</text><text class="s" x="34" y="74">the whole planet</text><text class="s" x="34" y="90">heights every 30″ (about 900 m)</text><text class="s" x="34" y="106">land cover by climate and guess</text><text class="s" x="34" y="122"></text><text class="a" x="34" y="138">200 MB · comes with the program</text><rect class="box" x="335" y="30" width="290" height="170" rx="6"/><text class="t" x="349" y="54">Mid view</text><text class="s" x="349" y="74">the whole planet</text><text class="s" x="349" y="90">heights every 15″ (about 450 m)</text><text class="s" x="349" y="106">real land cover (forest, field, town)</text><text class="s" x="349" y="122"></text><text class="a" x="349" y="138">1.6 GB · offered at first start</text><rect class="core" x="650" y="30" width="290" height="170" rx="6"/><text class="t" x="664" y="54">High view</text><text class="s" x="664" y="74">territories of 1° × 1°</text><text class="s" x="664" y="90">heights every 30 m, land cover 10 m</text><text class="s" x="664" y="106">roads, rails, water, buildings, trees,</text><text class="s" x="664" y="122">power lines, bridges</text><text class="a" x="664" y="138">4–340 MB each · picked on the map</text><path class="wire" d="M310 115 L335 115"/><polygon class="head" points="335.0,115.0 327.6,118.1 327.6,111.9"/><path class="wire" d="M625 115 L650 115"/><polygon class="head" points="650.0,115.0 642.6,118.1 642.6,111.9"/></svg>

## When data is downloaded

| When | What | From |
|---|---|---|
| With the program | The low view of the whole planet | the release archive |
| At the first start, if you agree | The mid view of the whole planet, 1.6 GB | the Rotonyx store |
| When you pick a territory on the map | That territory's high view | the Rotonyx store |
| While you fly | **Nothing** | — |

The programs ask no map server. After the downloads the world works without a network — for a closed network, copy
the data folder to the other computers.

![The first start offers the mid view](../img/shot-offer.jpg)

## Downloads that survive a bad connection

Every file is checked against its SHA-256 before the world sees it. A broken connection is tried again and goes on
from the byte it stopped at; close the viewer in the middle and the next start continues. **Stop** deletes what has
arrived of that item.

## Where it lives

| System | Folder |
|---|---|
| Linux | `~/.local/share/rotonyx/world/w2` |
| Windows | `%LOCALAPPDATA%\Rotonyx\world\w2` |

`level1/` is the mid view, `blocks/N50E030/` a territory (named by its south-west corner). The low view stays next
to the program, in `data/world/level0`. A server without a window reads the same folders; `--levels DIR` points it
elsewhere.

## Your own store

A store is plain files: a `catalog.json` and objects named by their checksum. Any static web server or object
storage can serve it, and the viewer takes another catalog's address in ++esc++ → **World** → *Catalog of
territories*. That is how an organisation keeps its own mirror.

## Whose data it is

Heights, land cover and the map come from open data sets with their own licences: OpenStreetMap contributors
(ODbL), ESA WorldCover (CC BY 4.0), Copernicus DEM, ETOPO 2022, Natural Earth and others. The viewer shows the
credits on the screen and the server sends them to every participant. If you publish pictures or video of the
world, keep the credit line in the frame. The full list: [Data and licences](../reference/licences.md).
