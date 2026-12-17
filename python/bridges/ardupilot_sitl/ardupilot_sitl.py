#!/usr/bin/env python3
"""ArduPilot SITL flying its own built-in physics appears in a Rotonyx world.

    arducopter --model quad --defaults copter.parm --home LAT,LON,ALT,YAW     # the firmware, built for SITL
    python3 ardupilot_sitl.py                                                 # here
    python3 ardupilot_sitl.py --demo                                          # ...and fly it: take off, a square

The firmware simulates the aircraft inside itself and reports the simulation truth as SIM_STATE and its outputs as
SERVO_OUTPUT_RAW; this bridge asks for both on the firmware's first serial port (TCP 5760: a SITL firmware waits for
a connection there before it starts; --connect tcp:127.0.0.1:5762 if a ground station has it) and moves a world
entity. Details: https://docs.rotonyx.com/components/bridge-ardupilot-sitl
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import mavlink_bridge  # noqa: E402


def start_hint(lat, lon, alt):
    return f"arducopter --model quad --defaults copter.parm --home {lat:.7f},{lon:.7f},{alt:.1f},0"


def make_demo(height, side):
    """A flight without a ground station, for a multicopter: GUIDED, arm, take off, then a square for ever. Commands
    are repeated until the firmware does them (it refuses to arm until its position estimate is ready)."""
    s = {"next": 0.0, "corner": 0, "since": 0.0, "said": ""}
    corners = [(0.0, 0.0), (side, 0.0), (side, side), (0.0, side)]

    def say(text):
        if s["said"] != text:
            s["said"] = text
            print("demo:", text)

    def demo(mav, mavutil, state, now):
        if now < s["next"]:
            return
        s["next"] = now + 1.0
        ml = mavutil.mavlink
        with state.lock:
            armed, mode, est, local = state.armed, state.mode, state.est, state.local
            fix = bool(state.gps and state.gps["fix"])
        rel = est["rel_alt"] if est else 0.0
        if not armed:
            say("waiting for the position estimate, then arming" if fix else "waiting for the GPS fix")
            s["corner"], s["up"] = 0, False
            if fix:
                if mode != "GUIDED":
                    mav.set_mode("GUIDED")
                else:
                    mav.mav.command_long_send(mav.target_system, mav.target_component, ml.MAV_CMD_COMPONENT_ARM_DISARM,
                                              0, 1, 0, 0, 0, 0, 0, 0)
        elif not s.get("up"):
            say(f"taking off to {height:.0f} m")
            if rel > 0.9 * height:
                s["up"], s["since"] = True, now
            elif rel < 1.0:
                mav.mav.command_long_send(mav.target_system, mav.target_component, ml.MAV_CMD_NAV_TAKEOFF, 0,
                                          0, 0, 0, 0, 0, 0, height)
        else:
            say(f"flying a {side:.0f} m square")
            n, e = corners[s["corner"]]
            if (local and math.hypot(local[0] - n, local[1] - e) < 2.0) or now - s["since"] > 40.0:
                s["corner"], s["since"] = (s["corner"] + 1) % 4, now
                n, e = corners[s["corner"]]
            mav.mav.set_position_target_local_ned_send(0, mav.target_system, mav.target_component, ml.MAV_FRAME_LOCAL_NED,
                                                       0x0DF8, n, e, -height, 0, 0, 0, 0, 0, 0, 0, 0)
    return demo


def extra(ap):
    ap.add_argument("--demo", action="store_true", help="fly it (a multicopter): arm, take off, a square, for ever")
    ap.add_argument("--demo-height", type=float, default=15.0, help="m")
    ap.add_argument("--demo-side", type=float, default=60.0, help="m")


def cli():
    """The command rotonyx-ardupilot-sitl of the installed package."""
    args = mavlink_bridge.arguments(__doc__, "tcp:127.0.0.1:5760", extra).parse_args()
    mavlink_bridge.main(args, "ArduPilot SITL", start_hint,
                        make_demo(args.demo_height, args.demo_side) if args.demo else None)


if __name__ == "__main__":
    cli()
