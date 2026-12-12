// ESP32-S3 node firmware (P0.8). So far: boots, checks its own HMAC-SHA256 against a published test vector,
// and prints a heartbeat. Sensors, the signed message and MQTT come in step 4.

#include <Arduino.h>

#include <cstring>

#include "src/trusttwin/hex.h"
#include "src/trusttwin/hmac_sha256.h"

static const char kFirmwareVersion[] = "0.0.2-p0.8-step3";

// RFC 4231 test case 2. A board whose HMAC does not reproduce it must not sign anything; step 4 refuses to
// publish when this fails.
static bool hmac_self_test() {
  static const char kKey[] = "Jefe";
  static const char kMsg[] = "what do ya want for nothing?";
  static const char kWant[] = "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843";
  uint8_t mac[trusttwin::kSha256Bytes];
  trusttwin::hmac_sha256(reinterpret_cast<const uint8_t*>(kKey), std::strlen(kKey),
                         reinterpret_cast<const uint8_t*>(kMsg), std::strlen(kMsg), mac);
  return trusttwin::to_hex(mac, sizeof mac) == kWant;
}

void setup() {
  Serial.begin(115200);
  delay(100);
  Serial.printf("trusttwin node %s booted on %s rev %d\n", kFirmwareVersion, ESP.getChipModel(),
                ESP.getChipRevision());
  Serial.printf("selftest hmac-sha256 rfc4231: %s\n", hmac_self_test() ? "PASS" : "FAIL");
}

void loop() {
  Serial.printf("alive uptime_ms=%lu\n", static_cast<unsigned long>(millis()));
  delay(1000);
}
