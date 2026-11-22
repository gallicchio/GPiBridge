#!/usr/bin/env python3
"""Print a pty_tap.py log as bursts: each run of bytes one way on one line.

    python3 taplog.py LOG [MARK]     (from the last line starting '=== MARK' on)"""
import ast, sys

lines = open(sys.argv[1]).read().splitlines()
if len(sys.argv) > 2:
    starts = [i for i, l in enumerate(lines) if l.startswith("=== " + sys.argv[2])]
    lines = lines[starts[-1]:] if starts else []
cur, buf = None, b""
for line in lines:
    p = line.split(" ", 2)
    if len(p) < 3 or p[1] not in "<>" or p[2].startswith("inject"):
        if buf:
            print(cur, buf)
            cur, buf = None, b""
        print(line)
        continue
    d, b = p[1], ast.literal_eval(p[2].strip())
    if d != cur and buf:
        print(cur, buf)
        buf = b""
    cur = d
    buf += b
if buf:
    print(cur, buf)
