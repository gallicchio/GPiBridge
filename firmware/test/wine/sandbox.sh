#!/bin/sh
# sandbox.sh COMMAND...: run COMMAND with every real serial device of this computer
# covered by /dev/null (bubblewrap, no root needed).  Windows programs scan COM ports,
# and Wine maps COM numbers to /dev/ttyS*, /dev/ttyUSB* and /dev/ttyACM* by itself (even
# for numbers its registry leaves empty), so without this a scan reaches whatever is
# plugged in: an adapter on the bench, an instrument's USB serial port.  The pseudo-
# terminals of sim_board and pty_tap.py stay reachable.
set -e
args=""
for d in /dev/ttyS* /dev/ttyUSB* /dev/ttyACM* /dev/ttyAMA* /dev/rfcomm*; do
    [ -e "$d" ] && args="$args --ro-bind /dev/null $d"
done
# shellcheck disable=SC2086
exec bwrap --dev-bind / / $args "$@"
