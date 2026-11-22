/* usb_descriptors.c: what GPiBridge says it is on USB.
 *
 * By default it looks like a Prologix: one serial port.
 *   interfaces 0-1  CDC "GPiBridge GPIB"      the Prologix "++" controller
 *   interface 2     Raspberry Pi's reset interface: `picotool reboot -u -f --vid 0x1209 --pid 0x0001`
 *                   reaches BOOTSEL with nobody touching the board
 * With "++t console 1" (saved; the device reconnects) a second serial port:
 *   interfaces 0-1  CDC "GPiBridge GPIB"
 *   interfaces 2-3  CDC "GPiBridge console"   JSON logs and commands
 *   interface 4     the reset interface
 * With "++t usbtmc 1" (the same) a USB test-and-measurement interface, USB488, after the
 * rest, so that the serial port and the reset interface keep their numbers: every program
 * finds the serial port where it was.
 *   interface 3, or 5 with the console   USBTMC "GPiBridge USBTMC" (usbtmc_usb.c)
 * With "++t usbtmc 2" it comes first, and the rest move up by one:
 *   interface 0                          USBTMC
 *   interfaces 1-2 (3-4 the console)     the serial ports
 *   interface 3, or 5 with the console   the reset interface
 * Some host software looks for USBTMC at interface 0 only: pyvisa-py's USB backend (0.8.1)
 * takes interface 0 whatever it is, and unbinds its kernel driver first, which with
 * layout 1 is the serial port's (A1, 2026-11-20).  Linux's usbtmc driver takes either
 * (/dev/usbtmcN); Windows needs a VISA's USBTMC driver, and shows a device without a
 * driver until then, which is why the interface is off unless asked for.
 *
 * Windows binds its built-in drivers by itself: usbser to the serial ports
 * (Windows 10 and later), and WinUSB to the reset interface, which the
 * Microsoft OS 2.0 descriptors below ask for, so picotool can reach it with
 * no driver installed.  That needs the device to say USB 2.1 (bcdUSB 0x0210),
 * or Windows never asks for them.
 *
 * VID:PID 1209:0001 is pid.codes' test PID, for development only; a public
 * release needs a PID of its own (DESIGN_NOTES.md: pid.codes, or Raspberry
 * Pi's own scheme for RP2350 products).
 * Serial number: the flash's unique ID, so two adapters never look alike.
 */
#include "tusb.h"
#include "device/usbd_pvt.h"
#include "pico/unique_id.h"
#include "pico/usb_reset_interface.h"
#include "usb_descriptors.h"
#include "gpib_hal.h"

#define VID 0x1209
#define PID 0x0001

enum { STR_LANG = 0, STR_MANUFACTURER, STR_PRODUCT, STR_SERIAL, STR_GPIB, STR_CONSOLE, STR_RESET, STR_TMC };

#define EP_GPIB_NOTIF    0x81
#define EP_GPIB_OUT      0x02
#define EP_GPIB_IN       0x82
#define EP_CONSOLE_NOTIF 0x83
#define EP_CONSOLE_OUT   0x04
#define EP_CONSOLE_IN    0x84
#define EP_TMC_OUT       0x05
#define EP_TMC_IN        0x85
#define EP_TMC_INT       0x86
/* 16, not 8: a SERIAL_STATE notification is 10 bytes, and goes in one packet (usb_serial_state) */
#define NOTIF_SIZE 16
#define TUD_RPI_RESET_DESC_LEN 9
#define MAX_POWER_MA 300            /* the transceivers at most 220, the rest about 50 */

/* bcdDevice: 0x0220 for this descriptor set (0.6.1 polls the GPIB port's notification
 * endpoint every 1 ms; 0.5.0 made the notification endpoints 16 bytes, 0x0210; until then
 * 0x0200), plus the layout: bit 0 the console, bits 1-2 "++t usbtmc".
 * Windows keeps what it has read of a device (its Microsoft OS descriptors among it) by
 * vendor, product and bcdDevice; the reset interface's number in those descriptors moves
 * with the layout, so each layout, and each change of descriptors, must have its own
 * number.  Bump the 0x0220 whenever a descriptor changes. */
#define BCD_DEVICE 0x0220
static tusb_desc_device_t device = {
    .bLength = sizeof(tusb_desc_device_t),
    .bDescriptorType = TUSB_DESC_DEVICE,
    .bcdUSB = 0x0210,                    /* 2.1: Windows then reads the BOS descriptor */
    .bDeviceClass = TUSB_CLASS_MISC,     /* composite with interface associations */
    .bDeviceSubClass = MISC_SUBCLASS_COMMON,
    .bDeviceProtocol = MISC_PROTOCOL_IAD,
    .bMaxPacketSize0 = CFG_TUD_ENDPOINT0_SIZE,
    .idVendor = VID,
    .idProduct = PID,
    .bcdDevice = BCD_DEVICE,             /* the layout's bits added in usb_descriptors_init() */
    .iManufacturer = STR_MANUFACTURER,
    .iProduct = STR_PRODUCT,
    .iSerialNumber = STR_SERIAL,
    .bNumConfigurations = 1,
};

#define RESET_ITF_DESC(itf) \
    TUD_RPI_RESET_DESC_LEN, TUSB_DESC_INTERFACE, (itf), 0, 0, TUSB_CLASS_VENDOR_SPECIFIC, \
    RESET_INTERFACE_SUBCLASS, RESET_INTERFACE_PROTOCOL, STR_RESET

/* USBTMC, USB488: Bulk-OUT, Bulk-IN, and the interrupt endpoint for status bytes and SRQ */
#define TMC_DESC_LEN (TUD_USBTMC_IF_DESCRIPTOR_LEN + TUD_USBTMC_BULK_DESCRIPTORS_LEN + TUD_USBTMC_INT_DESCRIPTOR_LEN)
#define TMC_ITF_DESC(itf) \
    TUD_USBTMC_IF_DESCRIPTOR((itf), 3, STR_TMC, TUD_USBTMC_PROTOCOL_USB488), \
    TUD_USBTMC_BULK_DESCRIPTORS(EP_TMC_OUT, EP_TMC_IN, 64), TUD_USBTMC_INT_DESCRIPTOR(EP_TMC_INT, 8, 4)
/* TinyUSB's TUD_CDC_DESCRIPTOR (same length, TUD_CDC_DESC_LEN), but with the notification
 * endpoint polled every 1 ms instead of 16.  Windows's usbser.sys starts reading that endpoint
 * when a program opens the port, and shows CTS off until the DSR there reaches it: on 0.6.0
 * the first open after a plug-in saw CTS off for its first 10-14 ms (the lab laptop,
 * 2026-11-21), long enough for a program that checks CTS at once to pass the adapter by. */
#define CDC_DESCRIPTOR_FAST_NOTIF(_itfnum, _stridx, _ep_notif, _ep_notif_size, _epout, _epin, _epsize) \
    8, TUSB_DESC_INTERFACE_ASSOCIATION, _itfnum, 2, TUSB_CLASS_CDC, CDC_COMM_SUBCLASS_ABSTRACT_CONTROL_MODEL, \
        CDC_COMM_PROTOCOL_NONE, 0, \
    9, TUSB_DESC_INTERFACE, _itfnum, 0, 1, TUSB_CLASS_CDC, CDC_COMM_SUBCLASS_ABSTRACT_CONTROL_MODEL, \
        CDC_COMM_PROTOCOL_NONE, _stridx, \
    5, TUSB_DESC_CS_INTERFACE, CDC_FUNC_DESC_HEADER, U16_TO_U8S_LE(0x0120), \
    5, TUSB_DESC_CS_INTERFACE, CDC_FUNC_DESC_CALL_MANAGEMENT, 0, (uint8_t)((_itfnum) + 1), \
    4, TUSB_DESC_CS_INTERFACE, CDC_FUNC_DESC_ABSTRACT_CONTROL_MANAGEMENT, 6, \
    5, TUSB_DESC_CS_INTERFACE, CDC_FUNC_DESC_UNION, _itfnum, (uint8_t)((_itfnum) + 1), \
    7, TUSB_DESC_ENDPOINT, _ep_notif, TUSB_XFER_INTERRUPT, U16_TO_U8S_LE(_ep_notif_size), 1, \
    9, TUSB_DESC_INTERFACE, (uint8_t)((_itfnum) + 1), 0, 2, TUSB_CLASS_CDC_DATA, 0, 0, 0, \
    7, TUSB_DESC_ENDPOINT, _epout, TUSB_XFER_BULK, U16_TO_U8S_LE(_epsize), 0, \
    7, TUSB_DESC_ENDPOINT, _epin, TUSB_XFER_BULK, U16_TO_U8S_LE(_epsize), 0
#define CDC_GPIB_DESC(itf) \
    CDC_DESCRIPTOR_FAST_NOTIF((itf), STR_GPIB, EP_GPIB_NOTIF, NOTIF_SIZE, EP_GPIB_OUT, EP_GPIB_IN, 64)
#define CDC_CONSOLE_DESC(itf) \
    TUD_CDC_DESCRIPTOR((itf), STR_CONSOLE, EP_CONSOLE_NOTIF, NOTIF_SIZE, EP_CONSOLE_OUT, EP_CONSOLE_IN, 64)
#define ONE_LEN (TUD_CONFIG_DESC_LEN + TUD_CDC_DESC_LEN + TUD_RPI_RESET_DESC_LEN)
#define TWO_LEN (ONE_LEN + TUD_CDC_DESC_LEN)

/* one serial port, as a Prologix */
static const uint8_t config_one[] = {
    TUD_CONFIG_DESCRIPTOR(1, 3, 0, ONE_LEN, 0, MAX_POWER_MA), CDC_GPIB_DESC(0), RESET_ITF_DESC(2),
};
/* with the console */
static const uint8_t config_two[] = {
    TUD_CONFIG_DESCRIPTOR(1, 5, 0, TWO_LEN, 0, MAX_POWER_MA), CDC_GPIB_DESC(0), CDC_CONSOLE_DESC(2), RESET_ITF_DESC(4),
};
/* each with USBTMC after it (++t usbtmc 1) */
static const uint8_t config_one_tmc[] = {
    TUD_CONFIG_DESCRIPTOR(1, 4, 0, ONE_LEN + TMC_DESC_LEN, 0, MAX_POWER_MA), CDC_GPIB_DESC(0), RESET_ITF_DESC(2),
    TMC_ITF_DESC(3),
};
static const uint8_t config_two_tmc[] = {
    TUD_CONFIG_DESCRIPTOR(1, 6, 0, TWO_LEN + TMC_DESC_LEN, 0, MAX_POWER_MA), CDC_GPIB_DESC(0), CDC_CONSOLE_DESC(2),
    RESET_ITF_DESC(4), TMC_ITF_DESC(5),
};
/* and with USBTMC before it (++t usbtmc 2) */
static const uint8_t config_tmc_one[] = {
    TUD_CONFIG_DESCRIPTOR(1, 4, 0, ONE_LEN + TMC_DESC_LEN, 0, MAX_POWER_MA), TMC_ITF_DESC(0), CDC_GPIB_DESC(1),
    RESET_ITF_DESC(3),
};
static const uint8_t config_tmc_two[] = {
    TUD_CONFIG_DESCRIPTOR(1, 6, 0, TWO_LEN + TMC_DESC_LEN, 0, MAX_POWER_MA), TMC_ITF_DESC(0), CDC_GPIB_DESC(1),
    CDC_CONSOLE_DESC(3), RESET_ITF_DESC(5),
};
TU_VERIFY_STATIC(sizeof config_one == ONE_LEN && sizeof config_two == TWO_LEN
                 && sizeof config_one_tmc == ONE_LEN + TMC_DESC_LEN && sizeof config_two_tmc == TWO_LEN + TMC_DESC_LEN
                 && sizeof config_tmc_one == ONE_LEN + TMC_DESC_LEN && sizeof config_tmc_two == TWO_LEN + TMC_DESC_LEN,
                 "a configuration's length is not what its header says");

static bool console;
static int tmc;                         /* 0 none, 1 after the serial ports, 2 before them */

void usb_descriptors_init(bool with_console, int usbtmc)
{
    console = with_console;
    tmc = usbtmc;
    device.bcdDevice = (uint16_t)(BCD_DEVICE | (with_console ? 1 : 0) | (unsigned)(usbtmc & 3) << 1);
}

const uint8_t *tud_descriptor_device_cb(void) { return (const uint8_t *)&device; }

const uint8_t *tud_descriptor_configuration_cb(uint8_t index)
{
    (void)index;
    if (tmc == 2)
        return console ? config_tmc_two : config_tmc_one;
    if (tmc)
        return console ? config_two_tmc : config_one_tmc;
    return console ? config_two : config_one;
}

/* The serial port's modem lines, as the host sees them: DSR and DCD (carrier), by CDC's
 * SERIAL_STATE notification.  The class has no CTS, and what a host shows for CTS is its
 * driver's own business (COMPATIBILITY.md).  False: not sent, try again. */
uint8_t usb_cdc_notif_ep(unsigned port) { return port ? EP_CONSOLE_NOTIF : EP_GPIB_NOTIF; }

bool usb_serial_state(bool dsr_dcd)
{
    static uint8_t note[10] = {0xa1, 0x20, 0, 0, 0 /* the port's interface */, 0, 2, 0, 0, 0};
    if (!tud_ready() || usbd_edpt_busy(0, EP_GPIB_NOTIF))
        return false;
    note[4] = tmc == 2 ? 1 : 0;
    note[8] = dsr_dcd ? 0x03 : 0x00;    /* bit 0 bRxCarrier (DCD), bit 1 bTxCarrier (DSR) */
    return usbd_edpt_xfer(0, EP_GPIB_NOTIF, note, sizeof note);
}

/* ---- Microsoft OS 2.0: WinUSB for the reset interface ----------------------- */
#define MS_OS_20_VENDOR_CODE 1
#define MS_OS_20_DESC_LEN 166
#define BOS_TOTAL_LEN (TUD_BOS_DESC_LEN + TUD_BOS_MICROSOFT_OS_DESC_LEN)

static const uint8_t bos[] = {
    TUD_BOS_DESCRIPTOR(BOS_TOTAL_LEN, 1),
    TUD_BOS_MS_OS_20_DESCRIPTOR(MS_OS_20_DESC_LEN, MS_OS_20_VENDOR_CODE),
};

const uint8_t *tud_descriptor_bos_cb(void) { return bos; }

/* As the Pico SDK's own (pico_stdio_usb/reset_interface.c), with the reset
 * interface's number filled in, and the same interface GUID, which picotool
 * does not depend on. */
static uint8_t ms_os_20[MS_OS_20_DESC_LEN] = {
    /* set header: length, type, Windows 8.1+, total length */
    U16_TO_U8S_LE(0x000A), U16_TO_U8S_LE(MS_OS_20_SET_HEADER_DESCRIPTOR), U32_TO_U8S_LE(0x06030000),
    U16_TO_U8S_LE(MS_OS_20_DESC_LEN),
    /* function subset header: length, type, first interface (index 14, set below), reserved, subset length */
    U16_TO_U8S_LE(0x0008), U16_TO_U8S_LE(MS_OS_20_SUBSET_HEADER_FUNCTION), 0, 0, U16_TO_U8S_LE(0x009C),
    /* compatible ID: WINUSB */
    U16_TO_U8S_LE(0x0014), U16_TO_U8S_LE(MS_OS_20_FEATURE_COMPATBLE_ID), 'W', 'I', 'N', 'U', 'S', 'B', 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0,
    /* registry property DeviceInterfaceGUID (REG_SZ) */
    U16_TO_U8S_LE(0x0080), U16_TO_U8S_LE(MS_OS_20_FEATURE_REG_PROPERTY), U16_TO_U8S_LE(0x0001),
    U16_TO_U8S_LE(0x0028),
    'D', 0, 'e', 0, 'v', 0, 'i', 0, 'c', 0, 'e', 0, 'I', 0, 'n', 0, 't', 0, 'e', 0,
    'r', 0, 'f', 0, 'a', 0, 'c', 0, 'e', 0, 'G', 0, 'U', 0, 'I', 0, 'D', 0, 0, 0,
    U16_TO_U8S_LE(0x004E),
    '{', 0, 'b', 0, 'c', 0, '7', 0, '3', 0, '9', 0, '8', 0, 'c', 0, '1', 0, '-', 0,
    '7', 0, '3', 0, 'c', 0, 'd', 0, '-', 0, '4', 0, 'c', 0, 'b', 0, '7', 0, '-', 0,
    '9', 0, '8', 0, 'b', 0, '8', 0, '-', 0, '9', 0, '1', 0, '3', 0, 'a', 0, '8', 0,
    'f', 0, 'c', 0, 'a', 0, '7', 0, 'b', 0, 'f', 0, '6', 0, '}', 0, 0, 0,
};
TU_VERIFY_STATIC(sizeof(ms_os_20) == MS_OS_20_DESC_LEN, "MS OS 2.0 descriptor size");
#define MS_OS_20_FIRST_ITF 14

/* Every vendor-type control request lands here first (TinyUSB); only the
 * MS OS 2.0 one is ours.  picotool's reset requests are class requests to
 * the reset interface, which its own driver takes. */
bool tud_vendor_control_xfer_cb(uint8_t rhport, uint8_t stage, tusb_control_request_t const *request)
{
    if (stage != CONTROL_STAGE_SETUP)
        return true;
    if (request->bRequest == MS_OS_20_VENDOR_CODE && request->wIndex == 7) {
        ms_os_20[MS_OS_20_FIRST_ITF] = (uint8_t)((console ? 4 : 2) + (tmc == 2));   /* the reset interface */
        return tud_control_xfer(rhport, request, (void *)(uintptr_t)ms_os_20, sizeof ms_os_20);
    }
    return false;
}

/* ---- strings -------------------------------------------------------------------- */
static const char *strings[] = {
    [STR_MANUFACTURER] = "GPiBridge (open hardware)",
    [STR_PRODUCT] = "GPiBridge USB-GPIB",
    [STR_GPIB] = "GPiBridge GPIB",
    [STR_CONSOLE] = "GPiBridge console",
    [STR_RESET] = "Reset",
    [STR_TMC] = "GPiBridge USBTMC",
};

const uint16_t *tud_descriptor_string_cb(uint8_t index, uint16_t langid)
{
    (void)langid;
    static uint16_t desc[40];
    char serial[2 * PICO_UNIQUE_BOARD_ID_SIZE_BYTES + 1];
    const char *s;
    if (index == STR_LANG) {
        desc[1] = 0x0409;
        desc[0] = (uint16_t)((TUSB_DESC_STRING << 8) | 4);
        return desc;
    }
    if (index == STR_SERIAL) {
        pico_get_unique_board_id_string(serial, sizeof serial);
        s = serial;
    } else if (index == STR_PRODUCT && hal_board_known() && hal_lite()) {
        s = "GPiBridge Lite USB-GPIB";       /* lsusb tells the two boards apart */
    } else if (index < sizeof strings / sizeof strings[0] && strings[index]) {
        s = strings[index];
    } else {
        return NULL;
    }
    size_t n = 0;
    while (s[n] && n < 39) {
        desc[1 + n] = (uint8_t)s[n];
        n++;
    }
    desc[0] = (uint16_t)((TUSB_DESC_STRING << 8) | (2 * n + 2));
    return desc;
}
