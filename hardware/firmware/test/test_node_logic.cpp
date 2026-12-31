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
#include "trusttwin/outbox.h"
#include "trusttwin/scaled_time.h"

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
  r.boot_id = 0xdeadbeef00c0ffeeULL;
  r.seq = 42;
  r.ts_ms = 1797087987123LL;
  r.voltage_v = 18.25;
  r.current_a = 5.42;
  r.power_w = 98.912;
  r.temperature_c = 41.5;
  return r;
}

static void test_topic() {
  check_eq(trusttwin::reading_topic("cairo", "main"), "twin/v1/cairo/main/reading", "topic main");
  check_eq(trusttwin::reading_topic("aswan", "reference"), "twin/v1/aswan/reference/reading", "topic reference");
}

static void test_payload() {
  const std::string sig(64, 'a');
  const std::string canonical = trusttwin::canonical_string(sample());
  check_eq(trusttwin::reading_payload(canonical, sig), canonical + "\nsig=" + sig, "payload is canonical, LF, sig");
  check_eq(trusttwin::reading_payload(canonical, "short"), "", "no payload without a 64-hex signature");
  check_eq(trusttwin::reading_payload(canonical, std::string(64, 'A')), "", "no payload with uppercase hex");
  check_eq(trusttwin::reading_payload("", sig), "", "no payload without a canonical string");
  check_eq(trusttwin::payload_one_line("v=1\nsite_id=cairo\nsig=ab"), "v=1 site_id=cairo sig=ab", "serial log line");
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

// The link-drop buffer (FR-DEV-03) follows the Python devices' outbox: oldest first, unchanged, bounded.
static void test_outbox() {
  trusttwin::Outbox box(3);
  std::string got;
  const auto take = [&got](const std::string& m) {
    got += m;
    return true;
  };
  check_true(box.send_with(take) == 0 && got.empty(), "an empty outbox sends nothing");
  box.add("1");
  box.add("2");
  check_true(box.send_with([](const std::string&) { return false; }) == 0, "a refused send counts as not sent");
  check_true(box.waiting() == 2, "a refused message stays");
  check_true(box.send_with(take) == 2, "both leave once the link is back");
  check_eq(got, "12", "oldest first");

  got.clear();
  for (const char* m : {"3", "4", "5", "6"}) box.add(m);
  check_true(box.waiting() == 3 && box.dropped() == 1, "a full outbox drops one message");
  int left = 2;
  const auto two = [&](const std::string& m) { return left-- > 0 && take(m); };
  check_true(box.send_with(two) == 2, "the link drops again after two");
  box.add("7");
  box.send_with(take);
  check_eq(got, "4567", "the oldest was the one dropped, and nothing overtakes a waiting message");
  check_true(trusttwin::Outbox().waiting() == 0 && trusttwin::kOutboxSize == 60, "60 by default, as in Python");
}

// Compressed time (C17): the clock itself at scale 1, `scale` times faster from the epoch otherwise.
static void test_scaled_time() {
  using trusttwin::scaled_time_ms;
  constexpr int64_t kEpoch = 1687219200000LL;  // 2023-06-20 00:00 UTC, the simulator's day
  check_true(scaled_time_ms(kEpoch + 1234, 0, 1) == kEpoch + 1234, "scale 1 is the clock, whatever the epoch");
  check_true(scaled_time_ms(kEpoch, kEpoch, 60) == kEpoch, "time starts at the epoch");
  check_true(scaled_time_ms(kEpoch + 1500, kEpoch, 60) == kEpoch + 90000, "1.5 s at 60x is 90 s");
  check_true(scaled_time_ms(kEpoch + 288000, kEpoch, 300) == kEpoch + 86400000, "288 s at 300x is a day");
}

static int run_all() {
  test_outbox();
  test_scaled_time();
  test_ina226_settings();
  test_ina226_conversions();
  test_topic();
  test_payload();
  test_sim_keys();
  std::printf("%d checks, %d failed\n", g_checks, g_failures);
  return g_failures == 0 ? 0 : 1;
}

int main(int argc, char** argv) {
  // `message SITE DEVICE`: one signed payload for that identity with its simulator key, as the board would send it,
  // on one line (LF shown as a space, as in the board's serial log).
  if (argc == 4 && std::strcmp(argv[1], "message") == 0) {
    Reading r = sample();
    r.site_id = argv[2];
    r.device_id = argv[3];
    const char* key = trusttwin::sim_key(argv[2], argv[3]);
    if (!key) return 2;
    const std::string canonical = trusttwin::canonical_string(r);
    const std::string sig =
        trusttwin::sign_hex(reinterpret_cast<const uint8_t*>(key), std::strlen(key), canonical);
    std::printf("%s\n", trusttwin::payload_one_line(trusttwin::reading_payload(canonical, sig)).c_str());
    return 0;
  }
  return run_all();
}
