# Rotonyx World SDK

Rotonyx World is a shared 3D world on real terrain: a **world server** builds the world (terrain, land cover, roads,
buildings, trees) from open map data, and any program can join it as a participant — place entities, stream their
poses, hang cameras on them, ask the world for ground and obstacles, look through any camera in the **viewer**.

This repository is the open side of it:

| Path | What |
|---|---|
| `docs/protocol.md` | The Rotonyx World protocol (`rotonyx/world`, version 2): messages, entity descriptions, binary pose and chunk frames |
| `cpp/proto` | C++20 reference library of the protocol (`fdm_world_proto`, depends on nlohmann-json only) |
| `cpp/ws` | A small WebSocket hub and client (`fdm_world_ws`, POSIX sockets, no other dependencies) |
| `python/rotonyx_world` | Python SDK (asyncio) |
| `python/examples` | 23 examples from a box to a car, a plane, a walking man and camera effects; each has its own README |
| `python/bridges` | outside simulators as participants: PX4 SIH and ArduPilot SITL over MAVLink, JSBSim; each a small program with a README |
| `python/tests/sdk_test.py` | SDK test against a world server without a window |

The world server and the viewer are free to use and come as programs for Linux and Windows; their source is not
public.

- **Website:** https://world.rotonyx.com/ — what it is, pictures, downloads.
- **Documentation:** https://docs.rotonyx.com/ — overview, quick start, SDK guide, reference.
- **Rotonyx Physics:** https://rotonyx.com/physics — a multirotor flight dynamics model built from the drone's real
  parts (works with Betaflight and ArduPilot SITL); it flies in this world. A separate program, free for personal use.
- **Download** (version 0.2.1, about 270 MB each, checksums in
  [SHA256SUMS](https://data.rotonyx.com/releases/SHA256SUMS)):
  [Linux x86_64](https://data.rotonyx.com/releases/rotonyx-world-0.2.1-linux-x86_64.tar.gz),
  [Windows x86_64](https://data.rotonyx.com/releases/rotonyx-world-0.2.1-windows-x86_64.zip). Free to use under the
  [terms of use](https://docs.rotonyx.com/reference/terms.html); the SDK version 0.2.0 goes with it.

## Build the C++ part

```bash
cmake --preset debug && cmake --build --preset debug && ctest --preset debug
```

Needs CMake ≥ 3.25, a C++20 compiler, nlohmann-json ≥ 3.11 and, for the tests, Catch2 v3. To use it from your own
CMake project: `add_subdirectory(rotonyx-world-sdk)` and link `fdm_world_proto` / `fdm_world_ws`.

## Python

```bash
pip install rotonyx-world                 # the SDK (module rotonyx_world); needs only `websockets`
pip install "rotonyx-world[all]"          # plus what the simulator bridges need (pymavlink, jsbsim)
```

The package also brings the bridge commands `rotonyx-px4-sih`, `rotonyx-ardupilot-sitl` and `rotonyx-jsbsim`
(`python/bridges`). The examples are in this repository only; they run from a checkout with or without the package:

```bash
python3 python/examples/01_hello_box/hello_box.py            # with a viewer or a server running
python3 python/tests/sdk_test.py --host-bin /path/to/rotonyx-world-server
```

The package is described by `pyproject.toml` (version = `rotonyx_world.__version__`); a tag `v*` builds it and
publishes it (`.github/workflows/release.yml`).

## Licence

Apache License 2.0 (`LICENSE`). "Rotonyx" is a trademark; the licence does not grant rights to it (section 6).
Map data shown by the world has its own licences and attribution (OpenStreetMap contributors, ODbL; ESA WorldCover,
CC BY 4.0; elevation data sets); the server tells every participant in `welcome.session.credits`.
