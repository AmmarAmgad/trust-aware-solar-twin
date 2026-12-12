// ESP32-S3 node firmware (P0.8), step 1: a minimal sketch that proves the pinned toolchain builds for the
// ESP32-S3 and that the board boots in the emulators. Sensors, signing and MQTT come in later steps.

#include <Arduino.h>

static const char kFirmwareVersion[] = "0.0.1-p0.8-step1";

void setup() {
  Serial.begin(115200);
  delay(100);
  Serial.printf("trusttwin node %s booted on %s rev %d\n", kFirmwareVersion, ESP.getChipModel(),
                ESP.getChipRevision());
}

void loop() {
  Serial.printf("alive uptime_ms=%lu\n", static_cast<unsigned long>(millis()));
  delay(1000);
}
