#!/usr/bin/env python3
"""Other people's Prologix code against a simulated GPiBridge: PyVISA with pyvisa-py's
Prologix sessions, PyMeasure's PrologixAdapter, and prologix-gpib-async, through
firmware/test/sim_board and its simulated HP 33120A at GPIB 10. Nothing of GPiBridge's own
host code is between them and the firmware: they are given the pseudo-terminal's name and
nothing else. (prologix-gpib-async is written for the Prologix GPIB-ETHERNET, so it gets a
TCP port in front of the pseudo-terminal, as `ser2net` gives any serial adapter.)

    python3 compat_check.py          (make runs it after sim_board is built)
    make compat-venv                 once: a Python environment with the three libraries,
                                     in .venv here, which this script then uses by itself

Needs pyvisa, pyvisa-py, pymeasure and prologix-gpib-async. Without them (and without
.venv) it says SKIPPED and passes: a skipped check has not run. It runs each library against
both boards (GPiBridge and GPiBridge Lite).

What this shows: the "++" layer and the bus engine suit both libraries (queries, a binary
block holding every byte that must be escaped, serial poll, clear, trigger, ++auto 1, an
address with nothing at it). What it cannot show: USB, a real instrument, macOS, Windows.
"""
import json
import os
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
VENV_PYTHON = os.path.join(HERE, '.venv', 'bin', 'python')
LINK = os.path.join(HERE, 'out', 'compat_port')
results = []


def libraries():
    try:
        import prologix_gpib_async, pymeasure, pyvisa, pyvisa_py, serial   # noqa: F401
        return True
    except ImportError:
        return False


def check(name, ok, detail=''):
    results.append((name, bool(ok)))
    print('  %-4s %s%s' % ('ok' if ok else 'FAIL', name, (': ' + str(detail)) if detail != '' else ''))


def board(lite):
    os.makedirs(os.path.dirname(LINK), exist_ok=True)
    if os.path.lexists(LINK):
        os.remove(LINK)
    log = open(os.path.join(HERE, 'out', 'compat_sim_board.log'), 'w')
    p = subprocess.Popen([os.path.join(HERE, 'sim_board')] + (['lite'] if lite else []) + ['--instrument', '--link', LINK],
                         stdout=subprocess.PIPE, stderr=log, text=True)
    print(json.loads(p.stdout.readline())['board'] + ':')
    return p


# ---------------------------------------------------------------- PyVISA, pyvisa-py
def pyvisa_run():
    import pyvisa
    import pyvisa_py
    print('PyVISA %s, pyvisa-py %s' % (pyvisa.__version__, pyvisa_py.__version__))
    rm = pyvisa.ResourceManager('@py')
    intf = rm.open_resource('PRLGX-ASRL0::%s::INTFC' % LINK)
    intf.timeout = 5000
    gen = rm.open_resource('GPIB0::10::INSTR')
    gen.timeout = 5000
    try:
        idn = gen.query('*IDN?')
        check('query *IDN?', '33120A' in idn, idn.strip())
        gen.write('APPL:SIN 1234.5,0.1,0')
        v = gen.query('APPL?')                         # the simulator's VOLT? is a fixed answer
        f, vpp, off = (float(x) for x in v.strip().strip('"').split(' ', 1)[1].split(','))
        check('write APPL:SIN, then query APPL?', (f, vpp, off) == (1234.5, 0.1, 0.0), v.strip())
        e = gen.query('SYST:ERR?')
        check('SYST:ERR?', e.startswith('+0'), e.strip())
        check('*OPC?', gen.query('*OPC?').strip() == '1')
        # 20 queries back to back, with pyvisa-py's own 50 ms ++read_tmo_ms
        t0 = time.time()
        bad = sum('33120A' not in gen.query('*IDN?') for _ in range(20))
        check('20 queries back to back', bad == 0, '%.0f a second' % (20 / (time.time() - t0)))
        # the characters a Prologix wants escaped, inside a message (ECHO? is the simulator's)
        try:
            stb = gen.read_stb()
            check('read_stb (serial poll, ++spoll)', isinstance(stb, int), stb)
        except Exception as x:
            check('read_stb (serial poll, ++spoll)', False, repr(x))
        try:
            gen.clear()
            check('clear (++clr), then a query', '33120A' in gen.query('*IDN?'))
        except Exception as x:
            check('clear (++clr)', False, repr(x))
        try:
            gen.assert_trigger()
            check('assert_trigger (++trg), then a query', '33120A' in gen.query('*IDN?'))
        except Exception as x:
            check('assert_trigger (++trg)', False, repr(x))
        # a binary block: 500 points, values that include 0x0A, 0x0D, 0x1B and 0x2B bytes
        pts = [((k * 37) % 4095) - 2047 for k in range(500)]
        pts[:8] = [10, 13, 27, 43, 0x070A, 0x070D, 0x071B, 0x072B]   # LF, CR, ESC, '+' bytes, within +-2047
        blob = struct.pack('<500h', *pts)
        assert all(bytes([b]) in blob for b in (10, 13, 27, 43)) and max(map(abs, pts)) <= 2047
        print('       the block holds %d LF, %d CR, %d ESC, %d plus bytes'
              % tuple(blob.count(bytes([b])) for b in (10, 13, 27, 43)))
        try:
            gen.write('FORM:BORD SWAP')
            gen.write_binary_values('DATA:DAC VOLATILE,', pts, datatype='h', is_big_endian=False)
            n = gen.query('DATA:ATTR:POIN? VOLATILE')
            avg = gen.query('DATA:ATTR:AVER? VOLATILE')
            check('write_binary_values, 500 points with LF, CR, ESC and + bytes', int(float(n)) == 500
                  and abs(float(avg) - sum(pts) / 500 / 2047) < 1e-3, '%s points, average %s (sent %.5f)'
                  % (n.strip(), avg.strip(), sum(pts) / 500 / 2047))
            e = gen.query('SYST:ERR?')
            check('no error after the upload', e.startswith('+0'), e.strip())
        except Exception as x:
            check('write_binary_values', False, repr(x))
        # an address with nothing there: a timeout, not a hang, and the next query still works
        try:
            ghost = rm.open_resource('GPIB0::9::INSTR')
            ghost.timeout = 1500
            t0 = time.time()
            try:
                ghost.query('*IDN?')
                check('nothing at GPIB 9: a timeout', False, 'it answered')
            except pyvisa.errors.VisaIOError as x:
                check('nothing at GPIB 9: a timeout', True, '%s after %.1f s' % (x.abbreviation, time.time() - t0))
            ghost.close()
            check('and GPIB 10 answers again', '33120A' in gen.query('*IDN?'))
        except Exception as x:
            check('nothing at GPIB 9', False, repr(x))
    finally:
        gen.close()
        intf.close()
        rm.close()


# ---------------------------------------------------------------- PyMeasure
def pymeasure_run():
    import pymeasure
    from pymeasure.adapters import PrologixAdapter
    from pymeasure.instruments import Instrument
    print('PyMeasure %s' % pymeasure.__version__)
    ad = PrologixAdapter('ASRL%s::INSTR' % LINK, address=10, visa_library='@py', timeout=5000)
    try:
        ad.write('++ver')
        check('adapter ++ver', True, ad.read().strip())
        ad.write('*IDN?')
        idn = ad.read()
        check('adapter write, read', '33120A' in idn, idn.strip())
        inst = Instrument(ad, 'the simulated 33120A', includeSCPI=True)
        check('Instrument.id (SCPI mixin)', '33120A' in inst.id, inst.id)
        inst.write('APPL:SQU 2500,0.25,0')
        v = inst.ask('APPL?')
        check('Instrument.write APPL:SQU, then ask APPL?', v.strip().startswith('"SQU 2.5') and '+2.500000E-01' in v, v.strip())
        try:
            errs = inst.check_errors()
            check('Instrument.check_errors', errs == [], errs)
        except Exception as x:
            check('Instrument.check_errors', False, repr(x))
        ad.auto = True                                  # ++auto 1: read after write
        try:
            ad.connection.write('*IDN?')
            got = ad.connection.read()
            check('++auto 1: the answer with no ++read', '33120A' in got, got.strip())
        except Exception as x:
            check('++auto 1', False, repr(x))
        ad.auto = False
    finally:
        ad.close()


# ---------------------------------------------------------------- prologix-gpib-async
def tcp_bridge():
    """A TCP port in front of the board's serial port; returns its number. One connection."""
    import socket
    import threading
    import serial
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(('127.0.0.1', 0))
    srv.listen(1)

    def run():
        conn, _ = srv.accept()
        srv.close()
        conn.settimeout(0.002)
        ser = serial.Serial(LINK, timeout=0)
        try:
            while True:
                try:
                    d = conn.recv(4096)
                    if not d:
                        break
                    ser.write(d)
                except socket.timeout:
                    pass
                d = ser.read(4096)
                if d:
                    conn.sendall(d)
        except (OSError, serial.SerialException):
            pass
        finally:
            ser.close()
            conn.close()
    threading.Thread(target=run, daemon=True).start()
    return srv.getsockname()[1]


def prologix_async_run():
    import asyncio
    import prologix_gpib_async
    from prologix_gpib_async import AsyncPrologixGpibEthernetController, EosMode
    print('prologix-gpib-async %s' % getattr(prologix_gpib_async, '__version__', '?'))
    port = tcp_bridge()

    async def go():
        async with AsyncPrologixGpibEthernetController('127.0.0.1', pad=10, port=port, timeout=1,
                                                       eos_mode=EosMode.APPEND_LF) as dev:
            ver = await dev.version()
            check('version (++ver)', 'GPIB-USB' in ver, ver)
            addr = await dev.get_address()
            check('get_address (++addr)', addr.get('pad') == 10, addr)
            check('get_eoi, get_eos_mode, get_read_after_write, get_eot (the queries)',
                  (await dev.get_eoi()) is True and (await dev.get_eos_mode()) == EosMode.APPEND_LF
                  and (await dev.get_read_after_write()) is False and (await dev.get_eot()) is False)
            check('get_save_config: off, as it asked on connecting (++savecfg)', (await dev.get_save_config()) is False)
            await dev.write(b'*IDN?')
            idn = await dev.read()
            check('write, read', b'33120A' in idn, idn.decode().strip())
            await dev.write(b'APPL:SQU 2500,0.25,0')
            await dev.write(b'APPL?')
            a = await dev.read()
            check('write APPL:SQU, then APPL?', a.startswith(b'"SQU 2.5') and b'+2.500000E-01' in a, a.decode().strip())
            # (its read(character=...) sends "++read 44" and then waits for a line feed, which
            # neither a Prologix nor a GPiBridge sends after such a read: not checked here)
            stb = await dev.serial_poll()
            check('serial_poll (++spoll)', stb == 64, stb)
            check('test_srq (++srq)', (await dev.test_srq()) is False)
            await dev.clear()
            await dev.trigger()
            await dev.ibloc()
            await dev.interface_clear()
            await dev.remote_enable(True)
            await dev.write(b'*IDN?')
            check('clear, trigger, ibloc, interface_clear, remote_enable, then a query', b'33120A' in await dev.read())
            # a binary block: 500 points holding LF, CR, ESC and '+' bytes; the library escapes them
            pts = [((k * 37) % 4095) - 2047 for k in range(500)]
            pts[:8] = [10, 13, 27, 43, 0x070A, 0x070D, 0x071B, 0x072B]
            blob = struct.pack('<500h', *pts)
            await dev.set_eos_mode(EosMode.APPEND_NONE)         # the block's own bytes end it, with EOI
            await dev.write(b'FORM:BORD SWAP')
            await dev.write(b'DATA:DAC VOLATILE, #41000' + blob)
            await dev.set_eos_mode(EosMode.APPEND_LF)
            await dev.write(b'DATA:ATTR:POIN? VOLATILE')
            n = await dev.read()
            await dev.write(b'DATA:ATTR:AVER? VOLATILE')
            avg = await dev.read()
            check('a 1000-byte block with LF, CR, ESC and + bytes', int(float(n)) == 500
                  and abs(float(avg) - sum(pts) / 500 / 2047) < 1e-6, '%s points, average %s' % (n.decode().strip(), avg.decode().strip()))
            await dev.write(b'SYST:ERR?')
            e = await dev.read()
            check('no error after it', e.startswith(b'+0'), e.decode().strip())
    asyncio.run(go())


def main():
    if not libraries():
        # (.venv's python is a link to this one: tell them apart by the flag, not the path)
        if os.path.exists(VENV_PYTHON) and not os.environ.get('COMPAT_CHECK_IN_VENV'):
            return subprocess.call([VENV_PYTHON, '-W', 'ignore', os.path.abspath(__file__)],
                                   env=dict(os.environ, COMPAT_CHECK_IN_VENV='1'))
        print('compat check: SKIPPED, it has not run (needs pyvisa, pyvisa-py, pymeasure and prologix-gpib-async: '
              '`make compat-venv`)')
        return 0
    if not os.path.exists(os.path.join(HERE, 'sim_board')):
        sys.exit('compat check: no sim_board here: run make')
    for lite in (False, True):
        for run in (pyvisa_run, pymeasure_run, prologix_async_run):
            p = board(lite)
            try:
                run()
            except Exception as x:                      # the whole run fell over
                import traceback
                traceback.print_exc()
                check(run.__name__, False, repr(x))
            finally:
                p.terminate()
                p.wait()
    print('compat check: %d of %d passed' % (sum(ok for _, ok in results), len(results)))
    return 0 if all(ok for _, ok in results) else 1


if __name__ == '__main__':
    sys.exit(main())
