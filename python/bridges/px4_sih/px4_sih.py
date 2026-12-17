#!/usr/bin/env python3
"""PX4 flying its own built-in simulation (SIH) appears in a Rotonyx world.

    make px4_sitl_sih sihsim_quadx        # in the PX4 source tree (older releases: make px4_sitl sihsim_quadx)
    python3 px4_sih.py                    # here; the world is the viewer or rotonyx-world-server

The firmware simulates the aircraft inside itself and reports the simulation truth as HIL_STATE_QUATERNION and its
motor outputs as HIL_ACTUATOR_CONTROLS; this bridge asks for both on PX4's API link (UDP 14540) and moves a world
entity. Details: https://docs.rotonyx.com/components/bridge-px4-sih
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import mavlink_bridge  # noqa: E402


def start_hint(lat, lon, alt):
    return (f"PX4_HOME_LAT={lat:.7f} PX4_HOME_LON={lon:.7f} PX4_HOME_ALT={alt:.1f} make px4_sitl_sih sihsim_quadx\n"
            f"    (or in its shell: param set SIH_LOC_LAT0 {lat:.7f}; param set SIH_LOC_LON0 {lon:.7f}; "
            f"param set SIH_LOC_H0 {alt:.1f}; then restart it)")


def cli():
    """The command rotonyx-px4-sih of the installed package."""
    args = mavlink_bridge.arguments(__doc__, "udpin:0.0.0.0:14540").parse_args()
    mavlink_bridge.main(args, "PX4 SIH", start_hint)


if __name__ == "__main__":
    cli()
