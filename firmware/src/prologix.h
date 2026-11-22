/* prologix.h: the Prologix GPIB-USB "++" command set, controller mode, over
 * a byte stream (the USB serial port "GPiBridge GPIB").
 *
 * As the Prologix manual (6.0, datasheets/) describes it: input is gathered
 * into lines ended by an unescaped CR or LF; ESC escapes CR, LF, ESC and '+'
 * (and unescaped ones are dropped); a line starting with "++" is a command,
 * any other line goes to the instrument at ++addr with the ++eos terminator,
 * EOI on its last byte if ++eoi is 1, and, with ++auto 1, is followed by a
 * read until EOI.
 *
 * A data line longer than the line buffer is passed on as it arrives, so an
 * upload of any length goes through, EOI on its last byte.
 *
 * GPiBridge's own commands start "++t " (++t help lists them); ++ver says
 * "GPiBridge", or Prologix's string after "++t compat 1" for software that
 * insists.  "++t console 1" adds the second USB serial port (JSON console)
 * and reconnects; by default there is one port, as on a Prologix.
 * "++t usbtmc 1" (or 2) adds a USB test-and-measurement interface (usbtmc.h)
 * and reconnects; a "++" line may also come in through it (prologix_inband).
 */
#pragma once
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint8_t pad;            /* 0-30 */
    int8_t sad;             /* -1 none, else 0-30 (++addr takes 96-126) */
    bool autoread;
    bool eoi;
    uint8_t eos;            /* 0 CR LF, 1 CR, 2 LF, 3 none */
    bool eot_enable;
    uint8_t eot_char;
    uint16_t read_tmo_ms;   /* 1-3000 */
    bool compat_ver;        /* ++ver answers as a Prologix */
    bool console_port;      /* a second USB serial port, "console" (++t console 1); off: one port, as a Prologix */
    bool manual_start;      /* ++t autostart 0: off the bus when the host configures us, until "++t power 1" */
    uint8_t usbtmc;         /* ++t usbtmc: 0 none; a USBTMC/USB488 interface (usbtmc.h) 1 after the serial port,
                               which stays interface 0; 2 before it, as interface 0, for hosts that look only there */
} prologix_config;
/* The settings in flash are this struct, kept if its size is unchanged.  usbtmc took the
 * byte that was padding (and so 0, off) in every setting saved before 0.5.0: a board keeps
 * its settings over that update, "++t autostart 0" among them.  A new field that changes
 * the size sends every board back to the defaults, on the bus: don't, without thinking. */
static_assert(sizeof(prologix_config) == 14, "saved settings would be dropped: see above");
static_assert(offsetof(prologix_config, usbtmc) == 13, "usbtmc must sit in the old padding byte");

typedef struct {
    void (*write)(const uint8_t *data, size_t n);   /* to the host */
    void (*flush)(void);
    void (*save)(const prologix_config *cfg);       /* ++savecfg: to flash */
    void (*reboot)(bool bootsel);                    /* ++rst, ++t bootsel */
    void (*log)(const char *json);                   /* the console, for ++t trace */
    void (*status_extra)(char *json, size_t n);      /* more ++t status fields: ',"key":value...' */
    void (*capture)(const char *what);               /* ++t capture start|stop|status|dump */
    void (*info)(char *json, size_t n);              /* ++t info: the chip's own facts, ',"key":value...' */
    void (*identify)(int seconds);                   /* ++t identify: flash the LEDs (0 stops) */
    void (*crash)(void);                             /* ++t crash: hang, to test the watchdog's failsafe */
    /* The host's input still in the USB buffer: its next byte (-1: none), and drop that byte.
     * A read that the host has given up on stops for it (REVB.md 2.15). NULL: never. */
    int (*host_peek)(void);
    void (*host_drop)(void);
    bool (*must_stop)(void);                         /* a reboot is due: a read under way ends */
    void (*compat)(bool on);                         /* ++t compat changed: the serial port's DSR and DCD */
    void (*usbtmc_fault)(void);                      /* ++t usbtmc fault: reboot with a USBTMC interface that fails */
} prologix_io;

extern prologix_config prologix_cfg;

void prologix_init(const prologix_io *io, const prologix_config *saved);   /* saved may be NULL */
void prologix_input(const uint8_t *data, size_t n);
void prologix_defaults(prologix_config *cfg);
/* A "++" line that came some other way than the serial port (a USBTMC message, usbtmc.c):
 * `text` is the line with its "++" (n bytes, no line end needed); it is carried out as if
 * typed, and what it answers goes into `out` (at most `max` bytes) instead of to the serial
 * port.  Returns the answer's length.  The line being typed on the serial port is untouched. */
/* `pad` and `sad` (may be NULL): the caller's own address, which "++addr" in that line
 * reads and sets, never saved as the serial port's; every other command uses it too. */
size_t prologix_inband(const char *text, size_t n, uint8_t *out, size_t max, uint8_t *pad, int8_t *sad);
/* The serial port has asked ++srq or ++spoll in the last 10 s: it is looking after SRQ */
bool prologix_srq_recent(void);
/* A data line longer than the buffer is on its way to the instrument, which is addressed
 * and waiting for the rest: nobody else may use the bus until the line ends. */
bool prologix_streaming(void);
void prologix_abandon(void);            /* ... or until it is given up: the rest of that line is dropped */
