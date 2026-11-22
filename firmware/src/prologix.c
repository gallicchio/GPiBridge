/* prologix.c: the "++" command set over gpib.c.  See prologix.h. */
#include "prologix.h"
#include "bringup.h"
#include "gpib.h"
#include "gpib_hal.h"
#include "version.h"
#include <ctype.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define LINE_MAX 8192            /* a line; a longer data line streams to the instrument as it arrives */
/* How long a listener may hold NRFD (busy) or NDAC before a write gives up on it.  Not
 * ++read_tmo_ms: the Prologix manual gives that to ++read and ++spoll only.  1 s until
 * 0.4.3: the bench's 33120A, going from local back to remote, held NRFD for longer after a
 * message's first byte, and the rest was dropped (2026-11-18).  10 s is NI-488.2's
 * default (T10s); a write that hits it is counted and logged as a timeout. */
#define WRITE_TIMEOUT_US 10000000
#define ESC 27

prologix_config prologix_cfg;
static const prologix_io *io;
static bool savecfg = true;     /* not saved itself; on at every start (the manual) */
static bool trace;

/* the line being gathered */
static uint8_t line[LINE_MAX + 2];
static size_t len;
static bool esc, overflow, command;
static int leading_plus;
/* a data line longer than the buffer: the instrument is already addressed and
 * has the line's start; stream_failed: it stopped taking bytes, drop the rest */
static bool streaming, stream_failed;

/* output to the host, in chunks; or, while a line from elsewhere is carried out
 * (prologix_inband), into that caller's buffer */
static uint8_t obuf[64];
static size_t olen;
static uint8_t *cap;
static size_t cap_n, cap_max;

static void out_flush(void)
{
    if (cap)
        return;
    if (olen) {
        io->write(obuf, olen);
        olen = 0;
    }
    if (io->flush)
        io->flush();
}

static void out_byte(uint8_t b)
{
    if (cap) {
        if (cap_n < cap_max)
            cap[cap_n++] = b;
        return;
    }
    obuf[olen++] = b;
    if (olen == sizeof obuf) {
        io->write(obuf, olen);
        olen = 0;
    }
}

static void reply(const char *fmt, ...)
{
    /* ++t info with its extra fields is the longest.  Static, not on the stack (2 KB on
     * the board): reply() is never re-entered (what it calls writes to the host). */
    static char s[1024];
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(s, sizeof s - 2, fmt, ap);
    va_end(ap);
    if (n < 0)
        return;
    if (n > (int)sizeof s - 3)
        n = sizeof s - 3;
    s[n++] = '\r';
    s[n++] = '\n';
    for (int i = 0; i < n; i++)
        out_byte((uint8_t)s[i]);
    out_flush();
}

static void note(const char *what, gpib_status s)
{
    char j[160];
    snprintf(j, sizeof j, "{\"event\":\"%s\",\"status\":\"%s\",\"addr\":%d}", what, gpib_status_name(s),
             prologix_cfg.pad);
    if (io->log && (trace || s != GPIB_OK))
        io->log(j);
}

void prologix_defaults(prologix_config *c)
{
    memset(c, 0, sizeof *c);
    c->pad = 1;
    c->sad = -1;
    c->autoread = false;
    c->eoi = true;
    c->eos = 0;
    c->eot_enable = false;
    c->eot_char = '\n';
    c->read_tmo_ms = 500;
}

/* What is in flash: as loaded, or as last saved.  A session with "++savecfg 0" changes
 * prologix_cfg and leaves this alone. */
static prologix_config stored;

/* an in-band line from another front end with its own address (prologix_inband): that
 * address is swapped into prologix_cfg for the line, and the serial port's kept here */
static bool swapped;
static uint8_t serial_pad;
static int8_t serial_sad;
static uint64_t srq_asked_us;           /* when the serial port last asked ++srq or ++spoll */

bool prologix_srq_recent(void) { return srq_asked_us && hal_us() - srq_asked_us < 10000000u; }

static void changed(void)
{
    if (savecfg && io->save) {
        stored = prologix_cfg;
        if (swapped) {                   /* the other front end's address is never saved as ours */
            stored.pad = serial_pad;
            stored.sad = serial_sad;
        }
        io->save(&stored);
    }
}

/* The settings that change what the adapter is on USB (++t console, ++t usbtmc) are saved
 * whatever ++savecfg says, and nothing else with them: the adapter reconnects at once, and
 * a setting not in flash would be gone.  (tools/gpibridge.py and examples/ send
 * "++savecfg 0" first, so "console-port on" did nothing from 2026-11-19 until 0.5.0.) */
static void changed_shape(void)
{
    stored.console_port = prologix_cfg.console_port;
    stored.usbtmc = prologix_cfg.usbtmc;
    if (io->save)
        io->save(&stored);
}

void prologix_init(const prologix_io *i, const prologix_config *saved)
{
    io = i;
    prologix_defaults(&prologix_cfg);
    if (saved)
        prologix_cfg = *saved;
    stored = prologix_cfg;
    len = 0;
    esc = overflow = command = streaming = stream_failed = false;
    leading_plus = 0;
}

static const char *board_name(void) { return hal_board_name(); }   /* hal: R21 and GP29, read at start */

/* ',"vbus_mv":4980,"bus5v_mv":4950,"v1v1_mv":1101' on a board that measures its rails (rev B on) */
static void rails_json(char *json, size_t n)
{
    hal_rails_mv r;
    json[0] = 0;
    if (!hal_rails(&r))
        return;
    if (r.bus5v_mv >= 0)
        snprintf(json, n, ",\"vbus_mv\":%d,\"bus5v_mv\":%d,\"v1v1_mv\":%d", r.vbus_mv, r.bus5v_mv, r.v1v1_mv);
    else
        snprintf(json, n, ",\"vbus_mv\":%d,\"v1v1_mv\":%d", r.vbus_mv, r.v1v1_mv);
}

/* ---------------------------------------------------------------------------- */
/* What the host sent after the line being carried out: the rest of the input chunk, then the
 * USB buffer.  Bare line ends are no news (the LF of a CR LF; an empty line does nothing),
 * and once the chunk holds nothing else, those in the USB buffer are dropped. */
static const uint8_t *rest;
static size_t rest_n;

static bool host_sent_more(void)
{
    for (size_t k = 0; k < rest_n; k++)
        if (rest[k] != '\r' && rest[k] != '\n')
            return true;
    if (!io->host_peek)
        return false;
    int c;
    while ((c = io->host_peek()) == '\r' || c == '\n')
        io->host_drop();
    return c >= 0;
}

/* A read ends at EOI, the character or the timeout between bytes, as on a Prologix, whose
 * manual has no other way.  A talker that never stops (an HP 5316B sends reading after
 * reading, with no EOI) then held the adapter for good: everything the host sent queued
 * behind the read (REVB.md 2.15).  So: if nothing more from the host is waiting when the
 * read begins, the host is waiting for this answer, and anything it sends meanwhile means
 * it has given up: the read ends there, and what it sent is then carried out.  If more was
 * already waiting (several commands in one write), the read is a Prologix's. */
static void read_until(bool stop_eoi, int stop_char, bool quiet)
{
    bool host_can_stop = !host_sent_more(), by_host = false, any = false;
    uint32_t timeouts = gpib_count.timeouts;
    gpib_timeout_us = (uint32_t)prologix_cfg.read_tmo_ms * 1000u;
    gpib_status s = gpib_listen_start(prologix_cfg.pad, prologix_cfg.sad);
    while (s == GPIB_OK) {
        uint8_t b;
        bool eoi;
        s = gpib_listen_byte(&b, &eoi);
        if (s != GPIB_OK)
            break;
        any = true;
        out_byte(b);
        if (eoi && prologix_cfg.eot_enable)
            out_byte(prologix_cfg.eot_char);
        if ((eoi && stop_eoi) || (stop_char >= 0 && b == stop_char))
            break;
        if ((io->must_stop && io->must_stop()) || (host_can_stop && host_sent_more())) {
            by_host = true;
            break;
        }
    }
    out_flush();
    gpib_idle();                         /* UNT, UNL: the talker cut off is told to stop */
    if (quiet && !any) {
        gpib_count.timeouts = timeouts;  /* nothing to say is no error here (++auto 1) */
        return;
    }
    if (by_host) {
        if (io->log)
            io->log("{\"event\":\"read\",\"ended\":\"the host sent more, or a reboot is due\"}");
    } else if (s != GPIB_OK && !(s == GPIB_TIMEOUT && !stop_eoi && stop_char < 0)) {
        /* a read that ends in a timeout is how "++read" (no argument) is meant to end */
        note("read", s);
    }
}

/* The buffer is full and the line goes on: a real Prologix passes bytes on as
 * they come, and an arbitrary-waveform upload is tens of kilobytes in one
 * line.  Address the instrument once and send what is here, keeping the last
 * byte back: whichever byte turns out to end the line carries the EOI. */
static void stream_flush(void)
{
    gpib_status s = GPIB_OK;
    gpib_timeout_us = WRITE_TIMEOUT_US;
    if (!streaming)
        s = gpib_talk_start(prologix_cfg.pad, prologix_cfg.sad);
    streaming = true;
    for (size_t i = 0; s == GPIB_OK && i + 1 < len; i++)
        s = gpib_talk_byte(line[i], false);
    line[0] = line[len - 1];
    len = 1;
    if (s != GPIB_OK) {
        note("write", s);
        gpib_idle();
        stream_failed = true;
    }
}

static void send_line(void)
{
    static const char *eos[] = {"\r\n", "\r", "\n", ""};
    size_t n = len;
    for (const char *e = eos[prologix_cfg.eos & 3]; *e; e++)
        line[n++] = (uint8_t)*e;
    gpib_timeout_us = WRITE_TIMEOUT_US;
    gpib_status s = GPIB_OK;
    if (!streaming)                      /* a streamed line's start has gone already */
        s = gpib_talk_start(prologix_cfg.pad, prologix_cfg.sad);
    for (size_t i = 0; s == GPIB_OK && i < n; i++)
        s = gpib_talk_byte(line[i], prologix_cfg.eoi && i + 1 == n);
    if (s != GPIB_OK) {
        note("write", s);
        gpib_idle();
        return;
    }
    if (trace)
        note("write", s);
    if (prologix_cfg.autoread)
        read_until(true, -1, false);
    else
        gpib_idle();
}

/* Prologix manual 6.0, 8.2: "In addition, auto command also addresses the instrument at
 * the currently specified address to TALK or LISTEN.  ++auto 0 addresses the instrument to
 * LISTEN and ++auto 1 addresses the instrument to TALK", and (section 7) what an
 * instrument then says goes to the host.  So "++auto 1" reads, as after a write; an
 * instrument with nothing to say is no error (the read ends at ++read_tmo_ms, or at the
 * host's next line).  EZGPIB reads that way: a query, "++auto 1", "++auto 0" (Wine, on the
 * simulated board, 2026-11-21).  Neither touches the bus from a USBTMC in-band line. */
static void auto_addresses(bool talk)
{
    if (cap || !gpib_powered())
        return;
    if (talk) {
        read_until(true, -1, true);
        return;
    }
    uint32_t nobody = gpib_count.no_listener;
    gpib_timeout_us = WRITE_TIMEOUT_US;
    gpib_talk_start(prologix_cfg.pad, prologix_cfg.sad);
    gpib_idle();                         /* (addressed, then let go: the engine leaves nobody addressed) */
    gpib_count.no_listener = nobody;     /* nobody at the address: no news here */
}

/* ---------------------------------------------------------------------------- */
static int argc;
static char *argv[34];

static bool number(const char *s, int lo, int hi, int *v)
{
    char *end;
    long x = strtol(s, &end, 10);
    if (end == s || *end || x < lo || x > hi)
        return false;
    *v = (int)x;
    return true;
}

static bool flag_arg(bool *f)
{
    int v;
    if (argc < 2) {
        reply("%d", *f ? 1 : 0);
        return false;
    }
    if (number(argv[1], 0, 1, &v)) {
        *f = v != 0;
        return true;
    }
    return false;
}

/* a (PAD [SAD]) pair from argv[i]; returns how many arguments it used */
static int pad_sad(int i, int *pad, int *sad)
{
    if (i >= argc || !number(argv[i], 0, 30, pad))
        return 0;
    if (i + 1 < argc && number(argv[i + 1], 96, 126, sad)) {
        *sad -= 96;
        return 2;
    }
    *sad = -1;
    return 1;
}

static void addressed_command(uint8_t msg)
{
    uint8_t cmd[4];
    size_t k = 0;
    cmd[k++] = GPIB_UNL;
    cmd[k++] = (uint8_t)(GPIB_LAD | prologix_cfg.pad);
    if (prologix_cfg.sad >= 0)
        cmd[k++] = (uint8_t)(GPIB_SAD | prologix_cfg.sad);
    cmd[k++] = msg;
    gpib_timeout_us = WRITE_TIMEOUT_US;
    gpib_status s = gpib_command(cmd, k);
    if (s != GPIB_OK)
        note("command", s);
    gpib_idle();
}

static void tether_command(void)
{
    const char *what = argc > 1 ? argv[1] : "help";
    int v;
    if (!strcmp(what, "status")) {
        static char extra[320], rails[80], why[200];
        extra[0] = why[0] = 0;
        if (io->status_extra)
            io->status_extra(extra, sizeof extra);
        rails_json(rails, sizeof rails);
        if (!gpib_powered() && gpib_refusal())
            snprintf(why, sizeof why, ",\"refused\":\"%s\"", gpib_refusal());
        reply("{\"version\":\"%s\",\"bus_power\":%d,\"bus\":\"%s\",\"srq\":%d,\"addr\":%d,\"bytes_out\":%lu,"
              "\"bytes_in\":%lu,\"timeouts\":%lu,\"no_listener\":%lu,\"autostart\":%d%s%s%s}",
              GPIBRIDGE_VERSION, gpib_powered(),
              gpib_busy() ? "busy" : !gpib_powered() ? "off" : gpib_is_raw() ? "raw" : "controller",
              gpib_srq(), prologix_cfg.pad, (unsigned long)gpib_count.bytes_out,
              (unsigned long)gpib_count.bytes_in, (unsigned long)gpib_count.timeouts,
              (unsigned long)gpib_count.no_listener, !prologix_cfg.manual_start, rails, why, extra);
    } else if (!strcmp(what, "raw") || !strcmp(what, "lines") || !strcmp(what, "selftest")) {
        bringup_command(argc - 1, argv + 1, reply, board_name());
    } else if (!strcmp(what, "info")) {
        static char info[440], id[80], rails[80];
        info[0] = 0;
        if (io->info)
            io->info(info, sizeof info);
        hal_board_json(id, sizeof id);
        rails_json(rails, sizeof rails);
        reply("{\"version\":\"%s\",\"board\":\"%s\"%s%s%s}", GPIBRIDGE_VERSION, board_name(), id, rails, info);
    } else if (!strcmp(what, "identify")) {
        /* both LEDs flash, so one board of several on a bench can be told apart */
        v = 30;
        if (argc > 2 && !number(argv[2], 0, 3600, &v))
            v = -1;
        if (v >= 0 && io->identify)
            io->identify(v);
    } else if (!strcmp(what, "autostart")) {
        /* 0: stay off the bus when the host configures us, until "++t power 1"
         * (two controllers on one bench bus; a bus somebody else is running) */
        if (argc == 2) {
            reply("%d", !prologix_cfg.manual_start);
        } else if (number(argv[2], 0, 1, &v)) {
            prologix_cfg.manual_start = !v;
            changed();
        }
    } else if (!strcmp(what, "console") && argc > 2 && number(argv[2], 0, 1, &v)) {
        /* the USB device changes shape: save, then reconnect with the new one */
        prologix_cfg.console_port = v;
        changed_shape();
        reply("console port %s: reconnecting", v ? "on" : "off");
        out_flush();
        io->reboot(false);
    } else if (!strcmp(what, "usbtmc")) {
        /* a USB test-and-measurement interface beside the serial port: the same, saved and
         * reconnecting.  Off unless asked for: on Windows it shows as a device without a
         * driver until a VISA is installed.  1: after the serial port, which stays where
         * every program looks for it.  2: before it, as interface 0, for host software that
         * looks nowhere else (pyvisa-py's USB backend, 0.8.1); the serial port is then
         * interface 1. */
        if (argc == 2) {
            reply("%d", prologix_cfg.usbtmc);
        } else if (number(argv[2], 0, 2, &v)) {
            prologix_cfg.usbtmc = (uint8_t)v;
            changed_shape();
            reply("USBTMC interface %s: reconnecting", v == 2 ? "on, first" : v ? "on" : "off");
            out_flush();
            io->reboot(false);
        } else if (!strcmp(argv[2], "fault") && io->usbtmc_fault) {
            /* The failsafe's test (bringup): the next start, and only that one, has a USBTMC
             * interface that the firmware refuses, as a descriptor mistake would make it.
             * USB then never comes up, and after 8 s the firmware restarts without it. */
            reply("USBTMC interface: one start with a fault built in");
            out_flush();
            io->usbtmc_fault();
        }
    } else if (!strcmp(what, "echo")) {
        /* the words after it, back: an answer of a chosen length, for testing a transport */
        char e[200];
        size_t k = 0;
        for (int i = 2; i < argc; i++)
            k += (size_t)snprintf(e + k, sizeof e - k, "%s%s", i > 2 ? " " : "", argv[i]);
        e[k < sizeof e ? k : sizeof e - 1] = 0;
        reply("%s", e);
    } else if (!strcmp(what, "capture")) {
        if (io->capture)
            io->capture(argc > 2 ? argv[2] : "status");
        else
            reply("no capture on this build");
    } else if (!strcmp(what, "power") && argc > 2 && number(argv[2], 0, 2, &v)) {
        /* 1: on the bus, unless another controller has it; 2: on it regardless */
        if (!v)
            gpib_stop();
        else if (!gpib_start(v == 2) && io->log && gpib_refusal()) {
            char j[240];
            snprintf(j, sizeof j, "{\"event\":\"bus\",\"error\":\"%s\"}", gpib_refusal());
            io->log(j);
        }
    } else if (!strcmp(what, "ren") && argc > 2 && number(argv[2], 0, 1, &v)) {
        gpib_ren(v);
    } else if (!strcmp(what, "compat")) {
        if (argc == 2) {
            reply("%d", prologix_cfg.compat_ver);
        } else if (number(argv[2], 0, 1, &v)) {
            prologix_cfg.compat_ver = v;
            changed();
            if (io->compat)
                io->compat(v);
        }
    } else if (!strcmp(what, "trace") && argc > 2 && number(argv[2], 0, 1, &v)) {
        trace = v;
    } else if (!strcmp(what, "bootsel")) {
        out_flush();
        io->reboot(true);
    } else if (!strcmp(what, "crash")) {
        /* the failsafe's test: the firmware hangs, the watchdog restarts it, and
         * the third timeout in a row lands in the ROM bootloader */
        if (io->crash) {
            out_flush();
            io->crash();
        } else {
            reply("no watchdog on this build");
        }
    } else {
        reply("++t status | info | power 0|1|2 | autostart [0|1] | ren 0|1 | compat [0|1] | trace 0|1 | console 0|1 | "
              "usbtmc [0|1|2] | capture start|stop|status|dump | identify [s] | echo text | bootsel | crash");
        reply("++t lines | selftest | raw [dev_listen|dev_talk|ctrl_listen|ctrl_talk | set 0xMASK | "
              "get [up|down] | pe 0|1 | off]");
    }
}

static void do_command(char *text)
{
    /* split "word args" (the leading ++ already gone; NUL at its end) at spaces */
    argc = 0;
    for (char *p = text; *p && argc < (int)(sizeof argv / sizeof argv[0]);) {
        while (*p == ' ' || *p == '\t')
            p++;
        if (!*p)
            break;
        argv[argc++] = p;
        while (*p && *p != ' ' && *p != '\t')
            p++;
        if (*p)
            *p++ = 0;
    }
    if (!argc)
        return;
    for (char *p = argv[0]; *p; p++)
        *p = (char)tolower((unsigned char)*p);
    const char *c = argv[0];
    int v, pad, sad;
    prologix_config *cfg = &prologix_cfg;

    if (!strcmp(c, "addr")) {
        if (argc == 1)
            cfg->sad >= 0 ? reply("%d %d", cfg->pad, cfg->sad + 96) : reply("%d", cfg->pad);
        else if (pad_sad(1, &pad, &sad)) {
            cfg->pad = (uint8_t)pad;
            cfg->sad = (int8_t)sad;
            changed();
        }
    } else if (!strcmp(c, "auto")) {
        if (flag_arg(&cfg->autoread)) {
            changed();
            auto_addresses(cfg->autoread);
        }
    } else if (!strcmp(c, "eoi")) {
        if (flag_arg(&cfg->eoi))
            changed();
    } else if (!strcmp(c, "eos")) {
        if (argc == 1)
            reply("%d", cfg->eos);
        else if (number(argv[1], 0, 3, &v)) {
            cfg->eos = (uint8_t)v;
            changed();
        }
    } else if (!strcmp(c, "eot_enable")) {
        if (flag_arg(&cfg->eot_enable))
            changed();
    } else if (!strcmp(c, "eot_char")) {
        if (argc == 1)
            reply("%d", cfg->eot_char);
        else if (number(argv[1], 0, 255, &v)) {
            cfg->eot_char = (uint8_t)v;
            changed();
        }
    } else if (!strcmp(c, "read_tmo_ms")) {
        if (argc == 1)
            reply("%d", cfg->read_tmo_ms);
        else if (number(argv[1], 1, 3000, &v)) {
            cfg->read_tmo_ms = (uint16_t)v;
            changed();
        }
    } else if (!strcmp(c, "read")) {
        if (argc == 1)
            read_until(false, -1, false);
        else if (!strcmp(argv[1], "eoi"))
            read_until(true, -1, false);
        else if (number(argv[1], 0, 255, &v))
            read_until(false, v, false);
    } else if (!strcmp(c, "spoll")) {
        if (!cap)
            srq_asked_us = hal_us();
        if (!pad_sad(1, &pad, &sad)) {
            pad = cfg->pad;
            sad = cfg->sad;
        }
        uint8_t status = 0;
        gpib_timeout_us = (uint32_t)cfg->read_tmo_ms * 1000u;
        gpib_status s = gpib_serial_poll(pad, sad, &status);
        if (s == GPIB_OK)
            reply("%d", status);
        else
            note("spoll", s);
    } else if (!strcmp(c, "srq")) {
        if (!cap)
            srq_asked_us = hal_us();
        reply("%d", gpib_srq() ? 1 : 0);
    } else if (!strcmp(c, "clr")) {
        addressed_command(GPIB_SDC);
    } else if (!strcmp(c, "loc")) {
        addressed_command(GPIB_GTL);
    } else if (!strcmp(c, "llo")) {
        addressed_command(GPIB_LLO);
    } else if (!strcmp(c, "trg")) {
        uint8_t cmd[2 + 2 * 15];
        size_t k = 0;
        cmd[k++] = GPIB_UNL;
        int i = 1, used;
        while ((used = pad_sad(i, &pad, &sad)) && k < sizeof cmd - 3) {
            cmd[k++] = (uint8_t)(GPIB_LAD | pad);
            if (sad >= 0)
                cmd[k++] = (uint8_t)(GPIB_SAD | sad);
            i += used;
        }
        if (k == 1) {
            cmd[k++] = (uint8_t)(GPIB_LAD | cfg->pad);
            if (cfg->sad >= 0)
                cmd[k++] = (uint8_t)(GPIB_SAD | cfg->sad);
        }
        cmd[k++] = GPIB_GET;
        gpib_timeout_us = WRITE_TIMEOUT_US;
        gpib_status s = gpib_command(cmd, k);
        if (s != GPIB_OK)
            note("trg", s);
        gpib_idle();
    } else if (!strcmp(c, "ifc")) {
        gpib_ifc();
    } else if (!strcmp(c, "mode")) {
        if (argc == 1)
            reply("1");
        else if (number(argv[1], 0, 1, &v) && v == 0 && io->log)
            io->log("{\"event\":\"mode\",\"error\":\"device mode is not supported; staying a controller\"}");
    } else if (!strcmp(c, "savecfg")) {
        if (flag_arg(&savecfg) && savecfg)
            changed();
    } else if (!strcmp(c, "rst")) {
        out_flush();
        io->reboot(false);
    } else if (!strcmp(c, "ver")) {
        if (cfg->compat_ver)
            reply("Prologix GPIB-USB Controller version 6.107");
        else
            /* "compatible with version 6.107": programs that read a Prologix's version from this
             * line (KE5FX's GPIB Toolkit takes "ersion %d.%d") find the command set they need
             * (++auto and ++read need 3.12c or later); our own version ends the line, and
             * "GPiBridge" starts it (tools/, bringup/ and lab-instrument-control look there).
             * Until 0.6.0: "GPiBridge GPIB-USB controller version 0.5.0", which KE5FX took for
             * a Prologix too old to read with (Wine, 2026-11-21). */
            reply("%s GPIB-USB controller, compatible with version 6.107, firmware %s",
                  hal_board_known() && hal_lite() ? "GPiBridge Lite" : "GPiBridge", GPIBRIDGE_VERSION);
    } else if (!strcmp(c, "help")) {
        reply("++addr [pad [sad]] | ++auto [0|1] | ++clr | ++eoi [0|1] | ++eos [0-3] | ++eot_enable [0|1] | "
              "++eot_char [n] | ++ifc | ++llo | ++loc | ++mode | ++read [eoi|n] | ++read_tmo_ms [ms]");
        reply("++rst | ++savecfg [0|1] | ++spoll [pad [sad]] | ++srq | ++trg [pad ...] | ++ver | ++help | ++t help");
    } else if (!strcmp(c, "t")) {
        tether_command();
    } else if (!strcmp(c, "lon") || !strcmp(c, "status")) {
        if (io->log)
            io->log("{\"event\":\"command\",\"error\":\"device-mode command: not supported\"}");
    } else {
        reply("Unrecognized command");
    }
}

/* ---------------------------------------------------------------------------- */
static void end_of_line(void)
{
    if (stream_failed) {
        /* reported when it happened; the rest of the line was dropped */
    } else if (overflow) {
        if (io->log)
            io->log("{\"event\":\"input\",\"error\":\"command too long: dropped\"}");
    } else if (command) {
        line[len] = 0;
        do_command((char *)line);
    } else if (len) {
        send_line();
    }
    len = 0;
    esc = overflow = command = streaming = stream_failed = false;
    leading_plus = 0;
}

static void keep(uint8_t c)
{
    if (stream_failed)
        return;
    if (len == LINE_MAX) {
        if (command) {
            overflow = true;
            return;
        }
        stream_flush();
        if (stream_failed)
            return;
    }
    line[len++] = c;
}

size_t prologix_inband(const char *text, size_t n, uint8_t *out, size_t max, uint8_t *pad, int8_t *sad)
{
    char own[256];                       /* do_command() cuts its text up */
    while (n && (text[n - 1] == '\r' || text[n - 1] == '\n' || text[n - 1] == ' '))
        n--;
    if (n < 2 || text[0] != '+' || text[1] != '+' || n - 2 >= sizeof own)
        return 0;
    memcpy(own, text + 2, n - 2);
    own[n - 2] = 0;
    cap = out;
    cap_n = 0;
    cap_max = max;
    if (pad && sad) {
        serial_pad = prologix_cfg.pad;
        serial_sad = prologix_cfg.sad;
        prologix_cfg.pad = *pad;
        prologix_cfg.sad = *sad;
        swapped = true;
    }
    do_command(own);
    if (swapped) {
        *pad = prologix_cfg.pad;
        *sad = prologix_cfg.sad;
        prologix_cfg.pad = serial_pad;
        prologix_cfg.sad = serial_sad;
        swapped = false;
    }
    cap = NULL;
    return cap_n;
}

bool prologix_streaming(void) { return streaming && !stream_failed; }

void prologix_abandon(void)
{
    if (!prologix_streaming())
        return;
    gpib_idle();
    stream_failed = true;                /* the rest of the line is dropped as it comes */
    if (io->log)
        io->log("{\"event\":\"write\",\"error\":\"a line too long for the buffer stopped arriving: given up\"}");
}

void prologix_input(const uint8_t *data, size_t n)
{
    for (size_t i = 0; i < n; i++) {
        uint8_t c = data[i];
        if (esc) {                       /* the escaped byte, whatever it is */
            esc = false;
            keep(c);
            continue;
        }
        if (c == ESC) {
            esc = true;
        } else if (c == '\r' || c == '\n') {
            rest = data + i + 1;         /* what follows, for a read to look at */
            rest_n = n - i - 1;
            end_of_line();
            rest_n = 0;
        } else if (c == '+') {
            if (command) {
                keep(c);
            } else if (len == 0 && ++leading_plus == 2) {
                command = true;          /* an unescaped "++" starts the line */
            }
            /* any other unescaped '+' is dropped, as the manual says */
        } else {
            keep(c);
        }
    }
}
