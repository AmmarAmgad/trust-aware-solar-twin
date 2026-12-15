#include "canonical.h"

#include <cmath>
#include <cstdio>

#include "hex.h"
#include "hmac_sha256.h"

namespace trusttwin {

bool valid_identity(const std::string& s) {
  if (s.empty()) return false;
  for (char c : s) {
    if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_' || c == '-')) return false;
  }
  return true;
}

std::string fixed_decimal(const std::optional<double>& value, int places) {
  if (!value || !std::isfinite(*value) || places < 0 || places > 6) return "";
  // A double cannot hold most decimal halves exactly (4.2105 is stored as 4.21049999...), so rounding it directly
  // would round some halves down. Go to whole nano-units first, which removes that noise for any value with up to
  // 9 decimals (every INA226 and DS18B20 reading), then round half away from zero in integers.
  const double nano_d = *value * 1e9;
  if (std::fabs(nano_d) > 9.0e18) return "";
  const long long nano = std::llround(nano_d);
  long long divisor = 1;
  for (int i = places; i < 9; ++i) divisor *= 10;
  const unsigned long long mag_nano = nano < 0 ? 0ULL - (unsigned long long)nano : (unsigned long long)nano;
  unsigned long long units = mag_nano / divisor;
  if ((mag_nano % divisor) * 2 >= (unsigned long long)divisor) ++units;  // half away from zero
  unsigned long long scale = 1;
  for (int i = 0; i < places; ++i) scale *= 10;
  std::string out = nano < 0 && units ? "-" : "";  // a value that rounds to zero has no minus sign
  out += std::to_string(units / scale);
  if (places > 0) {
    std::string frac = std::to_string(units % scale);
    out += '.';
    out.append(size_t(places) - frac.size(), '0');
    out += frac;
  }
  return out;
}

std::string missing_measurements(const Reading& r) {
  std::string out;
  const struct {
    const char* name;
    const std::optional<double>& value;
  } fields[] = {{"voltage_v", r.voltage_v},
                {"current_a", r.current_a},
                {"power_w", r.power_w},
                {"temperature_c", r.temperature_c}};
  for (const auto& f : fields) {
    if (f.value && std::isfinite(*f.value)) continue;
    if (!out.empty()) out += ',';
    out += f.name;
  }
  return out;
}

std::string canonical_string(const Reading& r) {
  if (!valid_identity(r.site_id) || !valid_identity(r.device_id) || r.seq == 0) return "";
  // A missing measurement stays in the string as an empty value: fixed_decimal gives "" for it.
  char head[96];
  std::snprintf(head, sizeof head, "\nboot_id=%016llx\nseq=%lu\nts=%lld", (unsigned long long)r.boot_id,
                (unsigned long)r.seq, (long long)r.ts_ms);
  std::string s;
  s.reserve(192);
  s += "v=" + std::to_string(kFormatVersion);
  s += "\nsite_id=" + r.site_id;
  s += "\ndevice_id=" + r.device_id;
  s += head;
  s += "\nvoltage_v=" + fixed_decimal(r.voltage_v, kVoltagePlaces);
  s += "\ncurrent_a=" + fixed_decimal(r.current_a, kCurrentPlaces);
  s += "\npower_w=" + fixed_decimal(r.power_w, kPowerPlaces);
  s += "\ntemperature_c=" + fixed_decimal(r.temperature_c, kTemperaturePlaces);
  return s;
}

std::string sign_hex(const uint8_t* key, size_t key_len, const std::string& canonical) {
  uint8_t mac[kSha256Bytes];
  hmac_sha256(key, key_len, reinterpret_cast<const uint8_t*>(canonical.data()), canonical.size(), mac);
  return to_hex(mac, sizeof mac);
}

}  // namespace trusttwin
