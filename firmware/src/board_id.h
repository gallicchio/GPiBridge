/* board_id.h: which GPiBridge the firmware is on, decided at every start.
 *
 * Two things on the board say it (firmware/BOARD_ID.md is the contract every
 * future board keeps):
 *
 *   R21 on DC (GPIO19), every board since rev A: 10 k to 3.3 V on GPiBridge,
 *   1 k to ground on GPiBridge Lite.  It says which pin layer is safe: the
 *   transceivers', or the Lite's open-drain pins.  hal_rp2350.c reads it with
 *   the pad's pull-down, then its pull-up: a pin that follows the pull has no R21.
 *
 *   GP29 (ADC3), from rev B on: a divider from 3.3 V (the upper resistor) to
 *   ground (the lower one).  Its ratio, lower / (upper + lower), names the
 *   board.  Rev A has nothing on GP29: the pin follows the pad's own pull.
 *
 * The ADC's reference is the same 3.3 V rail, so the ratio does not depend on
 * the rail.  GP29 is read three times, the input buffer off throughout
 * (RP2350-E9): with the pad's pull-up, with its pull-down, and with neither.
 * A divider (at most 5 k seen from the pin, against the pad's 50-80 k) moves
 * little with the pull; a bare pin goes from one end to the other.
 *
 * Nothing here touches the hardware: hal_rp2350.c takes the readings, and
 * test/test_board.c checks this against every resistor and pull tolerance.
 */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* One assigned value of the GP29 divider. */
typedef struct {
    uint16_t milli;          /* the ratio, lower / (upper + lower), in thousandths */
    bool lite;               /* the board it names is a GPiBridge Lite (R21 must agree) */
    char rev;                /* 'B', 'C', ... */
    bool bus5v;              /* GP27 carries +5V_GPIB / 2: the transceivers' 5 V can be checked */
    const char *parts;       /* "R27 10k (up), R28 4.7k (down)" */
} board_id_entry;

extern const board_id_entry board_ids[];
extern const size_t board_ids_count;

#define BOARD_ID_WINDOW 25   /* thousandths either side of an assigned ratio */

typedef enum {
    ID_NONE,                 /* GP29 follows the pad's pull: nothing there (rev A) */
    ID_KNOWN,                /* a divider whose ratio this image knows */
    ID_UNKNOWN,              /* a divider, but a ratio this image does not know: a newer board */
    ID_ODD,                  /* neither: a resistor open or shorted, or something else on the pin */
} board_id_kind;

typedef struct {
    board_id_kind kind;
    uint16_t milli;          /* the ratio with no pull (ID_KNOWN, ID_UNKNOWN, ID_ODD) */
    const board_id_entry *entry;   /* ID_KNOWN */
} board_id_reading;

/* GP29's three 12-bit readings: pad pull-up, pad pull-down, no pull */
board_id_reading board_id_classify(uint16_t up, uint16_t down, uint16_t none);

/* The board's name, as ++t status, ++t info and the bus capture give it:
 *   "GPiBridge rev A", "GPiBridge Lite rev B",
 *   "GPiBridge rev ? (ID 0.405)"          a newer board than this image knows
 *   "GPiBridge rev ? (ID odd: 0.998)"     GP29 reads like neither
 *   "unknown (R21 not read) rev B"        R21 missing or open: off the bus
 *   "unknown (R21 and GP29 disagree) rev B"
 * r21_known: R21 read high or low; lite: it read low. */
void board_id_name(char *out, size_t n, bool r21_known, bool lite, const board_id_reading *id);

/* Does this board's R21 agree with what its ID says?  (Always, for an ID this
 * image does not know: then R21 alone says which board.) */
bool board_id_agrees(bool lite, const board_id_reading *id);

/* The revision letter: 'A' (no ID), the entry's, or '?' */
char board_id_rev(const board_id_reading *id);

/* Does the board measure its rails on GP26-28 (every board with a divider on GP29,
 * by the contract), and GP27 its transceivers' 5 V (every GPiBridge with one)? */
bool board_id_has_rails(const board_id_reading *id);
