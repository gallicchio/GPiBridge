#!/usr/bin/env python3
"""Windows programs written for a Prologix, under Wine, against real GPiBridges on the bench.

    python3 wine_bench.py --gen SERIAL --counter SERIAL [--label L] [ke5fx] [ezgpib] [winpython] [repo]

The bench it was written for (2026-11-21): an HP 3325B synthesizer at GPIB 17 on one
GPiBridge (--gen, its USB serial number), an HP 5370B counter at GPIB 3 on another
(--counter), the 3325B's MAIN SIGNAL into the 5370B's STOP.  The Windows programs see the
3325B's adapter as COM5 and the 5370B's as COM6.

  * KE5FX's GPIB Toolkit: QUERY ID? with ++t compat 0 and 1, TALK FR then QUERY IFR, on
    the 3325B; 5370.EXE (KE5FX's own program for the 5370A/B: continuous readings) on the
    5370B, counting what the 3325B makes;
  * EZGPIB: a script that asks the 3325B its identity, sets a frequency and reads it back
    (with both adapters there, then with COM5 alone); one that reads the 5370B (COM6 alone);
  * Windows's Python (win_bench_check.py): pyserial, PyVISA + pyvisa-py on the 3325B
    (COM5) and PyMeasure on the 5370B (COM6), five fun numbers set on one and counted on
    the other;
  * this repository's own tools and examples, by Windows's Python with pyserial alone:
    tools/gpib_report.py, tools/gpibridge.py, examples/hp_3325b.py, hp_5370b.py and
    fun_numbers.py (win_run.py runs each from its own folder).

**It puts 0.5 Vpp on the 3325B's output** (a sine, 0 V offset) and at the end leaves it
at 1 mVpp, both instruments on their front panels (the 5370B with its start-up codes) and
both adapters parked: their settings back to the firmware's defaults, ++t compat 0,
++t autostart 0 saved, off the bus.

Safety, as wine_check.py's and more: Wine runs in sandbox.sh, where every real serial
device of this computer is /dev/null; the prefix has two COM ports, COM5 and COM6, each a
pseudo-terminal of pty_tap.py's (wine_check.guard() refuses anything else before every
Windows program).  pty_tap.py runs outside the sandbox and opens one adapter each, by its
/dev/serial/by-id/ name, which carries its USB serial number: only the two named here.
No other adapter plugged in is opened, by Wine or by this.

The modem lines a program sees are what Linux reports for the real adapter at that
moment (read from its device, the ioctl alone), handed to the program by modem_shim.c:
the tap's pseudo-terminal has none of its own.  Linux's cdc_acm reports CTS always;
what Windows's usbser.sys reports is still the open question (COMPATIBILITY.md).

Every byte each program sent and was sent is in build/wine/runs/bench_tap5.log and
bench_tap6.log; each run's output in build/wine/runs/bench_*.
"""
import fcntl, glob, os, re, signal, statistics, struct, subprocess, sys, termios, time

import wine_check as WC

GEN_ADDR, CTR_ADDR = 17, 3
TTY6 = os.path.join(WC.W, 'gpibridge_tty6')
LOGS = {5: os.path.join(WC.RUNS, 'bench_tap5.log'), 6: os.path.join(WC.RUNS, 'bench_tap6.log')}
SOCKS = {5: WC.TAP_SOCK, 6: os.path.join(WC.W, 'tap6.sock')}
TTYS = {5: WC.TTY, 6: TTY6}
BYID = {}                                   # COM number -> the adapter's /dev/serial/by-id/ name
NUMBER = re.compile(r'[-+]?\s*\d*\.?\d+(?:\s*[eE]\s*[-+]?\s*\d+)?')
# the 5370B as fun_numbers.py sets it (frequency on STOP, 0.1 s gate, levels by HP-IB), but
# held after each reading until an MR (MD2), as KE5FX's 5370.EXE and a script would use it
CTR_SETUP = ('ST1ST6', 'FN3', 'MD2', 'IN2', 'SR', 'SA1', 'SO1', 'TR', 'TA0.00', 'TO0.00', 'ST1', 'GT3')
CTR_STARTUP = 'FN1GT1ST1SS1MD1IN1SA1SO1AR1'  # its start-up codes (Table 3-4)


def by_id(serial):
    """The GPIB port (interface 0) of the GPiBridge with this USB serial number."""
    if not re.fullmatch(r'[0-9A-F]{16}', serial):
        sys.exit('wine bench: %r is not a GPiBridge serial number (16 hex digits)' % serial)
    found = glob.glob('/dev/serial/by-id/usb-GPiBridge*_%s-if00' % serial)
    if len(found) != 1:
        sys.exit('wine bench: no GPiBridge %s plugged in (%s)' % (serial, found or 'nothing in /dev/serial/by-id'))
    return found[0]


def real_lines(com):
    """The modem lines Linux reports for the real adapter behind COMn, as modem_shim.c
    takes them ('CTS,DSR,DCD')."""
    fd = os.open(BYID[com], os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        bits = struct.unpack('I', fcntl.ioctl(fd, termios.TIOCMGET, struct.pack('I', 0)))[0]
    finally:
        os.close(fd)
    return ','.join(n for n, b in (('CTS', termios.TIOCM_CTS), ('DSR', termios.TIOCM_DSR),
                                   ('DCD', termios.TIOCM_CAR), ('RI', termios.TIOCM_RNG)) if bits & b)


def start_taps():
    for com in (5, 6):
        t = subprocess.Popen([sys.executable, os.path.join(WC.HERE, 'pty_tap.py'), BYID[com], TTYS[com], LOGS[com],
                              SOCKS[com]], stdout=subprocess.DEVNULL,
                             stderr=open(os.path.join(WC.RUNS, 'bench_tap%d.err' % com), 'w'), start_new_session=True)
        WC.procs.append(t)
    for _ in range(50):
        if all(os.path.exists(TTYS[c]) and os.path.exists(SOCKS[c]) for c in (5, 6)):
            return True
        time.sleep(0.1)
    return False


def say(com, *lines):
    """'++' lines (and data lines) to the adapter behind COMn, from this side, between runs."""
    return WC.adapter(*lines, tty=TTYS[com])


def hide(com):
    """COMn's link gone for a while: a program that opens it is told there is no such port."""
    os.rename(TTYS[com], TTYS[com] + '.hidden')


def unhide(com):
    os.rename(TTYS[com] + '.hidden', TTYS[com])


def mark(what):
    for com in (5, 6):
        WC.mark(what, LOGS[com])


def sent(com, what):
    return WC.sent(what, LOGS[com])


def brief(s, n=300):
    s = ' '.join(s.split())
    return s if len(s) <= n else s[:n] + ' ...'


def numbers(text, prefix='FRQ='):
    out = []
    for line in text.replace('\r', '\n').split('\n'):
        if prefix in line:
            m = NUMBER.search(line.split(prefix, 1)[1])
            if m:
                v = float(re.sub(r'\s', '', m.group()))
                if v < 1e15:                    # 9.99999999999E+62: no measurement
                    out.append(v)
    return out


def set_gen(f):
    say(5, '++addr %d' % GEN_ADDR, 'FR %.3f HZ' % f)


def ppm(v, f):
    return (v - f) / f * 1e6


# ---------------------------------------------------------------- KE5FX
def ke5fx(label):
    print("KE5FX's GPIB Toolkit (QUERY, TALK, 5370.EXE):")
    k = os.path.join(WC.PREFIX, 'drive_c', 'KE5FX')
    if not os.path.exists(os.path.join(k, 'query.exe')):
        WC.check('KE5FX GPIB Toolkit', None, 'not installed in the prefix: run wine_check.py ke5fx first')
        return
    user = os.path.join(WC.PREFIX, 'drive_c', 'users', os.environ.get('USER', 'user'), 'AppData', 'Local', 'KE5FX',
                        'GPIB')
    os.makedirs(user, exist_ok=True)

    def ini(com):
        t = WC.text(os.path.join(k, 'default_connect.ini')).replace(
            'interface_settings  GPIB0', 'interface_settings  com%d:baud=115200 parity=N data=8 stop=1' % com)
        for d in (k, user):
            open(os.path.join(d, 'connect.ini'), 'w').write(t)

    def run(com, tag, args, compat, background=False):
        say(com, '++t compat %d' % compat)
        ini(com)
        lines = real_lines(com)
        mark('ke5fx ' + tag)
        out = os.path.join(WC.RUNS, 'bench_ke5fx_%s.txt' % tag)
        e = WC.shim(lines, cancel=True, tag='bench_ke5fx_' + tag)
        e['GPIBRIDGE_TAP_SOCK'] = SOCKS[com]
        if background:
            return WC.wine(args, out, e, background=True, cwd=k), out, lines
        rc = WC.wine(args, out, e, timeout=40, cwd=k)
        return rc, WC.text(out), lines

    for compat in (0, 1):
        rc, out, lines = run(5, 'id_compat%d' % compat, ['query.exe', str(GEN_ADDR), 'ID?', '-1'], compat)
        WC.check('QUERY ID? on the 3325B, ++t compat %d (modem lines %s)' % (compat, lines or 'none'),
                 'HP3325B' in out, brief(out) or 'nothing; it sent: ' + brief(sent(5, 'ke5fx id_compat%d' % compat)))
    f = 2718281.828
    rc, out, _ = run(5, 'talk_fr', ['talk.exe', str(GEN_ADDR), 'FR %.3f HZ' % f], 0)
    rc, out, _ = run(5, 'query_ifr', ['query.exe', str(GEN_ADDR), 'IFR', '-1'], 0)
    WC.check('TALK FR %.3f HZ, then QUERY IFR, ++t compat 0' % f, ('%.3f' % f) in out,
             brief(out) or 'nothing; it sent: ' + brief(sent(5, 'ke5fx query_ifr')))

    # 5370.EXE: continuous readings, MD2 and MR, until a key; stopped after 12 s
    f = 3141592.654
    set_gen(f)
    say(6, '++addr %d' % CTR_ADDR, *CTR_SETUP)
    p, out, lines = run(6, '5370', ['5370.exe', str(CTR_ADDR)], 0, background=True)
    WC.procs.append(p)
    time.sleep(14)
    os.killpg(p.pid, signal.SIGTERM)
    subprocess.run(['pkill', '-f', r'(^|\\)5370\.exe'], stderr=subprocess.DEVNULL)
    time.sleep(2)
    t = WC.text(out)
    v = numbers(t)
    good = [x for x in v if abs(ppm(x, f)) < 1]
    WC.check('5370.EXE on the 5370B, the 3325B at %s Hz (modem lines %s)' % ('{:,.3f}'.format(f), lines or 'none'),
             len(good) >= 5 and len(good) == len(v),
             '%d readings in about 12 s%s' % (len(v), (', median %+.3f ppm' % statistics.median(ppm(x, f) for x in v))
                                         if v else '; it printed: ' + brief(t) + '; it sent: ' + brief(sent(6, 'ke5fx 5370'))))
    say(6, '++t compat 0')
    say(5, '++t compat 0')


# ---------------------------------------------------------------- EZGPIB
EZ_GEN = r"""Program GPiBridgeBench3325B;
// wine_bench.py: the HP 3325B at GPIB 17, on a real GPiBridge
const Gen=17;
      OutFile='C:\EZGPIB\bench_result.txt';
var answer:string;
procedure Say(s:string);
begin
  EZGPIB_ScreenWriteLn(s);
  EZGPIB_FileClearBuffer; EZGPIB_FileAddToBuffer(s); EZGPIB_FileWrite(OutFile);
end;
begin
  EZGPIB_ScreenClear;
  EZGPIB_FileDelete(OutFile);
  EZGPIB_BusWriteData(Gen,'ID?');
  if EZGPIB_BusWaitForData(Gen,answer,5.0) then Say('ID '+answer) else Say('ID no answer');
  EZGPIB_BusWriteData(Gen,'FR 1618033.989 HZ');
  EZGPIB_BusWriteData(Gen,'IFR');
  if EZGPIB_BusWaitForData(Gen,answer,5.0) then Say('IFR '+answer) else Say('IFR no answer');
  Say('DONE');
end.
"""

EZ_CTR = r"""Program GPiBridgeBench5370B;
// wine_bench.py: the HP 5370B at GPIB 3, on a real GPiBridge, held after each reading (MD2)
const Ctr=3;
      OutFile='C:\EZGPIB\bench_result.txt';
var answer:string;
    i:integer;
procedure Say(s:string);
begin
  EZGPIB_ScreenWriteLn(s);
  EZGPIB_FileClearBuffer; EZGPIB_FileAddToBuffer(s); EZGPIB_FileWrite(OutFile);
end;
begin
  EZGPIB_ScreenClear;
  EZGPIB_FileDelete(OutFile);
  for i:=1 to 3 do
    begin
      EZGPIB_BusWriteData(Ctr,'MR');
      if EZGPIB_BusWaitForData(Ctr,answer,5.0) then Say('READ '+answer) else Say('READ no answer');
    end;
  Say('DONE');
end.
"""


def ezgpib(label):
    print('EZGPIB:')
    e = os.path.join(WC.PREFIX, 'drive_c', 'EZGPIB')
    if not os.path.isdir(e) or not WC.tool('xdotool'):
        WC.check('EZGPIB', None, 'not in the prefix (run wine_check.py ezgpib first), or no xdotool')
        return

    def run(tag, script, com_lines, others_hidden):
        for c in others_hidden:
            hide(c)
        try:
            lines = real_lines(com_lines)
            mark('ezgpib ' + tag)
            r = WC.ez_run(e, 'bench_' + tag, script, 'bench_result.txt', WC.shim(lines, tag='bench_ezgpib_' + tag),
                          log=os.devnull, wait=30)
        finally:
            for c in others_hidden:
                unhide(c)
        return r, lines

    def talked(com, tag):
        s = sent(com, 'ezgpib ' + tag)
        return '++ver' in s, '++mode 1' in s, s

    def said(r, what, value):
        return any(l.startswith(what) and value in l.replace(' ', '') for l in r.splitlines())

    # both adapters there: which does it take?
    set_gen(1000000)
    r, lines = run('gen_both', EZ_GEN, 5, ())
    t5, n5, s5 = talked(5, 'gen_both')
    t6, n6, s6 = talked(6, 'gen_both')
    took = [c for c, t in ((5, t5), (6, t6)) if t]
    # EZGPIB works with one adapter: with two there, which?  (2026-11-21, 0.4.6: COM6, the
    # higher number, and not one byte to COM5.)  Reported; it fails only if it took none or both
    WC.check('EZGPIB with COM5 and COM6 there: takes one adapter (%s)' % (
             ' and '.join('COM%d' % c for c in took) or 'neither'), len(took) == 1,
             'the 3325B script%s: %s' % (' on its own bus' if took == [5] else (' on the 5370B\'s bus'
                                         if took == [6] else ''), brief(r) or 'no result'))
    # COM5 alone
    set_gen(1000000)
    r, lines = run('gen', EZ_GEN, 5, (6,))
    t5, newer, s5 = talked(5, 'gen')
    ok = said(r, 'ID', 'HP3325B') and said(r, 'IFR', '1618033.989')
    WC.check('EZGPIB, COM5 alone (modem lines %s): ID?, FR, IFR on the 3325B' % (lines or 'none'), ok,
             '%s; %s' % ('as a newer Prologix (++mode 1, ++read)' if newer else
                         ('as an older Prologix (++auto 1, ++auto 0)' if t5 else 'it passed the adapter by'),
                         brief(r) or 'no result; it sent: ' + brief(s5)))
    # COM6 alone: the 5370B
    f = 1420405.752
    set_gen(f)
    say(6, '++addr %d' % CTR_ADDR, *CTR_SETUP)
    r, lines = run('ctr', EZ_CTR, 6, (5,))
    t6, newer, s6 = talked(6, 'ctr')
    v = numbers(r)
    WC.check('EZGPIB, COM6 alone (modem lines %s): three MR readings of the 5370B, the 3325B at %s Hz' % (
        lines or 'none', '{:,.3f}'.format(f)), len(v) == 3 and all(abs(ppm(x, f)) < 1 for x in v),
        '%s; %s' % ('as a newer Prologix' if newer else ('as an older Prologix' if t6 else 'it passed the adapter by'),
                    brief(r) or 'no result; it sent: ' + brief(s6)))


# ---------------------------------------------------------------- Windows Python
def winpython(label):
    print("Windows's Python (pyserial, PyVISA + pyvisa-py, PyMeasure):")
    py = os.path.join(WC.PREFIX, 'drive_c', 'Python312', 'python.exe')
    if not os.path.exists(py):
        WC.check('Windows Python', None, 'not in the prefix: run wine_check.py winpython first')
        return
    say(6, '++addr %d' % CTR_ADDR, *CTR_SETUP)
    script = 'Z:' + os.path.join(WC.HERE, 'win_bench_check.py').replace('/', '\\')
    lines = real_lines(5)
    mark('winpython')
    out = os.path.join(WC.RUNS, 'bench_winpy.txt')
    WC.wine([py, script, 'COM5', str(GEN_ADDR), 'COM6', str(CTR_ADDR)], out, WC.shim(lines, tag='bench_winpy'),
            timeout=300)
    t = WC.text(out)
    for line in t.splitlines():
        if line.strip().startswith(('ok', 'FAIL')):
            print('   ', line.strip())
    fails = [l.strip() for l in t.splitlines() if l.strip().startswith('FAIL')]
    summary = [l for l in t.splitlines() if 'win bench check' in l]
    WC.check(summary[0].strip() if summary else 'Windows Python: no summary (%s)' % brief(t, 200),
             bool(summary) and not fails, '; '.join(fails))


# ---------------------------------------------------------------- this repository's own tools
def repo(label):
    """What a Windows user of this repository runs, by Windows's Python with pyserial alone:
    tools/gpib_report.py (the Windows PC test's first step, COMPATIBILITY.md part A),
    tools/gpibridge.py, and the examples for these two instruments."""
    print("This repository's tools and examples, by Windows's Python (pyserial alone):")
    py = os.path.join(WC.PREFIX, 'drive_c', 'Python312', 'python.exe')
    if not os.path.exists(py):
        WC.check('Windows Python', None, 'not in the prefix: run wine_check.py winpython first')
        return

    def z(*p):
        return 'Z:' + os.path.join(*p).replace('/', '\\')

    runner = z(WC.HERE, 'win_run.py')
    for tag, script, args, want, what in (
            ('report_gen', 'tools/gpib_report.py', ['--port', 'COM5', '--address', str(GEN_ADDR), '--query', 'ID?',
                                                    '--out', z(WC.RUNS, 'bench_gpib_report_gen.md')],
             lambda rc, t: rc == 0 and 'HP3325B' in t, 'gpib_report.py --address 17 --query ID? on COM5'),
            ('report_ctr', 'tools/gpib_report.py', ['--port', 'COM6', '--address', str(CTR_ADDR), '--query', 'MR',
                                                    '--out', z(WC.RUNS, 'bench_gpib_report_ctr.md')],
             lambda rc, t: rc == 0 and 'FRQ=' in t, 'gpib_report.py --address 3 --query MR on COM6 (the 5370B)'),
            ('status', 'tools/gpibridge.py', ['--port', 'COM5', 'status'],
             lambda rc, t: rc == 0 and '"version"' in t, 'gpibridge.py --port COM5 status'),
            ('ask', 'tools/gpibridge.py', ['--port', 'COM5', 'ask', str(GEN_ADDR), 'IFR'],
             lambda rc, t: rc == 0 and 'HZ' in t, 'gpibridge.py --port COM5 ask 17 IFR'),
            ('hp_3325b', 'examples/hp_3325b.py', ['--port', 'COM5'],
             lambda rc, t: rc == 0, 'examples/hp_3325b.py --port COM5 (0.1 Vpp, then 1 mVpp)'),
            ('hp_5370b', 'examples/hp_5370b.py', ['--port', 'COM6'],
             lambda rc, t: rc == 0, 'examples/hp_5370b.py --port COM6'),
            ('fun', 'examples/fun_numbers.py', ['--gen-port', 'COM5', '--c70-port', 'COM6', '--once'],
             lambda rc, t: rc == 0 and re.search(r'5370B: read 1[45] of 15', t),
             'examples/fun_numbers.py --gen-port COM5 --c70-port COM6 --once')):
        if tag == 'report_ctr':
            say(6, '++addr %d' % CTR_ADDR, *CTR_SETUP)
        # modem_shim.c gives every port the same lines: those of the port this run is about
        lines = real_lines(6 if 'COM6' in args and 'COM5' not in args else 5)
        mark('repo ' + tag)
        out = os.path.join(WC.RUNS, 'bench_repo_%s.txt' % tag)
        rc = WC.wine([py, runner, z(WC.ROOT, script)] + args, out, WC.shim(lines, tag='bench_repo_' + tag),
                     timeout=180)
        t = WC.text(out)
        last = [l for l in t.splitlines() if l.strip()]
        WC.check(what, bool(want(rc, t)), 'exit %s; %s' % (rc, brief(' / '.join(last[-3:]), 400)))


# ---------------------------------------------------------------- the end
def park():
    """The instruments to their front panels, the adapters parked (bringup/steps.py park())."""
    say(5, '++auto 0', '++addr %d' % GEN_ADDR, 'AM 0.001 VO', '++loc')
    say(6, '++auto 0', '++addr %d' % CTR_ADDR, CTR_STARTUP, 'TLSL', '++loc')
    for com in (5, 6):
        say(com, '++t compat 0', '++savecfg 0', '++addr 1', '++auto 0', '++eoi 1', '++eos 0', '++eot_enable 0',
            '++eot_char 10', '++read_tmo_ms 500', '++savecfg 1', '++t autostart 0', '++t power 0')
    for com in (5, 6):
        st = say(com, '++t status')
        print('  parked COM%d: %s' % (com, brief(st, 400)))


def main():
    args = sys.argv[1:]

    def opt(name):
        if name in args:
            i = args.index(name)
            v = args[i + 1]
            del args[i:i + 2]
            return v
        return None

    gen, ctr, label = opt('--gen'), opt('--counter'), opt('--label') or 'bench'
    keep = '--keep' in args
    parts = [a for a in args if not a.startswith('--')] or ['ke5fx', 'ezgpib', 'winpython', 'repo']
    if not gen or not ctr or gen == ctr:
        sys.exit(__doc__.split('\n\n')[1])
    BYID[5], BYID[6] = by_id(gen), by_id(ctr)
    WC.TAPS = dict(TTYS)
    WC.DISPLAY = ''
    for need in ('wine', 'bwrap'):
        if not WC.shutil.which(need):
            print('wine bench: SKIPPED (no %s)' % need)
            return 0
    if not WC.start_x():
        print('wine bench: SKIPPED (no Xvfb)')
        return 0
    os.makedirs(WC.RUNS, exist_ok=True)
    subprocess.run(['cc', '-shared', '-fPIC', '-O2', '-o', os.path.join(WC.W, 'modem_shim.so'),
                    os.path.join(WC.HERE, 'modem_shim.c'), '-ldl'], check=True)
    ws = None
    try:
        ws = WC.start_wine()
        dd = os.path.join(WC.PREFIX, 'dosdevices')
        missing = [c for c in WC.TAPS if not os.path.islink(os.path.join(dd, 'com%d' % c))]
        if missing:
            sys.exit('wine bench: Wine made no link for COM%s' % ', COM'.join(map(str, missing)))
        if not start_taps():
            sys.exit('wine bench: the taps did not start (build/wine/runs/bench_tap*.err)')
        for com in (5, 6):
            v = say(com, '++ver', '++t status')
            print('COM%d -> %s: %s' % (com, os.path.basename(BYID[com]), brief(v, 400)))
            say(com, '++t power 1')
        say(5, '++addr %d' % GEN_ADDR, 'FU 1', 'OF 0 VO', 'AM 0.5 VO')
        print('wine bench (%s): %s, display %s' % (label, subprocess.run(['wine', '--version'], capture_output=True,
                                                                        text=True).stdout.strip(), WC.DISPLAY))
        for part in parts:
            {'ke5fx': ke5fx, 'ezgpib': ezgpib, 'winpython': winpython, 'repo': repo}[part](label)
    finally:
        try:
            park()
        except Exception as x:
            print('  PARKING FAILED: %r (park both boards by hand)' % x)
        if not keep:
            if ws:
                subprocess.run([WC.SANDBOX, ws, '-k'], env=WC.env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for p in WC.procs:
                try:
                    os.killpg(p.pid, signal.SIGTERM)
                except Exception:
                    pass
    ran = [r for r in WC.results if r[1] is not None]
    bad = [n for n, ok in WC.results if ok is False]
    print('wine bench (%s): %d of %d passed' % (label, len(ran) - len(bad), len(ran)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
