/* usbtmc_usb.h: usbtmc.c's USB side on the board (usbtmc_usb.c). */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* The functions usbtmc.h's tmc_io wants from USB (main.c adds the LEDs, the log, the clock). */
void tmc_usb_in_send(const uint8_t *data, size_t n);
bool tmc_usb_in_busy(void);
void tmc_usb_out_halt(void);
bool tmc_usb_notify(uint8_t b1, uint8_t b2);
int tmc_usb_out_waiting_tag(void);      /* a Bulk-OUT header packet that waits for the main loop: its bTag; else -1 */
/* The main loop: the packet that has come, if any, and the bus work, when `bus_ours` (no
 * "++" line is streaming to the instrument); then Bulk-OUT is made ready for the next. */
bool tmc_usb_task(bool bus_ours);       /* true: a packet was taken, or an answer sent */
bool tmc_usb_open(void);                /* the host has configured the interface */
bool tmc_usb_waiting(void);             /* a packet has come and waits for the bus */
void tmc_usb_enable(void);              /* before tusb_init(): the interface is in the descriptors */
/* The failsafe's test ("++t usbtmc fault"): refuse the interface when the host configures it,
 * as a descriptor mistake would, so that USB never comes up with it. */
void tmc_usb_refuse(void);
