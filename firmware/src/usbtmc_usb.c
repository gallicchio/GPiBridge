/* usbtmc_usb.c: the USBTMC interface on TinyUSB: its endpoints and its control requests,
 * handed to usbtmc.c, which knows what they mean.
 *
 * A class driver of our own, not TinyUSB's (class/usbtmc, 0.18): that one never makes
 * Bulk-OUT ready again after a TRIGGER message, has no REN_CONTROL, GO_TO_LOCAL or
 * LOCAL_LOCKOUT, and refuses to send a notification unless one is already on its way.
 * TinyUSB takes one list of such drivers from the application, and the Pico SDK's reset
 * interface (picotool reboot) already gives one: CMakeLists.txt renames that function, and
 * the list below holds both.
 *
 * Linux's usbtmc driver sends four of the class requests (GET_CAPABILITIES,
 * INDICATOR_PULSE, INITIATE_CLEAR, CHECK_CLEAR_STATUS) to interface 0, whatever the
 * USBTMC interface's number is; with "++t usbtmc 1" ours is 3 or 5, behind the serial port,
 * whose number 0 a board keeps so that every program finds it where it was.  So while the USBTMC interface
 * is on, the serial ports' class driver is TinyUSB's own behind a door of ours, which
 * hands those four to usbtmc.c and everything else to TinyUSB (A1, 2026-11-20: without it
 * the driver said "can't read capabilities" and its clear failed).  With the interface off
 * the list is the reset interface alone, as before 0.5.0.
 *
 * Nothing here touches the bus.  A Bulk-OUT packet is kept until the main loop takes it
 * (tmc_usb_task), and the endpoint is not made ready again before that: USB's own flow
 * control holds the host while the instrument takes its bytes.
 */
#include "tusb.h"
#include "class/cdc/cdc_device.h"
#include "device/usbd_pvt.h"
#include "usbtmc.h"
#include "usbtmc_usb.h"
#include "usb_descriptors.h"

static uint8_t rhp, ep_out, ep_in, ep_int;
static bool is_open;
static bool out_armed, out_halted, rx_ready;    /* Bulk-OUT: waiting for a packet; halted; a packet waits for the main loop */
static bool in_active, in_zlp;                  /* Bulk-IN: a transfer is queued; an empty packet must follow it */
static bool did;                                /* since the last task: a packet taken, an answer sent */
static bool enabled, refuse;
static uint16_t rx_n;
static uint8_t rx[TMC_PACKET];
static uint8_t note2[2];
static uint8_t ctrl[24];

bool tmc_usb_open(void) { return is_open; }
bool tmc_usb_in_busy(void) { return in_active; }
bool tmc_usb_waiting(void) { return rx_ready; }
void tmc_usb_refuse(void) { refuse = true; }
void tmc_usb_enable(void) { enabled = true; }

void tmc_usb_in_send(const uint8_t *data, size_t n)
{
    if (!is_open)
        return;
    /* a transfer that ends on a full packet needs an empty one after it, or the host's
     * read, which asked for more, goes on waiting */
    in_zlp = n % TMC_PACKET == 0;
    in_active = usbd_edpt_xfer(rhp, ep_in, (uint8_t *)(uintptr_t)data, (uint16_t)n);
    did = true;
}

void tmc_usb_out_halt(void)
{
    if (!is_open)
        return;
    usbd_edpt_stall(rhp, ep_out);       /* (this also drops a transfer that was waiting there) */
    out_halted = true;
    out_armed = rx_ready = false;
}

bool tmc_usb_notify(uint8_t b1, uint8_t b2)
{
    if (!is_open || usbd_edpt_busy(rhp, ep_int))
        return false;
    note2[0] = b1;
    note2[1] = b2;
    return usbd_edpt_xfer(rhp, ep_int, note2, 2);
}

int tmc_usb_out_waiting_tag(void) { return rx_ready && rx_n >= 12 && rx[1] == (uint8_t)~rx[2] ? rx[1] : -1; }

bool tmc_usb_task(bool bus_ours)
{
    did = false;
    if (is_open && rx_ready && bus_ours) {
        rx_ready = false;
        did = true;
        tmc_out_packet(rx, rx_n);
    }
    if (bus_ours)
        tmc_task();
    if (is_open && !rx_ready && !out_armed && !out_halted)
        out_armed = usbd_edpt_xfer(rhp, ep_out, rx, TMC_PACKET);
    return did;
}

/* ---- TinyUSB's side ----------------------------------------------------------- */
static void d_init(void) {}

static void d_reset(uint8_t rhport)
{
    (void)rhport;
    is_open = out_armed = out_halted = rx_ready = in_active = in_zlp = false;
    tmc_reset();
}

static uint16_t d_open(uint8_t rhport, tusb_desc_interface_t const *itf, uint16_t max_len)
{
    TU_VERIFY(itf->bInterfaceClass == TUSB_CLASS_APPLICATION_SPECIFIC && itf->bInterfaceSubClass == TUD_USBTMC_APP_SUBCLASS, 0);
    TU_VERIFY(!refuse, 0);              /* nobody takes the interface: TinyUSB then refuses the configuration */
    uint16_t len = sizeof(tusb_desc_interface_t);
    uint8_t const *p = tu_desc_next(itf);
    uint8_t found = 0, out = 0, in = 0, irq = 0;
    while (found < itf->bNumEndpoints && len < max_len) {
        if (tu_desc_type(p) == TUSB_DESC_ENDPOINT) {
            tusb_desc_endpoint_t const *e = (tusb_desc_endpoint_t const *)p;
            TU_ASSERT(usbd_edpt_open(rhport, e), 0);
            if (e->bmAttributes.xfer == TUSB_XFER_INTERRUPT)
                irq = e->bEndpointAddress;
            else if (tu_edpt_dir(e->bEndpointAddress) == TUSB_DIR_IN)
                in = e->bEndpointAddress;
            else
                out = e->bEndpointAddress;
            found++;
        }
        len = (uint16_t)(len + tu_desc_len(p));
        p = tu_desc_next(p);
    }
    TU_VERIFY(out && in && irq, 0);
    rhp = rhport;
    ep_out = out;
    ep_in = in;
    ep_int = irq;
    out_armed = out_halted = rx_ready = in_active = in_zlp = false;
    is_open = true;
    tmc_reset();
    return len;                         /* the main loop makes Bulk-OUT ready */
}

static bool d_control(uint8_t rhport, uint8_t stage, tusb_control_request_t const *r)
{
    if (stage != CONTROL_STAGE_SETUP)
        return true;
    if (r->bmRequestType_bit.type == TUSB_REQ_TYPE_STANDARD) {
        /* CLEAR_FEATURE(ENDPOINT_HALT), which TinyUSB has carried out already: the
         * endpoint starts again, its data toggle with it */
        if (r->bmRequestType_bit.recipient == TUSB_REQ_RCPT_ENDPOINT && r->bRequest == TUSB_REQ_CLEAR_FEATURE
            && r->wValue == TUSB_REQ_FEATURE_EDPT_HALT) {
            uint8_t ep = tu_u16_low(r->wIndex);
            if (ep == ep_out) {
                out_halted = out_armed = rx_ready = false;
                tmc_out_cleared();
            } else if (ep == ep_in) {
                in_active = in_zlp = false;
            }
        }
        return true;
    }
    if (r->bmRequestType_bit.type != TUSB_REQ_TYPE_CLASS)
        return false;
    int n = tmc_control(r->bmRequestType, r->bRequest, r->wValue, r->wIndex, r->wLength, ctrl);
    if (n < 0)
        return false;
    return tud_control_xfer(rhport, r, ctrl, (uint16_t)n);
}

static bool d_xfer(uint8_t rhport, uint8_t ep, xfer_result_t result, uint32_t n)
{
    if (ep == ep_out) {
        out_armed = false;
        if (result == XFER_RESULT_SUCCESS && n) {   /* (an empty packet means nothing here) */
            rx_n = (uint16_t)n;
            rx_ready = true;
        }
    } else if (ep == ep_in) {
        if (result == XFER_RESULT_SUCCESS && in_zlp) {
            in_zlp = false;
            in_active = usbd_edpt_xfer(rhport, ep_in, NULL, 0);
        } else {
            in_active = in_zlp = false;
        }
    }
    return true;
}

/* The serial ports: TinyUSB's driver, but for the four requests Linux sends to interface 0. */
static void cdc_nothing(uint8_t rhport) { (void)rhport; }   /* TinyUSB's own entry in its list does init and reset */

static bool cdc_control(uint8_t rhport, uint8_t stage, tusb_control_request_t const *r)
{
    if (is_open && r->bmRequestType == 0xa1 && tu_u16_low(r->wIndex) == 0
        && (r->bRequest == 5 || r->bRequest == 6 || r->bRequest == 7 || r->bRequest == 64))
        return d_control(rhport, stage, r);
    return cdcd_control_xfer_cb(rhport, stage, r);
}

/* TinyUSB's CDC driver takes completions of its data endpoints only; one of the notification
 * endpoint (SERIAL_STATE, sent by usb_serial_state() with "++t compat 1") fails its
 * TU_ASSERT, which stops at a breakpoint with a debugger attached (reviewer, 2026-11-21).
 * Those are ours: nothing to do when they have gone. */
static bool cdc_xfer(uint8_t rhport, uint8_t ep, xfer_result_t result, uint32_t n)
{
    if (ep == usb_cdc_notif_ep(0) || ep == usb_cdc_notif_ep(1))
        return true;
    return cdcd_xfer_cb(rhport, ep, result, n);
}

/* the SDK's reset interface gives its driver through this (CMakeLists.txt renames it) */
usbd_class_driver_t const *pico_reset_app_driver_get(uint8_t *driver_count);

usbd_class_driver_t const *usbd_app_driver_get_cb(uint8_t *driver_count)
{
    static usbd_class_driver_t drivers[3];
    uint8_t n = 0;
    drivers[0] = *pico_reset_app_driver_get(&n);
    drivers[1] = (usbd_class_driver_t){
        .name = "USBTMC", .init = d_init, .reset = d_reset, .open = d_open, .control_xfer_cb = d_control, .xfer_cb = d_xfer,
    };
    drivers[2] = (usbd_class_driver_t){
        .name = "CDC", .init = d_init, .reset = cdc_nothing, .open = cdcd_open, .control_xfer_cb = cdc_control,
        .xfer_cb = cdc_xfer,
    };
    /* All three whether the USBTMC interface is on or not: the serial ports always go through
     * the door above (with USBTMC off it hands everything to TinyUSB), so that the
     * notification endpoint's completions never reach TinyUSB's CDC driver. */
    *driver_count = 3;
    return drivers;
}
