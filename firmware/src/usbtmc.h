/* usbtmc.h: the adapter as a USB test-and-measurement device (USBTMC 1.0 with the USB488
 * subclass 1.0), so that a VISA sees the instrument itself: `USB0::0x1209::...::INSTR`,
 * and Linux `/dev/usbtmcN`.  It is on only after "++t usbtmc 1" (prologix.h).
 *
 * One instrument at a time, at this interface's own address: the saved `++addr` at the
 * start, then whatever "++addr" sets when it comes in through this interface.  The serial
 * port's ++addr is the serial port's: a program there changing it does not move a VISA
 * program's instrument (until 0.6.0 they shared one, live).  To make an address the one
 * this interface starts with, save it as ++addr on the serial port.  What the host sends
 * becomes:
 *
 *   DEV_DEP_MSG_OUT            the bytes to the instrument, as they are, EOI on the last
 *                              when the host marks the end of the message (EOM)
 *   REQUEST_DEV_DEP_MSG_IN     the instrument addressed to talk; its bytes back until EOI,
 *                              until the host's TermChar if it enabled one, or until the
 *                              host's size, the rest following in the next transfer
 *   TRIGGER                    Group Execute Trigger (GET)
 *   INITIATE_CLEAR             Selected Device Clear (SDC)
 *   READ_STATUS_BYTE           a serial poll, by the main loop; the byte on the interrupt
 *                              endpoint with the request's tag, 0 in the control answer
 *                              (USB488 4.3.1)
 *   REN_CONTROL, GO_TO_LOCAL,  the REN line; GTL to the instrument; LLO
 *   LOCAL_LOCKOUT
 *   the instrument's SRQ       a serial poll, and its status byte on the interrupt endpoint:
 *                              once a program uses the instrument through this interface,
 *                              and not while the serial port has used ++srq or ++spoll in
 *                              the last 10 s (its own SRQ handling would find the byte gone)
 *
 * A message that begins "++" is not for the instrument: it is a line for the adapter
 * itself, carried out as if typed on the serial port (prologix_inband), and its answer is
 * the next message read.  So a VISA program alone can set the address ("++addr 12"), ask
 * "++ver" or "++t status", and the transport can be tested with no instrument at all.  No
 * instrument message begins with two plus signs.
 *
 * Waiting.  A read with no answer yet is not an error here: the instrument stays addressed
 * to talk and the request stays open for as long as the host waits (its own timeout), and
 * ends when the host aborts it, clears, or sends a new message.  Once the first byte has
 * come, `++read_tmo_ms` without another ends the message, as if EOI had come: an
 * instrument that sends no EOI (an HP 5370B) still gets its answer to the host.  With the
 * bus off, or nobody on it at all, a read is answered at once with an empty message.
 *
 * This file knows no USB stack and no SDK: packets and requests come in through the
 * functions below, and go out through tmc_io (usbtmc_usb.c on the board; a pretended host
 * in firmware/test/test_usbtmc.c).  The bus work happens only in tmc_out_packet() and
 * tmc_task(), which the main loop calls when the bus is free; tmc_control(), which runs
 * inside the USB stack, never touches the bus.
 *
 * Waiting, and the serial port.  A read still waiting for its first byte is given up when
 * the serial port uses the bus (tmc_bus_taken), and answered empty when the bus goes off.
 */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define TMC_PACKET 64           /* full-speed bulk packets */
#define TMC_DATA_MAX 2048       /* the most answer bytes in one Bulk-IN transfer */

typedef struct {
    /* Queue one whole Bulk-IN transfer (header and data); the USB side adds the empty
     * packet a transfer needs when its length is a multiple of the packet size. */
    void (*in_send)(const uint8_t *data, size_t n);
    bool (*in_busy)(void);                  /* that transfer has not all gone to the host yet */
    void (*out_halt)(void);                 /* halt Bulk-OUT: a bad header, a clear, an abort */
    bool (*notify)(uint8_t b1, uint8_t b2); /* two bytes on the interrupt endpoint; false: still busy with the last */
    void (*identify)(int seconds);          /* INDICATOR_PULSE: flash the LEDs */
    void (*log)(const char *json);          /* an error for the console; may be NULL */
    /* The bTag of a Bulk-OUT header packet that has come but not been taken yet (it waits for
     * the main loop); -1 if none.  May be NULL. */
    int (*out_waiting_tag)(void);
    uint64_t (*us)(void);                   /* a clock, microseconds */
} tmc_io;

void tmc_init(const tmc_io *io);
void tmc_reset(void);                       /* USB reset, or a new configuration: forget everything */
void tmc_out_packet(const uint8_t *p, size_t n);   /* the next Bulk-OUT packet */
void tmc_out_cleared(void);                 /* the host cleared Bulk-OUT's halt */
void tmc_task(void);                        /* the main loop, whenever the bus is ours to use */
/* A class request to the interface or its endpoints.  The answer goes into `resp` (room for
 * 24 bytes) and its length is returned; -1: not ours, stall it. */
int tmc_control(uint8_t bmRequestType, uint8_t bRequest, uint16_t wValue, uint16_t wIndex, uint16_t wLength,
                uint8_t *resp);
/* In the middle of a message on the bus (the instrument addressed, more to come): nobody
 * else may use the bus meanwhile.  Only waiting for an answer's first byte is not that: */
bool tmc_holds_bus(void);
void tmc_yield(void);                       /* ... then let go of the talker; the wait takes it up again */
void tmc_break(void);                       /* give up whatever is under way on the bus (the host stopped half-way) */
void tmc_bus_taken(void);                   /* the serial port has just used the bus: a waiting read is given up */
int tmc_address(void);                      /* this interface's instrument's primary address */
bool tmc_used(void);                        /* the host has spoken to the interface since it was configured */

/* test_usbtmc.c: a mistake built in on purpose, which the tests must catch (0: none) */
extern int tmc_fault;
enum { TMC_FAULT_NO_EOI = 1, TMC_FAULT_TAG, TMC_FAULT_NO_EOM, TMC_FAULT_SRQ_LOST, TMC_FAULT_COUNT };
