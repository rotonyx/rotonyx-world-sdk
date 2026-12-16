# The 2D canvas: draw over the view of your entity

Every participant of a Rotonyx world can draw on a flat canvas that lies over the picture of whoever looks at its
entity: an OSD like in FPV goggles, gauges, a cockpit panel, a target mark, a message. **The world itself draws none
of these.** It does not know what an OSD is; it shows the shapes you send. A copter draws one OSD, an aeroplane
another, somebody reads the places of the elements from a firmware's settings — it is your program's choice, and you
change it without waiting for a new viewer.

![An instrument panel drawn by example 22](img/canvas_panel.jpg)

## One call

```python
from rotonyx_world import World, text, line, group

await world.canvas(entity_id, [text(0.05, 0.08, "HOLD", 0.03),
                               group(0.5, 0.5, [line(-0.1, 0, 0.1, 0)], rotate=-roll_deg)],
                   camera="fpv", ttl=2.0)
```

- The drawing belongs to **your entity**. Viewers see it only while they look at that entity.
- `camera="fpv"`: only through that camera of the entity. `camera=""`: through any of its cameras and in the
  third-person view. Both may be on the screen at once (a panel for the cockpit, a name plate for everyone).
- Each call **replaces** your previous drawing for that camera; `[]` clears it.
- A viewer who starts looking later has seen nothing yet, so **send the drawing again a few times a second** (ten
  for something that moves). With `ttl` a viewer drops the drawing that many seconds after your last one — give one
  to anything live, so a frozen picture does not stay when your program stops.

C++: `fdm/world/proto/Canvas.h` has the same builders (`fdm::world_proto::canvas::text(...)`, `group(...)`,
`overlay(entity, camera, items, ttl)`); the message is section 5 of [the protocol](protocol.md).

## Where things are

Two ways to say where, and you can mix them.

**The screen's shares** — the top level of a drawing. `x` and `y` run from 0 to 1 across the screen (x right, y down
from the top-left corner). Sizes — text height, line width, a circle's radius — are shares of the screen's
**height**. Simple, but a square drawn with `w = h` is as wide as the screen is, and a turned shape is skewed.

**A group** — a frame of your own. `group(x, y, items, rotate, scale)` puts an origin at `(x, y)` and inside it
**everything is a share of the screen height**: positions and sizes alike, x right and y down from the origin, and
negative numbers are fine. A square is a square on any screen, and the whole group turns (`rotate`, degrees
clockwise) and grows (`scale`) as one piece. Groups can be inside groups.

So the usual way to lay out a drawing: hang a group on a corner or the middle of the screen and draw around its
origin.

```python
group(0, 0, [...])       # the top-left corner:  x from the left edge, y from the top
group(1, 0, [...])       # the top-right corner: use negative x
group(0.5, 1, [...])     # the middle of the bottom edge: negative y goes up
group(0.5, 0.5, [...])   # the middle of the screen: a cross, a horizon
```

The screen is 1 high and `width / height` wide in these units (1.78 on a 16:9 screen): what must stay on a narrow
screen should hang within ±0.6 of the middle or on a corner.

## What you can draw

| Item | Python | Notes |
|---|---|---|
| Text | `text(x, y, s, size, color, align, font, outline)` | `(x, y)` is the start of the baseline; `align` left / center / right says which point of the text `x` is. `font`: `sans`, `mono`, `mono-bold`. A mono character is 0.6 of `size` wide — enough to place things next to a text. `outline=True` puts a dark edge around the letters: readable over sky and ground. |
| Line | `line(x, y, x2, y2, color, width)` | For a line seen over anything, draw a dark, wider one under a light one. |
| Line through points | `polyline(points, color, width, closed)` | `[(x, y), …]`, at most 512 points. |
| Filled shape | `polygon(points, color)` | Its outline; it must not cross itself. |
| Box | `rect(x, y, w, h, color, fill, width)` | |
| Circle | `circle(x, y, r, color, fill, width)` | |
| Part of a circle | `arc(x, y, r, start, end, color, width)` | Degrees clockwise from "up": a gauge's scale. |
| Bar | `bar(x, y, w, h, value, color)` | A frame filled from the left by `value` 0…1. |
| Picture | `image(x, y, src, w, h, color)` | `(x, y)` is its top-left corner; give `w` or `h` and the other follows the picture. `color` tints it. |
| Group | `group(x, y, items, rotate, scale)` | See above. |

**Colours** are `"#rrggbb"` or `"#rrggbbaa"` (the last two digits: 00 clear … ff solid).

**Pictures.** `src` is either a file path **on the viewer's computer** (fine when you run both) or the picture
itself: `image_data("badge.png")` turns a PNG, JPEG or WebP file into a `data:` source that travels inside the
drawing. A viewer reads each source once and keeps it. An inline picture is sent with every drawing, so keep it small
(an icon, a gauge face: a few kilobytes) — or put it in a drawing of its own that you send once a second, on another
camera name or the `""` layer.

**Order.** Items are drawn in the order you give them: the panel's background first, the needle last.

**What moves.** There is no animation in the canvas: you send the next drawing. Blinking is "draw it in half of the
calls"; a needle is a group with a new `rotate`.

## Knowing what the viewer sees

- A camera's `fov_deg` is its **vertical** field of view, so one screen height is `fov_deg` degrees: a horizon line
  for a pitch of 10° on a 100° camera lies 0.1 below the middle. Roll is a group's `rotate`.
- Your entity's attitude is yours — the canvas does not add a horizon or a compass for you.
- The viewer's own key **O** hides and shows all participants' drawings.

## Limits

A viewer draws at most 2,000 items of one drawing and 512 points of one line; a `data:` picture may be 4 MB. Unknown
items and fields are skipped, so a newer program still draws on an older viewer what that viewer knows.

## Examples

- [22 · An instrument panel](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/22_canvas): dials, an attitude indicator, a turning
  heading rose, a picture — groups inside groups.
- [11 · Drawing on the screen](https://github.com/rotonyx/rotonyx-world-sdk/tree/main/python/examples/11_hud): the first steps — text, bars, a graph.
- `python/rotonyx_osd`: a whole pilot's OSD (mode, battery, height, speed, satellites, home arrow, compass strip,
  horizon, blinking warnings) as about 200 lines of these items. The simulator bridges draw it; copy it and make it
  yours.
- 21 (monster truck), 13 and 14 (aeroplanes), 08 and 09 (cars): small drawings beside the action.
