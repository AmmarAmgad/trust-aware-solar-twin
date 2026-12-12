// The canonical string a node signs: PROVISIONAL until P0.3 writes message format v1 (contract C1,
// docs/message-spec.md, where the canonical string is still "TBD").
//
// Everything about the format lives in this file and canonical.cpp, so moving to P0.3's format is a change here
// plus the known-answer test in hardware/firmware/test/test_signing.cpp, nothing else. Until then:
//
//   tt1|site_id|device_id|boot_id|seq|ts_ms|voltage_v|current_a|power_w|temperature_c
//
// - Fields are P0.7's (C2/C3 handoff): `device_id` is `main` or `reference`, `ts_ms` is int milliseconds UTC,
//   `power_w` is the INA226's own power reading. `boot_id` is from decision 0010 (a restart resets `seq`).
// - Measurements are fixed-point decimals: voltage 3, current 4, power 3, temperature 2 places. They are rounded
//   from an integer count of the last place (half away from zero), never by printf of a float, so the Verifier can
//   rebuild the same text in Python. A value that rounds to zero prints without a minus sign.
// - A missing or non-finite measurement is an empty field: a sensor that did not answer is reported as missing,
//   never as a made-up value.
// - Identity fields must be non-empty and free of '|'; otherwise the string would be ambiguous, so none is built.
#pragma once

#include <cstdint>
#include <optional>
#include <string>

namespace trusttwin {

struct Reading {
  std::string site_id;    // cairo, aswan, alexandria
  std::string device_id;  // main or reference
  uint32_t boot_id = 0;   // random per boot
  uint32_t seq = 0;       // strictly increasing within one boot
  int64_t ts_ms = 0;      // milliseconds since the Unix epoch, UTC
  std::optional<double> voltage_v;
  std::optional<double> current_a;
  std::optional<double> power_w;
  std::optional<double> temperature_c;
};

constexpr char kFormatVersion[] = "tt1";  // provisional; P0.3 names the real one
constexpr int kVoltagePlaces = 3;
constexpr int kCurrentPlaces = 4;
constexpr int kPowerPlaces = 3;
constexpr int kTemperaturePlaces = 2;

// `value` with `places` decimals, rounded half away from zero from an integer count; "" when missing or non-finite.
// The message (message.h) writes numbers with the same text, so the Verifier can rebuild the canonical string.
std::string fixed_decimal(const std::optional<double>& value, int places);

// True when `s` can be a field of the canonical string: non-empty and without '|'.
bool valid_identity(const std::string& s);

// The canonical string of `r`, or "" when an identity field is empty or contains '|'.
std::string canonical_string(const Reading& r);

// HMAC-SHA256 of `canonical` under `key`, as lowercase hex (64 characters).
std::string sign_hex(const uint8_t* key, size_t key_len, const std::string& canonical);

}  // namespace trusttwin
