#!/usr/bin/env python3
"""What this computer sees of a GPiBridge (or a Prologix), written down for COMPATIBILITY.md:
run it on a Windows PC, a Mac or a Linux box and send back the file it writes.  Python 3
and pyserial (`pip install pyserial`), nothing else.

    python3 tools/gpib_report.py                    find the adapter, ask it about itself
    python3 tools/gpib_report.py --compat 1         and switch `++t compat` first (0 to undo)
    python3 tools/gpib_report.py --address 10       and one query to the instrument at GPIB 10
    python3 tools/gpib_report.py --port COM7        an adapter it does not find by itself
    (Windows: `py tools\\gpib_report.py ...`)

Without --address it sends the adapter's own "++" queries only: nothing goes to the GPIB
bus, and no setting is changed (but `++t compat` when asked).  With --address it sends one
query (`*IDN?`, or --query) to that instrument and reads the answer, and a serial poll; a
GPiBridge that is off the bus is left off unless --power-on is given.

The report is printed and written to gpib_report_<computer>_<time>.md in the current folder
(--out names another).  It holds: the system, every serial port, the adapter's USB facts,
the modem lines the driver reports (CTS, DSR, DCD, RI, and CTS again with RTS dropped: the
question for EZGPIB and KE5FX's toolkit), `++ver`, the adapter's settings and status, how
fast it answers, and the instrument's answer if asked.
"""
import argparse
import datetime
import json
import platform
import socket
import statistics
import sys
import time

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    sys.exit('this needs pyserial: pip install pyserial   (Windows: py -m pip install pyserial)')

USB_IDS = [(0x1209, 0x0001)]               # GPiBridge (pid.codes' test PID, for now; an own PID: one more line)
FTDI = (0x0403, 0x6001)                    # a Prologix GPIB-USB is an FTDI FT245R
lines = []


def say(text=''):
    lines.append(text)
    print(text)


def fact(name, value):
    say('- **%s:** %s' % (name, value))


def find():
    """(device, what) of the one adapter plugged in; exits with the list if there is none or several."""
    mine, ftdi = [], []
    for p in list_ports.comports():
        if (p.vid, p.pid) in USB_IDS and 'console' not in (p.interface or '').lower():
            mine.append(p.device)
        elif (p.vid, p.pid) == FTDI:
            ftdi.append(p.device)
    if len(mine) == 1:
        return mine[0], 'GPiBridge'
    if not mine and len(ftdi) == 1:
        return ftdi[0], 'an FTDI serial port (a Prologix?)'
    return None, 'GPiBridges: %s; FTDI ports: %s' % (mine or 'none', ftdi or 'none')


class Adapter:
    def __init__(self, port):
        self.s = serial.Serial(port, timeout=1.5)
        time.sleep(0.2)
        self.s.reset_input_buffer()

    def ask(self, line, timeout=None):
        """An adapter command's one-line answer ('' if it gives none within the timeout)."""
        if timeout is not None:
            self.s.timeout = timeout
        self.s.reset_input_buffer()
        self.s.write(line.encode() + b'\n')
        answer = self.s.readline().decode(errors='replace').strip()
        self.s.timeout = 1.5
        return answer

    def cmd(self, line):
        self.s.write(line.encode() + b'\n')

    def modem(self):
        out = []
        for name in ('cts', 'dsr', 'cd', 'ri'):
            try:
                out.append('%s %s' % (name.upper() if name != 'cd' else 'DCD', 'on' if getattr(self.s, name) else 'off'))
            except (OSError, serial.SerialException) as x:
                out.append('%s not readable (%s)' % (name.upper(), type(x).__name__))
        return ', '.join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--port', help='the serial port (found by itself if one adapter is plugged in)')
    ap.add_argument('--compat', type=int, choices=(0, 1), help='send `++t compat N` first (a GPiBridge: Prologix\'s '
                    '++ver string, and DSR and DCD shown on the port)')
    ap.add_argument('--address', type=int, help='also query the instrument at this GPIB address')
    ap.add_argument('--query', default='*IDN?', help='what to ask it (*IDN?); instruments from before 1990 want their own')
    ap.add_argument('--power-on', action='store_true', help='with --address: put a GPiBridge that is off the bus on it (++t power 1)')
    ap.add_argument('--out', help='the report file (gpib_report_<computer>_<time>.md)')
    o = ap.parse_args()
    now = datetime.datetime.now()

    say('# GPiBridge report, %s' % now.strftime('%Y-%m-%d %H:%M'))
    say()
    say('## This computer')
    fact('system', '%s (%s)' % (platform.platform(), platform.machine()))
    fact('Python', '%s, pyserial %s' % (platform.python_version(), serial.__version__))
    say()
    say('## Serial ports')
    ports = sorted(list_ports.comports(), key=lambda p: p.device)
    for p in ports:
        ids = '%04x:%04x' % (p.vid, p.pid) if p.vid is not None else 'not USB'
        say('- `%s`: %s | %s | serial %s | interface %s | at %s | %s'
            % (p.device, p.description, ids, p.serial_number, p.interface, p.location, p.hwid))
    if not ports:
        say('- none')
    port, what = (o.port, 'named with --port') if o.port else find()
    say()
    if not port:
        say('**No single adapter found** (%s). Is it plugged in, with a USB cable that carries data? '
            'Name its port with --port.' % what)
        return finish(o, now, 1)

    say('## The adapter on `%s` (%s)' % (port, what))
    try:
        a = Adapter(port)
    except (OSError, serial.SerialException) as x:
        say('**It could not be opened:** %s. On Linux: the `dialout` group. Is another program using it?' % x)
        return finish(o, now, 1)
    fact('modem lines as opened', a.modem())
    try:
        a.s.rts = False
        time.sleep(0.2)
        fact('with RTS dropped', a.modem())
        a.s.rts = True
        a.s.dtr = False
        time.sleep(0.2)
        fact('with DTR dropped', a.modem())
        a.s.dtr = True
        time.sleep(0.2)
    except (OSError, serial.SerialException) as x:
        fact('RTS and DTR', 'cannot be set here (%s)' % type(x).__name__)
    ver = a.ask('++ver')
    fact('`++ver`', '`%s`' % ver)
    if not ver:
        say('**No answer to `++ver`.** Not an adapter that takes "++" commands, or the wrong port.')
        a.s.close()
        return finish(o, now, 1)
    gpibridge = 'GPiBridge' in ver or bool(a.ask('++t compat'))
    if o.compat is not None and gpibridge:
        a.cmd('++t compat %d' % o.compat)
        time.sleep(0.5)
        fact('after `++t compat %d`' % o.compat, 'modem lines %s; `++ver` says `%s`; `++savecfg` is %s (1: the setting is kept)'
             % (a.modem(), a.ask('++ver'), a.ask('++savecfg')))
    dts = []
    for _ in range(50):
        t0 = time.perf_counter()
        if a.ask('++ver'):
            dts.append(1e3 * (time.perf_counter() - t0))
    fact('50 `++ver` round trips', '%d answered; median %.2f ms, slowest %.2f ms' % (len(dts), statistics.median(dts), max(dts))
         if dts else 'none answered')
    say()
    say('### Its settings (asked, not changed)')
    for q in ('++mode', '++addr', '++auto', '++eoi', '++eos', '++eot_enable', '++eot_char', '++read_tmo_ms', '++savecfg'):
        say('- `%s` -> `%s`' % (q, a.ask(q)))
    say('- an unknown command (`++nonsense`) -> `%s`' % a.ask('++nonsense', timeout=0.7))
    status = {}
    if gpibridge:
        for q in ('++t compat', '++t usbtmc', '++t autostart'):
            say('- `%s` -> `%s`' % (q, a.ask(q)))
        raw = a.ask('++t status')
        say('- `++t status` -> `%s`' % raw)
        say('- `++t info` -> `%s`' % a.ask('++t info'))
        try:
            status = json.loads(raw)
        except ValueError:
            say('- **`++t status` is not JSON**')
    if sys.platform.startswith('linux'):
        import glob
        say('- Linux usbtmc nodes: %s' % (', '.join(sorted(glob.glob('/dev/usbtmc*'))) or 'none'))

    rc = 0
    if o.address is not None:
        say()
        say('## The instrument at GPIB %d' % o.address)
        if gpibridge and status.get('bus') != 'controller':
            if o.power_on:
                a.cmd('++t power 1')
                time.sleep(0.5)
                status = json.loads(a.ask('++t status'))
                fact('`++t power 1`', 'the bus is now `%s`' % status.get('bus'))
            if status.get('bus') != 'controller':
                say('**The adapter is off the bus (`%s`).** Nothing was sent. --power-on puts it on.' % status.get('bus'))
                a.s.close()
                return finish(o, now, 1)
        old = a.ask('++addr')
        for c in ('++savecfg 0', '++mode 1', '++auto 0', '++eoi 1', '++eos 2', '++eot_enable 0', '++read_tmo_ms 1000',
                  '++addr %d' % o.address):
            a.cmd(c)                                   # this session's, not saved
        t0 = time.perf_counter()
        a.cmd(o.query)
        answer = a.ask('++read eoi', timeout=3)
        dt = 1e3 * (time.perf_counter() - t0)
        fact('`%s`' % o.query, '`%s` (%.0f ms)' % (answer, dt) if answer else '**no answer** in %.0f ms' % dt)
        fact('`++spoll`', '`%s`' % a.ask('++spoll'))
        if answer:
            t0 = time.perf_counter()
            same = 0
            for _ in range(20):
                a.cmd(o.query)
                same += a.ask('++read eoi', timeout=3) == answer
            fact('20 more', '%d the same as the first, %d different (a measurement may differ, an identity should '
                 'not), %.0f a second' % (same, 20 - same, 20 / (time.perf_counter() - t0)))
        else:
            rc = 1
        a.cmd('++loc')
        a.cmd('++addr %s' % old)
        if gpibridge:
            say('- `++t status` after -> `%s`' % a.ask('++t status'))
    a.s.close()
    return finish(o, now, rc)


def finish(o, now, rc):
    name = o.out or 'gpib_report_%s_%s.md' % (socket.gethostname().split('.')[0], now.strftime('%Y%m%d_%H%M%S'))
    with open(name, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('\nwritten to %s: send that file back' % name)
    return rc


if __name__ == '__main__':
    sys.exit(main())
