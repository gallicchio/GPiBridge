#!/usr/bin/env python3
"""A GPiBridge's USBTMC interface, checked through Linux's own usbtmc driver (/dev/usbtmcN).
Python's standard library alone: no VISA, no pyusb.

    python3 tools/usbtmc_check.py                  the transport, with no instrument needed
    python3 tools/usbtmc_check.py --address 10     and one instrument: *IDN?, its status byte
    python3 tools/usbtmc_check.py --address 17 --query ID?             an instrument from before 488.2
    python3 tools/usbtmc_check.py --address 3 --query MR --termchar 10 one that ends with LF, no EOI
    python3 tools/usbtmc_check.py --serial 9F9D... one adapter of several

The interface is there after `++t usbtmc 1` on the adapter's serial port, once (it is saved,
and the adapter reconnects).  /dev/usbtmcN must be yours to open: tools/60-gpibridge.rules.

Without --address nothing goes to the GPIB bus that it could act on: the checks use the
lines the adapter takes for itself ("++ver", "++t status", "++t echo"), which travel the
same USB path as an instrument's messages, and then what the adapter does with the bus off.
The adapter's bus state is read first and left as found; with the bus on, the checks that
need it off are skipped, and it says so.

With --address the adapter must be on the bus already (`++t power 1`, or plugged in
unparked).  It sets the adapter's ++addr through USBTMC and puts the old one back.

Exit status 0 when every check passed.
"""
import argparse
import array
import errno
import fcntl
import glob
import json
import os
import sys
import time

USB_IDS = [('1209', '0001')]               # every ID GPiBridge firmware carries (an own PID: one more line)


# linux/usb/tmc.h
def _io(nr): return (91 << 8) | nr
def _ior(nr, size): return (2 << 30) | (size << 16) | (91 << 8) | nr
def _iow(nr, size): return (1 << 30) | (size << 16) | (91 << 8) | nr


INDICATOR_PULSE, CLEAR, ABORT_BULK_OUT, ABORT_BULK_IN = _io(1), _io(2), _io(3), _io(4)
SET_TIMEOUT, CONFIG_TERMCHAR = _iow(10, 4), _iow(12, 2)
GET_CAPS, READ_STB, REN_CONTROL = _ior(17, 1), _ior(18, 1), _iow(19, 1)
GOTO_LOCAL, LOCAL_LOCKOUT, TRIGGER = _io(20), _io(21), _io(22)

results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok)))
    print('  %-4s %s%s' % ('ok' if ok else 'FAIL', name, (': ' + str(detail)) if detail != '' else ''))
    return ok


def nodes(serial_number=None):
    """[(node, serial)] of every GPiBridge USBTMC interface the usbtmc driver has."""
    found = []
    for n in sorted(glob.glob('/sys/class/usbmisc/usbtmc*')):
        dev = os.path.realpath(os.path.join(n, 'device', '..'))      # the interface's USB device
        try:
            ids = [open(os.path.join(dev, f)).read().strip() for f in ('idVendor', 'idProduct', 'serial')]
        except OSError:
            continue
        if tuple(ids[:2]) in USB_IDS and serial_number in (None, ids[2]):
            found.append(('/dev/' + os.path.basename(n), ids[2]))
    return found


class Tmc:
    def __init__(self, node):
        self.fd = os.open(node, os.O_RDWR)
        self.ioctl(SET_TIMEOUT, array.array('I', [2000]))

    def ioctl(self, req, arg=0):
        return fcntl.ioctl(self.fd, req, arg)

    def write(self, data):
        return os.write(self.fd, data if isinstance(data, bytes) else data.encode())

    def read(self, n=4096):
        return os.read(self.fd, n)

    def ask(self, line):
        self.write(line)
        return self.read().decode(errors='replace')

    def byte(self, req):
        b = array.array('B', [0])
        self.ioctl(req, b)
        return b[0]

    def close(self):
        os.close(self.fd)


def error_of(f):
    """The errno a call fails with, or None if it does not fail."""
    try:
        f()
    except OSError as e:
        return e.errno
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--address', type=int, help='also query the instrument at this GPIB address')
    ap.add_argument('--query', default='*IDN?', help='what to ask it (*IDN?); instruments from before 1990 want their own')
    ap.add_argument('--termchar', type=int, help='end each read on this byte too (USBTMC TermChar; 10 for an '
                    'instrument that ends its answers with LF and no EOI)')
    ap.add_argument('--serial', help="the adapter's USB serial number, when several are plugged in")
    o = ap.parse_args()
    if not sys.platform.startswith('linux'):
        sys.exit('this check drives Linux\'s usbtmc driver: on other systems use a VISA (COMPATIBILITY.md)')
    found = nodes(o.serial)
    if not found:
        sys.exit('no GPiBridge USBTMC interface here: is it switched on (`++t usbtmc 1` on the serial port), '
                 'and is the usbtmc kernel driver loaded?')
    if len(found) > 1:
        sys.exit('several: %s. Name one with --serial' % ', '.join('%s (%s)' % f for f in found))
    node, serial = found[0]
    print('%s: GPiBridge %s' % (node, serial))
    try:
        t = Tmc(node)
    except PermissionError:
        sys.exit('%s is not yours to open: install tools/60-gpibridge.rules (the file says how), then replug' % node)

    # ---- the adapter's own lines: the whole USB path, no instrument
    ver = t.ask('++ver\n')
    check('++ver through USBTMC', 'GPIB-USB' in ver and ver.endswith('\r\n'), ver.strip())
    st = json.loads(t.ask('++t status\n'))
    check('++t status, an answer of several packets', st.get('usbtmc') == 'open' and 'version' in st,
          '%d fields; bus %s' % (len(st), st.get('bus')))
    bus = st.get('bus')
    bad = []
    t0 = time.time()
    for n in range(1, 191):                           # answers of 3 to 192 bytes: 52 and 116 fill their last packet
        text = ''.join(chr(0x41 + (n * 7 + k) % 26) for k in range(n))
        got = t.ask('++t echo %s\n' % text)
        if got != text + '\r\n':
            bad.append((n, got[:30]))
    dt = time.time() - t0
    check('190 answers of every length from 3 to 192 bytes', not bad, bad[:3] or '%.0f round trips a second' % (190 / dt))
    t.write('++t echo %s\n' % ('x' * 150))
    pieces = []
    while len(b''.join(pieces)) < 152:
        p = t.read(20)                                # the driver asks for 20 bytes at a time
        if not p:
            break
        pieces.append(p)
    check('an answer read 20 bytes at a time', b''.join(pieces) == b'x' * 150 + b'\r\n' and len(pieces) == 8,
          '%d pieces' % len(pieces))
    old_addr = t.ask('++addr\n').strip()
    check('++addr asked through USBTMC', old_addr.split()[0].isdigit(), old_addr)

    # ---- the class requests
    caps = t.byte(GET_CAPS)
    check('capabilities: trigger, REN/GTL/LLO, 488.2, DT1, RL1, SR1', caps == 0x77, hex(caps))
    check('INDICATOR_PULSE (the yellow and red LEDs flash for a second)', error_of(lambda: t.ioctl(INDICATOR_PULSE)) is None)
    # (with nothing under way the adapter answers "failed" to both; Linux's driver takes that
    # as done for Bulk-IN and as EPERM for Bulk-OUT)
    check('abort of Bulk-IN and Bulk-OUT with nothing under way',
          error_of(lambda: t.ioctl(ABORT_BULK_IN)) is None and error_of(lambda: t.ioctl(ABORT_BULK_OUT)) in (None, errno.EPERM))
    check('INITIATE_CLEAR and what follows it', error_of(lambda: t.ioctl(CLEAR)) is None)
    check('and the adapter answers after the clear', 'GPIB-USB' in t.ask('++ver\n'))

    if bus == 'off' and o.address is None:
        # ---- the bus off: errors, never a hang
        t0 = time.time()
        t.write('*IDN?\n')                            # goes nowhere: the adapter's red LED, its log
        got = t.read()
        dt = time.time() - t0
        check('a query with the bus off: an empty answer at once, no hang', got == b'' and dt < 0.5,
              '%d bytes after %.3f s' % (len(got), dt))
        check('READ_STATUS_BYTE with the bus off: an error', error_of(lambda: t.byte(READ_STB)) == errno.EIO)
        check('TRIGGER, REN_CONTROL, GO_TO_LOCAL, LOCAL_LOCKOUT are taken',
              all(error_of(f) is None for f in (lambda: t.ioctl(TRIGGER), lambda: t.ioctl(REN_CONTROL, array.array('B', [1])),
                                                lambda: t.ioctl(GOTO_LOCAL), lambda: t.ioctl(LOCAL_LOCKOUT))))
        check('a second clear, after those', error_of(lambda: t.ioctl(CLEAR)) is None)
        after = json.loads(t.ask('++t status\n'))
        check('the bus is still off, and nothing went out on it',
              after.get('bus') == 'off' and after.get('bus_power') == 0 and after.get('bytes_out') == st.get('bytes_out'),
              'bus %s, %s bytes out' % (after.get('bus'), after.get('bytes_out')))
    elif o.address is None:
        print('  (the bus is %s: the checks that need it off were skipped)' % bus)

    if o.address is not None:
        if bus != 'controller':
            sys.exit('the adapter is not on the bus (%s): `++t power 1` on its serial port first' % bus)
        t.write('++addr %d\n' % o.address)
        q = o.query + '\n'
        if o.termchar is not None:
            t.ioctl(CONFIG_TERMCHAR, array.array('B', [o.termchar, 1]))
        try:
            t0 = time.time()
            idn = t.ask(q)
            check('%s from GPIB %d' % (o.query, o.address), len(idn) > 3,
                  '%s (%.0f ms)' % (idn.strip(), 1e3 * (time.time() - t0)))
            stb = t.byte(READ_STB)
            check('READ_STATUS_BYTE: a serial poll', True, hex(stb))
            t0 = time.time()
            answers = [t.ask(q) for _ in range(50)]
            dt = time.time() - t0
            same = sum(a == idn for a in answers)
            check('50 more, all answered', all(len(a) > 3 for a in answers),
                  '%d the same as the first, %d different (a measurement may differ, an identity should not); '
                  '%.0f a second' % (same, 50 - same, 50 / dt))
            again = []
            check('INITIATE_CLEAR (a Selected Device Clear), then a query',
                  error_of(lambda: t.ioctl(CLEAR)) is None and again.append(t.ask(q)) is None and len(again[0]) > 3,
                  again[0].strip() if again else '')
            check('GO_TO_LOCAL', error_of(lambda: t.ioctl(GOTO_LOCAL)) is None)
        finally:
            if o.termchar is not None:
                t.ioctl(CONFIG_TERMCHAR, array.array('B', [10, 0]))
            t.write('++addr %s\n' % old_addr)
    t.close()
    print('usbtmc check: %d of %d passed' % (sum(ok for _, ok in results), len(results)))
    return 0 if all(ok for _, ok in results) else 1


if __name__ == '__main__':
    sys.exit(main())
