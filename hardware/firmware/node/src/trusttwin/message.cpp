#include "message.h"

#include <cstdio>

namespace trusttwin {
namespace {

bool is_sig_hex(const std::string& s) {
  if (s.size() != 64) return false;
  for (char c : s) {
    if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) return false;
  }
  return true;
}

std::string number_or_null(const std::optional<double>& v, int places) {
  const std::string text = fixed_decimal(v, places);
  return text.empty() ? "null" : text;
}

}  // namespace

std::string reading_topic(const std::string& site_id, const std::string& device_id) {
  return "trusttwin/" + site_id + "/" + device_id + "/reading";
}

std::string message_json(const Reading& r, const std::string& sig_hex) {
  // Identity fields are checked here as in the canonical string; they are lowercase names (identity.py), so they
  // need no JSON escaping once '|' and empty values are refused and only [a-z0-9_-] reach this point in practice.
  if (!valid_identity(r.site_id) || !valid_identity(r.device_id) || !is_sig_hex(sig_hex)) return "";
  for (const std::string* id : {&r.site_id, &r.device_id}) {
    for (char c : *id) {
      if (c == '"' || c == '\\' || static_cast<unsigned char>(c) < 0x20) return "";
    }
  }
  char ids[96];
  std::snprintf(ids, sizeof ids, ",\"boot_id\":%lu,\"seq\":%lu,\"ts\":%lld", (unsigned long)r.boot_id,
                (unsigned long)r.seq, (long long)r.ts_ms);
  std::string s;
  s.reserve(320);
  s += "{\"v\":\"";
  s += kFormatVersion;
  s += "\",\"site_id\":\"" + r.site_id + "\",\"device_id\":\"" + r.device_id + "\"";
  s += ids;
  s += ",\"voltage_v\":" + number_or_null(r.voltage_v, kVoltagePlaces);
  s += ",\"current_a\":" + number_or_null(r.current_a, kCurrentPlaces);
  s += ",\"power_w\":" + number_or_null(r.power_w, kPowerPlaces);
  s += ",\"temperature_c\":" + number_or_null(r.temperature_c, kTemperaturePlaces);
  s += ",\"sig\":\"" + sig_hex + "\"}";
  return s;
}

}  // namespace trusttwin
