/* usb_descriptors.h: the choices the USB descriptors make at start-up. */
#pragma once
#include <stdbool.h>

/* before tusb_init(): one serial port (as a Prologix), or two with the console; and the
 * USB test-and-measurement interface: 0 none, 1 after them, 2 before them (interface 0) */
void usb_descriptors_init(bool with_console, int usbtmc);
/* the GPIB serial port's DSR and DCD, as the host sees them; false: not sent yet, try again */
bool usb_serial_state(bool dsr_dcd);
uint8_t usb_cdc_notif_ep(unsigned port);   /* the notification endpoint of serial port 0 (GPIB) or 1 (console) */
