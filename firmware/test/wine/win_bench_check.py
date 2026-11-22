"""Windows's Python, under Wine, on two real GPiBridges: an HP 3325B on one, an HP 5370B on
the other (wine_bench.py runs it).

    wine python.exe win_bench_check.py COM5 17 COM6 3

  * pyserial on the 3325B's port: the modem lines, ++ver, ID?;
  * PyVISA + pyvisa-py (PRLGX-ASRL), the 3325B: query ID?, write FR, query IFR;
  * PyMeasure's PrologixAdapter, the 5370B (held after each reading, MD2: wine_bench.py
    sets it): a reading after each MR;
  * then five fun numbers, set by PyVISA on the 3325B and counted by PyMeasure on the
    5370B, each within 1 ppm (the two instruments' own timebases agreed to 0.03 ppm).
"""
import re, sys, time

results = []
NUMBER = re.compile(r'[-+]?\s*\d*\.?\d+(?:\s*[eE]\s*[-+]?\s*\d+)?')


def check(name, ok, detail=''):
    results.append((name, ok))
    print('  %-5s %s%s' % ('ok' if ok else 'FAIL', name, (': ' + str(detail)) if detail != '' else ''))


def frequency(text):
    m = NUMBER.search(text.split('FRQ=', 1)[-1])
    return float(re.sub(r'\s', '', m.group())) if m else None


def main():
    gen_port, gen, ctr_port, ctr = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4])
    print('Windows Python %s on %s' % (sys.version.split()[0], sys.platform))

    import serial
    s = serial.Serial(gen_port, 115200, timeout=2)
    try:
        check('pyserial %s: the modem lines as Windows reports them' % serial.__version__, True,
              'CTS %s, DSR %s, DCD %s' % (s.cts, s.dsr, s.cd))
        s.reset_input_buffer()
        s.write(b'++ver\n')
        v = s.readline().decode(errors='replace').strip()
        check('++ver', 'GPIB-USB' in v, v)
        s.write(b'++savecfg 0\n++mode 1\n++auto 0\n++addr %d\nID?\n++read eoi\n' % gen)
        idn = s.readline().decode(errors='replace').strip()
        check('pyserial: ID? with ++read eoi', idn == 'HP3325B', idn)
    finally:
        s.close()

    import pyvisa, pyvisa_py
    from pymeasure.adapters import PrologixAdapter
    import pymeasure
    rm = pyvisa.ResourceManager('@py')
    intf = rm.open_resource('PRLGX-ASRL0::%s::INTFC' % gen_port[3:])
    intf.timeout = 5000
    g = rm.open_resource('GPIB0::%d::INSTR' % gen)
    g.timeout = 5000
    idn = g.query('ID?').strip()
    check('PyVISA %s, pyvisa-py %s: query ID?' % (pyvisa.__version__, pyvisa_py.__version__), idn == 'HP3325B', idn)
    g.write('FR 6022140.760 HZ')
    r = g.query('IFR').strip()
    check('PyVISA: write FR 6022140.760 HZ, query IFR', '6022140.760' in r.replace(' ', ''), r)

    c = PrologixAdapter('ASRL%s::INSTR' % ctr_port[3:], address=ctr, visa_library='@py', timeout=5000)
    try:
        time.sleep(0.3)
        c.write('MR')
        got = c.read()
        f = frequency(got)
        check('PyMeasure %s: MR, then a 5370B reading' % pymeasure.__version__,
              f is not None and abs(f - 6022140.760) / 6022140.760 < 1e-6, got.strip())
        fun = [(12345678.9, '1 2 3 4 5 6 7 8 9'), (3141592.654, 'pi MHz'), (9192631.770, 'the caesium second / 1000'),
               (8675309.0, '867-5309'), (19999999.999, 'all nines')]
        worst, read = 0.0, []
        for hz, what in fun:
            g.write('FR %.3f HZ' % hz)
            g.query('IFR')                         # answered once it has taken it
            time.sleep(0.2)
            c.write('MR')
            got = c.read()
            f = frequency(got)
            read.append('%s %s' % (what, '{:,.2f}'.format(f) if f else repr(got)))
            worst = max(worst, abs(f - hz) / hz * 1e6 if f else 1e9)
        check('five fun numbers: PyVISA sets the 3325B, PyMeasure reads the 5370B, each within 1 ppm',
              worst < 1, 'worst %.3f ppm; ' % worst + '; '.join(read))
    finally:
        c.connection.close()
        g.close()
        intf.close()
    bad = [n for n, ok in results if not ok]
    print('win bench check: %d of %d passed' % (len(results) - len(bad), len(results)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
