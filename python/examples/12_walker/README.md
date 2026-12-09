# 12 · A walking man

A little man made of primitives that you walk from the viewer's keyboard: W/S walk, A/D turn, Shift
run, Space jump; from his eyes, mouse look like a shooter. Arms and legs are hinge joints swinging with the stride.

- He follows the ground and stands on whatever is under his feet (`height(objects=True)`): a 0.3 m platform in
  front of him he steps onto.
- Rays at knee and chest height one step ahead stop him at walls, trees and solid entities: the 1.2 m crate.
- Jumping and falling are a few lines of his own physics (gravity, landing on the top below).
- First person (C: his eyes) plays like a shooter. The `eyes` camera says `capture_mouse`: the viewer hides the
  cursor and sends mouse movement (`subscribe(mouse=True)`, input axes `mouse_x`/`mouse_y`); the mouse turns him
  and tilts his head (a hinge on the `neck` node that carries the camera), W/S walk, A/D step aside, Shift runs.
  Leave the eyes (C, Tab, Esc) and the viewer lets the mouse go.
- The script knows which view the player is in from `watch` messages (`w.on("watch", fn)`: who looks at the entity
  and through which camera): from behind A/D turn him, from his eyes A/D step aside.

## Run

```bash
python3 python/examples/12_walker/walker.py
```

You need a running world: start the viewer, which hosts one on `ws://127.0.0.1:9110` (or `rotonyx-world-server --place LAT,LON` without a window: the same real world). Another world: pass its address, e.g. `ws://192.168.1.20:9110/`, or set `ROTONYX_WORLD`. Ctrl+C ends the script; its entities leave with it.
