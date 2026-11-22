/* modem_shim.c: modem lines for a pseudo-terminal, for Windows programs run under Wine.
 *
 * A GPiBridge on Linux is a cdc-acm port, whose driver answers TIOCMGET with CTS always
 * on, and DSR and DCD as the adapter signals them (always from 0.6.1; with ++t compat 1
 * on 0.5.0 to 0.6.0).  sim_board
 * is a pseudo-terminal instead, which has no modem lines at all: TIOCMGET fails, so a
 * Windows program's GetCommModemStatus() fails under Wine, and EscapeCommFunction(SETRTS)
 * and the like fail too.  This library, put in front of Wine with LD_PRELOAD, answers
 * those calls for any pseudo-terminal:
 *
 *   GPIBRIDGE_MODEM       the input lines it reports, any of CTS,DSR,DCD,RI
 *                         ("CTS,DSR,DCD" if unset; "" for none)
 *   GPIBRIDGE_MODEM_LOG   a file: every modem-line call, with the time, is appended
 *
 * RTS and DTR, which the program sets, are remembered and reported back, and logged.
 * Everything else, and every other file, goes to the real ioctl().  Wine runs 32-bit
 * Windows programs on its 64-bit Unix side (WoW64), so one 64-bit build serves both.
 *
 *   GPIBRIDGE_TAP_SOCK    pty_tap.py's control socket: see "PurgeComm" below
 *
 * PurgeComm(PURGE_RXABORT).  On Windows it ends a pending overlapped ReadFile at once.
 * Wine 10 only discards the input (tcflush), and the read stays pending: a program that
 * then waits for that read, as KE5FX's gpiblib does after every receive that ran out of
 * time, waits for ever.  With GPIBRIDGE_TAP_SOCK set, each input flush on a pseudo-
 * terminal asks pty_tap.py to send the program one byte (0x00), which completes the
 * pending read as Windows's cancel would; the program discards it.  The tap writes each
 * such byte to its log as "< inject", so a byte that lands anywhere else shows.
 *
 *   cc -shared -fPIC -O2 -o modem_shim.so modem_shim.c -ldl
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <errno.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

static int (*real_ioctl)(int, unsigned long, ...);
static int (*real_tcflush)(int, int);
static int out_lines = TIOCM_DTR | TIOCM_RTS;       /* what the program sets */
static int in_lines = -1;                           /* what we report: read from the environment */

static void init(void)
{
    if (!real_ioctl)
        real_ioctl = (int (*)(int, unsigned long, ...))dlsym(RTLD_NEXT, "ioctl");
    if (!real_tcflush)
        real_tcflush = (int (*)(int, int))dlsym(RTLD_NEXT, "tcflush");
    if (in_lines < 0) {
        const char *s = getenv("GPIBRIDGE_MODEM");
        if (!s)
            s = "CTS,DSR,DCD";
        in_lines = 0;
        if (strstr(s, "CTS")) in_lines |= TIOCM_CTS;
        if (strstr(s, "DSR")) in_lines |= TIOCM_DSR;
        if (strstr(s, "DCD")) in_lines |= TIOCM_CAR;
        if (strstr(s, "RI")) in_lines |= TIOCM_RNG;
    }
}

static int is_pty(int fd)
{
    struct stat st;
    if (fstat(fd, &st) || !S_ISCHR(st.st_mode))
        return 0;
    unsigned maj = major(st.st_rdev);
    return maj >= 136 && maj <= 143;                /* /dev/pts/N */
}

static void note(const char *what, int lines)
{
    const char *path = getenv("GPIBRIDGE_MODEM_LOG");
    if (!path)
        return;
    FILE *f = fopen(path, "a");
    if (!f)
        return;
    struct timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    fprintf(f, "%ld.%03ld %s%s%s%s%s%s%s\n", (long)ts.tv_sec, ts.tv_nsec / 1000000, what,
            lines & TIOCM_RTS ? " RTS" : "", lines & TIOCM_DTR ? " DTR" : "",
            lines & TIOCM_CTS ? " CTS" : "", lines & TIOCM_DSR ? " DSR" : "",
            lines & TIOCM_CAR ? " DCD" : "", lines & TIOCM_RNG ? " RI" : "");
    fclose(f);
}

/* an input flush: ask the tap for the byte that ends the pending read (see the top) */
static void ask_tap(void)
{
    const char *path = getenv("GPIBRIDGE_TAP_SOCK");
    if (!path)
        return;
    int s = socket(AF_UNIX, SOCK_DGRAM, 0);
    if (s < 0)
        return;
    struct sockaddr_un a = {.sun_family = AF_UNIX};
    strncpy(a.sun_path, path, sizeof a.sun_path - 1);
    sendto(s, "abort", 5, 0, (struct sockaddr *)&a, sizeof a);
    close(s);
}

int tcflush(int fd, int queue)
{
    init();
    int r = real_tcflush(fd, queue);
    if ((queue == TCIFLUSH || queue == TCIOFLUSH) && is_pty(fd)) {
        note("flush-in", 0);
        ask_tap();
    }
    return r;
}

int ioctl(int fd, unsigned long req, ...)
{
    va_list ap;
    va_start(ap, req);
    void *arg = va_arg(ap, void *);
    va_end(ap);
    init();
    if ((req == TIOCMGET || req == TIOCMSET || req == TIOCMBIS || req == TIOCMBIC) && is_pty(fd)) {
        int *p = (int *)arg;
        switch (req) {
        case TIOCMGET:
            *p = (out_lines & (TIOCM_DTR | TIOCM_RTS)) | in_lines;
            note("get", *p);
            return 0;
        case TIOCMSET:
            out_lines = *p & (TIOCM_DTR | TIOCM_RTS);
            note("set", out_lines);
            return 0;
        case TIOCMBIS:
            out_lines |= *p & (TIOCM_DTR | TIOCM_RTS);
            note("raise", *p);
            return 0;
        case TIOCMBIC:
            out_lines &= ~(*p & (TIOCM_DTR | TIOCM_RTS));
            note("drop", *p);
            return 0;
        }
    }
    if (req == TCFLSH && is_pty(fd) && ((long)arg == TCIFLUSH || (long)arg == TCIOFLUSH)) {
        int r = real_ioctl(fd, req, arg);
        note("flush-in", 0);
        ask_tap();
        return r;
    }
    return real_ioctl(fd, req, arg);
}
