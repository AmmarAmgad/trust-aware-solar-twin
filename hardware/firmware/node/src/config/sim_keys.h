// Placeholder keys for the EMULATED boards only (Wokwi, esp32sim). Hard rules 2 and 3, decision 0010:
//
// - every value starts with SIM-ONLY-NOT-A-REAL-KEY: they are public, in a public repo, and protect nothing;
// - one key per device identity (site + node); main and reference never share one, even here;
// - real boards never use them: a build for a real board stops in node_config.h, and its key is provisioned per
//   board in P6.4, never put in source.
//
// The Python side (devices in P1.2, the Verifier) gets the same placeholder values through its environment
// variables when it talks to emulated boards; nothing here is ever printed by the firmware.
#pragma once

#include <cstring>

namespace trusttwin {

struct SimKey {
  const char* site_id;
  const char* device_id;
  const char* key;
};

inline constexpr SimKey kSimKeys[] = {
    {"cairo", "main", "SIM-ONLY-NOT-A-REAL-KEY-cairo-main-3f9c27d1e48b"},
    {"cairo", "reference", "SIM-ONLY-NOT-A-REAL-KEY-cairo-reference-a71e05c9b263"},
    {"aswan", "main", "SIM-ONLY-NOT-A-REAL-KEY-aswan-main-5d82be194f07"},
    {"aswan", "reference", "SIM-ONLY-NOT-A-REAL-KEY-aswan-reference-c4096f7a1e38"},
    {"alexandria", "main", "SIM-ONLY-NOT-A-REAL-KEY-alexandria-main-8be2d3507c91"},
    {"alexandria", "reference", "SIM-ONLY-NOT-A-REAL-KEY-alexandria-reference-16f4a9ce28d5"},
};

// The placeholder key of one identity, or nullptr when there is none (unknown site or device).
inline const char* sim_key(const char* site_id, const char* device_id) {
  for (const SimKey& k : kSimKeys) {
    if (std::strcmp(k.site_id, site_id) == 0 && std::strcmp(k.device_id, device_id) == 0) return k.key;
  }
  return nullptr;
}

}  // namespace trusttwin
