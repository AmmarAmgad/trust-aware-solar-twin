// INA226 current/power monitor as a Wokwi custom chip (P0.8 step 5), so the live simulation runs our real firmware
// against a real-looking sensor. Register behaviour follows TI's datasheet (SBOS547) and matches esp32sim's model,
// so both simulators answer the firmware the same way:
//
//   0x00 config (bit 15 resets)   0x01 shunt voltage, 2.5 uV/bit   0x02 bus voltage, 1.25 mV/bit
//   0x03 power = |current| x bus / 20000   0x04 current = shunt x CAL / 2048   0x05 calibration
//   0x06 mask/enable   0x07 alert limit   0xFE manufacturer 0x5449   0xFF die id 0x2260
//
// Inputs: two sliders (chip.json "busVoltage" in volts and "current" in amps through the shunt) and the
// "shuntOhms" attribute (0.01 for the main node, 0.1 for the reference, set in diagram.json). The shunt voltage
// clips at +-81.92 mV like the real part. Values are recomputed whenever the firmware starts a read, so a slider
// move shows up in the next reading.
//
// Build: hardware/wokwi/build_chip.py (clang to wasm32-wasi). The .wasm beside this file is its output.
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "wokwi-api.h"

#define INA226_ADDRESS 0x40
#define SHUNT_LSB_V 2.5e-6
#define BUS_LSB_V 0.00125
#define SHUNT_FULL_SCALE_V 0.08192
#define CONFIG_RESET 0x4127

typedef struct {
  uint16_t regs[8];
  uint8_t pointer;
  uint8_t write_count;  // bytes written since the last START: pointer, then MSB, then LSB
  uint8_t read_count;   // bytes read since the last START: MSB, then LSB
  uint16_t write_msb;
  uint32_t attr_bus_v;
  uint32_t attr_current_a;
  uint32_t attr_shunt_ohm;
} ina226_t;

static int32_t clamp_i32(int64_t v, int32_t lo, int32_t hi) { return v < lo ? lo : (v > hi ? hi : (int32_t)v); }

static void reset_registers(ina226_t *chip) {
  memset(chip->regs, 0, sizeof chip->regs);
  chip->regs[0] = CONFIG_RESET;
}

// Refreshes the result registers from the sliders, as a conversion would.
static void convert(ina226_t *chip) {
  const float bus_v = attr_read_float(chip->attr_bus_v);
  const float current_a = attr_read_float(chip->attr_current_a);
  const float shunt_ohm = attr_read_float(chip->attr_shunt_ohm);

  double shunt_v = (double)current_a * (double)shunt_ohm;
  if (shunt_v > SHUNT_FULL_SCALE_V) shunt_v = SHUNT_FULL_SCALE_V;
  if (shunt_v < -SHUNT_FULL_SCALE_V) shunt_v = -SHUNT_FULL_SCALE_V;
  const int32_t shunt_raw = clamp_i32(llround(shunt_v / SHUNT_LSB_V), -32768, 32767);
  const int32_t bus_raw = clamp_i32(llround((bus_v < 0 ? 0 : bus_v) / BUS_LSB_V), 0, 32767);
  const int32_t current_raw = clamp_i32((int64_t)shunt_raw * chip->regs[5] / 2048, -32768, 32767);
  const int32_t power_raw = clamp_i32((int64_t)abs(current_raw) * bus_raw / 20000, 0, 65535);

  chip->regs[1] = (uint16_t)(int16_t)shunt_raw;
  chip->regs[2] = (uint16_t)bus_raw;
  chip->regs[3] = (uint16_t)power_raw;
  chip->regs[4] = (uint16_t)(int16_t)current_raw;
}

static uint16_t register_value(const ina226_t *chip, uint8_t pointer) {
  if (pointer <= 7) return chip->regs[pointer];
  if (pointer == 0xfe) return 0x5449;  // Texas Instruments
  if (pointer == 0xff) return 0x2260;
  return 0;
}

static void write_register(ina226_t *chip, uint8_t pointer, uint16_t value) {
  if (pointer == 0x00) {
    if (value & 0x8000) {
      reset_registers(chip);
    } else {
      chip->regs[0] = (uint16_t)((value & 0x0fff) | 0x4000);  // bits 14-12 always read back 100
    }
  } else if (pointer == 0x05) {
    chip->regs[5] = value & 0x7fff;  // bit 15 is reserved
  } else if (pointer == 0x06 || pointer == 0x07) {
    chip->regs[pointer] = value;
  }
  // 0x01-0x04, 0xFE and 0xFF are read-only.
}

static bool on_connect(void *user_data, uint32_t address, bool read) {
  ina226_t *chip = user_data;
  (void)address;
  if (read) {
    chip->read_count = 0;
    convert(chip);
  } else {
    chip->write_count = 0;
  }
  return true;  // ACK
}

static uint8_t on_read(void *user_data) {
  ina226_t *chip = user_data;
  const uint16_t value = register_value(chip, chip->pointer);
  const uint8_t byte = (chip->read_count % 2 == 0) ? (uint8_t)(value >> 8) : (uint8_t)(value & 0xff);
  chip->read_count++;
  return byte;
}

static bool on_write(void *user_data, uint8_t data) {
  ina226_t *chip = user_data;
  if (chip->write_count == 0) {
    chip->pointer = data;
  } else if (chip->write_count == 1) {
    chip->write_msb = data;
  } else if (chip->write_count == 2) {
    write_register(chip, chip->pointer, (uint16_t)((chip->write_msb << 8) | data));
  }
  chip->write_count++;
  return true;  // ACK
}

void chip_init(void) {
  ina226_t *chip = calloc(1, sizeof(ina226_t));
  reset_registers(chip);
  chip->attr_bus_v = attr_init_float("busVoltage", 18.0f);
  chip->attr_current_a = attr_init_float("current", 5.0f);
  chip->attr_shunt_ohm = attr_init_float("shuntOhms", 0.01f);

  const i2c_config_t config = {
      .user_data = chip,
      .address = INA226_ADDRESS,
      .scl = pin_init("SCL", INPUT_PULLUP),
      .sda = pin_init("SDA", INPUT_PULLUP),
      .connect = on_connect,
      .read = on_read,
      .write = on_write,
      .disconnect = NULL,
  };
  i2c_init(&config);
}
