/* test_board.c: which board, from R21 and GP29 (src/board_id.c), on a PC.
 *
 * GP29's three readings are computed from the resistors, the pad's pull and the
 * ADC's own errors, at every corner of their tolerances:
 *   resistors 1 % (BOARD_ID.md asks for 1 %), the pad's pulls 30-80 k (the
 *   RP2350 datasheet gives 50 k nominal), the ADC's offset +-10 counts and gain
 *   +-1 %, the 3.3 V rail 3.23-3.37 V (it cancels: the ADC's reference is the
 *   same rail; it is varied anyway).
 * What must hold:
 *   - every assigned ID reads as itself, never as another;
 *   - every reserved value (BOARD_ID.md: the revisions to come) reads as a board
 *     this image does not know, within 15 thousandths of its value, never as an
 *     assigned one;
 *   - a bare pin (rev A) reads as no ID, whatever it floats at with no pull;
 *   - a resistor open, the pin shorted, or a read with the input buffer on
 *     (RP2350-E9) reads as odd: never as rev A, never as a value;
 *   - the names the firmware gives each case;
 * and the saved settings' layout, which every firmware since 0.4.0 shares
 * (prologix.h): a field never moves, so a board keeps its settings across an
 * update either way.
 */
#include "../src/board_id.h"
#include "../src/prologix.h"
#include <math.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>

static int failures, checks;
#define CHECK(cond, ...)                                     \
    do {                                                     \
        checks++;                                            \
        if (!(cond)) {                                       \
            failures++;                                      \
            printf("FAIL %s:%d: ", __FILE__, __LINE__);      \
            printf(__VA_ARGS__);                             \
            printf("\n");                                    \
        }                                                    \
    } while (0)

#define OPEN 0.0                         /* a resistor not fitted */

/* The pin's voltage: the divider (either side may be open), and the pad's pull
 * (+1 up, -1 down, 0 none) */
static double volts(double upper, double lower, double pull_ohms, int pull, double rail)
{
    double g = 0, i = 0;
    if (upper > 0) {
        g += 1 / upper;
        i += rail / upper;
    }
    if (lower > 0)
        g += 1 / lower;
    if (pull > 0) {
        g += 1 / pull_ohms;
        i += rail / pull_ohms;
    } else if (pull < 0) {
        g += 1 / pull_ohms;
    }
    return g > 0 ? i / g : NAN;
}

static uint16_t code(double v, double rail, double offset, double gain)
{
    double c = v / rail * 4096.0 * (1 + gain) + offset;
    if (c < 0)
        c = 0;
    if (c > 4095)
        c = 4095;
    return (uint16_t)(c + 0.5);
}

static board_id_reading read_pair(double upper, double lower, double pull_ohms, double rail, double offset, double gain)
{
    uint16_t up = code(volts(upper, lower, pull_ohms, +1, rail), rail, offset, gain);
    uint16_t down = code(volts(upper, lower, pull_ohms, -1, rail), rail, offset, gain);
    double vn = volts(upper, lower, pull_ohms, 0, rail);
    uint16_t none = isnan(vn) ? 1700 : code(vn, rail, offset, gain);
    return board_id_classify(up, down, none);
}

/* Every corner of the tolerances: calls back with each reading and the nominal ratio */
typedef void (*corner_fn)(board_id_reading r, double nominal, const char *what);
static int corners;
static void every_corner(double upper, double lower, double tol, const char *what, corner_fn fn)
{
    static const double pulls[] = {30e3, 50e3, 80e3}, rails[] = {3.23, 3.30, 3.37}, offsets[] = {-10, 0, 10},
                        gains[] = {-0.01, 0, 0.01};
    double nominal = lower / (upper + lower);
    for (int su = -1; su <= 1; su++)
        for (int sl = -1; sl <= 1; sl++)
            for (size_t p = 0; p < 3; p++)
                for (size_t r = 0; r < 3; r++)
                    for (size_t o = 0; o < 3; o++)
                        for (size_t g = 0; g < 3; g++) {
                            corners++;
                            fn(read_pair(upper * (1 + su * tol), lower * (1 + sl * tol), pulls[p], rails[r], offsets[o],
                                         gains[g]),
                               nominal, what);
                        }
}

static const board_id_entry *want_entry;
static int worst_off;
static void expect_known(board_id_reading r, double nominal, const char *what)
{
    CHECK(r.kind == ID_KNOWN && r.entry == want_entry, "%s: read as kind %d, %s (0.%03u)", what, (int)r.kind,
          r.entry ? r.entry->parts : "-", r.milli);
    int off = abs((int)r.milli - (int)lrint(nominal * 1000));
    if (off > worst_off)
        worst_off = off;
}

static void expect_unknown(board_id_reading r, double nominal, const char *what)
{
    int off = abs((int)r.milli - (int)lrint(nominal * 1000));
    CHECK(r.kind == ID_UNKNOWN && off <= 15, "%s: read as kind %d, 0.%03u (nominal %.3f)", what, (int)r.kind, r.milli,
          nominal);
    if (off > worst_off)
        worst_off = off;
}

static void expect_odd(board_id_reading r, double nominal, const char *what)
{
    (void)nominal;
    CHECK(r.kind == ID_ODD, "%s: read as kind %d (0.%03u), not odd", what, (int)r.kind, r.milli);
}

static void name_is(bool r21, bool lite, board_id_reading id, const char *want)
{
    char got[64];
    board_id_name(got, sizeof got, r21, lite, &id);
    CHECK(!strcmp(got, want), "named \"%s\", not \"%s\"", got, want);
}

int main(void)
{
    /* ---- the assigned IDs ---- */
    for (size_t i = 0; i < board_ids_count; i++) {
        const board_id_entry *e = &board_ids[i];
        double upper = 10e3, lower = 10e3 * e->milli / (1000.0 - e->milli);   /* the entry's own pair, below */
        if (e->milli == 320)
            upper = 10e3, lower = 4.7e3;
        else if (e->milli == 680)
            upper = 4.7e3, lower = 10e3;
        want_entry = e;
        worst_off = 0;
        every_corner(upper, lower, 0.01, e->parts, expect_known);
        printf("rev %c%s (%s): read as itself at every corner, at most %d thousandths off (window %d)\n", e->rev,
               e->lite ? " Lite" : "", e->parts, worst_off, BOARD_ID_WINDOW);
    }

    /* ---- the reserved values: a newer board, which this image does not know ---- */
    static const struct {
        double upper, lower;
        const char *what;
    } reserved[] = {
        {10e3, 3.3e3, "rev C (10k / 3.3k)"}, {3.3e3, 10e3, "rev C Lite (3.3k / 10k)"},
        {10e3, 6.8e3, "rev D (10k / 6.8k)"}, {6.8e3, 10e3, "rev D Lite (6.8k / 10k)"},
        {10e3, 2.2e3, "rev E (10k / 2.2k)"}, {2.2e3, 10e3, "rev E Lite (2.2k / 10k)"},
        {10e3, 1.2e3, "rev F (10k / 1.2k)"}, {1.2e3, 10e3, "rev F Lite (1.2k / 10k)"},
        {10e3, 10e3, "a third kind of board (10k / 10k)"},
    };
    worst_off = 0;
    for (size_t i = 0; i < sizeof reserved / sizeof reserved[0]; i++)
        every_corner(reserved[i].upper, reserved[i].lower, 0.01, reserved[i].what, expect_unknown);
    printf("%zu reserved values: each read as a board this image does not know, at most %d thousandths off\n",
           sizeof reserved / sizeof reserved[0], worst_off);

    /* ---- rev A: nothing on GP29.  With no pull it floats anywhere ---- */
    static const double pulls[] = {30e3, 50e3, 80e3};
    for (size_t p = 0; p < 3; p++)
        for (int n = 0; n <= 4095; n += 455) {
            uint16_t up = code(volts(OPEN, OPEN, pulls[p], +1, 3.3), 3.3, 0, 0);
            uint16_t down = code(volts(OPEN, OPEN, pulls[p], -1, 3.3), 3.3, 0, 0);
            board_id_reading r = board_id_classify(up, down, (uint16_t)n);
            CHECK(r.kind == ID_NONE, "a bare pin (floating at %d) read as kind %d", n, (int)r.kind);
        }

    /* ---- faults: odd, never rev A, never a value ---- */
    every_corner(10e3, OPEN, 0.01, "GPiBridge rev B, R28 open", expect_odd);
    every_corner(OPEN, 4.7e3, 0.01, "GPiBridge rev B, R27 open", expect_odd);
    every_corner(4.7e3, OPEN, 0.01, "Lite rev B, R28 open", expect_odd);
    every_corner(OPEN, 10e3, 0.01, "Lite rev B, R27 open", expect_odd);
    CHECK(board_id_classify(0, 0, 0).kind == ID_ODD, "GP29 shorted to ground");
    CHECK(board_id_classify(4095, 4095, 4095).kind == ID_ODD, "GP29 shorted to 3.3 V");
    /* RP2350-E9: a bare pin read with its input buffer on sits at 2.2 V on the pull-down */
    CHECK(board_id_classify(4095, code(2.2, 3.3, 0, 0), 1700).kind == ID_ODD, "a bare pin read with the buffer on");

    /* ---- names ---- */
    board_id_reading none = board_id_classify(4095, 0, 1700);
    board_id_reading b = read_pair(10e3, 4.7e3, 50e3, 3.3, 0, 0), bl = read_pair(4.7e3, 10e3, 50e3, 3.3, 0, 0);
    board_id_reading future = read_pair(10e3, 6.8e3, 50e3, 3.3, 0, 0), odd = board_id_classify(4095, 3412, 4095);
    name_is(true, false, none, "GPiBridge rev A");
    name_is(true, true, none, "GPiBridge Lite rev A");
    name_is(false, true, none, "unknown (R21 not read) rev A");
    name_is(true, false, b, "GPiBridge rev B");
    name_is(true, true, bl, "GPiBridge Lite rev B");
    name_is(false, false, b, "unknown (R21 not read) rev B");
    name_is(true, true, b, "unknown (R21 and GP29 disagree) rev B");
    name_is(true, false, bl, "unknown (R21 and GP29 disagree) rev B");
    name_is(true, false, future, "GPiBridge rev ? (ID 0.405)");
    name_is(true, true, future, "GPiBridge Lite rev ? (ID 0.405)");
    name_is(true, false, odd, "GPiBridge rev ? (ID odd: 1.000)");
    CHECK(board_id_agrees(true, &future) && board_id_agrees(false, &future), "a board this image does not know: R21 decides");
    CHECK(!board_id_agrees(false, &bl) && board_id_agrees(true, &bl), "the Lite's ID against R21");
    CHECK(board_id_has_rails(&b) && board_id_has_rails(&future) && !board_id_has_rails(&none) && !board_id_has_rails(&odd),
          "which boards measure their rails");
    CHECK(b.entry->bus5v && !bl.entry->bus5v, "GP27 carries the transceivers' 5 V on GPiBridge rev B, not on the Lite");

    /* ---- the saved settings: the layout every firmware since 0.4.0 reads and writes ---- */
    static const struct {
        const char *field;
        size_t at, want;
    } layout[] = {
        {"pad", offsetof(prologix_config, pad), 0},
        {"sad", offsetof(prologix_config, sad), 1},
        {"autoread", offsetof(prologix_config, autoread), 2},
        {"eoi", offsetof(prologix_config, eoi), 3},
        {"eos", offsetof(prologix_config, eos), 4},
        {"eot_enable", offsetof(prologix_config, eot_enable), 5},
        {"eot_char", offsetof(prologix_config, eot_char), 6},
        {"read_tmo_ms", offsetof(prologix_config, read_tmo_ms), 8},     /* byte 7: padding, the last free byte */
        {"compat_ver", offsetof(prologix_config, compat_ver), 10},
        {"console_port", offsetof(prologix_config, console_port), 11},
        {"manual_start", offsetof(prologix_config, manual_start), 12},  /* ++t autostart 0 */
        {"usbtmc", offsetof(prologix_config, usbtmc), 13},              /* 0.5.0: was padding (0) before */
    };
    for (size_t i = 0; i < sizeof layout / sizeof layout[0]; i++)
        CHECK(layout[i].at == layout[i].want, "settings: %s at byte %zu, saved at byte %zu by 0.4.x-0.5.0",
              layout[i].field, layout[i].at, layout[i].want);
    CHECK(sizeof(prologix_config) == 14, "settings: %zu bytes, 14 in every firmware since 0.4.0", sizeof(prologix_config));

    printf("board ID: %d checks over %d tolerance corners; %d failures\n", checks, corners, failures);
    return failures != 0;
}
