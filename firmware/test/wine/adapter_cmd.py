#!/usr/bin/env python3
"""Send "++" lines to the adapter behind the tap and print the answers.

    python3 adapter_cmd.py PORT "++t compat 1" "++ver" ...

For setting the simulated adapter up between runs of a Windows program."""
import os, sys, termios, time, tty, select

fd = os.open(sys.argv[1], os.O_RDWR | os.O_NOCTTY)
tty.setraw(fd)
for line in sys.argv[2:]:
    os.write(fd, line.encode() + b"\n")
    out = b""
    end = time.time() + 0.6
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.1)
        if r:
            out += os.read(fd, 4096)
    print("%s -> %r" % (line, out))
os.close(fd)
