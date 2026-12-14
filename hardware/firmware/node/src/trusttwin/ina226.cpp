#include "ina226.h"

#include <cmath>

namespace trusttwin {

std::optional<Ina226Settings> ina226_settings_for(const std::string& device_id) {
  constexpr double kShuntLsbV = 2.5e-6;
  if (device_id == "main") return Ina226Settings{0.01, kShuntLsbV / 0.01};
  if (device_id == "reference") return Ina226Settings{0.1, kShuntLsbV / 0.1};
  return std::nullopt;
}

uint16_t ina226_calibration(const Ina226Settings& s) {
  return uint16_t(std::lround(0.00512 / (s.current_lsb_a * s.shunt_ohm)));
}

double ina226_bus_volts(uint16_t raw) { return raw * kIna226BusLsbV; }

double ina226_current_amps(uint16_t raw, const Ina226Settings& s) { return int16_t(raw) * s.current_lsb_a; }

double ina226_power_watts(uint16_t raw, const Ina226Settings& s) { return raw * 25.0 * s.current_lsb_a; }

}  // namespace trusttwin
