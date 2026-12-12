#include "canonical.h"

#include <cmath>
#include <cstdio>

#include "hex.h"
#include "hmac_sha256.h"

namespace trusttwin {
namespace {

constexpr char kVersion[] = "tt1";  // provisional; P0.3 names the real one

bool valid_identity(const std::string& s) { return !s.empty() && s.find('|') == std::string::npos; }

// `value` with `places` decimals, rounded half away from zero from an integer count, or "" when missing.
std::string fixed(const std::optional<double>& value, int places) {
  if (!value || !std::isfinite(*value)) return "";
  long long scale = 1;
  for (int i = 0; i < places; ++i) scale *= 10;
  const long long units = std::llround(*value * double(scale));
  const unsigned long long magnitude = units < 0 ? 0ULL - (unsigned long long)units : (unsigned long long)units;
  char buf[48];
  std::snprintf(buf, sizeof buf, "%s%llu.%0*llu", units < 0 ? "-" : "", magnitude / scale, places,
                magnitude % scale);
  return buf;
}

}  // namespace

std::string canonical_string(const Reading& r) {
  if (!valid_identity(r.site_id) || !valid_identity(r.device_id)) return "";
  char head[64];
  std::snprintf(head, sizeof head, "|%lu|%lu|%lld|", (unsigned long)r.boot_id, (unsigned long)r.seq,
                (long long)r.ts_ms);
  std::string s;
  s.reserve(128);
  s += kVersion;
  s += '|';
  s += r.site_id;
  s += '|';
  s += r.device_id;
  s += head;
  s += fixed(r.voltage_v, 3);
  s += '|';
  s += fixed(r.current_a, 4);
  s += '|';
  s += fixed(r.power_w, 3);
  s += '|';
  s += fixed(r.temperature_c, 2);
  return s;
}

std::string sign_hex(const uint8_t* key, size_t key_len, const std::string& canonical) {
  uint8_t mac[kSha256Bytes];
  hmac_sha256(key, key_len, reinterpret_cast<const uint8_t*>(canonical.data()), canonical.size(), mac);
  return to_hex(mac, sizeof mac);
}

}  // namespace trusttwin
