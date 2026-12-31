// Build-time configuration of one node: where it runs, which site and which node it is. One firmware for every
// target (hardware instructions): these settings change, the signing, message and sensor code does not.
//
// hardware/firmware/build.py writes these numbers to a generated build_settings.h in the copy it compiles:
//   TT_TARGET  1 = esp32sim, 2 = Wokwi          (a real board has no number yet: P6 adds provisioning)
//   TT_SITE    1 = cairo, 2 = aswan, 3 = alexandria
//   TT_DEVICE  1 = main, 2 = reference
#pragma once

#if __has_include("build_settings.h")
#include "build_settings.h"
#endif

#if !defined(TT_TARGET) || !defined(TT_SITE) || !defined(TT_DEVICE)
#error "Build with hardware/firmware/build.py (it sets TT_TARGET, TT_SITE and TT_DEVICE); see hardware/README.md"
#endif

#if TT_TARGET == 1
#define TT_TARGET_NAME "esp32sim"
#define TT_WIFI_SSID "esp32sim"
#define TT_WIFI_PASSWORD "esp32sim-pass"
// esp32sim's NAT gateway; our patch hardware/esp32sim/patches/0001 maps it to the laptop's localhost broker.
#define TT_BROKER_HOST "10.0.2.2"
// esp32sim's own SNTP server on the gateway (patch 0002): the clock is the run's `--net nat,epoch=S`, so a
// scripted run needs no internet and gives the same timestamps every time.
#define TT_NTP_SERVER "10.0.2.2"
#elif TT_TARGET == 2
#define TT_TARGET_NAME "wokwi"
#define TT_WIFI_SSID "Wokwi-GUEST"
#define TT_WIFI_PASSWORD ""
// Wokwi for VS Code's built-in gateway reaches the laptop's localhost broker by this name (spike 2a).
#define TT_BROKER_HOST "host.wokwi.internal"
#define TT_NTP_SERVER "pool.ntp.org"  // Wokwi's gateway reaches the internet
#else
// Real boards get their key, Wi-Fi and broker by provisioning (P6.4), never from source or simulator settings.
#error "Unknown TT_TARGET: only the emulated boards (1 = esp32sim, 2 = Wokwi) can be built before P6.4"
#endif

#if TT_SITE == 1
#define TT_SITE_ID "cairo"
#elif TT_SITE == 2
#define TT_SITE_ID "aswan"
#elif TT_SITE == 3
#define TT_SITE_ID "alexandria"
#else
#error "Unknown TT_SITE"
#endif

#if TT_DEVICE == 1
#define TT_DEVICE_ID "main"
#elif TT_DEVICE == 2
#define TT_DEVICE_ID "reference"
#else
#error "Unknown TT_DEVICE"
#endif

#ifndef TT_BROKER_PORT
#define TT_BROKER_PORT 1883  // plain MQTT on localhost until TLS in P2.1 / P2.8; the link-drop run uses another
#endif
#ifndef TT_PERIOD_MS
#define TT_PERIOD_MS 5000  // one reading every 5 s; scripted runs may set another period
#endif

// Compressed time (C17, docs/design/hardware-bridge.md): simulated time passes TT_TIME_SCALE times faster than the
// board's clock, counted from TT_TIME_EPOCH_S, the clock at power-on. Only a scripted esp32sim run may set it.
#ifndef TT_TIME_SCALE
#define TT_TIME_SCALE 1
#endif
#ifndef TT_TIME_EPOCH_S
#define TT_TIME_EPOCH_S 0
#endif
#if TT_TIME_SCALE < 1
#error "TT_TIME_SCALE must be 1 or more"
#endif
#if TT_TIME_SCALE != 1 && TT_TARGET != 1
#error "Compressed time is only for esp32sim: every other board signs its real clock"
#endif
#if TT_TIME_SCALE != 1 && TT_TIME_EPOCH_S == 0
#error "Compressed time needs TT_TIME_EPOCH_S, the emulated clock at power-on"
#endif

// Pins of the ESP32-S3 node (parts list v0): I2C for the INA226, one GPIO for the DS18B20 (4.7 kohm pull-up).
#define TT_I2C_SDA 8
#define TT_I2C_SCL 9
#define TT_ONEWIRE_PIN 4
