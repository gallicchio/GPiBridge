"""compat_check.py's PyVISA and PyMeasure checks, run by Windows's Python under Wine.

    wine python.exe win_python_check.py COM5

The same checks as on Linux, so what differs is pyserial's Windows half (serialwin32:
CreateFile, overlapped ReadFile, PurgeComm, the modem-status calls) and pyvisa-py's
Windows port names.  Wine hands the COM port to Linux's tty driver, so this says
nothing about Windows's own usbser.sys.
"""
import os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))          # firmware/test, for compat_check
import compat_check as C


def raw_pyserial(port):
    import serial
    print('pyserial %s, %s' % (serial.__version__, serial.Serial.__module__))
    s = serial.Serial(port, 115200, timeout=1)
    try:
        C.check('modem lines as Windows reports them', True,
                'CTS %s, DSR %s, DCD %s' % (s.cts, s.dsr, s.cd))
        s.reset_input_buffer()
        s.write(b'++ver\n')
        v = s.readline().decode(errors='replace').strip()
        C.check('++ver', 'GPIB-USB' in v, v)
        s.write(b'++addr 10\n*IDN?\n++read eoi\n')
        idn = s.readline().decode(errors='replace').strip()
        C.check('*IDN? with ++read eoi', '33120A' in idn, idn)
    finally:
        s.close()


def main():
    port = sys.argv[1] if len(sys.argv) > 1 else 'COM5'
    # compat_check names the port in VISA resources ('ASRL%s::INSTR' % LINK): on Windows
    # pyvisa-py wants the COM port's number there ('ASRL5::INSTR' is COM5)
    C.LINK = port[3:] if port.upper().startswith('COM') else port
    print('Windows Python %s on %s' % (sys.version.split()[0], sys.platform))
    for name, fn in (('pyserial', lambda: raw_pyserial(port)), ('PyVISA', C.pyvisa_run), ('PyMeasure', C.pymeasure_run)):
        try:
            fn()
        except Exception as x:
            C.check(name, False, repr(x))
    bad = [n for n, ok in C.results if not ok]
    print('win python check: %d of %d passed' % (len(C.results) - len(bad), len(C.results)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
