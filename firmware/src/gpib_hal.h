/* gpib_hal.h: the IEEE-488 bus as the engine (gpib.c) sees it.
 *
 * Every line is "asserted" (true) or "released" (false), whatever its polarity
 * on the wire (the bus is active low).  Two implementations:
 *   hal_rp2350.c     the boards: GPiBridge's GPIOs, SN75160B/SN75161B controls and
 *                    5 V switch, or GPiBridge Lite's open-drain pins (hal_lite())
 *   test/sim_bus.c   a simulated bus with scripted instruments, for the host tests
 *
 * Who drives what (SN75161B function table, DC and TE):
 *   controller (DC low):   we drive ATN, REN, IFC; SRQ is an input
 *   talking (TE high):     we drive DIO1-8, DAV, EOI; NRFD, NDAC are inputs
 *   listening (TE low):    we drive NRFD, NDAC; DIO1-8, DAV, EOI are inputs
 * hal_talk() changes direction in the order that never has the RP2354A and a
 * transceiver driving the same wire.
 */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef enum { L_EOI, L_DAV, L_NRFD, L_NDAC, L_IFC, L_REN, L_ATN, L_SRQ, L_COUNT } gpib_line;

bool hal_lite(void);                    /* GPiBridge Lite (no transceivers)? Read once from the board;
                                           also true for an unknown board: the layer that drives nothing high */
bool hal_board_known(void);             /* R21 read high or low, and GP29's ID (if any) agrees; false: stay off the bus */

/* ---- which board, read once before any pin is driven (board_id.h, BOARD_ID.md) ---- */
const char *hal_board_name(void);       /* "GPiBridge rev A", "GPiBridge Lite rev B", "GPiBridge rev ? (ID 0.405)", ... */
char hal_board_rev(void);               /* 'A', 'B', ...; '?': an ID this image does not know */
void hal_board_json(char *json, size_t n);   /* ',"rev":"B","id":"0.320","id_raw":[up,down,none]' for ++t info */

/* The board's own supplies, from rev B on (GP26 VBUS / 2, GP27 +5V_GPIB / 2, GP28 +1V1),
 * in millivolts, the ADC's reference taken as 3.3 V.  False: this board cannot measure
 * them (rev A).  bus5v_mv is -1 where there is no such rail to read (the Lite). */
typedef struct {
    int vbus_mv, bus5v_mv, v1v1_mv;
} hal_rails_mv;
bool hal_rails(hal_rails_mv *r);
/* After hal_power(true): has the transceivers' 5 V come up?  Waits for it a while.  True
 * at once on a board that cannot see it (rev A, the Lite, an ID this image does not know). */
bool hal_supply_up(void);
/* While powered: has it gone (a board that can see it, and knows it can)?  One quick look. */
bool hal_supply_lost(void);
int hal_bus5v_mv(void);                 /* the last reading behind either; -1: never read */
uint16_t hal_adc(unsigned input, unsigned samples);   /* the board only: the ADC's mean (input 4: the temperature) */
void hal_init(void);                    /* pins to their safe state; transceivers unpowered */
void hal_power(bool on);                /* 5 V to the transceivers (and the green BUS LED); the Lite: its BUS LED */
void hal_controller(bool on);           /* DC: controller drives ATN, REN, IFC */
void hal_talk(bool on);                 /* TE: talker drives DIO, DAV, EOI; listener NRFD, NDAC */
void hal_totem(bool on);                /* PE: DIO totem-pole (normal) or open collector (parallel poll) */
void hal_set(gpib_line line, bool asserted);
bool hal_get(gpib_line line);
void hal_data_out(uint8_t byte);        /* DIO1 = bit 0; a 1 bit is an asserted line */
uint8_t hal_data_in(void);
void hal_data_release(void);
uint64_t hal_us(void);                  /* microseconds since start */
void hal_delay_us(uint32_t us);
void hal_idle(void);                    /* while waiting on the bus: let USB run */

/* ---- bring-up: the board as sixteen wires ("++t raw", bringup.c) -------------
 * A role is one row of the transceivers' function tables: which lines this
 * board drives and which it reads.  Lines travel as a 16-bit mask, 1 =
 * asserted: DIO1-8 in bits 0-7, then RAW_BIT(L_xxx).
 *
 *   role          drives                          reads
 *   dev_listen    NRFD NDAC SRQ                   DIO DAV EOI ATN REN IFC
 *   dev_talk      DIO DAV SRQ                     ATN REN IFC NRFD NDAC
 *   ctrl_listen   NRFD NDAC ATN REN IFC           DIO DAV SRQ
 *   ctrl_talk     DIO DAV EOI ATN REN IFC         NRFD NDAC SRQ
 *
 * (EOI's direction follows ATN in dev_talk and ctrl_listen, so there it is
 * neither driven nor trusted.)  GPiBridge Lite's pins are the bus: every line
 * is driven (open-drain) and read in every role.  Two controllers on one bus
 * fight over ATN, REN and IFC: whoever drives this picks the roles. */
typedef enum { RAW_DEV_LISTEN, RAW_DEV_TALK, RAW_CTRL_LISTEN, RAW_CTRL_TALK, RAW_ROLES } raw_role;
#define RAW_BIT(line) (1u << (8 + (line)))
#define RAW_DATA 0x00ffu
void hal_raw_role(raw_role role);       /* let go of everything, turn the transceivers, then drive our lines released */
void hal_raw_end(void);                 /* let go of everything; the transceivers a listening device */
uint16_t hal_raw_drives(void);          /* the lines this board drives in its role */
uint16_t hal_raw_reads(void);           /* the lines whose pins show the bus in its role */
void hal_raw_set(uint16_t asserted);    /* assert these of the lines we drive, release the rest */
/* Every line as its pin reads it now (low = 1).  pull: the pads' pull on the
 * pins we do not drive while reading, +1 up, -1 down, 0 as they are.  A pin a
 * transceiver drives ignores the pull; an open joint follows it. */
uint16_t hal_raw_get(int pull);
