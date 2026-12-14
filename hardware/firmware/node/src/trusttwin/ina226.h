// INA226 settings and register conversions (TI datasheet SBOS547), without any I2C code: node.ino does the bus
// transfers, this file turns raw registers into volts, amps and watts and is tested on the host.
//
// Settings follow the physics spec (docs/design/physics.md §11.1): shunts 0.01 ohm (main) and 0.1 ohm
// (reference), current LSB = 2.5 uV / R_shunt, 16-sample averaging. Physics question Q3 is answered by P0.8:
// keep these shunts (brief clipping above about 1300 W/m2 is accepted).
#pragma once

#include <cstdint>
#include <optional>
#include <string>

namespace trusttwin {

constexpr uint8_t kIna226Address = 0x40;  // A0 = A1 = GND
constexpr uint8_t kIna226RegConfig = 0x00;
constexpr uint8_t kIna226RegShunt = 0x01;
constexpr uint8_t kIna226RegBus = 0x02;
constexpr uint8_t kIna226RegPower = 0x03;
constexpr uint8_t kIna226RegCurrent = 0x04;
constexpr uint8_t kIna226RegCalibration = 0x05;
constexpr uint8_t kIna226RegManufacturer = 0xfe;
constexpr uint16_t kIna226ManufacturerTi = 0x5449;  // "TI"

// AVG = 16 (bits 11-9 = 010), VBUSCT = VSHCT = 1.1 ms (100), MODE = shunt and bus, continuous (111).
constexpr uint16_t kIna226Config = 0x4000 | (0b010 << 9) | (0b100 << 6) | (0b100 << 3) | 0b111;

constexpr double kIna226BusLsbV = 0.00125;

struct Ina226Settings {
  double shunt_ohm;
  double current_lsb_a;
};

// The settings of one node, by device id (`main` or `reference`); none for anything else.
std::optional<Ina226Settings> ina226_settings_for(const std::string& device_id);

// Calibration register value, datasheet equation 1: CAL = 0.00512 / (current_LSB x R_shunt).
uint16_t ina226_calibration(const Ina226Settings& s);

double ina226_bus_volts(uint16_t raw);
// The current register is two's complement: a reverse current reads negative.
double ina226_current_amps(uint16_t raw, const Ina226Settings& s);
// Power LSB = 25 x current LSB; the chip multiplies its own current and bus readings.
double ina226_power_watts(uint16_t raw, const Ina226Settings& s);

}  // namespace trusttwin
