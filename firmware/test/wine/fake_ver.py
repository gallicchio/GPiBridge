#!/usr/bin/env python3
"""A pretend adapter that answers ++ver with a given line and nothing else, for finding
out how a program's adapter search reads the version: fake_ver.py LINK "ANSWER" LOG [cr]
(cr: a line ends at CR as well as LF, so "++ver\r" is answered before its LF arrives)"""
import os, sys, time, tty, select
link, answer, log = sys.argv[1], sys.argv[2], open(sys.argv[3], 'a', buffering=1)
m, s = os.openpty(); tty.setraw(s)
if os.path.lexists(link): os.unlink(link)
os.symlink(os.ttyname(s), link)
buf = b''
while True:
    r, _, _ = select.select([m], [], [], 1)
    if not r: continue
    d = os.read(m, 4096); buf += d
    log.write('%.3f > %r\n' % (time.time(), d))
    if len(sys.argv) > 4:
        buf = buf.replace(b'\r', b'\n')
    while b'\n' in buf:
        line, buf = buf.split(b'\n', 1)
        if line.strip() == b'++ver':
            os.write(m, answer.encode() + b'\r\n'); log.write('%.3f < %r\n' % (time.time(), answer))
