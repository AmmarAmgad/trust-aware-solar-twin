// ESP32-S3 node firmware (P0.8): reads its panel's INA226 and DS18B20, signs each reading with its own key and
// publishes it to the local broker. One firmware for main and reference, for esp32sim and Wokwi; which one is
// build-time config (src/config/node_config.h), set by hardware/firmware/build.py.
//
// This file is the hardware glue only: I2C, OneWire, Wi-Fi, NTP and MQTT. What the bytes mean (INA226
// conversions, canonical string, signature, message) is in src/trusttwin/ and is tested on the host.
//
// Safety rules kept here:
// - a reading with a sensor that does not answer is skipped, never sent with a made-up value (message format v1
//   has no "missing" value);
// - nothing is published before the HMAC self-test passes, before the clock is set, or without this identity's
//   own key; the key is never printed;
// - the broker is the local one only (build-time host), plain MQTT on localhost until TLS (P2.8).

#include <Arduino.h>
#include <DallasTemperature.h>
#include <OneWire.h>
#include <PubSubClient.h>
#include <WiFi.h>
#include <Wire.h>
#include <esp_random.h>
#include <sys/time.h>

#include <cstring>
#include <ctime>

#include "src/config/node_config.h"
#include "src/config/sim_keys.h"
#include "src/trusttwin/canonical.h"
#include "src/trusttwin/hex.h"
#include "src/trusttwin/hmac_sha256.h"
#include "src/trusttwin/ina226.h"
#include "src/trusttwin/message.h"

static const char kFirmwareVersion[] = "0.1.0-p0.8";
static constexpr int64_t kClockValidAfterMs = 1704067200000LL;  // 2024-01-01: earlier means "not set yet"
static constexpr size_t kMqttBufferBytes = 512;                // v1 payloads are about 250 bytes

static WiFiClient g_net;
static PubSubClient g_mqtt(g_net);
static OneWire g_onewire(TT_ONEWIRE_PIN);
static DallasTemperature g_ds18b20(&g_onewire);

static bool g_selftest_ok = false;
static bool g_ina_ok = false;
static const char* g_key = nullptr;
static trusttwin::Ina226Settings g_ina{};
static uint64_t g_boot_id = 0;  // set at the first publish, once the clock is known
static uint32_t g_seq = 0;
static String g_topic;
static String g_client_id;
static unsigned long g_last_ms = 0;

// RFC 4231 test case 2: a board whose HMAC does not reproduce it must not sign anything.
static bool hmac_self_test() {
  static const char kKey[] = "Jefe";
  static const char kMsg[] = "what do ya want for nothing?";
  static const char kWant[] = "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843";
  uint8_t mac[trusttwin::kSha256Bytes];
  trusttwin::hmac_sha256(reinterpret_cast<const uint8_t*>(kKey), std::strlen(kKey),
                         reinterpret_cast<const uint8_t*>(kMsg), std::strlen(kMsg), mac);
  return trusttwin::to_hex(mac, sizeof mac) == kWant;
}

// Message format v1 test vector 1 (docs/message-spec.md): the board must build the same canonical string and
// signature as the spec before it signs a real reading. The key is the spec's public test key, used only here.
static bool c1_vector_self_test() {
  static const char kKey[] = "SIM-ONLY-NOT-A-REAL-KEY-main-0001";
  static const char kWant[] = "0f92767eaf7b16b5380541d2dec860d40841c2beb566638a552006e2627a9b89";
  trusttwin::Reading r;
  r.site_id = "cairo";
  r.device_id = "main";
  r.boot_id = 0x0123456789abcdefULL;
  r.seq = 42;
  r.ts_ms = 1700000000000LL;
  r.voltage_v = 13.5;
  r.current_a = 4.21;
  r.power_w = 56.835;
  r.temperature_c = 31.2;
  const std::string canonical = trusttwin::canonical_string(r);
  return trusttwin::sign_hex(reinterpret_cast<const uint8_t*>(kKey), std::strlen(kKey), canonical) == kWant;
}

static bool ina_write(uint8_t reg, uint16_t value) {
  Wire.beginTransmission(trusttwin::kIna226Address);
  Wire.write(reg);
  Wire.write(uint8_t(value >> 8));
  Wire.write(uint8_t(value & 0xff));
  return Wire.endTransmission() == 0;
}

static bool ina_read(uint8_t reg, uint16_t& value) {
  Wire.beginTransmission(trusttwin::kIna226Address);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(trusttwin::kIna226Address, uint8_t(2)) != 2) return false;
  const uint8_t hi = Wire.read();
  const uint8_t lo = Wire.read();
  value = uint16_t((hi << 8) | lo);
  return true;
}

// Finds the INA226 by its manufacturer id and programs averaging and calibration for this node's shunt.
static bool ina_setup() {
  uint16_t id = 0;
  if (!ina_read(trusttwin::kIna226RegManufacturer, id) || id != trusttwin::kIna226ManufacturerTi) return false;
  return ina_write(trusttwin::kIna226RegConfig, trusttwin::kIna226Config) &&
         ina_write(trusttwin::kIna226RegCalibration, trusttwin::ina226_calibration(g_ina));
}

static int64_t now_ms() {
  struct timeval tv;
  gettimeofday(&tv, nullptr);
  return int64_t(tv.tv_sec) * 1000 + tv.tv_usec / 1000;
}

static void wifi_connect() {
  if (WiFi.status() == WL_CONNECTED) return;
  Serial.printf("wifi: joining %s\n", TT_WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(TT_WIFI_SSID, TT_WIFI_PASSWORD);
  for (int i = 0; i < 150 && WiFi.status() != WL_CONNECTED; ++i) delay(100);
  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("wifi: connected ip=%s\n", WiFi.localIP().toString().c_str());
  } else {
    Serial.println("wifi: not connected, will retry");
  }
}

static bool mqtt_connect() {
  if (g_mqtt.connected()) return true;
  if (WiFi.status() != WL_CONNECTED) return false;
  if (g_mqtt.connect(g_client_id.c_str())) {
    Serial.printf("mqtt: connected to %s:%d\n", TT_BROKER_HOST, TT_BROKER_PORT);
    return true;
  }
  Serial.printf("mqtt: connect to %s:%d failed, state=%d\n", TT_BROKER_HOST, TT_BROKER_PORT, g_mqtt.state());
  return false;
}

static trusttwin::Reading take_reading() {
  trusttwin::Reading r;
  r.site_id = TT_SITE_ID;
  r.device_id = TT_DEVICE_ID;
  r.boot_id = g_boot_id;
  r.ts_ms = now_ms();  // `seq` is given in publish_one, only to a complete reading

  if (!g_ina_ok) g_ina_ok = ina_setup();  // a sensor plugged in later is picked up
  uint16_t bus = 0, current = 0, power = 0;
  if (g_ina_ok && ina_read(trusttwin::kIna226RegBus, bus) && ina_read(trusttwin::kIna226RegCurrent, current) &&
      ina_read(trusttwin::kIna226RegPower, power)) {
    r.voltage_v = trusttwin::ina226_bus_volts(bus);
    r.current_a = trusttwin::ina226_current_amps(current, g_ina);
    r.power_w = trusttwin::ina226_power_watts(power, g_ina);
  } else {
    g_ina_ok = false;  // leaves V, I and P missing
  }

  g_ds18b20.requestTemperatures();
  const float t = g_ds18b20.getTempCByIndex(0);
  if (t != DEVICE_DISCONNECTED_C) r.temperature_c = t;  // otherwise missing
  return r;
}

static void publish_one() {
  if (!g_selftest_ok || g_key == nullptr) {
    Serial.println("publish: refused (self-test failed or no key for this identity)");
    return;
  }
  if (now_ms() < kClockValidAfterMs) {
    Serial.println("publish: waiting for the clock (NTP)");
    return;
  }
  if (g_boot_id == 0) {
    // Set once the clock is known. The hardware RNG alone is not enough: an emulator starts it the same way on every
    // boot, so two boots would share a boot_id and a restart would look like a replay. Mixing in the boot time
    // (milliseconds, never the same for two boots of one node) keeps it unique there and random on a real board.
    const uint64_t t = static_cast<uint64_t>(now_ms());
    g_boot_id = ((static_cast<uint64_t>(esp_random()) << 32) | esp_random()) ^ t;
    if (g_boot_id == 0) g_boot_id = 1;  // 0 means "not set yet"
    Serial.printf("boot_id=%016llx\n", static_cast<unsigned long long>(g_boot_id));
  }
  if (!mqtt_connect()) return;

  trusttwin::Reading r = take_reading();
  const std::string missing = trusttwin::missing_measurements(r);
  if (!missing.empty()) {
    // v1 has no "missing" value, and a made-up number would be a lie the Verifier cannot see: skip this reading.
    // `seq` is not used up, so the next complete reading carries on from the last one sent.
    Serial.printf("publish: skipped, sensor missing: %s\n", missing.c_str());
    return;
  }
  r.seq = g_seq + 1;
  const std::string canonical = trusttwin::canonical_string(r);
  const std::string sig = trusttwin::sign_hex(reinterpret_cast<const uint8_t*>(g_key), std::strlen(g_key), canonical);
  const std::string payload = trusttwin::reading_payload(canonical, sig);
  if (payload.empty()) {
    Serial.println("publish: no message built (invalid identity)");
    return;
  }
  g_seq = r.seq;  // used up even if the publish fails: v1 allows gaps, never a repeat
  const bool ok = g_mqtt.publish(g_topic.c_str(), payload.c_str());
  Serial.printf("publish: %s seq=%lu %s\n", ok ? "ok" : "FAILED", static_cast<unsigned long>(r.seq),
                trusttwin::payload_one_line(payload).c_str());
}

void setup() {
  Serial.begin(115200);
  delay(100);
  Serial.printf("trusttwin node %s target=%s site=%s device=%s on %s\n", kFirmwareVersion, TT_TARGET_NAME,
                TT_SITE_ID, TT_DEVICE_ID, ESP.getChipModel());

  const bool rfc_ok = hmac_self_test();
  const bool c1_ok = c1_vector_self_test();
  g_selftest_ok = rfc_ok && c1_ok;
  Serial.printf("selftest hmac-sha256 rfc4231: %s\n", rfc_ok ? "PASS" : "FAIL");
  Serial.printf("selftest message-format v1 vector 1: %s\n", c1_ok ? "PASS" : "FAIL");
  g_key = trusttwin::sim_key(TT_SITE_ID, TT_DEVICE_ID);
  g_ina = *trusttwin::ina226_settings_for(TT_DEVICE_ID);
  g_topic = trusttwin::reading_topic(TT_SITE_ID, TT_DEVICE_ID).c_str();
  g_client_id = String("trusttwin-") + TT_SITE_ID + "-" + TT_DEVICE_ID;
  Serial.printf("topic=%s\n", g_topic.c_str());

  Wire.begin(TT_I2C_SDA, TT_I2C_SCL);
  g_ina_ok = ina_setup();
  Serial.printf("ina226: %s (shunt %.3f ohm, cal %u)\n", g_ina_ok ? "found" : "MISSING", g_ina.shunt_ohm,
                trusttwin::ina226_calibration(g_ina));
  g_ds18b20.begin();
  g_ds18b20.setResolution(12);
  Serial.printf("ds18b20: %d found\n", g_ds18b20.getDeviceCount());

  wifi_connect();
  configTime(0, 0, TT_NTP_SERVER);  // UTC; `ts` is milliseconds since the Unix epoch
  g_mqtt.setServer(TT_BROKER_HOST, TT_BROKER_PORT);
  g_mqtt.setBufferSize(kMqttBufferBytes);
}

void loop() {
  wifi_connect();
  g_mqtt.loop();
  const unsigned long now = millis();
  if (g_last_ms == 0 || now - g_last_ms >= TT_PERIOD_MS) {
    g_last_ms = now;
    publish_one();
  }
  delay(10);
}
