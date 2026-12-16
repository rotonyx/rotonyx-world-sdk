# Server options

```text
rotonyx-world-server [--listen ADDR] [--port P] [--place LAT,LON | --origin LAT,LON,ALT]
                     [--spawn N,E[,AGL[,YAW]]] [--seed N] [--levels DIR] [--status S]
```

| Option | Meaning | Default |
|---|---|---|
| `--place LAT,LON` | The session's place, with its real world: terrain, land cover, roads, buildings, trees. The server starts listening once the first region is built. | — |
| `--origin LAT,LON,ALT` | A session origin **without** a world: flat ground, nothing on it. Degrees, degrees, metres above sea level. | 0, 0, 0 |
| `--listen ADDR` | Who may join: `127.0.0.1` this computer, `0.0.0.0` other computers too. | `127.0.0.1` |
| `--port P` | WebSocket port; `0` picks a free one (the first line printed says which). | `9110` |
| `--spawn N,E[,AGL[,YAW]]` | Where viewers start: metres north and east of the place, metres above the ground, heading in degrees. The first region is built there. | `0,0,2,0` |
| `--exact-origin` | The session origin is the place itself. Without it the origin is the nearest point of a 0.1° lattice and the place becomes the spawn point — so sessions around one place share one frame and one cache of the world. | off |
| `--seed N` | World seed: placement of trees and props. Same seed and same data files = the same world. | `1` |
| `--levels DIR` | The folder of world data files to build from. | the user's data folder |
| `--max-regions K` | Regions of the world held at once, for participants far apart. | `6` |
| `--status S` | Print participants and entities every S seconds; `0` never. | off |
| `--version` | Print the version and exit. | |
| `--help` | The list of options. | |

## What it prints

```text
world: session origin 50.5, 30.5 (0.1 degree lattice); the place is the spawn point n -5565.97 e 1416.16
world: building the region at 50.5, 30.5
world: ready, origin ground 97.8984 m above sea
world server 0.2.0: ws://127.0.0.1:9110/ session s-1797419567338, seed 1
participant 2 'hello box' from 127.0.0.1
```

Without `--place` the listening line is the first one; scripts that start a server read the address from it:

```python
import re, subprocess
host = subprocess.Popen(["rotonyx-world-server", "--port", "0"], stdout=subprocess.PIPE, text=True)
url = re.search(r"ws://[\d.]+:\d+/", host.stdout.readline()).group(0)
```

## A server for tests

```bash
rotonyx-world-server --port 0 --origin 47.4,8.5,400       # flat ground, starts at once, any free port
rotonyx-world-server --place 47.4,8.5 --seed 7            # the real place, reproducible
```

Together with [time control](../guide/weather-time.md#for-tests) this gives runs that do not depend on the
machine's speed.

## Other computers

`--listen 0.0.0.0` lets the network in; a firewall may still block the port. This version checks no rights: anyone
who can reach the port may join, spawn entities, set the weather and pause the session. Use it on a network you
trust.

## Files

| | Linux | Windows |
|---|---|---|
| The low view (with the program) | `<program>/data/world/level0` | the same |
| The mid view and territories | `~/.local/share/rotonyx/world/w2` | `%LOCALAPPDATA%\Rotonyx\world\w2` |
| Caches (safe to delete) | `~/.cache/rotonyx` | `%LOCALAPPDATA%\Rotonyx\cache` |
