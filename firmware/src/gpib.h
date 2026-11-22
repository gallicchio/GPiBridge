/* gpib.h: IEEE-488.1 as the system controller sees it.
 *
 * The three-wire handshake in C, line by line, over gpib_hal.h.  Every wait
 * has a timeout; nothing here can hang the firmware.  The engine is the
 * controller in charge and the only system controller on the bus (it owns
 * IFC and REN), as a Prologix in controller mode is.
 */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "gpib_hal.h"

typedef enum {
    GPIB_OK = 0,
    GPIB_TIMEOUT,          /* a handshake line did not move in time */
    GPIB_NO_LISTENER,      /* we would talk, but nobody is listening (NRFD and NDAC both released) */
    GPIB_OFF,              /* the transceivers are unpowered, or the lines are lent to "++t raw" */
} gpib_status;

const char *gpib_status_name(gpib_status s);

/* interface messages (IEEE 488.1 table, the bytes sent with ATN) */
enum {
    GPIB_GTL = 0x01, GPIB_SDC = 0x04, GPIB_PPC = 0x05, GPIB_GET = 0x08, GPIB_TCT = 0x09,
    GPIB_LLO = 0x11, GPIB_DCL = 0x14, GPIB_PPU = 0x15, GPIB_SPE = 0x18, GPIB_SPD = 0x19,
    GPIB_LAD = 0x20, GPIB_UNL = 0x3f, GPIB_TAD = 0x40, GPIB_UNT = 0x5f, GPIB_SAD = 0x60,
};

typedef struct {
    uint32_t bytes_out, bytes_in, timeouts, no_listener;
    uint32_t refused;      /* starts that found another controller on the bus and stood back */
    uint32_t no_supply;    /* starts whose 5 V never came, and times it went while on (rev B on) */
    uint32_t commands;     /* times something was addressed or commanded (ATN): who used the bus, and when */
} gpib_counters;

extern gpib_counters gpib_count;
extern uint32_t gpib_timeout_us;        /* each handshake step's limit (++read_tmo_ms sets it) */
extern uint8_t gpib_my_address;         /* ours, when we address ourselves to talk or listen */

/* Power up released, look for another controller, become system controller,
 * IFC.  False, with the bus off again and nothing ever asserted, if somebody
 * else holds ATN, REN or IFC; force skips the look (a bus with a line stuck). */
bool gpib_start(bool force);
bool gpib_busy(void);                   /* the last start stood back for another controller */
/* Why the bus is off after a start that did not take it (or after gpib_watch): one line of
 * text for the log and ++t status; NULL when the last start took it */
const char *gpib_refusal(void);
/* On the bus, and the transceivers' 5 V gone (a board that can see it, rev B on): let go
 * at once and power off.  True if it did.  For the main loop, between transfers; within a
 * transfer every wait on the bus looks too, about every 10 ms, and ends it with GPIB_OFF. */
bool gpib_watch(void);
bool gpib_supply_failed(void);          /* the bus is off because the transceivers' 5 V did not come, or went */
void gpib_stop(void);                   /* release everything, power off */
bool gpib_powered(void);
/* bring-up: the lines by hand, in one of the transceivers' four roles
 * (gpib_hal.h); the engine stands down until gpib_start() or gpib_stop() */
void gpib_raw(raw_role role);
bool gpib_is_raw(void);
void gpib_ifc(void);                    /* interface clear: 150 us, as a Prologix does */
void gpib_ren(bool on);
bool gpib_srq(void);

/* bytes with ATN asserted: addressing and interface messages */
gpib_status gpib_command(const uint8_t *cmd, size_t n);
/* streaming: address `pad` to listen and talk to it a byte at a time ... */
gpib_status gpib_talk_start(int pad, int sad);
gpib_status gpib_talk_byte(uint8_t b, bool eoi);
/* ... or address it to talk and listen a byte at a time; gpib_idle() ends either */
gpib_status gpib_listen_start(int pad, int sad);
gpib_status gpib_listen_byte(uint8_t *b, bool *eoi);
/* Addressed to talk (gpib_listen_start), is the instrument offering a byte now?  Tells it we
 * are ready (NRFD released) and looks, without waiting: if not, NRFD stays released, so the
 * byte may come at any time and gpib_listen_byte() then takes it.  For a caller that must
 * not sit in a wait: a USBTMC read stays open for as long as the host likes (usbtmc.c). */
bool gpib_listen_ready(void);
/* address `pad` (and `sad` if >= 0) to listen, us to talk; then send data */
gpib_status gpib_send_to(int pad, int sad, const uint8_t *data, size_t n, bool eoi_last);
/* address `pad` to talk, us to listen; read until EOI (if stop_eoi), the byte
 * `stop_char` (if >= 0), `max` bytes, or a timeout between bytes */
gpib_status gpib_receive_from(int pad, int sad, uint8_t *buf, size_t max, size_t *got,
                              bool stop_eoi, int stop_char, bool *eoi_seen);
/* serial poll one device: its status byte */
gpib_status gpib_serial_poll(int pad, int sad, uint8_t *status);
/* bring the bus to idle after a transfer: ATN asserted, untalk, unlisten */
void gpib_idle(void);
