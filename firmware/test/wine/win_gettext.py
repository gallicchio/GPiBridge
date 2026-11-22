"""Print the text of every child window of the top-level windows whose title contains
the given words (Windows Python under Wine): how wine_check.py reads EZGPIB's debug
window, a memo that a screenshot cannot scroll.

    wine python.exe win_gettext.py "Debug Messages" OUTFILE
"""
import ctypes, sys
from ctypes import wintypes

u = ctypes.WinDLL('user32', use_last_error=True)
u.SendMessageW.restype = ctypes.c_ssize_t
u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
WM_GETTEXT, WM_GETTEXTLENGTH = 0x000D, 0x000E
want, out = sys.argv[1], sys.argv[2]
texts = []


def title(h):
    n = u.GetWindowTextLengthW(h)
    b = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(h, b, n + 1)
    return b.value


def child(h, _):
    n = u.SendMessageW(h, WM_GETTEXTLENGTH, 0, 0)
    if n > 0:
        b = ctypes.create_unicode_buffer(n + 1)
        u.SendMessageW(h, WM_GETTEXT, n + 1, ctypes.addressof(b))
        cls = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(h, cls, 64)
        texts.append('--- %s (%d characters)\n%s' % (cls.value, n, b.value))
    return True


def top(h, _):
    if want in title(h):
        u.EnumChildWindows(h, EnumProc(child), 0)
    return True


u.EnumWindows(EnumProc(top), 0)
open(out, 'w', encoding='utf-8').write('\n'.join(texts).replace('\r\n', '\n'))
