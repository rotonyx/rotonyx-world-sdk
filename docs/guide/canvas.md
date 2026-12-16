# Drawing on the screen

Over the view of your entity you may draw on a flat canvas: an OSD, gauges, a cockpit panel, a warning. The world
draws none of these by itself — each participant decides what its pilot sees.

![An instrument panel drawn by a participant](../img/shot-panel.jpg)

## One call

```python
from rotonyx_world import text, line, group

await w.canvas(drone, [text(0.05, 0.08, "HOLD", 0.03),
                       group(0.5, 0.5, [line(-0.1, 0, 0.1, 0)], rotate=-roll_deg)],
               camera="fpv", ttl=2.0)
```

- The drawing belongs to **your entity**; viewers see it only while they look at it.
- `camera="fpv"`: only through that camera. `camera=""`: through any camera and in the third-person view.
- Each call **replaces** your previous drawing for that camera; `[]` clears it.
- **Send it again a few times a second** (ten for something that moves): a viewer who starts looking later has seen
  nothing yet. With `ttl` a viewer drops the drawing that many seconds after your last one — so a frozen picture
  does not stay when your program stops.

## Where things are

`x` and `y` run from 0 to 1 across the screen, from the top-left corner. Sizes — text height, line width, a radius
— are shares of the screen's **height**, so a drawing keeps its proportions on any screen.

A `group(x, y, items, rotate, scale)` is a frame of your own: inside it everything is in shares of the screen
height from the group's origin, and the whole group turns and scales together. That is how a horizon line banks or
a compass rose turns.

## The items

`text`, `line`, `polyline`, `polygon`, `rect`, `circle`, `arc`, `bar`, `image`, `group`. Each is a small builder
function; the full table with every field is in [2D canvas items](../canvas.md).

```python
from rotonyx_world import arc, bar, circle, text

gauge = group(0.12, 0.85, [
    arc(0, 0, 0.07, -120, 120, "#ffffff", 0.004),                 # the scale
    line(0, 0, *needle(speed), "#f2d21b", 0.005),                 # your own helper for the needle's tip
    text(0, 0.03, f"{speed:.0f}", 0.035, align="center"),
    bar(-0.06, 0.06, 0.12, 0.012, fuel, "#2ecc71"),
])
```

## A ready OSD to copy

The package carries `rotonyx_osd`: a pilot's OSD in about two hundred lines of these items — mode, battery, height,
speed, timer, satellites, home, a compass strip, an artificial horizon.

```python
import rotonyx_osd

body = rotonyx_osd.data(armed=True, mode="ANGLE", alt=12.3, climb=0.8, speed=7.0, vbat=15.9, cells=4)
await w.canvas(drone, rotonyx_osd.draw(body, quat=attitude, fov_deg=90.0), "fpv", ttl=2.0)
```

It is an example, not a rule: move the elements, drop some, or draw an aeroplane's panel instead.

Next: [Weather and time](weather-time.md).
