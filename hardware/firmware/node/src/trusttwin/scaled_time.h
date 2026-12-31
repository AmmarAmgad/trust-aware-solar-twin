// Compressed time (contract C17, docs/design/hardware-bridge.md): how the board's clock becomes a reading's `ts`.
//
// An emulated day would take hours at normal speed, so a scripted run may let simulated time pass `scale` times
// faster than the board's clock, counted from `epoch_ms`, the clock at power-on. The scale is a build setting
// (node_config.h) that only esp32sim builds may change; everywhere else it is 1 and `ts` is the clock itself.
#pragma once

#include <cstdint>

namespace trusttwin {

constexpr int64_t scaled_time_ms(int64_t clock_ms, int64_t epoch_ms, int64_t scale) {
  return scale == 1 ? clock_ms : epoch_ms + (clock_ms - epoch_ms) * scale;
}

}  // namespace trusttwin
