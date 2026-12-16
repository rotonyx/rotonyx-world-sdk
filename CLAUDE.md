# CLAUDE.md

**Rotonyx World SDK** — the open side of Rotonyx World (Apache-2.0; the repository stays private until launch, then
public): the protocol (`docs/protocol.md`), its C++ reference library (`cpp/proto`, `fdm_world_proto`, nlohmann-json
only), a WebSocket hub and client (`cpp/ws`, `fdm_world_ws`), the Python SDK (`python/rotonyx_world`) and examples
(`python/examples/NN_name/`, each with a README). The closed world server and viewer (`../rotonyx-world`) and the
flight engine (`../copter-fdm`) build against this repository.

Rules (user, 2026-12-09):

- Bridges (`python/bridges/`, index in its README): outside simulators as participants — PX4 SIH and ArduPilot SITL
  over MAVLink (`mavlink_bridge.py`), JSBSim in-process or by native FDM packets (`jsbsim_fdm/`; the folder must not be
  called `jsbsim`: it would shadow the package). Shared: `bridge_common.py` (placement, smoothing, models, FPV OSD).
  `pymavlink` and `jsbsim` are LGPL, optional, installed by the user, imported only. Every bridge entity has a camera
  `fpv`; the bridge draws its own OSD on the 2D canvas for that camera only (`rotonyx_osd` + `bc.show_osd`).
  Bridges pass samples on stamped with their own session time (no resampling); the viewer interpolates.
- **Time control (protocol 8.1, 2026-12-16):** message `time {rate 0.05…20, paused, step ≤ 10 s (paused only)}` from
  any participant; the host scales its session clock, tells everybody `time {time, rate, paused}` (also in
  `welcome.session`), and paces the bodies the server moves. A simulating participant follows by itself: Python
  `set_time / pause / resume / step`, `time_rate`, `paused`, `run_clock(hz)` (yields session `(t, dt)`); example 23;
  live checks in `python/tests/sdk_test.py`. The bridges do not follow it yet (their simulators run on their own).
- **The C++ libraries build for Windows too** (MinGW-w64): sockets go through `cpp/ws/src/Net.h` (Winsock / POSIX
  behind one set of calls; never call `::socket`, `::poll`, `errno` directly in `WsHub` / `WsClient`).
- **The documentation site (2026-12-16):** MkDocs Material (`mkdocs.yml`, sources in `docs/`, brand style
  `docs/assets/rotonyx.css`, diagrams as inline SVG with the classes of that file): overview, components, quick
  start, SDK guide, reference (`protocol.md` and `canvas.md` are pages of it; `reference/python.md` is written from
  the module's docstrings — regenerate it when the calls change). Build: `pip install "mkdocs-material>=9.5,<10"`,
  `mkdocs build -d /tmp/site`; published as plain files at `https://data.rotonyx.com/docs/index.html`
  (`use_directory_urls: false`: object storage serves no directory index; fonts are fetched at build time by the
  `privacy` plugin and served from the site). Every link must name a page of the site or a full GitHub address.
- **Clocks:** the SDK keeps time by `time.perf_counter()`, never `time.monotonic()` (15.6 ms steps on Windows);
  `ticks(hz)` stands for exactly `k / hz` and `send_poses()` inside it stamps the turn's own moment.
- Python SDK clock: `World.sync()` (ping, on connect) -> `session_time()`; `send_poses` stamps session time. The
- **The world has no OSD (user decision 2026-12-13, final).** The protocol and the viewer know only a 2D canvas
  (overlay kind `canvas`, old name `hud`; `docs/canvas.md`, protocol section 5): text, lines, polylines, polygons,
  rects, circles, arcs, bars, images, groups (their contents in shares of the screen height, turned and scaled).
  Every participant draws what its pilot needs. Python: `World.canvas(entity, items, camera, ttl)` and the item
  builders in `rotonyx_world`; C++: `fdm/world/proto/Canvas.h`. `python/rotonyx_osd` is one pilot's OSD made of those
  items (an example to copy, used by the bridges) — never put an OSD field, layout or message into the protocol; a
  new need becomes a general canvas item. Start small, grow when asked. Example 22 (`22_canvas`): a panel.
- Everything here is product-facing and public: English, plain wording, no internal lesson numbers, no names of other
  products except as integration targets, no secrets or internal paths.
- The pip package `rotonyx-world` (`pyproject.toml` at the root, setuptools, version = `rotonyx_world.__version__`):
  modules `rotonyx_world`, `rotonyx_osd`, `rotonyx_bridges` (= the directory `python/bridges`) and the commands
  `rotonyx-px4-sih`, `rotonyx-ardupilot-sitl`, `rotonyx-jsbsim` (each bridge file has `cli()`); extras `mavlink`,
  `jsbsim`, `all`. The bridge files keep flat imports through their own `sys.path` lines, so they run both from a
  checkout and installed — a new bridge file follows that and gets a row in `[project.scripts]`. Examples are not in
  the package. CI builds the wheel, installs it into a clean environment and runs the commands; a tag `v*` builds and
  publishes (`release.yml`; PyPI by trusted publishing, set up once on pypi.org by the owner).
- A protocol change starts here: `docs/protocol.md`, the C++ library, the Python SDK and frozen tests
  (`cpp/tests/test_world_proto.cpp`) in one commit; additions stay compatible (new messages, optional fields), a break
  needs a new protocol version.
- Commits never name an LLM as co-author.
- Dependencies permissive only. "Rotonyx" is a trademark (Apache-2.0 section 6).
- All documentation and code comments are English (Russian only in chat with the user).
- Before going public: rename C++ namespaces/targets away from the engine's `fdm` prefix if wanted (breaking for
  dependants — do it before the first public tag).

```bash
cmake --preset debug && cmake --build --preset debug && ctest --preset debug
python3 python/tests/sdk_test.py     # needs rotonyx-world-server: $ROTONYX_WORLD_SERVER or ../rotonyx-world/build/debug
python3 python/tests/bridges_test.py # the simulator bridges on synthetic streams (pymavlink / jsbsim parts skip if missing)
```

Reply to the user in Russian.
