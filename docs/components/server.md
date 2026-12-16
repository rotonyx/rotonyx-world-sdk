# World server

The server is the session: it keeps the clock, the list of entities, and the world itself. It is the only part that
reads world data; everybody else gets the world from it.

## Two ways to run it

=== "Inside the viewer"

    Start the viewer and a server starts with it, on `ws://127.0.0.1:9110/`. This is all one computer needs.
    In ++esc++ → **Server** you choose who may join (this computer, the network, nobody), the port and the place.

=== "Alone, without a window"

    ```bash
    rotonyx-world-server --place 50.45,30.52
    ```

    ```text
    world: session origin 50.5, 30.5 (0.1 degree lattice); the place is the spawn point n -5565.97 e 1416.16
    world: building the region at 50.5, 30.5
    world: ready, origin ground 97.8984 m above sea
    world server 0.2.0: ws://127.0.0.1:9110/ session s-1797419567338, seed 1
    ```

    For test benches, continuous integration, a classroom server. It needs no graphics card. Viewers on other
    computers join it with `--listen 0.0.0.0`.

Both are the same server and build the same world from the same data files.

## What it does

- **Builds the world around the people in it.** A region of a few kilometres is built where a participant or a viewer
  says it is interested; more regions for participants far apart. Far ground out to tens of kilometres is built
  coarser.
- **Hands the world out.** To viewers as chunks to draw, to participants as solids to collide with. A chunk has a
  hash: a viewer that has seen it before takes it from its own disk.
- **Answers queries**: ground height, rays, what stands at a point.
- **Relays**: entity descriptions and poses from each participant to everyone else, key presses from a viewer to the
  entity's owner, canvas drawings from an owner to the viewers looking through its camera.
- **Moves bodies** for participants that ask: crates, cars with suspension, anything with a shape and a mass —
  with gravity, the terrain, buildings, trees and each other.
- **Keeps time**: rate, pause, step for the whole session.

## What it does not do

- It does not fly anything. Aerodynamics, engines, flight controllers are the participants' business.
- It does not check rights in this version: any participant may set the weather or pause the session. Run it on a
  network you trust.
- It asks no map server. The world comes from the data files on the disk ([World data](world-data.md)).

All options: [Server options](../reference/server.md).
