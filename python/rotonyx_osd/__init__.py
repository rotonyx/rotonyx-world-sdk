"""A pilot's OSD drawn on the world's 2D canvas: the picture FPV goggles show.

The world does not know what an OSD is — it only gives every participant a canvas over the view of its entity
(rotonyx_world.canvas items, docs/canvas.md). This module is one OSD made of those items: mode, battery, current,
height, speed, timer, satellites and coordinates, the way home, a compass strip, an artificial horizon, your own rows
of text and blinking warnings. It is an example to copy: move the elements, drop some, read their places from your
firmware's settings, or draw something else entirely (an aeroplane's panel, a cockpit).

    import rotonyx_osd
    body = rotonyx_osd.data(armed=True, mode="ANGLE", alt=12.3, climb=0.8, speed=7.0, vbat=15.9, cells=4)
    items = rotonyx_osd.draw(body, quat=q, fov_deg=90.0)      # q: the aircraft's attitude, [w, x, y, z]
    await world.canvas(entity, items, "fpv", ttl=2.0)         # ten times a second

Layout: text is 1/32 of the screen height; everything hangs on the screen's corners and its middle (groups), so it
keeps its shape on any screen.
"""
import math
import time

from rotonyx_world import group, line, polygon, polyline, text

WHITE, RED, AMBER, DIM, BLACK = "#ffffff", "#ff5240", "#ffc740", "#d9e0e6e6", "#000000b3"
FS = 1.0 / 32.0           # text size, share of the screen height
MX, MY = 0.05, 0.06       # margins from the screen's edges
ROW = FS * 1.25
FONT = "mono-bold"
CHAR = 0.602              # width of a mono character, share of the text size
THIN, THICK = 0.00185, 0.0037     # a line and the dark line under it (2 and 4 pixels of a 1080-row screen)
LOW_CELL_V = 3.5


def data(*, armed=False, mode="", alt=None, climb=None, speed=None, vbat=None, cells=0, amps=None, mah=None,
         armed_time=0.0, gps=None, home=None, lines=(), warnings=()):
    """What the OSD shows, as one dictionary for draw(). Everything is optional; what you leave out is not drawn.

    alt m above the start, climb m/s up, speed m/s over the ground (None: a dash); vbat V of the pack and its cells
    in series; amps A, mah used; armed_time s. gps: {"sats", "fix", "lat", "lon"}. home: (distance m, bearing to it
    in degrees from north). lines: your own rows of text on the left (airspeed, throttle...); warnings: rows that
    blink in the middle."""
    o = {"armed": bool(armed), "mode": mode, "selected_mode": "" if armed else mode, "armed_time": armed_time,
         "alt": alt, "climb": climb, "speed": speed, "gps": {"present": False}, "home": {"set": False}}
    if vbat is not None:
        o["vbat"], o["cell"] = vbat, (vbat / cells if cells else 0.0)
    if amps is not None:
        o["amps"], o["mah"] = amps, mah or 0.0
    if gps is not None:
        o["gps"] = {"present": True, "healthy": True, "sats": int(gps.get("sats", 0)), "fix": bool(gps.get("fix")),
                    "fix_ever": bool(gps.get("fix_ever", gps.get("fix"))), "lat": gps.get("lat", 0.0),
                    "lon": gps.get("lon", 0.0)}
    if home is not None:
        o["home"] = {"set": True, "distance": home[0], "direction_deg": home[1]}
    if lines:
        o["lines"] = [str(x) for x in lines]
    if warnings:
        o["warnings"] = [str(x) for x in warnings]
    return {"osd": o}


def euler_deg(quat):
    """[w, x, y, z] body (forward, right, down) -> world (north, east, down) as roll, pitch, heading in degrees."""
    w, x, y, z = quat
    roll = math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    pitch = math.asin(max(-1.0, min(1.0, 2 * (w * y - z * x))))
    yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return math.degrees(roll), math.degrees(pitch), math.degrees(yaw) % 360.0


def _t(x, y, s, size=FS, color=WHITE, align="left"):
    return text(x, y, s, size, color, align, FONT)


def _stroke(x, y, x2, y2, color=WHITE):
    """A light line on a dark one: seen over sky and ground alike."""
    return [line(x, y, x2, y2, BLACK, THICK), line(x, y, x2, y2, color, THIN)]


def _alpha(rgb, a):
    return "%s%02x" % (rgb[:7], max(0, min(255, round(a * 255))))


def compass(heading_deg, width=0.56):
    """The strip at the top: ±60° around the heading, a tick every 10°, a label every 30°. Items for a group at the
    top middle of the screen."""
    out, span, y = [], 120.0, MY + FS * 0.1
    per_deg, small = width / span, FS * 0.7
    names = {0: "N", 90: "E", 180: "S", 270: "W"}
    d0 = int(math.floor((heading_deg - span / 2) / 10.0)) * 10
    for k in range(d0, int(heading_deg + span / 2) + 11, 10):
        off = (k - heading_deg) * per_deg
        if abs(off) > width / 2:
            continue
        deg = k % 360
        major = deg % 30 == 0
        h = FS * (0.55 if major else 0.3)
        e = (abs(off) - width * 0.35) / (width * 0.15)                  # fades towards the ends
        a = 1.0 - max(0.0, min(1.0, e)) ** 2 * (3 - 2 * max(0.0, min(1.0, e)))
        out += [line(off, y, off, y + h, _alpha("#000000", 0.7 * a), THICK), line(off, y, off, y + h, _alpha(WHITE, a), THIN)]
        if major:
            out.append(_t(off, y + h + small * 1.05, names.get(deg, str(deg)), FS if deg in names else small,
                          _alpha("#ffd94d" if deg == 0 else WHITE, a), "center"))
    out.append(polygon([(0, y - FS * 0.05), (-FS * 0.3, y - FS * 0.5), (FS * 0.3, y - FS * 0.5)], AMBER))
    out.append(_t(0, y + FS * 2.4, "%03d" % (round(heading_deg) % 360), small, DIM, "center"))
    return out


def horizon(roll_deg, pitch_deg, fov_deg):
    """The artificial horizon: a group for the middle of the screen, turned by the roll and moved by the pitch (one
    screen height is the camera's vertical field of view)."""
    per_deg = 1.0 / max(fov_deg, 10.0)
    y = pitch_deg * per_deg                                             # nose up: the horizon goes down
    items = []
    for s in (-1.0, 1.0):
        items += _stroke(s * FS * 1.5, y, s * 0.22, y)
    for deg in (-20.0, -10.0, 10.0, 20.0):                              # short marks every 10° of pitch
        items.append(line(-FS * 0.6, y + deg * per_deg, FS * 0.6, y + deg * per_deg, "#ffffff8c", 0.0014))
    return group(0.5, 0.5, items, rotate=-roll_deg)


def arrow(x, y, angle_deg, r):
    """An arrow head pointing `angle_deg` clockwise from "up"."""
    a = math.radians(angle_deg)
    dx, dy = math.sin(a), -math.cos(a)
    sx, sy = -dy, dx
    pts = [(x + dx * r, y + dy * r), (x - dx * r * 0.7 + sx * r * 0.6, y - dy * r * 0.7 + sy * r * 0.6),
           (x - dx * r * 0.35, y - dy * r * 0.35), (x - dx * r * 0.7 - sx * r * 0.6, y - dy * r * 0.7 - sy * r * 0.6)]
    return [polyline(pts, "#000000d9", THICK, closed=True), polygon(pts, WHITE)]


def draw(body, *, quat=None, roll_deg=0.0, pitch_deg=0.0, heading_deg=0.0, fov_deg=90.0, now=None, horizon_shown=True):
    """The canvas items of the OSD for data(...). quat ([w, x, y, z], body to north-east-down) or the three angles
    turn the horizon and the compass; fov_deg is the vertical field of view of the camera the OSD is for."""
    o = body.get("osd", body)
    if quat is not None:
        roll_deg, pitch_deg, heading_deg = euler_deg(quat)
    now = time.time() if now is None else now
    armed = bool(o.get("armed"))
    mode = str(o.get("mode", "")) if armed else "DISARMED"
    if not armed and o.get("selected_mode"):
        mode += "  " + str(o["selected_mode"])
    cell = float(o.get("cell", 0.0) or 0.0)
    low = 0.0 < cell < LOW_CELL_V

    top_left = [_t(MX, MY, mode, FS, WHITE if armed else DIM)]
    for i, row in enumerate(list(o.get("lines", []))[:10]):             # your own rows under the mode
        top_left.append(_t(MX, MY + (2.5 + i) * ROW, row, FS * 0.85, DIM))

    top_right = []
    if "vbat" in o:
        volts = "%.1fV  %.2fV" % (o["vbat"], cell) if cell > 0.0 else "%.1fV" % o["vbat"]
        top_right.append(_t(-MX, MY, volts, FS, RED if low else WHITE, "right"))

    bottom_left = []
    if "amps" in o:
        bottom_left.append(_t(MX, -MY, "%.1fA  %dmAh" % (o["amps"], round(o.get("mah", 0.0))), FS, WHITE))
    g = o.get("gps", {})
    if g.get("present"):
        sats_bad = not g.get("fix") or int(g.get("sats", 0)) < 4
        bottom_left.append(_t(MX, -MY - ROW, "SAT %d" % int(g.get("sats", 0)) if g.get("healthy") else "SAT NC", FS, RED if sats_bad else WHITE))
        if g.get("fix_ever") and (g.get("fix") or now % 1.0 < 0.5):     # a lost fix: the last coordinates blink
            bottom_left.append(_t(MX, -MY - 2 * ROW, "%.6f  %.6f" % (g.get("lat", 0.0), g.get("lon", 0.0)), FS, DIM))

    climb = o.get("climb") or 0.0
    mark = "↑" if climb > 0.3 else ("↓" if climb < -0.3 else " ")
    alt = "%.1f%s" % (o["alt"], mark) if o.get("alt") is not None else "-"
    spd = "%d" % round(o["speed"] * 3.6) if o.get("speed") is not None else "-"      # km/h
    sec = int(o.get("armed_time", 0.0))
    bottom_right = [_t(-MX, -MY, "ALT %s  SPD %s  %d:%02d" % (alt, spd, sec // 60, sec % 60), FS, WHITE, "right")]

    home = o.get("home", {})
    home_text = "H %dm" % round(home.get("distance", 0.0)) if home.get("set") else "H -"
    bottom_mid = [_t(0, -MY, home_text, FS, DIM, "center")]
    if home.get("set") and home.get("distance", 0.0) > 2.0:             # where home is, from the nose
        half = len(home_text) * CHAR * FS / 2
        bottom_mid += arrow(-half - FS * 0.8, -MY - FS * 0.35, home.get("direction_deg", 0.0) - heading_deg, FS * 0.5)

    k = FS * 0.5
    middle = _stroke(-k, 0, k, 0) + _stroke(0, -k, 0, k)                 # the cross in the middle
    warnings = [str(x) for x in o.get("warnings", [])]
    if armed and low:
        warnings.append("LOW BATTERY")
    if warnings and now % 1.0 < 0.65:
        middle += [_t(0, 0.18 + i * ROW, w, FS, RED, "center") for i, w in enumerate(warnings)]

    out = [group(0, 0, top_left), group(1, 0, top_right), group(0, 1, bottom_left), group(1, 1, bottom_right),
           group(0.5, 1, bottom_mid), group(0.5, 0, compass(heading_deg))]
    if horizon_shown:
        out.append(horizon(roll_deg, pitch_deg, fov_deg))
    out.append(group(0.5, 0.5, middle))
    return _short(out)


def _short(v):
    """Numbers to four decimals (a ten-thousandth of the screen): the drawing travels ten times a second."""
    if isinstance(v, float):
        return round(v, 4)
    if isinstance(v, list):
        return [_short(x) for x in v]
    if isinstance(v, dict):
        return {k: _short(x) for k, x in v.items()}
    return v
