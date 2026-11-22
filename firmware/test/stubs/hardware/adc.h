/* The Pico SDK ADC calls src/hal_rp2350.c makes, for test_wire.c and sim_board.c,
 * which answer them from wire_model.c's model of GP26-29 (and 876 for the
 * temperature sensor, a die at 27 C on a 3.30 V rail). */
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define ADC_TEMPERATURE_CHANNEL_NUM 4

void adc_init(void);
void adc_gpio_init(unsigned gpio);       /* the SDK's: no pulls, input buffer off, no function */
void adc_select_input(unsigned input);
uint16_t adc_read(void);
void adc_set_temp_sensor_enabled(bool enable);
/* the model's stand-in for the ADC's CS.ERR (RP2350 datasheet 12.4.3.4): the most
 * recent conversion went wrong, its result is undefined */
bool adc_failed(void);
