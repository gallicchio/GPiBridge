/* usbtmc.c: USBTMC and USB488 over gpib.c.  See usbtmc.h. */
#include "usbtmc.h"
#include "gpib.h"
#include "prologix.h"
#include <stdio.h>
#include <string.h>

/* USBTMC 1.0 table 2 (MsgID), table 15 (requests) and table 16 (status); USB488 1.0 table 9 */
enum { MSG_DEV_DEP_OUT = 1, MSG_REQUEST_IN = 2, MSG_DEV_DEP_IN = 2, MSG_TRIGGER = 128 };
enum {
    REQ_INITIATE_ABORT_BULK_OUT = 1, REQ_CHECK_ABORT_BULK_OUT, REQ_INITIATE_ABORT_BULK_IN, REQ_CHECK_ABORT_BULK_IN,
    REQ_INITIATE_CLEAR, REQ_CHECK_CLEAR, REQ_GET_CAPABILITIES, REQ_INDICATOR_PULSE = 64,
    REQ_READ_STATUS_BYTE = 128, REQ_REN_CONTROL = 160, REQ_GO_TO_LOCAL, REQ_LOCAL_LOCKOUT,
};
enum { ST_SUCCESS = 0x01, ST_PENDING = 0x02, ST_INTERRUPT_IN_BUSY = 0x20, ST_FAILED = 0x80, ST_NOT_IN_PROGRESS = 0x81 };
#define HEADER 12
#define RQS 0x40
/* how long a listener may hold a byte up, as in prologix.c (NI-488.2's default, T10s) */
#define WRITE_TIMEOUT_US 10000000

static const tmc_io *io;
int tmc_fault;

/* Bulk-OUT: where the host's transfer stands */
static enum { O_HEADER, O_DATA, O_HALT } ostate;
static uint32_t oleft, orxd;            /* message bytes of this transfer still to come, and taken */
static uint8_t otag;
static bool oeom;                       /* this transfer ends the message */

/* the message those transfers carry: nothing yet; one '+' held back; on its way to the
 * instrument, which is addressed; a "++" line for the adapter; or its rest thrown away */
static enum { M_NONE, M_PLUS, M_BUS, M_INBAND, M_DROP } mstate;
static char line[256];
static size_t nline;

/* Bulk-IN: the host's request for an answer, and the answer */
static bool req;
static uint8_t rtag, rtermchar, last_in_tag;
static uint32_t rsize, ntxd;
static bool rterm;
static bool listening;                  /* the instrument is addressed to talk, and we are ready for its byte */
static bool mid_answer;                 /* part of its message has gone to the host; its end has not come */
static uint8_t reply[1024];             /* what a "++" line answered */
static size_t nreply, reply_pos;
static uint8_t tx[HEADER + TMC_DATA_MAX];

/* asked for on the control endpoint (inside the USB stack), done by the main loop */
static volatile bool do_abort_out, do_abort_in, do_clear, do_forget, want_gtl, want_llo;
static volatile int want_ren = -1;

/* The instrument this interface talks to: its own address, not the serial port's (which
 * another program may change at any moment).  At the start, the saved ++addr; then what
 * "++addr" says when it comes in through this interface (reviewer U1, 2026-11-21). */
static uint8_t tpad;
static int8_t tsad;

static bool used;                       /* any class request since configured (Linux's driver asks at probe) */
static bool active;                     /* a program is using the instrument through us: a message, a read,
                                           REN, a status byte.  Only then are its SRQs ours to poll */
static uint8_t last_stb;                /* the last status byte a poll read */
/* READ_STATUS_BYTE: answered at once on the control endpoint, the byte itself on the
 * interrupt endpoint (USB488 4.3.1); the poll it needs is the main loop's, never inside the
 * USB stack (reviewer S5) */
static volatile bool stb_due;           /* a poll to do, for this tag */
static volatile uint8_t stb_tag;
static bool stb_unsent;                 /* its notification, still to go */
static uint8_t stb_note[2];
static bool srq_held, srq_unsent;       /* our poll for an SRQ read the status byte (RQS set, and so cleared in
                                           the instrument): kept for the host's READ_STATUS_BYTE; and not yet
                                           on the interrupt endpoint */
static uint8_t srq_stb;
static uint64_t srq_next;

static uint32_t read_tmo_us(void) { return (uint32_t)prologix_cfg.read_tmo_ms * 1000u; }

static void note(const char *what, gpib_status s)
{
    char j[160];
    if (!io->log)
        return;
    snprintf(j, sizeof j, "{\"event\":\"usbtmc\",\"what\":\"%s\",\"status\":\"%s\",\"addr\":%d}", what,
             gpib_status_name(s), tpad);
    io->log(j);
}

/* nobody addressed any more */
static void let_go(void)
{
    if (listening || mid_answer || mstate == M_BUS)
        gpib_idle();
    listening = mid_answer = false;
}

/* an interface message to our instrument alone: SDC, GET, GTL */
static void addressed(uint8_t msg, const char *what)
{
    uint8_t cmd[4];
    size_t k = 0;
    cmd[k++] = GPIB_UNL;
    cmd[k++] = (uint8_t)(GPIB_LAD | tpad);
    if (tsad >= 0)
        cmd[k++] = (uint8_t)(GPIB_SAD | tsad);
    cmd[k++] = msg;
    let_go();
    gpib_timeout_us = WRITE_TIMEOUT_US;
    gpib_status s = gpib_command(cmd, k);
    if (s != GPIB_OK)
        note(what, s);
    gpib_idle();
}

/* What the control endpoint asked for.  True if something under way was stopped: whoever
 * was in the middle of it drops it. */
static bool apply(void)
{
    bool stopped = do_abort_out || do_abort_in || do_clear || do_forget;
    if (do_forget) {                    /* USB reset: as at the start, the bus left idle */
        let_go();
        mstate = M_NONE;
        ostate = O_HEADER;
        req = mid_answer = false;
        nreply = reply_pos = 0;
        srq_held = srq_unsent = false;
        do_forget = do_abort_out = do_abort_in = do_clear = false;
        want_gtl = want_llo = false;
        want_ren = -1;
        return stopped;
    }
    if (do_abort_out || do_clear) {
        let_go();
        mstate = M_NONE;
        do_abort_out = false;
    }
    if (do_abort_in || do_clear) {
        let_go();
        req = false;
        nreply = reply_pos = 0;
        do_abort_in = false;
    }
    if (do_clear) {
        addressed(GPIB_SDC, "clear");
        srq_held = srq_unsent = false;
        do_clear = false;               /* CHECK_CLEAR_STATUS now says done */
    }
    return stopped;
}

/* ---- to the instrument ------------------------------------------------------- */
static void bus_begin(void)
{
    srq_held = false;                   /* the program is talking to the instrument again: a byte our SRQ poll
                                           took is history, and READ_STATUS_BYTE polls afresh */
    gpib_timeout_us = WRITE_TIMEOUT_US;
    gpib_status s = gpib_talk_start(tpad, tsad);
    if (s == GPIB_OK) {
        mstate = M_BUS;
    } else {                            /* the bus is off, or nobody is on it: the message goes nowhere, */
        note("write", s);               /* as on the serial port; the red LED and the log say so */
        gpib_idle();
        mstate = M_DROP;
    }
}

static void bus_byte(uint8_t b, bool eoi)
{
    if (mstate != M_BUS)
        return;
    gpib_timeout_us = WRITE_TIMEOUT_US;
    gpib_status s = gpib_talk_byte(b, eoi && tmc_fault != TMC_FAULT_NO_EOI);
    if (s != GPIB_OK) {
        note("write", s);
        gpib_idle();
        mstate = M_DROP;
    }
}

/* The message's last byte has gone. */
static void msg_end(void)
{
    if (mstate == M_PLUS) {             /* a message that is one '+' */
        bus_begin();
        bus_byte('+', true);
    }
    if (mstate == M_BUS) {
        gpib_idle();
    } else if (mstate == M_INBAND) {
        nreply = prologix_inband(line, nline, reply, sizeof reply, &tpad, &tsad);
        reply_pos = 0;
    }
    mstate = M_NONE;
}

/* The next bytes of the host's message; `end`: they are its last. */
static void msg_bytes(const uint8_t *d, size_t n, bool end)
{
    for (size_t i = 0; i < n; i++) {
        bool last = end && i + 1 == n;
        uint8_t b = d[i];
        if (do_abort_out || do_clear || do_forget)
            return;                     /* the host gave this message up while a byte waited on the bus */
        switch (mstate) {
        case M_NONE:
            /* A new message.  An answer still wanted, or half read, is given up for it
             * (IEEE 488.2 calls that interrupted), and so is what a "++" line answered. */
            let_go();
            req = false;
            nreply = reply_pos = 0;
            if (b == '+' && !last) {
                mstate = M_PLUS;
                break;
            }
            bus_begin();
            bus_byte(b, last);
            break;
        case M_PLUS:
            if (b == '+') {             /* "++": a line for the adapter itself */
                mstate = M_INBAND;
                line[0] = line[1] = '+';
                nline = 2;
                break;
            }
            bus_begin();
            bus_byte('+', false);
            bus_byte(b, last);
            break;
        case M_INBAND:
            if (nline < sizeof line - 1)
                line[nline++] = (char)b;
            break;
        case M_BUS:
            bus_byte(b, last);
            break;
        case M_DROP:
            break;
        }
    }
    if (end)
        msg_end();
}

void tmc_out_packet(const uint8_t *p, size_t n)
{
    bool short_packet = n < TMC_PACKET;
    used = active = true;
    apply();
    if (ostate == O_HALT)
        return;
    if (ostate == O_HEADER) {
        uint32_t size = 0;
        bool good = n >= HEADER && p[1] != 0 && p[1] == (uint8_t)~p[2];
        if (good)
            size = (uint32_t)p[4] | (uint32_t)p[5] << 8 | (uint32_t)p[6] << 16 | (uint32_t)p[7] << 24;
        if (good && p[0] == MSG_DEV_DEP_OUT) {
            otag = p[1];
            oeom = p[8] & 1;
            oleft = size;
            orxd = 0;
            ostate = O_DATA;
            p += HEADER;
            n -= HEADER;
        } else if (good && p[0] == MSG_REQUEST_IN && mstate != M_BUS) {
            /* (one that comes while an older answer is still queued waits for that to go) */
            srq_held = false;           /* (as in bus_begin: a request that comes later than the SRQ) */
            req = true;
            rtag = p[1];
            rsize = size;
            rterm = p[8] & 2;
            rtermchar = p[9];
            ntxd = 0;
            return;
        } else if (good && p[0] == MSG_TRIGGER) {
            addressed(GPIB_GET, "trigger");
            return;
        } else {
            /* not a header we know (USBTMC 3.2.2.3), or an answer asked for in the middle of
             * a message: halt, and the host clears it */
            if (io->log)
                io->log("{\"event\":\"usbtmc\",\"error\":\"a Bulk-OUT header that makes no sense: halted\"}");
            let_go();
            mstate = M_NONE;
            ostate = O_HALT;
            io->out_halt();
            return;
        }
    }
    /* message bytes; whatever follows them in the packet is alignment (12 and 64 are
     * multiples of 4, so it never runs into the next packet) */
    size_t k = n < oleft ? n : oleft;
    oleft -= k;
    orxd += k;
    msg_bytes(p, k, oleft == 0 && oeom);
    if (oleft == 0 || short_packet) {
        if (oleft != 0 && mstate != M_NONE) {   /* the transfer stopped short of its own size */
            let_go();
            mstate = M_NONE;
        }
        if (ostate == O_DATA)           /* (not if an abort or a clear halted it meanwhile) */
            ostate = O_HEADER;
    }
}

void tmc_out_cleared(void)
{
    if (ostate == O_HALT)
        ostate = O_HEADER;
}

/* ---- from the instrument ----------------------------------------------------- */
static void answer(size_t n, bool eom, bool term)
{
    uint8_t tag = tmc_fault == TMC_FAULT_TAG ? (uint8_t)(rtag + 1) : rtag;
    if (tmc_fault == TMC_FAULT_NO_EOM)
        eom = false;
    memset(tx, 0, HEADER);
    tx[0] = MSG_DEV_DEP_IN;
    tx[1] = tag;
    tx[2] = (uint8_t)~tag;
    tx[4] = (uint8_t)n;
    tx[5] = (uint8_t)(n >> 8);
    tx[6] = (uint8_t)(n >> 16);
    tx[8] = (uint8_t)((eom ? 1 : 0) | (term ? 2 : 0));
    req = false;
    last_in_tag = rtag;
    ntxd = (uint32_t)n;
    io->in_send(tx, HEADER + n);
}

static void read_answer(void)
{
    size_t max = rsize < TMC_DATA_MAX ? rsize : TMC_DATA_MAX, n = 0;
    bool eom = false, term = false;
    gpib_status s = GPIB_OK;
    if ((listening || mid_answer) && !gpib_powered())
        listening = mid_answer = false;     /* the bus went off under the wait (++t power 0, a suspend, the 5 V):
                                               answered below, at once, with an empty message (reviewer S4) */
    if (!listening) {
        gpib_timeout_us = read_tmo_us();
        s = gpib_listen_start(tpad, tsad);
        if (s != GPIB_OK) {
            /* the bus is off, or nobody at all is on it: no answer can come, so an empty
             * one goes back at once and the host is not left to time out */
            note("read", s);
            gpib_idle();
            mid_answer = false;
            answer(0, true, false);
            return;
        }
        listening = true;
    }
    /* Its first byte: is it there?  If not, back to the main loop, the talker addressed
     * and told we are ready (NRFD released): the request stays open while the host waits. */
    if (!gpib_listen_ready())
        return;
    gpib_timeout_us = read_tmo_us();
    while (n < max) {
        uint8_t b;
        bool eoi;
        s = gpib_listen_byte(&b, &eoi);
        if (s != GPIB_OK)
            break;                      /* nothing more for ++read_tmo_ms: taken as the message's end */
        tx[HEADER + n++] = b;
        term = rterm && b == rtermchar;
        eom = eoi;
        if (eom || term)
            break;
        if (do_abort_in || do_clear || do_forget)
            break;
    }
    if (apply())
        return;                         /* the host gave the read up meanwhile: nothing goes back */
    if (s != GPIB_OK)
        eom = true;
    /* The host's TermChar ends the message, as GPIB's EOS byte does (NI-488.2 reports END at
     * it): a host that reads until EOM (python-usbtmc) stops there too, as one that looks at
     * the TermChar bit (Linux's driver, R&S VISA) already did.  Until 0.6.2, EOM came with
     * EOI alone, and python-usbtmc read a talker that never stops (a 5370B in free run, a
     * 5316B) for ever (2026-11-21). */
    if (term)
        eom = true;
    if (eom) {
        gpib_idle();
        listening = mid_answer = false;
    } else {
        mid_answer = true;              /* the rest in the next transfer: the talker stays addressed, held */
    }
    answer(n, eom, term);
}

/* The instrument asks for service: read its status byte (which clears its request) and
 * pass it on, on the interrupt endpoint and to the next READ_STATUS_BYTE. */
static void srq_work(void)
{
    if (srq_unsent && io->notify(0x81, srq_stb))
        srq_unsent = false;
    /* Only for a program that is using the instrument through us (not for a driver that
     * merely asked our capabilities: Linux's does, at every plug-in), and never while the
     * serial port is looking after SRQ itself: its ++spoll would find the byte gone
     * (reviewer S2) */
    /* A new request while an earlier one's byte is still held for READ_STATUS_BYTE is
     * polled and reported too, its byte in the earlier one's place: a program that took the
     * notification and never asked for the byte (it read the data, or it ended) must not
     * leave every later request unheard (0.6.1 and before: A1 on an HP 5316B, 2026-11-21). */
    if (!active || prologix_srq_recent() || srq_unsent || mstate == M_BUS || mid_answer || !gpib_srq())
        return;
    uint64_t now = io->us();
    if (now < srq_next)
        return;
    srq_next = now + 500000;            /* a poll that fails, or an SRQ that is not ours (another
                                           instrument's): look again later */
    uint8_t stb = 0;
    gpib_timeout_us = read_tmo_us();
    gpib_status s = gpib_serial_poll(tpad, tsad, &stb);
    listening = false;                  /* the poll left nobody addressed; a read that waits takes it up again */
    if (s != GPIB_OK) {
        note("srq poll", s);
        return;
    }
    last_stb = stb;
    if (stb & RQS) {
        srq_next = now + 20000;         /* ours: its next request is heard at once, but no faster than this */
        srq_stb = stb;
        srq_held = true;
        srq_unsent = tmc_fault != TMC_FAULT_SRQ_LOST && !io->notify(0x81, stb);
    }
}

/* READ_STATUS_BYTE's poll, from the main loop: the byte on the interrupt endpoint, with
 * the request's tag.  A poll that fails (nobody at the address) sends nothing: the host's
 * read of the byte times out, as it would on an instrument that does not answer. */
static void status_byte_work(void)
{
    if (stb_due && mstate != M_BUS && !mid_answer) {
        uint8_t stb = 0;
        stb_due = false;
        gpib_timeout_us = read_tmo_us();
        gpib_status s = gpib_serial_poll(tpad, tsad, &stb);
        listening = false;              /* a read that waits takes the talker up again */
        if (s == GPIB_OK) {
            last_stb = stb;
            stb_note[0] = (uint8_t)(0x80 | stb_tag);
            stb_note[1] = stb;
            stb_unsent = true;
        } else {
            note("status byte", s);
        }
    }
    if (stb_unsent && io->notify(stb_note[0], stb_note[1]))
        stb_unsent = false;
}

void tmc_task(void)
{
    apply();
    if (mstate != M_BUS && !mid_answer) {
        if (want_ren >= 0) {
            gpib_ren(want_ren);
            want_ren = -1;
        }
        if (want_gtl) {
            want_gtl = false;
            addressed(GPIB_GTL, "go to local");
        }
        if (want_llo) {
            uint8_t llo = GPIB_LLO;
            want_llo = false;
            let_go();
            gpib_timeout_us = WRITE_TIMEOUT_US;
            gpib_status s = gpib_command(&llo, 1);
            if (s != GPIB_OK)
                note("local lockout", s);
            gpib_idle();
        }
    }
    status_byte_work();
    srq_work();
    if (!req || io->in_busy())
        return;
    if (reply_pos < nreply) {           /* what a "++" line answered */
        size_t n = nreply - reply_pos;
        if (n > rsize)
            n = rsize;
        if (n > TMC_DATA_MAX)
            n = TMC_DATA_MAX;
        memcpy(tx + HEADER, reply + reply_pos, n);
        reply_pos += n;
        answer(n, reply_pos == nreply, false);
        return;
    }
    read_answer();
}

/* ---- the control endpoint ---------------------------------------------------- */
static void put32(uint8_t *r, uint32_t v)
{
    r[0] = (uint8_t)v;
    r[1] = (uint8_t)(v >> 8);
    r[2] = (uint8_t)(v >> 16);
    r[3] = (uint8_t)(v >> 24);
}

int tmc_control(uint8_t bmRequestType, uint8_t bRequest, uint16_t wValue, uint16_t wIndex, uint16_t wLength,
                uint8_t *r)
{
    (void)wIndex;
    (void)wLength;
    bool busy = io->in_busy();
    if ((bmRequestType & 0xe0) != 0xa0)     /* class requests, device to host */
        return -1;
    used = true;
    memset(r, 0, 24);
    switch (bRequest) {
    case REQ_INITIATE_ABORT_BULK_OUT: {
        /* a transfer is under way once its first packet has come, even if the main loop has
         * not taken that packet yet (it waits in usbtmc_usb.c): then its tag is that packet's */
        int waiting = ostate == O_HEADER && io->out_waiting_tag ? io->out_waiting_tag() : -1;
        bool under_way = ostate == O_DATA || waiting >= 0;
        uint8_t cur = ostate == O_DATA ? otag : waiting >= 0 ? (uint8_t)waiting : otag;
        r[1] = cur;
        if (under_way && cur == (uint8_t)wValue) {
            r[0] = ST_SUCCESS;
            if (ostate != O_DATA)
                orxd = 0;                   /* none of its bytes taken: the halt drops the packet */
            do_abort_out = true;
            ostate = O_HALT;
            io->out_halt();
        } else {
            r[0] = under_way ? ST_NOT_IN_PROGRESS : ST_FAILED;
        }
        return 2;
    }
    case REQ_CHECK_ABORT_BULK_OUT:
        r[0] = do_abort_out ? ST_PENDING : ST_SUCCESS;
        put32(r + 4, orxd);
        return 8;
    case REQ_INITIATE_ABORT_BULK_IN:
        /* a request still waiting for its answer is dropped; an answer already queued
         * stays, for the host to read away (CHECK_ABORT says when it has gone) */
        r[1] = req ? rtag : last_in_tag;
        if ((req && rtag == (uint8_t)wValue) || (busy && last_in_tag == (uint8_t)wValue)) {
            r[0] = ST_SUCCESS;
            do_abort_in = true;
        } else {
            r[0] = req || busy ? ST_NOT_IN_PROGRESS : ST_FAILED;   /* (one under way, but not that one) */
        }
        return 2;
    case REQ_CHECK_ABORT_BULK_IN:
        r[0] = busy || do_abort_in ? ST_PENDING : ST_SUCCESS;
        r[1] = busy;
        put32(r + 4, ntxd);
        return 8;
    case REQ_INITIATE_CLEAR:
        do_clear = true;
        ostate = O_HALT;
        io->out_halt();
        r[0] = ST_SUCCESS;
        return 1;
    case REQ_CHECK_CLEAR:
        r[0] = busy || do_clear ? ST_PENDING : ST_SUCCESS;
        r[1] = busy;
        return 2;
    case REQ_GET_CAPABILITIES:
        r[0] = ST_SUCCESS;
        r[3] = 0x01;                    /* bcdUSBTMC 1.00 */
        r[4] = 0x04;                    /* indicator pulse; neither talk-only nor listen-only */
        r[5] = 0x01;                    /* a Bulk-IN transfer can end on the host's TermChar */
        r[13] = 0x01;                   /* bcdUSB488 1.00 */
        r[14] = 0x07;                   /* a 488.2 interface; REN_CONTROL, GO_TO_LOCAL, LOCAL_LOCKOUT; TRIGGER */
        r[15] = 0x07;                   /* SR1, RL1, DT1; not "SCPI": that is the instrument's to say */
        return 24;
    case REQ_INDICATOR_PULSE:
        if (io->identify)
            io->identify(1);
        r[0] = ST_SUCCESS;
        return 1;
    case REQ_READ_STATUS_BYTE: {
        /* USB488 4.3.1: with an interrupt endpoint the control answer carries 0, and the
         * byte goes on the interrupt endpoint with the request's tag.  The poll is the main
         * loop's (status_byte_work): never a bus transfer inside the USB stack. */
        uint8_t tag = (uint8_t)(wValue & 0x7f);
        active = true;
        r[1] = tag;
        r[2] = 0;
        if (stb_due || stb_unsent) {
            r[0] = ST_INTERRUPT_IN_BUSY;    /* the last one's byte has not gone yet */
        } else if (srq_held || mstate == M_BUS || mid_answer) {
            /* the byte our own poll for an SRQ took, its RQS with it; or a message is
             * half-way on the bus and a poll would cut it: the last byte read */
            uint8_t stb = srq_held ? srq_stb : last_stb;
            if (io->notify((uint8_t)(0x80 | tag), stb)) {
                srq_held = false;
                r[0] = ST_SUCCESS;
            } else {
                r[0] = ST_INTERRUPT_IN_BUSY;
            }
        } else if (!gpib_powered()) {
            r[0] = ST_FAILED;               /* the bus is off: no poll can go */
        } else {
            stb_tag = tag;
            stb_due = true;
            r[0] = ST_SUCCESS;
        }
        return 3;
    }
    case REQ_REN_CONTROL:
        active = true;
        want_ren = wValue & 1;
        r[0] = ST_SUCCESS;
        return 1;
    case REQ_GO_TO_LOCAL:
        active = true;
        want_gtl = true;
        r[0] = ST_SUCCESS;
        return 1;
    case REQ_LOCAL_LOCKOUT:
        active = true;
        want_llo = true;
        r[0] = ST_SUCCESS;
        return 1;
    default:
        return -1;
    }
}

/* ---- the rest ------------------------------------------------------------------ */
bool tmc_holds_bus(void) { return mstate == M_BUS || mid_answer; }
bool tmc_used(void) { return used; }

void tmc_yield(void)
{
    if (listening && !mid_answer) {
        gpib_idle();
        listening = false;
    }
}

void tmc_bus_taken(void)
{
    /* A read still waiting for its first byte belongs to a host that may have given up
     * (Linux's driver sends no abort when its read times out): taking the talker up again
     * now would queue the serial port's answer to nobody (reviewer S3).  Dropped; a host
     * still waiting times out, as on a busy instrument. */
    if (req && !mid_answer && reply_pos >= nreply) {
        req = listening = false;
        if (io->log)
            io->log("{\"event\":\"usbtmc\",\"note\":\"a read waiting for its answer given up: the serial port used the bus\"}");
    }
}

int tmc_address(void) { return tpad; }

void tmc_break(void)
{
    let_go();
    if (mstate == M_BUS)
        mstate = M_DROP;                /* the rest of that message, if it ever comes, goes nowhere */
}

void tmc_reset(void)
{
    do_forget = true;                   /* the main loop lets go of the bus */
    used = active = false;
    stb_due = stb_unsent = false;
}

void tmc_init(const tmc_io *i)
{
    io = i;
    ostate = O_HEADER;
    mstate = M_NONE;
    req = listening = mid_answer = used = active = false;
    stb_due = stb_unsent = false;
    tpad = prologix_cfg.pad;            /* the saved ++addr: prologix_init() has run */
    tsad = prologix_cfg.sad;
    nreply = reply_pos = 0;
    srq_held = srq_unsent = false;
    do_abort_out = do_abort_in = do_clear = do_forget = want_gtl = want_llo = false;
    want_ren = -1;
    srq_next = 0;
    last_stb = 0;
}
