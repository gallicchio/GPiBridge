/* gpib.c: the IEEE-488.1 three-wire handshake and the controller's
 * addressing, in C over gpib_hal.h.  See gpib.h.
 *
 * Source handshake (we talk), one byte:
 *   1. NRFD and NDAC both released: nobody is listening, stop.
 *   2. wait for NRFD released (every listener ready);
 *   3. data and EOI on the lines, 2 us to settle (T1 for any driver type);
 *   4. assert DAV;
 *   5. wait for NDAC released (every listener has it);
 *   6. release DAV, EOI and the data.
 * Acceptor handshake (we listen), one byte, entered with NRFD and NDAC asserted:
 *   1. release NRFD (ready);  2. wait for DAV;  3. assert NRFD, read data and EOI;
 *   4. release NDAC (accepted);  5. wait for DAV released;  6. assert NDAC.
 */
#include "gpib.h"
#include "gpib_hal.h"

gpib_counters gpib_count;
uint32_t gpib_timeout_us = 500000;      /* Prologix's default ++read_tmo_ms is 500 */
uint8_t gpib_my_address = 21;           /* an HP controller's habit; never an instrument's */

static bool powered;
static bool talking;                     /* our transceivers' direction */
static bool raw;                         /* bring-up has the lines (gpib_raw): the engine stands down */
static bool busy;                        /* the last start found another controller, and stood back */
static enum { R_NONE, R_BOARD, R_CONTROLLER, R_SUPPLY, R_SUPPLY_LOST } refused;   /* why the bus is off */
static int waiting;                      /* inside wait_line(), where USB runs: a USB callback may call in here */
static uint64_t supply_next;             /* when wait_line() next looks at the transceivers' 5 V */

/* Off the bus at once, with no handshake: every line let go, the transceivers' 5 V off.
 * For the 5 V gone, and for a stop that comes in the middle of a transfer.  The pin layer
 * drives nothing once it is unpowered, so the transfer that was under way can only end. */
static void lose(int why)
{
    hal_power(false);
    powered = raw = talking = busy = false;
    refused = why;
    if (why == R_SUPPLY_LOST)
        gpib_count.no_supply++;
}

/* The transceivers' 5 V, about every 10 ms, on a board that can see it (rev B on): from
 * inside every wait on the bus, so a transfer that is waiting when it goes ends within
 * 10 ms, and from the main loop between transfers (gpib_watch). */
static bool supply_lost_now(void)
{
    if (!powered || !hal_supply_lost())
        return false;
    lose(R_SUPPLY_LOST);
    return true;
}

static bool supply_gone(void)
{
    uint64_t t = hal_us();
    if (!powered || t < supply_next)
        return false;
    supply_next = t + 10000;
    return supply_lost_now();
}

/* the engine may use the bus: powered, and not lent to "++t raw" */
static bool ready(void) { return powered && !raw; }

const char *gpib_status_name(gpib_status s)
{
    switch (s) {
    case GPIB_OK: return "ok";
    case GPIB_TIMEOUT: return "timeout";
    case GPIB_NO_LISTENER: return "no listener";
    case GPIB_OFF: return raw ? "raw mode" : busy ? "another controller has the bus"
                   : refused == R_SUPPLY || refused == R_SUPPLY_LOST ? "bus power off: no 5 V for the transceivers"
                   : "bus power off";
    }
    return "?";
}

/* Wait until a line reaches `state`; USB keeps running about every millisecond.  False on
 * the time limit, or if the bus went away meanwhile (the 5 V, or a stop from a USB callback:
 * `powered` is then false, and the callers say GPIB_OFF). */
static bool wait_line(gpib_line line, bool state, uint32_t limit_us)
{
    uint64_t t0 = hal_us(), next_idle = t0 + 1000;
    bool ok = true;
    waiting++;
    if (supply_gone())
        ok = false;
    while (ok && hal_get(line) != state) {
        uint64_t t = hal_us();
        if (!powered || supply_gone() || t - t0 > limit_us) {
            ok = false;
            break;
        }
        if (t >= next_idle) {
            hal_idle();
            next_idle = t + 1000;
        }
    }
    waiting--;
    return ok && powered;
}

/* What a wait that failed means: a timeout, or the bus gone.  A handshake that goes wrong
 * is also what the transceivers losing their 5 V looks like (their outputs let go): so
 * look at once, not at the next 10 ms. */
static gpib_status failed(void)
{
    if (!powered || supply_lost_now())
        return GPIB_OFF;
    gpib_count.timeouts++;
    return GPIB_TIMEOUT;
}

static void become_talker(void)
{
    if (!talking) {
        hal_talk(true);
        talking = true;
    }
}

static void become_listener(void)
{
    if (talking) {
        hal_talk(false);                 /* holds NRFD and NDAC asserted */
        talking = false;
    }
}

static gpib_status send_byte(uint8_t b, bool eoi)
{
    if (!hal_get(L_NRFD) && !hal_get(L_NDAC)) {
        if (supply_lost_now())
            return GPIB_OFF;             /* (nobody listening: or no 5 V, so nothing can be heard) */
        gpib_count.no_listener++;
        return GPIB_NO_LISTENER;
    }
    if (!wait_line(L_NRFD, false, gpib_timeout_us))
        return failed();
    hal_data_out(b);
    hal_set(L_EOI, eoi);
    hal_delay_us(2);
    hal_set(L_DAV, true);
    bool ok = wait_line(L_NDAC, false, gpib_timeout_us);
    hal_set(L_DAV, false);
    hal_set(L_EOI, false);
    hal_data_release();
    if (!ok)
        return failed();
    gpib_count.bytes_out++;
    return GPIB_OK;
}

static gpib_status receive_byte(uint8_t *b, bool *eoi)
{
    hal_set(L_NRFD, false);
    if (!wait_line(L_DAV, true, gpib_timeout_us)) {
        hal_set(L_NRFD, true);
        return failed();
    }
    hal_set(L_NRFD, true);
    *b = hal_data_in();
    *eoi = hal_get(L_EOI);
    hal_set(L_NDAC, false);
    bool ok = wait_line(L_DAV, false, gpib_timeout_us);
    hal_set(L_NDAC, true);
    if (!ok)
        return failed();
    gpib_count.bytes_in++;
    return GPIB_OK;
}

/* ---------------------------------------------------------------------------- */
/* Is somebody else running this bus?  Only a controller asserts ATN, REN or
 * IFC, and one in charge holds REN (a Prologix, an NI board and this firmware
 * all do) or ATN.  Called with the transceivers powered as a listening device
 * and nothing of ours asserted: we look for a millisecond and touch nothing. */
static bool another_controller(void)
{
    uint64_t t0 = hal_us();
    do {
        if (hal_get(L_REN) || hal_get(L_ATN) || hal_get(L_IFC))
            return true;
    } while (hal_us() - t0 < 1000);
    return false;
}

/* After hal_power(true): the transceivers' 5 V, where the board can see it (rev B on).
 * If it never came, off again: nothing of ours may stay driven into unpowered chips. */
static bool supply_came(void)
{
    if (hal_supply_up())
        return true;
    hal_power(false);
    gpib_count.no_supply++;
    refused = R_SUPPLY;
    return false;
}

const char *gpib_refusal(void)
{
    switch (refused) {
    case R_BOARD: return "which board is not known (R21 not read, or R21 and GP29 disagree): staying off the bus";
    case R_CONTROLLER: return "another controller holds ATN, REN or IFC: staying off the bus (++t power 2 takes it regardless)";
    case R_SUPPLY: return "the transceivers' 5 V did not come up when switched on: off the bus again";
    case R_SUPPLY_LOST: return "the transceivers' 5 V went away: off the bus";
    default: return NULL;
    }
}

bool gpib_supply_failed(void) { return refused == R_SUPPLY || refused == R_SUPPLY_LOST; }

bool gpib_watch(void)
{
    if (!powered || !hal_supply_lost())
        return false;
    lose(R_SUPPLY_LOST);                 /* let go of everything at once, and the switch off */
    return true;
}

bool gpib_start(bool force)
{
    if (!hal_board_known()) {
        refused = R_BOARD;
        return false;                    /* R21 not read: which pin layer is not known (REVB.md 1.8) */
    }
    if (powered && !raw) {
        /* On the bus already ("++t power 1" again): take it again without switching the
         * transceivers off and on, as a Prologix never does either.  Until 0.4.4 this was
         * gpib_stop() and a new start.  Suspected on 2026-11-18 of stopping a 33120A; the
         * scope then showed the lines clean through both, and that unit stopping on its
         * own (REVB.md 2.14).  Not switching the 5 V is still the better restart. */
        gpib_ifc();
        gpib_ren(true);
        gpib_idle();
        return true;
    }
    if (powered)
        gpib_stop();                     /* never hal_init() with pins driven */
    hal_init();                          /* everything released, transceivers off */
    hal_power(true);
    hal_delay_us(5000);                  /* the 5 V settles and the transceivers wake */
    talking = false;
    busy = false;
    if (!supply_came())
        return false;
    busy = !force && another_controller();
    if (busy) {
        /* Two controllers on one bus drive ATN, REN and IFC against each other,
         * 48 mA drivers both.  Stand back: off the bus again, and say so. */
        hal_power(false);
        gpib_count.refused++;
        refused = R_CONTROLLER;
        return false;
    }
    refused = R_NONE;
    hal_talk(false);                     /* our listener outputs to a known state */
    hal_controller(true);                /* DC low: ATN, REN, IFC are ours (released) */
    hal_totem(true);
    powered = true;
    raw = false;
    gpib_ifc();                          /* we are controller in charge */
    gpib_ren(true);                      /* instruments go remote when addressed, as with a Prologix */
    gpib_idle();
    return true;
}

void gpib_stop(void)
{
    busy = false;
    if (waiting) {
        /* from a USB callback (suspend, unplug) while a transfer waits on the bus: no
         * handshake inside a handshake, just let go; the transfer then ends with GPIB_OFF */
        lose(R_NONE);
        return;
    }
    refused = R_NONE;                    /* off because asked: nothing to explain */
    if (!powered) {
        hal_init();                      /* still: every pin to its safe state */
        return;
    }
    if (raw) {
        hal_raw_end();                   /* nothing driven, a listening device */
        hal_power(false);
        powered = raw = false;
        return;
    }
    uint32_t limit = gpib_timeout_us;
    gpib_timeout_us = 50000;             /* (a stuck instrument does not hold the stop up) */
    gpib_idle();                         /* nobody left addressed when ATN goes and the 5 V with it */
    gpib_timeout_us = limit;
    hal_set(L_REN, false);
    hal_set(L_ATN, false);
    hal_set(L_IFC, false);
    become_listener();
    hal_controller(false);
    hal_power(false);
    powered = false;
}

bool gpib_powered(void) { return powered; }
bool gpib_busy(void) { return busy; }

/* ---- bring-up: the board as sixteen wires ------------------------------------
 * The engine lets go of the bus and lends it to "++t raw" until gpib_start()
 * or gpib_stop().  From off, the bus powers up straight into the role: no
 * IFC, no REN, nothing asserted. */
void gpib_raw(raw_role role)
{
    if (!hal_board_known()) {
        refused = R_BOARD;
        return;                          /* bringup.c says why */
    }
    busy = false;
    if (!powered) {
        hal_init();
        hal_power(true);
        hal_delay_us(5000);
        if (!supply_came())
            return;
        refused = R_NONE;
        powered = true;
        hal_totem(true);
    } else if (!raw) {
        hal_set(L_REN, false);
        hal_set(L_ATN, false);
        hal_set(L_IFC, false);
        become_listener();
        hal_controller(false);
    }
    talking = false;
    raw = true;
    hal_raw_role(role);
}

bool gpib_is_raw(void) { return raw; }

void gpib_ifc(void)
{
    if (!ready())
        return;
    hal_set(L_IFC, true);
    hal_delay_us(150);                   /* as long as a Prologix holds it (IEEE 488.1: >= 100 us) */
    hal_set(L_IFC, false);
}

void gpib_ren(bool on)
{
    if (ready())
        hal_set(L_REN, on);
}

bool gpib_srq(void) { return ready() && hal_get(L_SRQ); }

gpib_status gpib_command(const uint8_t *cmd, size_t n)
{
    if (!ready())
        return GPIB_OFF;
    gpib_count.commands++;
    hal_set(L_ATN, true);                /* every device stops and listens to commands */
    become_talker();
    hal_delay_us(2);                     /* they answer ATN within 200 ns: NDAC asserted */
    for (size_t i = 0; i < n; i++) {
        gpib_status s = send_byte(cmd[i], false);   /* never EOI with ATN: that is a parallel poll */
        if (s != GPIB_OK)
            return s;
    }
    return GPIB_OK;
}

static size_t address(uint8_t *cmd, uint8_t talker_byte, uint8_t listener_byte, int sad, bool sad_follows_talker)
{
    size_t k = 0;
    cmd[k++] = GPIB_UNL;
    cmd[k++] = talker_byte;
    if (sad >= 0 && sad_follows_talker)
        cmd[k++] = (uint8_t)(GPIB_SAD | sad);
    cmd[k++] = listener_byte;
    if (sad >= 0 && !sad_follows_talker)
        cmd[k++] = (uint8_t)(GPIB_SAD | sad);
    return k;
}

gpib_status gpib_talk_start(int pad, int sad)
{
    uint8_t cmd[5];
    size_t k = address(cmd, (uint8_t)(GPIB_TAD | gpib_my_address), (uint8_t)(GPIB_LAD | pad), sad, false);
    gpib_status s = gpib_command(cmd, k);
    if (s != GPIB_OK || !ready())
        return s != GPIB_OK ? s : GPIB_OFF;
    hal_set(L_ATN, false);               /* data: the addressed device listens to us */
    hal_delay_us(2);
    return GPIB_OK;
}

gpib_status gpib_talk_byte(uint8_t b, bool eoi) { return ready() ? send_byte(b, eoi) : GPIB_OFF; }

gpib_status gpib_listen_start(int pad, int sad)
{
    uint8_t cmd[5];
    size_t k = address(cmd, (uint8_t)(GPIB_TAD | pad), (uint8_t)(GPIB_LAD | gpib_my_address), sad, true);
    gpib_status s = gpib_command(cmd, k);
    if (s != GPIB_OK || !ready())
        return s != GPIB_OK ? s : GPIB_OFF;
    become_listener();                   /* NRFD, NDAC asserted before ATN goes */
    hal_set(L_ATN, false);               /* data: the addressed device talks */
    return GPIB_OK;
}

gpib_status gpib_listen_byte(uint8_t *b, bool *eoi) { return ready() ? receive_byte(b, eoi) : GPIB_OFF; }

bool gpib_listen_ready(void)
{
    if (!ready() || talking)
        return false;
    hal_set(L_NRFD, false);
    return hal_get(L_DAV);
}

gpib_status gpib_serial_poll(int pad, int sad, uint8_t *status)
{
    uint8_t cmd[6];
    size_t k = 0;
    if (!ready())
        return GPIB_OFF;                 /* and no pin moves: the lines below would drive an unpowered bus */
    cmd[k++] = GPIB_UNL;
    cmd[k++] = (uint8_t)(GPIB_LAD | gpib_my_address);
    cmd[k++] = GPIB_SPE;
    cmd[k++] = (uint8_t)(GPIB_TAD | pad);
    if (sad >= 0)
        cmd[k++] = (uint8_t)(GPIB_SAD | sad);
    gpib_status s = gpib_command(cmd, k);
    if (s == GPIB_OK) {
        bool eoi;
        become_listener();
        hal_set(L_ATN, false);
        s = receive_byte(status, &eoi);
    }
    if (!ready())
        return GPIB_OFF;                 /* the bus went away in the middle of it */
    hal_set(L_ATN, true);
    become_talker();
    uint8_t done[2] = {GPIB_SPD, GPIB_UNT};
    gpib_status s2 = gpib_command(done, 2);
    return s != GPIB_OK ? s : s2;
}

void gpib_idle(void)
{
    if (!ready())
        return;
    uint8_t cmd[2] = {GPIB_UNT, GPIB_UNL};
    uint32_t nobody = gpib_count.no_listener;
    gpib_command(cmd, 2);                /* ATN stays asserted: every device waits for commands */
    gpib_count.no_listener = nobody;     /* an empty bus is no news here: the transfer before this counted it */
}

gpib_status gpib_send_to(int pad, int sad, const uint8_t *data, size_t n, bool eoi_last)
{
    gpib_status s = gpib_talk_start(pad, sad);
    for (size_t i = 0; s == GPIB_OK && i < n; i++)
        s = send_byte(data[i], eoi_last && i + 1 == n);
    return s;
}

gpib_status gpib_receive_from(int pad, int sad, uint8_t *buf, size_t max, size_t *got,
                              bool stop_eoi, int stop_char, bool *eoi_seen)
{
    *got = 0;
    *eoi_seen = false;
    gpib_status s = gpib_listen_start(pad, sad);
    while (s == GPIB_OK && *got < max) {
        uint8_t b;
        bool eoi;
        s = receive_byte(&b, &eoi);
        if (s != GPIB_OK)
            break;
        buf[(*got)++] = b;
        if (eoi)
            *eoi_seen = true;
        if ((eoi && stop_eoi) || (stop_char >= 0 && b == stop_char))
            break;
    }
    gpib_idle();
    return s;
}
