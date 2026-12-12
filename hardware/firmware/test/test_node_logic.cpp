// Host tests for the node firmware's logic around signing (P0.8 step 4): INA226 settings and conversions, the
// message and topic, and the per-identity simulator keys. Plain C++17; tests/test_firmware_signing.py builds and
// runs it, and uses its `message` mode to check that Python can rebuild and verify what the firmware sends.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <set>
#include <string>

#include "config/sim_keys.h"
#include "trusttwin/canonical.h"
#include "trusttwin/ina226.h"
#include "trusttwin/message.h"

using trusttwin::Reading;

static int g_failures = 0;
static int g_checks = 0;

static void check_eq(const std::string& got, const std::string& want, const char* what) {
  ++g_checks;
  if (got != want) {
    ++g_failures;
    std::printf("FAIL %s\n  got  %s\n  want %s\n", what, got.c_str(), want.c_str());
  }
}

static void check_true(bool ok, const char* what) {
  ++g_checks;
  if (!ok) {
    ++g_failures;
    std::printf("FAIL %s\n", what);
  }
}

static void check_near(double got, double want, double tol, const char* what) {
  ++g_checks;
  if (!(std::fabs(got - want) <= tol)) {
    ++g_failures;
    std::printf("FAIL %s\n  got  %.9g\n  want %.9g\n", what, got, want);
  }
}

// Physics spec §11.1: 0.01 ohm / 0.1 ohm shunts, 2.5 uV shunt LSB, so 0.25 mA / 0.025 mA current LSB.
static void test_ina226_settings() {
  const auto main = trusttwin::ina226_settings_for("main");
  const auto ref = trusttwin::ina226_settings_for("reference");
  check_true(main.has_value() && ref.has_value(), "ina226 settings exist for both nodes");
  check_true(!trusttwin::ina226_settings_for("other").has_value(), "no ina226 settings for an unknown node");
  check_near(main->shunt_ohm, 0.01, 1e-12, "main shunt");
  check_near(ref->shunt_ohm, 0.1, 1e-12, "reference shunt");
  check_near(main->current_lsb_a, 0.00025, 1e-12, "main current LSB");
  check_near(ref->current_lsb_a, 0.000025, 1e-12, "reference current LSB");
  // CAL = 0.00512 / (current_LSB x R_shunt), datasheet equation 1.
  check_true(trusttwin::ina226_calibration(*main) == 2048, "main calibration 2048");
  check_true(trusttwin::ina226_calibration(*ref) == 2048, "reference calibration 2048");
  // Averaging 16 (physics spec), 1.1 ms conversions, continuous shunt and bus.
  check_true(trusttwin::kIna226Config == 0x4527, "ina226 config word 0x4527");
}

static void test_ina226_conversions() {
  const auto main = *trusttwin::ina226_settings_for("main");
  const auto ref = *trusttwin::ina226_settings_for("reference");
  check_near(trusttwin::ina226_bus_volts(14600), 18.25, 1e-9, "bus 14600 x 1.25 mV");
  check_near(trusttwin::ina226_current_amps(21680, main), 5.42, 1e-9, "main current 21680 x 0.25 mA");
  check_near(trusttwin::ina226_current_amps(uint16_t(-400), main), -0.1, 1e-9, "main negative current");
  check_near(trusttwin::ina226_current_amps(21680, ref), 0.542, 1e-9, "reference current 21680 x 25 uA");
  // Power LSB = 25 x current LSB.
  check_near(trusttwin::ina226_power_watts(15826, main), 98.9125, 1e-9, "main power 15826 x 6.25 mW");
  check_near(trusttwin::ina226_power_watts(15826, ref), 9.89125, 1e-9, "reference power 15826 x 0.625 mW");
}

static Reading sample() {
  Reading r;
  r.site_id = "cairo";
  r.device_id = "main";
  r.boot_id = 3735928559u;
  r.seq = 42;
  r.ts_ms = 1797087987123LL;
  r.voltage_v = 18.25;
  r.current_a = 5.42;
  r.power_w = 98.912;
  r.temperature_c = 41.5;
  return r;
}

static void test_topic() {
  check_eq(trusttwin::reading_topic("cairo", "main"), "trusttwin/cairo/main/reading", "topic main");
  check_eq(trusttwin::reading_topic("aswan", "reference"), "trusttwin/aswan/reference/reading", "topic reference");
}

static void test_message_json() {
  const std::string sig(64, 'a');
  check_eq(trusttwin::message_json(sample(), sig),
           "{\"v\":\"tt1\",\"site_id\":\"cairo\",\"device_id\":\"main\",\"boot_id\":3735928559,\"seq\":42,"
           "\"ts\":1797087987123,\"voltage_v\":18.250,\"current_a\":5.4200,\"power_w\":98.912,"
           "\"temperature_c\":41.50,\"sig\":\"" + sig + "\"}",
           "message json");
  Reading r = sample();
  r.temperature_c.reset();
  r.current_a = std::nan("");
  const std::string json = trusttwin::message_json(r, sig);
  check_true(json.find("\"temperature_c\":null") != std::string::npos, "missing temperature is null");
  check_true(json.find("\"current_a\":null") != std::string::npos, "non-finite current is null");
  r = sample();
  r.site_id = "bad|site";
  check_eq(trusttwin::message_json(r, sig), "", "no message for a bad identity");
  check_eq(trusttwin::message_json(sample(), "short"), "", "no message without a 64-hex signature");
}

// Hard rules 2 and 3: placeholder keys only, one per identity, never shared.
static void test_sim_keys() {
  std::set<std::string> seen;
  int count = 0;
  for (const char* site : {"cairo", "aswan", "alexandria"}) {
    for (const char* device : {"main", "reference"}) {
      const char* key = trusttwin::sim_key(site, device);
      ++count;
      check_true(key != nullptr, "every identity has a simulator key");
      if (!key) continue;
      check_true(std::strncmp(key, "SIM-ONLY-NOT-A-REAL-KEY", 23) == 0, "simulator key has the placeholder prefix");
      check_true(std::strlen(key) >= 32, "simulator key is at least 32 bytes");
      seen.insert(key);
    }
  }
  check_true(int(seen.size()) == count, "no two identities share a key");
  check_true(trusttwin::sim_key("cairo", "other") == nullptr, "no key for an unknown device");
  check_true(trusttwin::sim_key("giza", "main") == nullptr, "no key for an unknown site");
}

static int run_all() {
  test_ina226_settings();
  test_ina226_conversions();
  test_topic();
  test_message_json();
  test_sim_keys();
  std::printf("%d checks, %d failed\n", g_checks, g_failures);
  return g_failures == 0 ? 0 : 1;
}

int main(int argc, char** argv) {
  // `message SITE DEVICE`: one signed message for that identity with its simulator key, as the board would send it.
  if (argc == 4 && std::strcmp(argv[1], "message") == 0) {
    Reading r = sample();
    r.site_id = argv[2];
    r.device_id = argv[3];
    r.temperature_c.reset();  // includes a missing value on purpose
    const char* key = trusttwin::sim_key(argv[2], argv[3]);
    if (!key) return 2;
    const std::string canonical = trusttwin::canonical_string(r);
    const std::string sig =
        trusttwin::sign_hex(reinterpret_cast<const uint8_t*>(key), std::strlen(key), canonical);
    std::printf("%s\n", trusttwin::message_json(r, sig).c_str());
    return 0;
  }
  return run_all();
}
