# Entities and models

An entity is a description the server keeps and gives to everyone: a name, a kind, a model, and optionally nodes
with joints, cameras, a solid, and how it moves.

## Three kinds of model

=== "Primitive"

    ```python
    from rotonyx_world import primitive
    {"name": "tank", "model": primitive("cylinder", [2.0, 2.0, 3.0], "#8a8f93")}
    ```

    `box`, `sphere`, `cylinder`, `capsule`; size along forward, right, down.

=== "glTF"

    ```python
    from rotonyx_world import gltf
    {"name": "statue", "model": gltf("/home/me/models/statue.glb")}      # a path on the viewer's computer
    {"name": "statue", "model": gltf("https://example.org/statue.glb")}  # or an address the viewer can reach
    ```

    glTF axes (+Y up, −Z forward) are turned into the entity's axes by the viewer.

=== "Nodes"

    A model made of parts that move against each other — see below.

## Nodes and joints

A node is a named frame inside the entity: a position in its parent's axes, an optional model of its own, and an
optional joint.

```python
from rotonyx_world import node, primitive

MILL = {
    "name": "windmill",
    "nodes": [
        node("tower", (0, 0, -6), model=primitive("cylinder", [3, 3, 12], "#d5c4a1")),
        node("head", (0, 0, -12), joint="hinge", axis=(0, 0, 1),                 # turns about "down"
             model=primitive("box", [3, 2, 2], "#7f5539")),
        node("rotor", (1.8, 0, 0), parent="head", joint="spin", axis=(1, 0, 0),  # spins about "forward"
             model=primitive("sphere", [0.8, 0.8, 0.8], "#3d2b1f")),
    ],
}
```

| Joint | Its value is | Use |
|---|---|---|
| `hinge` | an angle, rad | a door, a control surface, a steering wheel |
| `slider` | a distance, m | a suspension strut, a piston |
| `spin` | a rate, rad/s — the viewer turns it by itself | a rotor, a propeller, a wheel |

Joint values travel with the pose, in the order of the entity's joint nodes:

```python
w.set_pose(mill, (30, -15, ground), yaw=0.0, joints=[head_angle, rotor_rate])
```

![Entities made of primitives, nodes and joints](../img/shot-shapes.jpg)

## Many of the same: templates

Describe once, copy many times — one message for a whole convoy:

```python
from rotonyx_world import copy

await w.define("truck", {"model": primitive("box", [6, 2.4, 2.6], "#556b2f")})
ids = await w.spawn([copy("truck", f"truck {k}", (100 + 12 * k, 0, ground - 1.3)) for k in range(20)])
```

## A solid: what others hit

The model is what viewers draw. The **solid** is what rays hit and what other participants' physics collides with —
give one to anything that should be an obstacle:

```python
from rotonyx_world import box_solid

{"name": "container", "model": primitive("box", [6, 2.4, 2.6], "#2c7fb8"),
 "solid": box_solid([6, 2.4, 2.6], mass_kg=2200)}
```

A solid may be a few convex shapes; a mass tells a colliding simulator how heavy the thing is.

## How it moves

```python
{"physics": "static"}                       # it stays
{"physics": "owner"}                        # you send its poses (the default)
{"physics": "server"}                       # the server moves it
```

Set the default for all your entities when connecting: `World.connect(url, physics="server")`.
See [Moving things](moving.md) and [Bodies the server moves](server-physics.md).

## Everything a description may hold

`name`, `kind` (a word for lists and for rays: `aircraft`, `vehicle`, `building`, `prop`, …), `model` or `nodes`,
`pose`, `solid`, `physics`, `cameras`, `inputs`, `persist`. The full table is in
[the protocol, section 4](../protocol.md#4-entities).
