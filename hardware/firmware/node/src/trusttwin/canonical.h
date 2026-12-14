// The canonical string a node signs: message format v1, contract C1 (docs/message-spec.md, owned by P0.3).
//
// Everything about the format lives in this file, canonical.cpp and message.h/.cpp; the known-answer tests in
// hardware/firmware/test/ reproduce the spec's two test vectors byte for byte.
//
// The canonical string is ten `name=value` lines in this fixed order, joined by LF, with no trailing newline:
//
//   v=1  site_id  device_id  boot_id  seq  ts  voltage_v  current_a  power_w  temperature_c
//
// - `boot_id` is 16 lowercase hex digits, random per boot; `seq` starts at 1 in each boot; `ts` is int ms UTC.
// - Measurements are fixed-point decimals: voltage 3, current 3, power 3, temperature 2 places. They are rounded
//   in integers, half away from zero, after removing float noise at 9 decimals (the spec names no rounding rule;
//   this one is recorded in the P0.8 handoff for P1.1 and P1.4). Never printf of a float. A value that rounds to zero prints
//   without a minus sign, as the spec requires.
// - v1 has no "missing" value: every measurement is required. A reading with a missing or non-finite measurement
//   has no canonical string, so the node skips it rather than send a made-up number (P0.8 decision, flagged to P0.3).
// - Identity fields are checked to be lowercase names ([a-z0-9_-], non-empty), so no '=', whitespace or LF can
//   reach a line.
#pragma once

#include <cstdint>
#include <optional>
#include <string>

namespace trusttwin {

struct Reading {
  std::string site_id;    // cairo, aswan, alexandria
  std::string device_id;  // main or reference
  uint64_t boot_id = 0;   // random per boot, written as 16 lowercase hex digits
  uint32_t seq = 0;       // starts at 1, strictly increasing within one boot
  int64_t ts_ms = 0;      // milliseconds since the Unix epoch, UTC
  std::optional<double> voltage_v;
  std::optional<double> current_a;
  std::optional<double> power_w;
  std::optional<double> temperature_c;
};

constexpr int kFormatVersion = 1;
constexpr int kVoltagePlaces = 3;
constexpr int kCurrentPlaces = 3;
constexpr int kPowerPlaces = 3;
constexpr int kTemperaturePlaces = 2;

// `value` with `places` (0-6) decimals, rounded half away from zero; "" when missing, non-finite or out of range.
std::string fixed_decimal(const std::optional<double>& value, int places);

// True when `s` can be an identity field: non-empty and only [a-z0-9_-].
bool valid_identity(const std::string& s);

// The names of the measurements of `r` that are missing or non-finite, comma-separated; "" when all are present.
std::string missing_measurements(const Reading& r);

// The canonical string of `r`, or "" when an identity field is invalid, `seq` is 0 or a measurement is missing.
std::string canonical_string(const Reading& r);

// HMAC-SHA256 of `canonical` under `key`, as lowercase hex (64 characters).
std::string sign_hex(const uint8_t* key, size_t key_len, const std::string& canonical);

}  // namespace trusttwin
