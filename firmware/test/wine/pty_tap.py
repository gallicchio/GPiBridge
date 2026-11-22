#!/usr/bin/env python3
"""A pseudo-terminal in front of another, which writes down every byte both ways.

    python3 pty_tap.py ADAPTER_TTY LINK LOG [CONTROL_SOCKET]

Opens ADAPTER_TTY (sim_board's pseudo-terminal; or, for wine_bench.py, a real GPiBridge,
which it opens only by its /dev/serial/by-id/ name), makes a new pseudo-terminal whose
name is linked at LINK, and copies bytes between them until killed.  Each burst is
written to LOG as one line: the time, '>' for host to adapter or '<' for adapter to
host, and the bytes as Python writes them (so CR, LF and ESC show).  A Windows
program under Wine opens LINK as its COM port; LOG then says which "++" commands it
sent, in what order, and what it was told.

CONTROL_SOCKET: a Unix datagram socket.  Each datagram on it makes the tap send the
program one byte, 0x00, logged as "< inject".  modem_shim.c sends one whenever Wine
flushes the port's input, to stand in for Windows's cancel of a pending read (Wine 10
does not cancel it on PurgeComm(PURGE_RXABORT)).
"""
import os, select, socket, sys, termios, time, tty


def main():
    adapter_path, link, log_path = sys.argv[1:4]
    ctl = None
    if len(sys.argv) > 4:
        try:
            os.unlink(sys.argv[4])
        except FileNotFoundError:
            pass
        ctl = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        ctl.bind(sys.argv[4])
    real = os.path.realpath(adapter_path)
    if not real.startswith("/dev/pts/"):
        # a real adapter (wine_bench.py): only by its /dev/serial/by-id/ name, which carries
        # its USB serial number, and only a GPiBridge's GPIB port (interface 0)
        name = os.path.basename(adapter_path)
        if not (os.path.dirname(adapter_path) == "/dev/serial/by-id" and name.startswith("usb-GPiBridge")
                and name.endswith("-if00")):
            sys.exit("pty_tap: REFUSED %s: a real serial port only by a GPiBridge's /dev/serial/by-id/ name"
                     % adapter_path)
    adapter = os.open(adapter_path, os.O_RDWR | os.O_NOCTTY)
    if os.fstat(adapter).st_rdev != os.stat(real).st_rdev:
        sys.exit("pty_tap: %s changed while it was opened" % adapter_path)
    tty.setraw(adapter)
    master, slave = os.openpty()
    tty.setraw(slave)
    name = os.ttyname(slave)
    try:
        os.unlink(link)
    except FileNotFoundError:
        pass
    os.symlink(name, link)
    log = open(log_path, "a", buffering=1)
    log.write("%.3f tap %s -> %s\n" % (time.time(), name, adapter_path))
    # keep our own slave descriptor open: the master then never reads EIO when the
    # program under Wine closes the port between runs
    while True:
        r, _, _ = select.select([master, adapter] + ([ctl] if ctl else []), [], [], 1.0)
        for fd in r:
            if ctl is not None and fd is ctl:
                ctl.recv(64)
                os.write(master, b"\x00")
                log.write("%.3f < inject b'\\x00'\n" % time.time())
                continue
            data = os.read(fd, 4096)
            if not data:
                continue
            if fd == master:
                os.write(adapter, data)
                log.write("%.3f > %r\n" % (time.time(), data))
            else:
                os.write(master, data)
                log.write("%.3f < %r\n" % (time.time(), data))


if __name__ == "__main__":
    main()
