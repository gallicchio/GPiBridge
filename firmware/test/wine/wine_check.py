#!/usr/bin/env python3
"""Windows programs written for a Prologix, under Wine, against a simulated GPiBridge.

    python3 wine_check.py [--fetch] [--keep] [ke5fx] [ezgpib] [winpython]

    --fetch   download what is missing (EZGPIB, KE5FX's GPIB Toolkit, Windows Python and
              its wheels) into build/wine/downloads/, each in a folder of its own
    --keep    leave Xvfb, the Wine server and the simulated adapter running afterwards

Runs, each against firmware/test/sim_board (a copy of it: make may rebuild the original)
with its simulated HP 33120A at GPIB 10, through pty_tap.py, which writes every byte both
ways to build/wine/runs/tap.log:

  * KE5FX's GPIB Toolkit: QUERY, TALK and BINQUERY, with ++t compat 0 and 1;
  * EZGPIB (20121217): gpibridge_test.488, with the modem lines it sees set four ways
    (modem_shim.c), and the same with the AR488 notes' two-byte patch;
  * Windows's own Python with pyserial, PyVISA + pyvisa-py and PyMeasure: compat_check.py's
    checks (win_python_check.py).

Each result is compared with what COMPATIBILITY.md says it should be; a difference fails.

What this cannot show: Wine hands a COM port to Linux's tty driver, so nothing here says
what Windows's usbser.sys reports for CTS, DSR or DCD on a real GPiBridge.  Two Wine
differences from Windows are worked round or noted (README.md here): a pending read is
not cancelled by PurgeComm(PURGE_RXABORT), and a serial read that times out fails
instead of returning what it has.

Safety: everything Wine runs goes through sandbox.sh, which covers every real serial device
of this computer with /dev/null (Windows programs scan COM ports; Wine maps COM numbers to
/dev/ttyS*, ttyUSB* and ttyACM* by itself), and the prefix has one COM port, COM5, the tap.
Nothing here opens a window on the user's display: Xvfb, a private one.

Without wine, bwrap or Xvfb, or a program's download, that part says SKIPPED; a skipped
check has not run.
"""
import json, os, shutil, signal, socket, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
W = os.path.join(ROOT, 'build', 'wine')
DL = os.path.join(W, 'downloads')
RUNS = os.path.join(W, 'runs')
PREFIX = os.path.join(W, 'prefix')
TTY = os.path.join(W, 'gpibridge_tty')
TAP_SOCK = os.path.join(W, 'tap.sock')
TAP_LOG = os.path.join(RUNS, 'tap.log')
SANDBOX = os.path.join(HERE, 'sandbox.sh')
LOCAL_X = os.path.expanduser('~/.local/opt/xvfb/usr')        # Xvfb, xdotool unpacked without root

DOWNLOADS = {
    'ezgpib': ('http://www.ulrich-bangert.de/EZGPIB.zip', 'EZGPIB.zip'),
    'ke5fx': ('http://www.ke5fx.com/gpib/setup.exe', 'setup.exe'),
    'winpython': ('https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip',
                  'python-3.12.10-embed-amd64.zip'),
}
# numpy 2.x's Windows wheels call ucrtbase's crealf, which Wine 10 lacks: older ones
WHEELS = ['pyserial', 'pyvisa', 'pyvisa-py', 'pymeasure', 'numpy==1.26.4', 'pandas==2.2.3']

results = []
procs = []
# The prefix's COM ports: each a pseudo-terminal of pty_tap.py's (wine_bench.py adds COM6)
TAPS = {5: TTY}


def check(name, ok, detail=''):
    results.append((name, ok))
    word = {True: 'ok', False: 'FAIL', None: 'SKIPPED'}[ok]
    print('  %-7s %s%s' % (word, name, (': ' + str(detail)) if detail != '' else ''))


def env():
    e = dict(os.environ, WINEPREFIX=PREFIX, WINEDEBUG='-all', WINEDLLOVERRIDES='mscoree=;mshtml=')
    e.pop('WAYLAND_DISPLAY', None)
    e['DISPLAY'] = DISPLAY
    return e


def tool(name):
    p = shutil.which(name)
    if not p and os.path.exists(os.path.join(LOCAL_X, 'bin', name)):
        p = os.path.join(LOCAL_X, 'bin', name)
    return p


def xenv():
    e = env()
    e['LD_LIBRARY_PATH'] = os.path.join(LOCAL_X, 'lib', 'x86_64-linux-gnu')
    return e


def wine(args, out, extra_env=None, timeout=120, background=False, cwd=None):
    """Wine, in the sandbox, its output to a file (a pipe would be held open by the
    Windows services Wine starts, and never close)."""
    if args[0] not in ('wineboot', 'regedit', 'cmd'):
        guard()                          # every Windows program: only COM5, the tap
    e = env()
    e.update(extra_env or {})
    f = open(out, 'w')
    cmd = [SANDBOX, 'wine'] + args
    if background:
        p = subprocess.Popen(cmd, env=e, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=cwd,
                             start_new_session=True)
        return p
    try:
        r = subprocess.run(cmd, env=e, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=cwd,
                           timeout=timeout)
        return r.returncode
    except subprocess.TimeoutExpired:
        return 'timeout'


def text(path):
    try:
        return open(path, errors='replace').read().replace('\r', '')
    except FileNotFoundError:
        return ''


def adapter(*lines, tty=None):
    """'++' lines straight to the adapter behind a tap (the simulated one unless `tty`),
    between runs."""
    out = subprocess.run([sys.executable, os.path.join(HERE, 'adapter_cmd.py'), tty or TTY] + list(lines),
                         capture_output=True, text=True, timeout=60).stdout
    return out


def mark(what, log=None):
    with open(log or TAP_LOG, 'a') as f:
        f.write('=== %s\n' % what)


def sent(what, log=None):
    """What the program sent the adapter in the run marked `what`, as one bytes string."""
    out = subprocess.run([sys.executable, os.path.join(HERE, 'taplog.py'), log or TAP_LOG, what],
                         capture_output=True, text=True).stdout
    return out


# ---------------------------------------------------------------- set-up
def fetch():
    for name, (url, fn) in DOWNLOADS.items():
        d = os.path.join(DL, name)
        if not os.path.exists(os.path.join(d, fn)):
            os.makedirs(d, exist_ok=True)
            print('fetching', url)
            subprocess.run(['curl', '-sS', '-L', '--max-time', '300', '-o', os.path.join(d, fn), url], check=True)
    wd = os.path.join(DL, 'winpython', 'wheels')
    if not os.path.isdir(wd):
        subprocess.run([sys.executable, '-m', 'pip', 'download', '--platform', 'win_amd64', '--python-version', '3.12',
                        '--implementation', 'cp', '--only-binary=:all:', '-d', wd] + WHEELS, check=True)
    ez = os.path.join(DL, 'ezgpib')
    if not os.path.isdir(os.path.join(ez, 'unpacked')):
        subprocess.run(['unzip', '-q', '-o', os.path.join(ez, 'EZGPIB.zip'), '-d', os.path.join(ez, 'unpacked')], check=True)


def start_x():
    """A private Xvfb; it picks a free display number itself (-displayfd)."""
    global DISPLAY, XVFB
    xvfb = tool('Xvfb')
    if not xvfb:
        return False
    r, w = os.pipe()
    XVFB = subprocess.Popen([xvfb, '-displayfd', str(w), '-screen', '0', '1280x900x24', '-nolisten', 'tcp'],
                            pass_fds=(w,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    os.close(w)
    procs.append(XVFB)
    n = b''
    while not n.endswith(b'\n'):
        c = os.read(r, 16)
        if not c:
            return False
        n += c
    os.close(r)
    DISPLAY = ':%d' % int(n)
    time.sleep(0.5)
    return True


def ports_reg():
    lines = ['Windows Registry Editor Version 5.00', '', '[HKEY_LOCAL_MACHINE\\Software\\Wine\\Ports]']
    for n in range(1, 301):
        lines.append('"COM%d"="%s"' % (n, TAPS.get(n, '')))
    p = os.path.join(W, 'ports.reg')
    open(p, 'w').write('\r\n'.join(lines) + '\r\n')
    return p


REAL_SERIAL = ('/dev/ttyACM', '/dev/ttyUSB', '/dev/ttyS', '/dev/ttyAMA', '/dev/rfcomm')


def block_com256():
    """Wine 10 honours HKLM\\Software\\Wine\\Ports only for COM1-COM255, and at every start
    gives COM256 to the first serial device it finds (/dev/ttyS0 here).  A directory named
    com256 in dosdevices stops that for good: Wine then makes no link there."""
    p = os.path.join(PREFIX, 'dosdevices', 'com256')
    if os.path.islink(p) or (os.path.exists(p) and not os.path.isdir(p)):
        os.remove(p)
    os.makedirs(p, exist_ok=True)


def guard():
    """Refuse to go on unless the only COM ports in the prefix are TAPS's (COM5, the tap),
    each a link to its tap, and the Wine server runs in sandbox.sh's mount namespace (where
    every real serial device is /dev/null).  Run before every Windows program."""
    dd = os.path.join(PREFIX, 'dosdevices')
    allowed = {'com%d' % n: link for n, link in TAPS.items()}
    bad = []
    for n in sorted(os.listdir(dd)):
        if not n.lower().startswith(('com', 'lpt', 'aux', 'prn')):
            continue
        p = os.path.join(dd, n)
        if n.lower() == 'com256' and os.path.isdir(p) and not os.path.islink(p):
            continue
        real = os.path.realpath(p)
        if n.lower() not in allowed or real.startswith(REAL_SERIAL):
            bad.append('%s -> %s' % (n, real))
        else:
            t, want = os.readlink(p), allowed[n.lower()]
            if os.path.basename(t) != os.path.basename(want) or \
                    os.path.realpath(os.path.dirname(t)) != os.path.realpath(os.path.dirname(want)):
                bad.append('%s -> %s (not the tap)' % (n, t))
    reg = text(os.path.join(PREFIX, 'system.reg'))
    for dev in REAL_SERIAL:
        if '"%s' % dev in reg.split('[Software\\\\Wine\\\\Ports]')[-1].split('\n\n')[0]:
            bad.append('the Ports key names %s' % dev)
    # this prefix's Wine server (it works in a folder named for the prefix's device and
    # inode) must run inside sandbox.sh's mount namespace: the server opens the files
    st = os.stat(PREFIX)
    ours = 'server-%x-%x' % (st.st_dev, st.st_ino)
    mine = os.readlink('/proc/self/ns/mnt')
    for pid in [int(x) for x in subprocess.run(['pgrep', '-x', 'wineserver'], capture_output=True, text=True).stdout.split()]:
        try:
            if os.path.basename(os.readlink('/proc/%d/cwd' % pid)) == ours and os.readlink('/proc/%d/ns/mnt' % pid) == mine:
                bad.append('its Wine server (pid %d) runs outside the sandbox' % pid)
        except OSError:
            pass
    if bad:
        raise SystemExit('wine check: REFUSED, a Windows program could reach a real serial port: ' + '; '.join(bad))


def start_wine():
    os.makedirs(RUNS, exist_ok=True)
    if not os.path.isdir(PREFIX):
        wine(['wineboot', '-i'], os.path.join(RUNS, 'wineboot.log'), timeout=600)
    ws = '/usr/lib/x86_64-linux-gnu/wine/wineserver'
    if not os.path.exists(ws):
        ws = shutil.which('wineserver') or ws
    # Wine's mount manager makes the COM links from the Ports key when it starts, at the
    # first program after the server: so the key first, then a fresh server, with every
    # COM link the key no longer names taken away (wine_bench.py's COM6, for one)
    dd = os.path.join(PREFIX, 'dosdevices')
    for first in (True, False):
        subprocess.run([SANDBOX, ws, '-k'], env=env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1)
        block_com256()
        for n in os.listdir(dd):
            if n.lower().startswith('com') and os.path.islink(os.path.join(dd, n)) and \
                    n.lower() not in ['com%d' % c for c in TAPS]:
                os.remove(os.path.join(dd, n))
        p = subprocess.Popen([SANDBOX, ws, '-f', '-p'], env=env(), stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        procs.append(p)
        time.sleep(1)
        if first:
            wine(['regedit', '/S', 'Z:' + ports_reg().replace('/', '\\')], os.path.join(RUNS, 'regedit.log'))
    wine(['cmd', '/c', 'echo', 'ok'], os.path.join(RUNS, 'wine_start.log'))
    guard()
    return ws


def start_adapter():
    exe = os.path.join(W, 'sim_board')
    shutil.copy(os.path.join(os.path.dirname(HERE), 'sim_board'), exe)
    log = open(os.path.join(RUNS, 'sim.log'), 'w')
    p = subprocess.Popen([exe, '--instrument', '--serial', 'WINE0001'], stdout=subprocess.PIPE, stderr=log, text=True,
                         start_new_session=True)
    procs.append(p)
    pty = json.loads(p.stdout.readline())['port']
    t = subprocess.Popen([sys.executable, os.path.join(HERE, 'pty_tap.py'), pty, TTY, TAP_LOG, TAP_SOCK],
                         stdout=subprocess.DEVNULL, stderr=open(os.path.join(RUNS, 'tap.err'), 'w'),
                         start_new_session=True)
    procs.append(t)
    for _ in range(50):
        if os.path.exists(TTY) and os.path.exists(TAP_SOCK):
            break
        time.sleep(0.1)


def shim(lines='CTS,DSR,DCD', cancel=False, tag='x'):
    e = {'LD_PRELOAD': os.path.join(W, 'modem_shim.so'), 'GPIBRIDGE_MODEM': lines,
         'GPIBRIDGE_MODEM_LOG': os.path.join(RUNS, 'modem_%s.log' % tag)}
    if cancel:
        e['GPIBRIDGE_TAP_SOCK'] = TAP_SOCK
    return e


# ---------------------------------------------------------------- KE5FX
def ke5fx():
    print("KE5FX's GPIB Toolkit (QUERY, TALK, BINQUERY):")
    setup = os.path.join(DL, 'ke5fx', 'setup.exe')
    k = os.path.join(PREFIX, 'drive_c', 'KE5FX')
    if not os.path.exists(setup):
        check('KE5FX GPIB Toolkit', None, 'no download: python3 wine_check.py --fetch')
        return
    if not os.path.exists(os.path.join(k, 'query.exe')):
        wine([setup, '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/DIR=C:\\KE5FX'],
             os.path.join(RUNS, 'ke5fx_install.log'), timeout=300)
    ver = [l for l in text(os.path.join(k, 'readme.htm')).splitlines() if 'This is version' in l]
    print('   ', ver[0].strip() if ver else '(version not found)')
    ini = text(os.path.join(k, 'default_connect.ini')).replace(
        'interface_settings  GPIB0', 'interface_settings  com5:baud=115200 parity=N data=8 stop=1')
    user = os.path.join(PREFIX, 'drive_c', 'users', os.environ.get('USER', 'user'), 'AppData', 'Local', 'KE5FX', 'GPIB')
    os.makedirs(user, exist_ok=True)
    for d in (k, user):
        open(os.path.join(d, 'connect.ini'), 'w').write(ini)

    def run(tag, args, compat, auto=0, lines='CTS,DSR,DCD'):
        adapter('++t compat %d' % compat, '++auto %d' % auto)
        mark('ke5fx ' + tag)
        out = os.path.join(RUNS, 'ke5fx_%s.txt' % tag)
        rc = wine(args, out, shim(lines, cancel=True, tag='ke5fx_' + tag), timeout=40, cwd=k)
        return rc, text(out)

    rc, out = run('query_compat1', ['query.exe', '10', '*IDN?', '-1'], 1)
    check('QUERY *IDN?, ++t compat 1', '33120A' in out, out.strip())
    rc, out = run('query_compat1_nolines', ['query.exe', '10', 'APPL?', '-1'], 1, lines='')
    check('the same with no modem lines at all (it never looks at them)', '"' in out, out.strip())
    rc, out = run('talk_compat1', ['talk.exe', '10', 'APPL:SQU 2500,0.3,0'], 1)
    a = adapter('++addr 10', 'APPL?', '++read eoi')
    check('TALK APPL:SQU 2500,0.3,0, ++t compat 1', 'SQU 2.5' in a, a.splitlines()[-1] if a else '')
    rc, out = run('binquery_compat1', ['binquery.exe', '10', '*IDN?', 'idn.bin', '2000'], 1)
    check('BINQUERY *IDN?, ++t compat 1', '37 bytes saved' in out, out.strip().splitlines()[-1] if out.strip() else '')
    # GPiBridge's own ++ver: until 0.6.0 ("...version 0.5.0") it read as a Prologix older than 3.12c
    # (no ++auto, no ++read: a query was never read unless the adapter already had ++auto 1).  From
    # 0.6.0 it says "compatible with version 6.107", and KE5FX's library talks to it as to a Prologix
    rc, out = run('query_compat0', ['query.exe', '10', '*IDN?', '-1'], 0)
    check('QUERY, ++t compat 0 (GPiBridge\'s own ++ver, 0.6.0 on)', '33120A' in out,
          (out.strip().splitlines() or [''])[0])
    rc, out = run('query_compat0_auto1', ['query.exe', '10', '*IDN?', '-1'], 0, auto=1)
    check('QUERY, ++t compat 0 with ++auto 1 already set', '33120A' in out, out.strip())
    rc, out = run('talk_compat0', ['talk.exe', '10', 'APPL:SIN 777,0.2,0'], 0)
    a = adapter('++auto 0', '++addr 10', 'APPL?', '++read eoi')
    check('TALK, ++t compat 0', 'SIN 7.77' in a, a.splitlines()[-1] if a else '')
    adapter('++t compat 0', '++auto 0')


# ---------------------------------------------------------------- EZGPIB
def xd(*args):
    return subprocess.run([tool('xdotool')] + list(args), env=xenv(), capture_output=True, text=True).stdout.split()


def ez_run(e, tag, script, result, extra_env, exe_name='EZGPIB.exe', log=None, wait=20):
    """EZGPIB in the folder `e`, with `script` as its Standard.488, run from its Program
    menu (it has no command line for that); the script's result file `result` (in `e`)
    once it says DONE, or after `wait` seconds."""
    os.makedirs(os.path.join(W, 'shots'), exist_ok=True)
    open(os.path.join(e, 'Standard.488'), 'w', newline='').write(script.replace('\r\n', '\n').replace('\n', '\r\n'))
    res = os.path.join(e, result)
    if os.path.exists(res):
        os.remove(res)
    mark('ezgpib ' + tag, log)
    p = wine([exe_name], os.path.join(RUNS, 'ezgpib_%s.out' % tag), extra_env, background=True, cwd=e)
    procs.append(p)
    wid = []
    for _ in range(60):
        time.sleep(0.5)
        wid = xd('search', '--name', 'started as EZGPIB')
        if wid:
            break
    time.sleep(8)                                 # it looks for adapters at start
    if wid:
        xd('windowmove', wid[0], '0', '0')
        time.sleep(0.5)
        xd('mousemove', '300', '120', 'click', '1')
        time.sleep(0.3)
        xd('key', '--window', wid[0], 'alt+p')
        time.sleep(1)
        for w in xd('search', '--onlyvisible', '--name', ''):
            g = subprocess.run([tool('xdotool'), 'getwindowgeometry', '--shell', w], env=xenv(), capture_output=True,
                               text=True).stdout
            d = dict(l.split('=') for l in g.split())
            if d.get('WIDTH') == '164' and d.get('HEIGHT') == '126':     # the Program menu
                xd('mousemove', str(int(d['X']) + 30), str(int(d['Y']) + 29), 'click', '1')   # Run
                break
    for _ in range(wait * 2):
        if 'DONE' in text(res):
            break
        time.sleep(0.5)
    if tool('import'):
        subprocess.run([tool('import'), '-display', DISPLAY, '-window', 'root',
                        os.path.join(W, 'shots', 'ezgpib_%s.png' % tag)], stderr=subprocess.DEVNULL)
    os.killpg(p.pid, signal.SIGTERM)
    subprocess.run(['pkill', '-f', r'^C:\\EZGPIB'], stderr=subprocess.DEVNULL)
    time.sleep(2)
    return text(res)


def ezgpib():
    print('EZGPIB:')
    src = os.path.join(DL, 'ezgpib', 'unpacked')
    xdo = tool('xdotool')
    if not os.path.isdir(src):
        check('EZGPIB', None, 'no download: python3 wine_check.py --fetch')
        return
    if not xdo:
        check('EZGPIB', None, 'no xdotool (apt download xdotool libxdo3; dpkg -x into %s)' % LOCAL_X)
        return
    e = os.path.join(PREFIX, 'drive_c', 'EZGPIB')
    if not os.path.isdir(e):
        shutil.copytree(src, e)
    exe = open(os.path.join(e, 'EZGPIB.exe'), 'rb').read()
    a, b = exe.find(bytes.fromhex('F6 04 24 10 74 06')), exe.find(bytes.fromhex('24 04 10 0F 95'))
    if a > 0 and b > 0:                               # the AR488 notes' patch: the CTS test turned round
        p = bytearray(exe)
        p[a + 4], p[b + 4] = 0x75, 0x94
        open(os.path.join(e, 'EZGPIB_ctspatch.exe'), 'wb').write(bytes(p))
    print('    EZGPIB.exe', time.strftime('%Y-%m-%d', time.gmtime(os.path.getmtime(os.path.join(src, 'EZGPIB.exe')))))

    def run(tag, lines, exe_name='EZGPIB.exe'):
        return ez_run(e, tag, open(os.path.join(HERE, 'gpibridge_test.488')).read(), 'gpibridge_result.txt',
                      shim(lines, tag='ezgpib_' + tag), exe_name)

    def judge(tag, lines, want, r, exe_note=''):
        """What is certain: with CTS on, EZGPIB opens COM5 and sends ++auto 0 and ++ver;
        with CTS off it sends nothing at all.  What is not (under Wine): having found the
        adapter, EZGPIB either takes it for a newer Prologix (++mode 1; reads with ++read 10:
        the script's queries are answered) or for an older one (no ++mode; reads by sending
        ++auto 1 then ++auto 0, which GPiBridge does not answer).  Which, changed between
        runs here with nothing else changed; it is reported, and only a wrong answer in the
        first mode fails."""
        got = sent('ezgpib ' + tag)
        talked = "++ver" in got
        newer = "++mode 1" in got
        ok = talked == want
        how = 'talks to it' if talked else 'passes it by'
        if talked and newer:
            ok = ok and 'IDN HEWLETT-PACKARD' in r and 'APPL "SIN 1.2345' in r
            how += ', as a newer Prologix (++read): ' + ' / '.join(r.split('\n')[:2])
        elif talked:
            how += ', as an older Prologix (++auto 1, ++auto 0 to read): ' + ' / '.join(r.split('\n')[:2])
        check('EZGPIB%s, modem lines %-11s: %s' % (exe_note, "'%s'" % lines, 'talks to it' if want else 'passes it by'),
              ok, how)

    adapter('++t compat 0', '++auto 0')
    for tag, lines, want in (('cts_dsr_dcd', 'CTS,DSR,DCD', True), ('cts_only', 'CTS', True),
                             ('dsr_dcd_no_cts', 'DSR,DCD', False), ('no_lines', '', False)):
        judge(tag, lines, want, run(tag, lines))
    if os.path.exists(os.path.join(e, 'EZGPIB_ctspatch.exe')):
        for tag, lines, want in (('patched_no_lines', '', True), ('patched_cts', 'CTS', False)):
            judge(tag, lines, want, run(tag, lines, 'EZGPIB_ctspatch.exe'), ' with the AR488 patch')


# ---------------------------------------------------------------- Windows Python
def winpython():
    print("Windows's Python (pyserial, PyVISA + pyvisa-py, PyMeasure):")
    z = os.path.join(DL, 'winpython', DOWNLOADS['winpython'][1])
    wd = os.path.join(DL, 'winpython', 'wheels')
    if not (os.path.exists(z) and os.path.isdir(wd)):
        check('Windows Python', None, 'no download: python3 wine_check.py --fetch')
        return
    p = os.path.join(PREFIX, 'drive_c', 'Python312')
    if not os.path.exists(os.path.join(p, 'python.exe')):
        os.makedirs(os.path.join(p, 'Lib', 'site-packages'))
        subprocess.run(['unzip', '-q', '-o', z, '-d', p], check=True)
        for w in sorted(os.listdir(wd)):
            subprocess.run(['unzip', '-q', '-o', os.path.join(wd, w), '-d', os.path.join(p, 'Lib', 'site-packages')],
                           check=True)
        open(os.path.join(p, 'python312._pth'), 'w', newline='').write('python312.zip\r\n.\r\nLib\\site-packages\r\nimport site\r\n')
    script = 'Z:' + os.path.join(HERE, 'win_python_check.py').replace('/', '\\')
    for compat in (0, 1):
        adapter('++t compat %d' % compat, '++auto 0')
        mark('winpython compat %d' % compat)
        out = os.path.join(RUNS, 'winpy_compat%d.txt' % compat)
        wine([os.path.join(p, 'python.exe'), script, 'COM5'], out, shim(tag='winpy%d' % compat), timeout=300)
        t = text(out)
        fails = [l.strip() for l in t.splitlines() if l.strip().startswith('FAIL')]
        # Wine: a serial read that times out fails (ERROR_TIMEOUT) where Windows returns the bytes it has
        wine_only = [f for f in fails if 'nothing at GPIB 9' in f and '1460' in f]
        summary = [l for l in t.splitlines() if 'win python check' in l]
        check('++t compat %d: %s' % (compat, summary[0].strip() if summary else 'no summary'),
              bool(summary) and len(fails) == len(wine_only),
              ('the one failure is Wine\'s (a read that times out fails: error 1460)' if wine_only else '')
              + ('; ' + '; '.join(f for f in fails if f not in wine_only) if len(fails) > len(wine_only) else ''))
    adapter('++t compat 0', '++auto 0')


def main():
    global DISPLAY
    DISPLAY = ''
    if '--fetch' in sys.argv:
        fetch()
    for need in ('wine', 'bwrap'):
        if not shutil.which(need):
            print('wine check: SKIPPED (no %s)' % need)
            return 0
    if not os.path.exists(os.path.join(os.path.dirname(HERE), 'sim_board')):
        print('wine check: SKIPPED (no sim_board: make it first)')
        return 0
    if not start_x():
        print('wine check: SKIPPED (no Xvfb: apt download xvfb; dpkg -x into %s)' % os.path.dirname(LOCAL_X))
        return 0
    os.makedirs(RUNS, exist_ok=True)
    subprocess.run(['cc', '-shared', '-fPIC', '-O2', '-o', os.path.join(W, 'modem_shim.so'),
                    os.path.join(HERE, 'modem_shim.c'), '-ldl'], check=True)
    ws = None
    try:
        ws = start_wine()
        start_adapter()
        print('wine check: %s, the adapter on COM5 (%s), display %s' % (
            subprocess.run(['wine', '--version'], capture_output=True, text=True).stdout.strip(), TTY, DISPLAY))
        parts = [a for a in sys.argv[1:] if not a.startswith('--')] or ['ke5fx', 'ezgpib', 'winpython']
        for part in parts:
            {'ke5fx': ke5fx, 'ezgpib': ezgpib, 'winpython': winpython}[part]()
    finally:
        if '--keep' not in sys.argv:
            if ws:
                subprocess.run([SANDBOX, ws, '-k'], env=env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for p in procs:
                try:
                    os.killpg(p.pid, signal.SIGTERM)
                except Exception:
                    pass
    ran = [r for r in results if r[1] is not None]
    bad = [n for n, ok in results if ok is False]
    skipped = [n for n, ok in results if ok is None]
    print('wine check: %d of %d passed%s' % (len(ran) - len(bad), len(ran),
                                              (', %d SKIPPED' % len(skipped)) if skipped else ''))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
