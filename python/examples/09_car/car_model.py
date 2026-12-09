"""The car of example 09, shared by car.py (it drives itself) and drive.py (you drive): its model and how it meets the
world. Not a script to run."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from rotonyx_world import axis_quat, box_solid, node, primitive, yaw_quat  # noqa: E402

WHEELBASE, TRACK, WHEEL_R = 2.6, 1.5, 0.35   # m
FRONT = 2.0                                  # m from the middle to the bumpers
HZ = 30


def wheel(name, pos, parent=""):
    """A wheel: frame turned so the cylinder's axis points sideways, spinning about that axis."""
    return node(name, pos, parent=parent, quat=axis_quat((1, 0, 0), math.pi / 2), joint="spin", axis=(0, 0, 1),
                model=primitive("cylinder", [2 * WHEEL_R, 2 * WHEEL_R, 0.25], "#222222"))


# Origin of the car: on the ground, midway between the axles. Nodes are in its axes: x forward, y right, z down.
CAR = {
    "name": "car", "kind": "vehicle",
    "nodes": [
        node("body", (0, 0, -0.75), model=primitive("box", [4.0, 1.8, 0.6], "#c0392b")),
        node("cabin", (-0.3, 0, -1.35), model=primitive("box", [2.0, 1.6, 0.6], "#34495e")),
        node("steer_fl", (WHEELBASE / 2, -TRACK / 2, -WHEEL_R), joint="hinge", axis=(0, 0, 1)),
        wheel("wheel_fl", (0, 0, 0), parent="steer_fl"),
        node("steer_fr", (WHEELBASE / 2, TRACK / 2, -WHEEL_R), joint="hinge", axis=(0, 0, 1)),
        wheel("wheel_fr", (0, 0, 0), parent="steer_fr"),
        wheel("wheel_rl", (-WHEELBASE / 2, -TRACK / 2, -WHEEL_R)),
        wheel("wheel_rr", (-WHEELBASE / 2, TRACK / 2, -WHEEL_R)),
    ],
    # joint order: steer_fl, wheel_fl, steer_fr, wheel_fr, wheel_rl, wheel_rr
    "solid": box_solid([4.0, 1.8, 1.6], top=-1.65, mass_kg=1300),
    "cameras": [{"name": "driver", "pos": [0.2, -0.4, -1.45], "fov_deg": 70}],
}


class Car:
    """Where the car is and how it stands: position (m NED), heading (rad), speed (m/s, < 0 backwards), steering."""

    def __init__(self, entity, n, e, heading):
        self.id, self.n, self.e, self.heading = entity, n, e, heading
        self.z, self.v, self.steer = None, 0.0, 0.0
        self.pitch = self.roll = 0.0

    async def obstacle(self, w, dt):
        """What would we hit this tick? Three rays from the bumper we move towards, 0.5 m above the ground, as long
        as this tick's travel + 0.5 m. Anything lower (a kerb, a speed bump) the car drives over. A ray that starts
        inside something (the side scraped a trunk while turning) does not count: the car may drive out."""
        c, s = math.cos(self.heading), math.sin(self.heading)
        sign = -1.0 if self.v < 0 else 1.0
        reach = abs(self.v) * dt + 0.5
        ground = self.z if self.z is not None else 0.0
        rays = []
        for side in (-0.85, 0.0, 0.85):
            a = (self.n + sign * c * FRONT - s * side, self.e + sign * s * FRONT + c * side, ground - 0.5)
            rays.append((a, (a[0] + sign * c * reach, a[1] + sign * s * reach, a[2])))
        hits = await w.raycasts(rays, ignore=[self.id])
        return next((h for h in hits if h["hit"] and h["kind"] != "ground" and h["distance"] > 0.01), None)

    def move(self, dt):
        """Bicycle model: the car turns about the rear axle by v / wheelbase * tan(steer)."""
        self.heading += self.v / WHEELBASE * math.tan(self.steer) * dt
        self.n += math.cos(self.heading) * self.v * dt
        self.e += math.sin(self.heading) * self.v * dt

    async def settle(self, w):
        """Stand on what is under the four wheels (ground, a speed bump, a roof...) and tilt to it."""
        c, s = math.cos(self.heading), math.sin(self.heading)
        wheels = [(WHEELBASE / 2, -TRACK / 2), (WHEELBASE / 2, TRACK / 2), (-WHEELBASE / 2, -TRACK / 2), (-WHEELBASE / 2, TRACK / 2)]
        down, _, _ = await w.height([(self.n + c * x - s * y, self.e + s * x + c * y) for x, y in wheels],
                                    objects=True, ignore=[self.id])
        fl, fr, rl, rr = down
        target = sum(down) / 4
        self.z = target if self.z is None else self.z + (target - self.z) * 0.5    # a soft suspension
        self.pitch = math.atan2((rl + rr) / 2 - (fl + fr) / 2, WHEELBASE)         # nose up when the front is higher
        self.roll = math.atan2((fr + rr) / 2 - (fl + rl) / 2, TRACK)              # right side down when it is lower

    def pose(self, w):
        """The pose and the joints: steering on both front hinges, wheel spin v / r on all four."""
        spin = self.v / WHEEL_R
        c, s = math.cos(self.heading), math.sin(self.heading)
        w.set_pose(self.id, (self.n, self.e, self.z), quat=yaw_quat(self.heading, self.pitch, self.roll),
                   joints=[self.steer, spin, self.steer, spin, spin, spin], vel=(c * self.v, s * self.v, 0.0))
