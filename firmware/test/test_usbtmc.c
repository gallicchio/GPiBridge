/* test_usbtmc.c: the USBTMC front end (usbtmc.c) and the bus engine against the simulated
 * instrument (sim_bus.c), on the host.  `make` here runs it.
 *
 * This file plays the USB host: it cuts messages into Bulk-OUT packets with their USBTMC
 * headers, asks for answers, takes the Bulk-IN transfers apart, and sends the class
 * requests, as a VISA or Linux's usbtmc driver does.  Each test checks what comes back and
 * what the instrument saw.
 *
 * Then every test runs again with a mistake built into usbtmc.c on purpose (tmc_fault):
 * each must be caught, or the tests are not looking.
 *
 * What is not here: USB itself (usbtmc_usb.c and TinyUSB), which only a board can run.
 */
#include "../src/gpib.h"
#include "../src/prologix.h"
#include "../src/usbtmc.h"
#include "../src/version.h"
#include "sim_bus.h"
#include <stdio.h>
#include <string.h>

/* ---- what prologix.c needs (its serial port goes nowhere here) ---------------- */
static char logged[8192];
static int reboots;
static void p_write(const uint8_t *d, size_t n) { (void)d; (void)n; }
static void p_flush(void) {}
static prologix_config saved_cfg;
static int saves;
static void p_save(const prologix_config *c)
{
    saved_cfg = *c;
    saves++;
}
static void p_reboot(bool bootsel) { (void)bootsel; reboots++; }
static void lg(const char *j)
{
    strncat(logged, j, sizeof logged - strlen(logged) - 2);
    strcat(logged, "\n");
}
static const prologix_io pio = {.write = p_write, .flush = p_flush, .save = p_save, .reboot = p_reboot, .log = lg};

/* ---- the USB side, pretended ------------------------------------------------ */
static uint8_t in_buf[12 + TMC_DATA_MAX];
static size_t in_len;
static bool in_queued, out_halted, notify_stuck;
static int out_waiting = -1;            /* a Bulk-OUT header packet come, not yet taken: its tag */
static int halts, identified;
static uint8_t notes[32][2];
static int n_notes;

static void u_in_send(const uint8_t *d, size_t n)
{
    memcpy(in_buf, d, n < sizeof in_buf ? n : sizeof in_buf);
    in_len = n;
    in_queued = true;
}
static bool u_in_busy(void) { return in_queued; }
static void u_out_halt(void)
{
    out_halted = true;
    halts++;
}
static bool u_notify(uint8_t a, uint8_t b)
{
    if (notify_stuck || n_notes == 32)
        return false;
    notes[n_notes][0] = a;
    notes[n_notes++][1] = b;
    return true;
}
static void u_identify(int s) { identified = s; }
static int u_out_waiting_tag(void) { return out_waiting; }
static uint64_t u_us(void) { return hal_us(); }
static const tmc_io uio = {.in_send = u_in_send, .in_busy = u_in_busy, .out_halt = u_out_halt, .notify = u_notify,
                           .identify = u_identify, .log = lg, .out_waiting_tag = u_out_waiting_tag, .us = u_us};

/* ---- checks ------------------------------------------------------------------- */
static int failures, checks;
static bool quiet;                      /* a run with a fault built in: failures are the point */
#define CHECK(cond, ...)                                     \
    do {                                                     \
        checks++;                                            \
        if (!(cond)) {                                       \
            failures++;                                      \
            if (!quiet) {                                    \
                printf("FAIL %s:%d: ", __FILE__, __LINE__);  \
                printf(__VA_ARGS__);                         \
                printf("\n   log: %s\n", logged);            \
            }                                                \
        }                                                    \
    } while (0)

/* ---- the host ----------------------------------------------------------------- */
static uint8_t tag;
static uint8_t next_tag(void)
{
    tag = (uint8_t)(tag % 255 + 1);
    return tag;
}

static void put_header(uint8_t *h, uint8_t id, uint8_t t, uint32_t size, uint8_t attr, uint8_t termchar)
{
    memset(h, 0, 12);
    h[0] = id;
    h[1] = t;
    h[2] = (uint8_t)~t;
    h[4] = (uint8_t)size;
    h[5] = (uint8_t)(size >> 8);
    h[6] = (uint8_t)(size >> 16);
    h[8] = attr;
    h[9] = termchar;
}

/* the packets of one transfer, the main loop turning between them; `packets` > 0 stops
 * after that many (a host that stops half-way) */
static uint8_t out_tag;
static void send_transfer(const uint8_t *t, size_t total, int packets)
{
    for (size_t off = 0; off < total && packets-- != 0; off += TMC_PACKET) {
        if (!out_halted)
            tmc_out_packet(t + off, total - off < TMC_PACKET ? total - off : TMC_PACKET);
        tmc_task();
    }
}

/* DEV_DEP_MSG_OUT: n bytes, the message's end (EOM) or not */
static void host_write_part(const void *d, size_t n, bool eom, int packets)
{
    static uint8_t t[12 + 40000 + 4];
    put_header(t, 1, out_tag = next_tag(), (uint32_t)n, eom, 0);
    memcpy(t + 12, d, n);
    size_t total = 12 + n;
    while (total & 3)
        t[total++] = 0;                 /* alignment */
    send_transfer(t, total, packets);
}
static void host_write(const char *s) { host_write_part(s, strlen(s), true, -1); }

/* REQUEST_DEV_DEP_MSG_IN: up to `size` bytes; termchar < 0: none */
static uint8_t host_request(uint32_t size, int termchar)
{
    uint8_t h[12];
    put_header(h, 2, next_tag(), size, termchar >= 0 ? 2 : 0, termchar >= 0 ? (uint8_t)termchar : 0);
    send_transfer(h, 12, -1);
    return tag;
}

/* the Bulk-IN transfer that answers it, if it comes within `turns` of the main loop */
typedef struct {
    bool came, eom, term;
    size_t n;
    const uint8_t *data;
} answer_t;
static answer_t host_take(uint8_t t, long turns)
{
    answer_t a = {0};
    for (long i = 0; !in_queued && i < turns; i++)
        tmc_task();
    if (!in_queued)
        return a;
    in_queued = false;
    uint32_t size = (uint32_t)in_buf[4] | (uint32_t)in_buf[5] << 8 | (uint32_t)in_buf[6] << 16;
    CHECK(in_len >= 12 && in_buf[0] == 2 && in_buf[3] == 0, "a DEV_DEP_MSG_IN header: MsgID %d", in_buf[0]);
    CHECK(in_buf[1] == t && in_buf[2] == (uint8_t)~t, "its bTag %d (and inverse %d), for request %d", in_buf[1], in_buf[2],
          t);
    CHECK(in_len == 12 + size, "TransferSize %u for %zu bytes sent", (unsigned)size, in_len);
    a.came = true;
    a.eom = in_buf[8] & 1;
    a.term = in_buf[8] & 2;
    a.n = in_len >= 12 ? in_len - 12 : 0;
    a.data = in_buf + 12;
    return a;
}

/* a whole message read as a VISA does: transfer after transfer until EOM */
static char got[8192];
static size_t host_read(uint32_t chunk, long turns)
{
    size_t n = 0;
    got[0] = 0;
    for (int i = 0; i < 64; i++) {
        answer_t a = host_take(host_request(chunk, -1), turns);
        if (!a.came)
            break;
        if (n + a.n < sizeof got) {
            memcpy(got + n, a.data, a.n);
            n += a.n;
            got[n] = 0;
        }
        if (a.eom)
            return n;
    }
    return (size_t)-1;                  /* it never ended */
}
static const char *host_query(const char *q)
{
    host_write(q);
    host_read(1024, 100);
    return got;
}

static uint8_t resp[24];
static int control(uint8_t type, uint8_t request, uint16_t wValue)
{
    memset(resp, 0xee, sizeof resp);
    return tmc_control(type, request, wValue, 0, 24, resp);
}

static void fresh(void)
{
    sim_reset();
    prologix_init(&pio, NULL);
    prologix_cfg.pad = SIM_ADDR;
    gpib_start(false);
    tmc_init(&uio);
    in_queued = out_halted = notify_stuck = false;
    out_waiting = -1;
    in_len = 0;
    halts = n_notes = reboots = saves = 0;
    identified = -1;
    logged[0] = 0;
    tag = 0;
}

#define IDN "HEWLETT-PACKARD,33120A,0,7.0-5.0-1.0\n"

/* INITIATE_CLEAR as a host does it: ask, wait until done, clear Bulk-OUT's halt */
static bool host_clear(void)
{
    bool ok = control(0xa1, 5, 0) == 1 && resp[0] == 0x01 && out_halted;
    for (int i = 0; i < 10; i++) {
        tmc_task();
        if (control(0xa1, 6, 0) == 2 && resp[0] == 0x01)
            break;
    }
    ok = ok && resp[0] == 0x01;
    out_halted = false;
    tmc_out_cleared();
    return ok;
}

/* (for the idle hook: the host gives a read up while the engine waits on the bus) */
static uint8_t abort_tag;
static int aborted = -1;
static void abort_in_now(void)
{
    if (aborted < 0)
        aborted = tmc_control(0xa2, 3, abort_tag, 0, 2, resp) == 2 ? resp[0] : 0;
}

static void tests(void)
{
    answer_t a;
    uint8_t t;

    /* ---- a query, and a command ---- */
    fresh();
    host_write("*IDN?\n");
    CHECK(sim_bytes_in == 6 && sim_last_eoi, "the instrument took 6 bytes, the last with EOI (%lu, EOI %d)", sim_bytes_in,
          sim_last_eoi);
    CHECK(!tmc_holds_bus(), "the bus is let go after a whole message");
    a = host_take(t = host_request(1024, -1), 100);
    CHECK(a.came && a.eom && !a.term && a.n == strlen(IDN) && !memcmp(a.data, IDN, a.n), "*IDN? answered, EOM set (%zu)",
          a.n);
    host_write("VOLT 2.5");             /* no line end: EOI alone ends it */
    CHECK(!strcmp(sim_last_message, "VOLT 2.5") && sim_last_eoi, "a command without a line end: \"%s\"", sim_last_message);
    CHECK(!strcmp(host_query("VOLT?\n"), "+1.00000E+00\n"), "a second query: \"%s\"", got);
    CHECK(logged[0] == 0, "nothing logged");

    /* ---- a message longer than a packet, and its answer in pieces ---- */
    fresh();
    char longmsg[201];
    for (int i = 0; i < 200; i++)
        longmsg[i] = (char)('A' + i % 26);
    longmsg[200] = 0;
    unsigned long sum = 0;
    for (int i = 0; i < 200; i++)
        sum += (unsigned char)longmsg[i];
    host_write(longmsg);                /* 212 bytes: four packets */
    CHECK(sim_bytes_in == 200 && sim_sum_in == sum && !strcmp(sim_last_message, longmsg), "200 bytes over four packets");
    host_write("ECHO?\n");
    a = host_take(t = host_request(52, -1), 100);   /* 12 + 52: exactly one packet */
    CHECK(a.came && a.n == 52 && !a.eom && !memcmp(a.data, longmsg, 52), "the first 52 bytes, EOM not set (%zu, %d)", a.n,
          a.eom);
    CHECK(tmc_holds_bus(), "the bus is held between the pieces of an answer");
    a = host_take(t = host_request(1024, -1), 100);
    CHECK(a.came && a.n == 149 && a.eom && !memcmp(a.data, longmsg + 52, 148) && a.data[148] == '\n',
          "the other 149, EOM set (%zu, %d)", a.n, a.eom);
    CHECK(!tmc_holds_bus(), "and let go at its end");
    host_write("ECHO?\n");
    CHECK(host_read(7, 100) == 201 && !memcmp(got, longmsg, 200), "the same in transfers of 7 bytes");

    /* ---- a message in two transfers: EOI only at its end ---- */
    fresh();
    host_write_part("VOLT ", 5, false, -1);
    CHECK(tmc_holds_bus() && sim_last_message[0] == 0, "half a message: the instrument addressed, nothing ended");
    host_write_part("3.5", 3, true, -1);
    CHECK(!strcmp(sim_last_message, "VOLT 3.5") && sim_last_eoi && !tmc_holds_bus(), "two transfers, one message: \"%s\"",
          sim_last_message);

    /* ---- a binary block of every byte value: nothing is escaped, nothing dropped ---- */
    fresh();
    {
        static uint8_t block[40 + 2000];
        size_t k = (size_t)sprintf((char *)block, "DATA:DAC VOLATILE, #42000");
        long total = 0;
        for (int i = 0; i < 1000; i++) {
            int v = i < 256 ? i - 128 : (i * 37) % 4095 - 2047;      /* low bytes 0x00 to 0xff, "++" among them */
            if (i == 300)
                v = 0x2b2b;             /* "++" in the middle of a message is data */
            block[k++] = (uint8_t)v;
            block[k++] = (uint8_t)(v >> 8);
            total += (int16_t)v;
        }
        host_write("FORM:BORD SWAP\n");
        unsigned long before = sim_bytes_in;
        host_write_part(block, k, true, -1);
        CHECK(sim_bytes_in - before == k, "the block's %zu bytes all arrived (%lu)", k, sim_bytes_in - before);
        CHECK(!strcmp(host_query("DATA:ATTR:POIN? VOLATILE\n"), "+1000\n"), "1000 points: %s", got);
        char want[32];
        snprintf(want, sizeof want, "%+.6E\n", (double)total / 1000 / 2047.0);
        CHECK(!strcmp(host_query("DATA:ATTR:AVER? VOLATILE\n"), want), "their average %s (sent %s)", got, want);
        host_query("SYST:ERR?\n");
        CHECK(!strncmp(got, "+0,", 3), "no error after it: %s", got);
    }

    /* ---- TermChar ---- */
    fresh();
    host_write("AB\rCD");               /* the instrument keeps what it does not know, for ECHO? */
    host_write("ECHO?\n");
    a = host_take(t = host_request(1024, '\r'), 100);
    CHECK(a.came && a.n == 3 && !memcmp(a.data, "AB\r", 3) && a.term && a.eom,
          "a read ends at the host's TermChar, which ends the message as GPIB's EOS byte does (%zu)", a.n);
    CHECK(!tmc_holds_bus(), "and the talker is let go");
    a = host_take(t = host_request(1024, '\r'), 100);
    CHECK(a.came && a.n == 3 && !memcmp(a.data, "CD\n", 3) && a.eom && !a.term,
          "and the next read takes the rest from the instrument, to EOI (%zu)", a.n);
    host_write("*IDN?\n");
    a = host_take(t = host_request(1024, '\n'), 100);
    CHECK(a.came && a.eom && a.term && a.n == strlen(IDN), "TermChar and EOI on one byte: both said");

    /* ---- an instrument that sends no EOI (an HP 5370B) ---- */
    fresh();
    sim_no_eoi = true;
    host_write("*IDN?\n");
    a = host_take(t = host_request(1024, -1), 100);
    CHECK(a.came && a.eom && a.n == strlen(IDN) && !memcmp(a.data, IDN, a.n),
          "no EOI: the answer still comes, ended by ++read_tmo_ms (%zu)", a.n);
    CHECK(!tmc_holds_bus(), "and the bus is let go");
    host_write("*IDN?\n");
    uint64_t t0 = hal_us();
    a = host_take(t = host_request(1024, '\n'), 100);
    CHECK(a.came && a.term && a.eom && a.n == strlen(IDN) && hal_us() - t0 < 100000,
          "with TermChar it ends at the line feed, at once, EOM set (a host that waits for EOM stops there too)");

    /* ---- an instrument that takes its time: the request stays open ---- */
    fresh();
    sim_answer_us = 3000000;            /* longer than ++read_tmo_ms: this is not a timeout */
    host_write("*IDN?\n");
    t = host_request(1024, -1);
    a = host_take(t, 1000);
    CHECK(!a.came, "no answer yet: nothing sent back");
    CHECK(!tmc_holds_bus(), "waiting for a first byte does not hold the bus");
    uint32_t timeouts = gpib_count.timeouts;
    a = host_take(t, 4000000);
    CHECK(a.came && a.eom && a.n == strlen(IDN) && !memcmp(a.data, IDN, a.n), "and when it comes, it is whole");
    CHECK(gpib_count.timeouts == timeouts && logged[0] == 0, "the wait counted no timeout and logged nothing");

    /* ---- the serial port takes the bus while a read waits (tmc_yield) ---- */
    fresh();
    sim_answer_us = 2000;
    host_write("*IDN?\n");
    t = host_request(1024, -1);
    a = host_take(t, 10);
    tmc_yield();
    uint8_t stb = 0;
    CHECK(gpib_serial_poll(SIM_ADDR, -1, &stb) == GPIB_OK, "somebody else's poll meanwhile");
    a = host_take(t, 100000);
    CHECK(a.came && a.eom && a.n == strlen(IDN), "the wait takes the talker up again");

    /* ---- nobody at the address: the write is lost, the read waits, the host aborts ---- */
    fresh();
    host_write("++addr 9");
    host_write("*IDN?\n");
    CHECK(strstr(logged, "no listener"), "a write to nobody is logged");
    t = host_request(1024, -1);
    a = host_take(t, 2000);
    CHECK(!a.came, "a read from nobody waits");
    CHECK(control(0xa2, 3, (uint16_t)(t + 1)) == 2 && resp[0] == 0x81, "INITIATE_ABORT_BULK_IN with another tag: not in progress");
    CHECK(control(0xa2, 3, t) == 2 && resp[0] == 0x01 && resp[1] == t, "INITIATE_ABORT_BULK_IN: success");
    CHECK(control(0xa2, 4, 0) == 8 && resp[0] == 0x02, "CHECK_ABORT_BULK_IN_STATUS: pending until the main loop has let go");
    tmc_task();
    CHECK(control(0xa2, 4, 0) == 8 && resp[0] == 0x01 && resp[1] == 0, "then success, nothing queued");
    a = host_take(t, 2000);
    CHECK(!a.came, "the aborted read sends nothing");
    CHECK(control(0xa2, 3, t) == 2 && resp[0] == 0x80, "aborting with nothing under way: failed");
    host_write("++addr 10");
    CHECK(!strcmp(host_query("*IDN?\n"), IDN), "and the next query works");

    /* ---- a new message while a read waits: the read is given up ---- */
    fresh();
    t = host_request(1024, -1);         /* nothing was asked: nothing will come */
    a = host_take(t, 200);
    CHECK(!a.came, "a read with no query waits");
    CHECK(!strcmp(host_query("*IDN?\n"), IDN), "a new message ends that wait, and its own answer comes");

    /* ---- the host gives a read up while its bytes are coming ---- */
    fresh();
    sim_endless = true;                 /* an HP 5316B addressed to talk: it never stops */
    t = host_request(100000, -1);
    a = host_take(t, 10);
    CHECK(a.came && a.n == TMC_DATA_MAX && !a.eom && tmc_holds_bus(), "an endless talker: a full transfer, no EOM (%zu)",
          a.n);
    tmc_break();
    CHECK(!tmc_holds_bus(), "tmc_break lets go of it");
    sim_endless = false;
    CHECK(!strcmp(host_query("*IDN?\n"), IDN), "and the next query works");
    host_write("*IDN?\n");
    sim_no_eoi = true;                  /* so the read ends in a wait on the bus, in which the abort arrives */
    aborted = -1;
    abort_tag = (uint8_t)(tag + 1);     /* the tag the request below will carry */
    sim_on_idle = abort_in_now;
    t = host_request(1024, -1);
    a = host_take(t, 100);
    sim_on_idle = NULL;
    CHECK(aborted == 0x01 && !a.came, "an abort in the middle of a read: nothing goes back (status %d)", aborted);
    sim_no_eoi = false;
    CHECK(!strcmp(host_query("*IDN?\n"), IDN), "and the next query works");

    /* ---- the status byte: answered at once, 0 in the control answer and the byte on the
     * interrupt endpoint (USB488 4.3.1); the poll is the main loop's, never a bus transfer
     * inside the USB stack (reviewer S5, 2026-11-21: it was, for up to several ++read_tmo_ms) ---- */
    fresh();
    sim_status = 0x10;
    uint32_t cmds = gpib_count.commands;
    CHECK(control(0xa1, 128, 5) == 3 && resp[0] == 0x01 && resp[1] == 5 && resp[2] == 0,
          "READ_STATUS_BYTE: success at once, 0 in the control answer (%02x %02x %02x)", resp[0], resp[1], resp[2]);
    CHECK(gpib_count.commands == cmds && n_notes == 0, "and nothing on the bus inside the USB stack");
    CHECK(control(0xa1, 128, 6) == 3 && resp[0] == 0x20, "a second before the first's byte has gone: interrupt-IN busy");
    tmc_task();
    CHECK(n_notes == 1 && notes[0][0] == 0x85 && notes[0][1] == 0x10, "the main loop polls: 85 10 on the interrupt endpoint");
    notify_stuck = true;
    CHECK(control(0xa1, 128, 6) == 3 && resp[0] == 0x01, "the next, while the interrupt endpoint is busy: taken");
    tmc_task();
    CHECK(n_notes == 1, "its byte waits for the endpoint");
    CHECK(control(0xa1, 128, 7) == 3 && resp[0] == 0x20, "and another meanwhile: interrupt-IN busy");
    notify_stuck = false;
    tmc_task();
    CHECK(n_notes == 2 && notes[1][0] == 0x86 && notes[1][1] == 0x10, "then it goes (%d)", n_notes);
    host_write_part("VOLT ", 5, false, -1);
    sim_status = 0x33;
    CHECK(control(0xa1, 128, 8) == 3 && resp[0] == 0x01 && n_notes == 3 && notes[2][0] == 0x88 && notes[2][1] == 0x10,
          "in the middle of a message no poll goes out: the last byte read, at once (%02x)", notes[2][1]);
    host_write_part("1.5", 3, true, -1);
    CHECK(!strcmp(sim_last_message, "VOLT 1.5"), "and the message is whole: \"%s\"", sim_last_message);
    CHECK(control(0xa1, 128, 9) == 3 && resp[0] == 0x01 && n_notes == 3, "then a fresh poll, for the main loop");
    tmc_task();
    CHECK(n_notes == 4 && notes[3][0] == 0x89 && notes[3][1] == 0x33, "its byte (%02x)", notes[3][1]);

    /* ---- a service request ---- */
    fresh();
    sim_status = 0x50;
    sim_srq = true;
    tmc_task();
    CHECK(sim_srq && n_notes == 0, "SRQ before the host has used the interface: left alone, for the serial port's ++spoll");
    control(0xa1, 7, 0);                /* GET_CAPABILITIES, as Linux's usbtmc driver asks at every plug-in */
    control(0xa1, 5, 0);                /* and a clear */
    for (int i = 0; i < 10; i++)
        tmc_task();
    out_halted = false;
    tmc_out_cleared();
    CHECK(sim_srq && n_notes == 0, "nor after a driver has only asked our capabilities (reviewer S2)");
    prologix_input((const uint8_t *)"++srq\n", 6);   /* the serial port is looking after SRQ itself */
    host_write("VOLT 1.0\n");           /* and a program uses the instrument through us */
    for (int i = 0; i < 10; i++)
        tmc_task();
    CHECK(sim_srq && n_notes == 0, "nor while the serial port has used ++srq in the last 10 s");
    hal_delay_us(10100000);
    sim_status = 0x50;
    host_write("VOLT 1.0\n");           /* (the main loop turns: the poll goes out) */
    CHECK(!sim_srq && n_notes == 1 && notes[0][0] == 0x81 && notes[0][1] == 0x50, "SRQ: polled, and 81 50 on the interrupt endpoint (%d)",
          n_notes);
    CHECK(control(0xa1, 128, 3) == 3 && resp[0] == 0x01 && n_notes == 2 && notes[1][0] == 0x83 && notes[1][1] == 0x50,
          "READ_STATUS_BYTE then gives that byte, RQS set (%02x)", notes[1][1]);
    control(0xa1, 128, 4);
    tmc_task();
    CHECK(n_notes == 3 && notes[2][0] == 0x84 && notes[2][1] == 0x10, "and after it a fresh one, RQS gone (%02x)", notes[2][1]);
    sim_status = 0x10;
    sim_srq = true;                     /* SRQ on the line, not from our instrument */
    int polls = 0;
    for (int i = 0; i < 1000; i++) {
        tmc_task();
        polls += !sim_srq;
        sim_srq = true;
    }
    CHECK(polls <= 2 && n_notes == 3, "an SRQ that is not ours: polled now and then, not reported (%d polls, %d notes)", polls,
          n_notes);
    sim_srq = false;

    /* ---- a second request before anyone has read the first one's byte (0.6.1 and before:
     * the held byte stopped every later poll; A1 on an HP 5316B, 2026-11-21) ---- */
    fresh();
    host_write("VOLT 1.0\n");           /* a program uses the instrument through us */
    sim_status = 0x50;
    sim_srq = true;
    for (int i = 0; i < 10; i++)
        tmc_task();
    CHECK(!sim_srq && n_notes == 1 && notes[0][0] == 0x81 && notes[0][1] == 0x50, "an SRQ: 81 50 (%d)", n_notes);
    hal_delay_us(30000);                /* nobody asks READ_STATUS_BYTE; the instrument asks again */
    sim_status = 0x41;
    sim_srq = true;
    for (int i = 0; i < 10; i++)
        tmc_task();
    CHECK(!sim_srq && n_notes == 2 && notes[1][0] == 0x81 && notes[1][1] == 0x41,
          "a second SRQ before the first one's byte was read: polled and reported too (%d notes)", n_notes);
    CHECK(control(0xa1, 128, 5) == 3 && resp[0] == 0x01 && n_notes == 3 && notes[2][0] == 0x85 && notes[2][1] == 0x41,
          "READ_STATUS_BYTE gives the newer byte (%02x)", notes[2][1]);
    hal_delay_us(30000);
    sim_status = 0x50;
    sim_srq = true;
    for (int i = 0; i < 10; i++)
        tmc_task();
    CHECK(n_notes == 4 && notes[3][0] == 0x81, "a third SRQ: reported (%d)", n_notes);
    host_write("VOLT 1.0\n");           /* the program talks to the instrument instead of asking the byte */
    sim_status = 0x10;
    control(0xa1, 128, 6);
    tmc_task();
    CHECK(n_notes == 5 && notes[4][0] == 0x86 && notes[4][1] == 0x10,
          "a byte held for READ_STATUS_BYTE is dropped once the program sends the instrument a message: polled afresh (%02x)",
          notes[4][1]);
    sim_srq = false;

    /* ---- trigger, clear, remote and local ---- */
    fresh();
    {
        uint8_t h[12];
        put_header(h, 128, next_tag(), 0, 0, 0);
        send_transfer(h, 12, -1);
        CHECK(sim_get_count == 1, "TRIGGER: Group Execute Trigger");
        CHECK(!strcmp(host_query("*IDN?\n"), IDN), "and Bulk-OUT goes on after it");
    }
    host_write("*IDN?\n");              /* an answer left unread */
    CHECK(control(0xa1, 5, 0) == 1 && resp[0] == 0x01 && out_halted, "INITIATE_CLEAR: success, Bulk-OUT halted");
    CHECK(control(0xa1, 6, 0) == 2 && resp[0] == 0x02, "CHECK_CLEAR_STATUS: pending until the main loop has done it");
    tmc_task();
    CHECK(sim_sdc_count == 1 && control(0xa1, 6, 0) == 2 && resp[0] == 0x01 && resp[1] == 0, "Selected Device Clear went out; then success");
    out_halted = false;
    tmc_out_cleared();
    CHECK(!strcmp(host_query("VOLT?\n"), "+1.00000E+00\n"), "after the clear, the next answer is the next query's: %s", got);
    CHECK(sim_ren(), "REN asserted from the start");
    CHECK(control(0xa1, 160, 0) == 1 && resp[0] == 0x01, "REN_CONTROL 0");
    tmc_task();
    CHECK(!sim_ren(), "REN released");
    control(0xa1, 160, 1);
    tmc_task();
    CHECK(sim_ren(), "REN_CONTROL 1: asserted again");
    control(0xa1, 161, 0);
    control(0xa1, 162, 0);
    tmc_task();
    CHECK(sim_gtl_count == 1 && sim_llo_count == 1, "GO_TO_LOCAL and LOCAL_LOCKOUT: GTL %d, LLO %d", sim_gtl_count, sim_llo_count);
    CHECK(control(0xa1, 64, 0) == 1 && resp[0] == 0x01 && identified == 1, "INDICATOR_PULSE flashes the LEDs");
    CHECK(control(0xa1, 7, 0) == 24 && resp[0] == 0x01 && resp[2] == 0x00 && resp[3] == 0x01 && resp[4] == 0x04 && resp[5] == 0x01
          && resp[12] == 0x00 && resp[13] == 0x01 && resp[14] == 0x07 && resp[15] == 0x07, "GET_CAPABILITIES");
    CHECK(control(0xa1, 99, 0) == -1 && control(0x21, 5, 0) == -1, "a request it does not know: stalled");

    /* ---- the bus off: nothing hangs ---- */
    fresh();
    gpib_stop();
    host_write("*IDN?\n");
    CHECK(strstr(logged, "bus power off"), "a write with the bus off is logged");
    t0 = hal_us();
    a = host_take(t = host_request(1024, -1), 10);
    CHECK(a.came && a.n == 0 && a.eom && hal_us() - t0 < 1000, "a read with the bus off: an empty message, at once");
    CHECK(control(0xa1, 128, 2) == 3 && resp[0] == 0x80 && n_notes == 0, "READ_STATUS_BYTE with the bus off: failed");
#define VER "GPiBridge GPIB-USB controller, compatible with version 6.107, firmware " GPIBRIDGE_VERSION
    CHECK(!strncmp(host_query("++ver"), VER, sizeof VER - 1),
          "and the adapter still answers for itself: %s", got);

    /* ---- lines for the adapter itself ---- */
    fresh();
    unsigned long before = sim_bytes_in;
    host_write("++addr 12\n");
    CHECK(tmc_address() == 12 && sim_bytes_in == before, "++addr sets this interface's address, nothing goes to the instrument");
    CHECK(prologix_cfg.pad == SIM_ADDR, "and not the serial port's (%d; reviewer U1)", prologix_cfg.pad);
    CHECK(!saves || saved_cfg.pad == SIM_ADDR, "nor is it saved as the serial port's (%d)", saved_cfg.pad);
    CHECK(!strcmp(host_query("++addr"), "12\r\n"), "++addr answers: %s", got);
    host_write("++addr 10");
    prologix_cfg.pad = 9;               /* a program on the serial port addresses another instrument */
    CHECK(!strcmp(host_query("*IDN?\n"), IDN), "a USBTMC query still goes to this interface's instrument: %s", got);
    prologix_cfg.pad = SIM_ADDR;
    host_write("++t status\n");
    size_t n = host_read(50, 10);       /* longer than a transfer of 50 */
    CHECK(n != (size_t)-1 && n > 100 && got[0] == '{' && strstr(got, "\"addr\":10") && !strcmp(got + n - 3, "}\r\n"),
          "++t status, whole, in pieces (%zu bytes)", n);
    host_write("++t echo 12345678901234567890123456789012345678901234567890");
    a = host_take(t = host_request(1024, -1), 10);
    CHECK(a.came && a.n == 52 && a.eom && in_len == 64, "an answer that fills a packet exactly (%zu)", in_len);
    host_write("+1.5\n");               /* one plus sign: the instrument's */
    CHECK(!strcmp(sim_last_message, "+1.5"), "a message that starts with one '+' is the instrument's: \"%s\"", sim_last_message);
    host_write("+");
    CHECK(!strcmp(sim_last_message, "+"), "and one that is a single '+'");
    host_write("++rst");
    CHECK(reboots == 1, "++rst through USBTMC reboots");
    CHECK(!strcmp(host_query("*IDN?\n"), IDN), "the instrument answers after all that");

    /* ---- headers that make no sense ---- */
    fresh();
    {
        uint8_t h[12];
        put_header(h, 1, 7, 4, 1, 0);
        h[2] = 7;                       /* not the tag's inverse */
        send_transfer(h, 12, -1);
        CHECK(out_halted && halts == 1, "a tag without its inverse: Bulk-OUT halted");
        host_write("VOLT 9\n");
        CHECK(sim_last_message[0] == 0, "and nothing is taken while halted");
        out_halted = false;
        tmc_out_cleared();
        CHECK(!strcmp(host_query("*IDN?\n"), IDN), "cleared, it goes on");
        put_header(h, 126, next_tag(), 0, 0, 0);    /* a vendor message */
        send_transfer(h, 12, -1);
        CHECK(out_halted && halts == 2, "a message ID it does not have: halted");
        out_halted = false;
        tmc_out_cleared();
    }

    /* ---- the host stops in the middle of a transfer ---- */
    fresh();
    host_write_part(longmsg, 200, true, 1);     /* its first packet only */
    CHECK(tmc_holds_bus() && sim_bytes_in == 52, "one packet of four: 52 bytes gone, the bus held");
    CHECK(control(0xa2, 1, (uint16_t)(out_tag + 1)) == 2 && resp[0] == 0x81, "INITIATE_ABORT_BULK_OUT with another tag: not in progress");
    CHECK(control(0xa2, 1, out_tag) == 2 && resp[0] == 0x01 && out_halted, "INITIATE_ABORT_BULK_OUT: success, halted");
    tmc_task();
    CHECK(!tmc_holds_bus() && control(0xa2, 2, 0) == 8 && resp[0] == 0x01 && resp[4] == 52, "the bus let go; 52 bytes counted (%d)",
          resp[4]);
    out_halted = false;
    tmc_out_cleared();
    CHECK(control(0xa2, 1, out_tag) == 2 && resp[0] == 0x80, "aborting with nothing under way: failed");
    CHECK(host_clear(), "a clear (the instrument holds half a message)");
    CHECK(!strcmp(host_query("*IDN?\n"), IDN), "and the next query works");
    host_write_part("VOLT ", 5, false, -1);     /* USB reset in the middle of a message */
    tmc_reset();
    tmc_task();
    CHECK(!tmc_holds_bus() && !tmc_used(), "a USB reset forgets everything and lets go of the bus");
    CHECK(host_clear() && !strcmp(host_query("*IDN?\n"), IDN), "and after a clear the next query works");

    /* ---- a read left waiting (its host gave up and sent no abort, as Linux's driver does on
     * a timeout), then the serial port queries: the answer is the serial port's (reviewer S3) ---- */
    fresh();
    t = host_request(1024, -1);         /* nothing asked: the read waits, the instrument addressed to talk */
    a = host_take(t, 50);
    CHECK(!a.came, "a read with nothing asked waits");
    tmc_yield();                        /* main.c, before the serial port's line */
    cmds = gpib_count.commands;
    CHECK(gpib_send_to(SIM_ADDR, -1, (const uint8_t *)"*IDN?\n", 6, true) == GPIB_OK, "the serial port's *IDN?");
    gpib_idle();
    if (gpib_count.commands != cmds)
        tmc_bus_taken();                /* main.c, after it: the serial port used the bus */
    for (int i = 0; i < 100; i++)
        tmc_task();
    CHECK(!in_queued, "nothing went to the USBTMC host that gave up");
    {
        uint8_t b[100];
        size_t got_n = 0;
        bool eoi;
        CHECK(gpib_receive_from(SIM_ADDR, -1, b, sizeof b, &got_n, true, -1, &eoi) == GPIB_OK && got_n == strlen(IDN),
              "the serial port's ++read has its own answer (%zu bytes)", got_n);
    }

    /* ---- a read waiting when the bus goes off: an empty message, at once (reviewer S4) ---- */
    fresh();
    t = host_request(1024, -1);
    a = host_take(t, 50);
    CHECK(!a.came, "a read with nothing asked waits");
    gpib_stop();                        /* ++t power 0, a suspend, the 5 V gone */
    a = host_take(t, 10);
    CHECK(a.came && a.n == 0 && a.eom, "then the bus off: an empty message (came %d)", a.came);

    /* ---- aborts, by tag ---- */
    fresh();
    host_write("*IDN?\n");
    t = host_request(1024, -1);
    for (int i = 0; i < 100 && !in_queued; i++)
        tmc_task();
    CHECK(in_queued, "an answer queued, unread");
    CHECK(control(0xa2, 3, (uint16_t)(t + 1)) == 2 && resp[0] == 0x81,
          "INITIATE_ABORT_BULK_IN with another tag while an answer waits: not in progress (%02x)", resp[0]);
    CHECK(control(0xa2, 3, t) == 2 && resp[0] == 0x01 && resp[1] == t, "with its own: success");
    in_queued = false;
    tmc_task();
    fresh();
    out_waiting = 42;                   /* a transfer's first packet has come; the main loop has not taken it */
    CHECK(control(0xa2, 1, 41) == 2 && resp[0] == 0x81, "INITIATE_ABORT_BULK_OUT with another tag: not in progress");
    CHECK(control(0xa2, 1, 42) == 2 && resp[0] == 0x01 && resp[1] == 42 && out_halted,
          "INITIATE_ABORT_BULK_OUT for a transfer whose first packet waits: success, halted (%02x)", resp[0]);
    out_waiting = -1;
    tmc_task();
    CHECK(control(0xa2, 2, 0) == 8 && resp[0] == 0x01 && resp[4] == 0, "CHECK_ABORT_BULK_OUT_STATUS: done, no byte taken");
    out_halted = false;
    tmc_out_cleared();
    CHECK(!strcmp(host_query("*IDN?\n"), IDN), "and the next query works");
}

int main(void)
{
    static const char *name[TMC_FAULT_COUNT] = {
        [TMC_FAULT_NO_EOI] = "no EOI on a message's last byte", [TMC_FAULT_TAG] = "the wrong tag on an answer",
        [TMC_FAULT_NO_EOM] = "an answer's end never said", [TMC_FAULT_SRQ_LOST] = "a service request not passed on",
    };
    tests();
    printf("usbtmc: %d checks, %d failures\n", checks, failures);
    int bad = failures;
    quiet = true;
    for (int f = 1; f < TMC_FAULT_COUNT; f++) {
        tmc_fault = f;
        checks = failures = 0;
        tests();
        printf("usbtmc with a fault built in (%s): %s by %d checks\n", name[f], failures ? "caught" : "NOT CAUGHT", failures);
        bad += !failures;
    }
    return bad ? 1 : 0;
}
