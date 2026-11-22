/* board_id.c: which GPiBridge, from GP29's three readings.  See board_id.h,
 * and firmware/BOARD_ID.md for the table's reserved values. */
#include "board_id.h"
#include <stdio.h>

/* The values given out so far.  Adding a board: a line here, and its row in
 * BOARD_ID.md.  A value never changes its meaning once a board carries it. */
const board_id_entry board_ids[] = {
    {320, false, 'B', true, "R27 10k (up), R28 4.7k (down)"},     /* 4.7 / 14.7 = 0.3197 */
    {680, true, 'B', false, "R27 4.7k (up), R28 10k (down)"},     /* 10 / 14.7 = 0.6803 */
};
const size_t board_ids_count = sizeof board_ids / sizeof board_ids[0];

#define FULL 4096u
/* A bare pin swings with the pad's pull from end to end; a divider of 5 k or
 * less, against the pad's 50-80 k, by under 15 % of full scale (10 k / 10 k
 * against 30 k at the very worst: 0.47 V).  Between the two: odd. */
#define SWING_BARE (FULL * 60u / 100u)
#define SWING_DIVIDER (FULL * 25u / 100u)
#define SLACK 40u                         /* ADC noise and offset, in counts */
/* a ratio this close to an end is one resistor open or the pin shorted, never a value.
 * This, not the swing, is what catches one resistor open: rev B's R28 open leaves R27's
 * 10 k against the pad's pull, a swing of 17-25 % (as much as a divider may show) */
#define END_MILLI 50u

static uint16_t milli(uint16_t code) { return (uint16_t)(((uint32_t)code * 1000u + FULL / 2) / FULL); }

board_id_reading board_id_classify(uint16_t up, uint16_t down, uint16_t none)
{
    board_id_reading r = {ID_ODD, milli(none), NULL};
    int swing = (int)up - (int)down;
    if (swing > (int)SWING_BARE) {
        r.kind = ID_NONE;
        r.milli = 0;
        return r;
    }
    if (swing < 0 || swing > (int)SWING_DIVIDER)
        return r;                         /* the pulls moved it, but not like a bare pin */
    if (none + SLACK < down || none > up + SLACK)
        return r;                         /* with no pull it should lie between the two */
    if (r.milli < END_MILLI || r.milli > 1000u - END_MILLI)
        return r;
    for (size_t i = 0; i < board_ids_count; i++) {
        int d = (int)r.milli - (int)board_ids[i].milli;
        if (d >= -BOARD_ID_WINDOW && d <= BOARD_ID_WINDOW) {
            r.kind = ID_KNOWN;
            r.entry = &board_ids[i];
            return r;
        }
    }
    r.kind = ID_UNKNOWN;
    return r;
}

bool board_id_agrees(bool lite, const board_id_reading *id)
{
    return id->kind != ID_KNOWN || id->entry->lite == lite;
}

char board_id_rev(const board_id_reading *id)
{
    switch (id->kind) {
    case ID_NONE: return 'A';
    case ID_KNOWN: return id->entry->rev;
    default: return '?';
    }
}

bool board_id_has_rails(const board_id_reading *id) { return id->kind == ID_KNOWN || id->kind == ID_UNKNOWN; }

void board_id_name(char *out, size_t n, bool r21_known, bool lite, const board_id_reading *id)
{
    char rev = board_id_rev(id);
    if (!r21_known) {
        snprintf(out, n, "unknown (R21 not read) rev %c", rev);
        return;
    }
    if (!board_id_agrees(lite, id)) {
        snprintf(out, n, "unknown (R21 and GP29 disagree) rev %c", rev);
        return;
    }
    const char *family = lite ? "GPiBridge Lite" : "GPiBridge";
    if (id->kind == ID_UNKNOWN)
        snprintf(out, n, "%s rev ? (ID 0.%03u)", family, (unsigned)id->milli);
    else if (id->kind == ID_ODD)
        snprintf(out, n, "%s rev ? (ID odd: %u.%03u)", family, (unsigned)(id->milli / 1000), (unsigned)(id->milli % 1000));
    else
        snprintf(out, n, "%s rev %c", family, rev);
}
