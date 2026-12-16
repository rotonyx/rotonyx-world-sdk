# Viewer keys and settings

## Keys

| Key | What it does |
|---|---|
| ++esc++ | The menu: settings, map of territories, quit |
| ++tab++ | List of entities and cameras (arrows, ++enter++; ++tab++ or ++esc++ closes) |
| ++c++ | The entity's own camera ↔ third-person view |
| ++bracket-left++ / ++bracket-right++ | Previous / next camera of the entity |
| ++f++ | Observer on / off: ++w++ ++a++ ++s++ ++d++ move, ++q++ / ++z++ up / down, drag to look, wheel to zoom; a click on an entity attaches to it |
| ++f9++ | Session time: pause / go on |
| ++f10++ | One step of 0.05 s (pauses first) |
| ++f7++ / ++f8++ | Slower / faster: 0.1, 0.25, 0.5, 1, 2, 4 |
| ++o++ | Participants' drawings over the view on / off |
| ++i++ | Service panel on / off: frames per second, the server, the view |
| anything else | goes to the owner of the entity you look at |

Time keys change the clock for **everyone** in the session.

## Command line

```bash
rotonyx-viewer -- --connect HOST[:PORT]      # join a server elsewhere instead of starting one
rotonyx-viewer -- --listen 0.0.0.0           # let other computers join the own server
rotonyx-viewer -- --port 9120                # the own server's port
```

The viewer's own options come after `--`.

## Settings (++esc++)

Applied at once and kept in one file. Rows that cost frames say how much on the menu.

| Tab | Row | Choices |
|---|---|---|
| Quality | Anti-aliasing | MSAA 2x, TAA, FXAA, off |
| | 3D resolution | 720, 900, 1080, 1440 rows, native |
| | Draw distance, Detail | sliders |
| | Sun shadows | high, low |
| | Shadows far away, Far towns, Forest edges far away | on / off |
| | Ambient occlusion | on / off |
| | Grass, Undergrowth, Sunlight through leaves, Rocks, Detailed rock faces | on / off |
| | Display | exclusive fullscreen, fullscreen window, window |
| Textures | Trees and bushes, Building detail | high, medium, low |
| World | Trees | none, simple, detailed |
| | Buildings; Map data | on / off |
| | Catalog of territories | a file or an address; empty = the usual store |
| Server | World server | own, or someone else's by address |
| | Who may join the own server | this computer, the network, nobody |
| | Port; Place of the own world (lat, lon) | |
| HUD | Participants' drawings; Service panel; Names over objects | |

On built-in graphics lower **3D resolution** to 720 rows, **Trees** to simple and **Textures** to medium first.

## Files

| | Linux | Windows |
|---|---|---|
| Settings | `~/.config/rotonyx/viewer.cfg` | `%LOCALAPPDATA%\Rotonyx\config\viewer.cfg` |
| World data | `~/.local/share/rotonyx/world/w2` | `%LOCALAPPDATA%\Rotonyx\world\w2` |
| Caches (safe to delete) | `~/.cache/rotonyx` | `%LOCALAPPDATA%\Rotonyx\cache` |

## Needs

A graphics card with Vulkan; 8 GB of memory. A discrete card from 2018 or later runs the default settings
comfortably at 1440p; built-in graphics needs the lower settings above.
