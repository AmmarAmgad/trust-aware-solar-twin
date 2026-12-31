// The link-drop buffer: signed messages waiting for the broker (P1.8, FR-DEV-03), the same rules as the Python
// devices' (src/trusttwin/devices/outbox.py), so the gateway cannot tell which kind of device resent a reading.
//
// Messages leave in the order they were signed and byte for byte as they were signed, so each keeps its original
// `seq` and `ts` (message spec "Late readings"). A message overtaken by a newer one would be a `replay`. The buffer
// is bounded: when it is full the oldest message goes, being the closest to too old to store, and the gap in `seq`
// shows the loss. It is in memory only, so a restart loses it; sent under a new boot it would be a `replay` anyway.
#pragma once

#include <cstddef>
#include <cstdint>
#include <deque>
#include <functional>
#include <string>

namespace trusttwin {

constexpr size_t kOutboxSize = 60;  // as the Python devices; about 16 kB of the board's 320 kB

class Outbox {
 public:
  explicit Outbox(size_t size = kOutboxSize) : size_(size == 0 ? 1 : size) {}

  size_t waiting() const { return messages_.size(); }
  uint32_t dropped() const { return dropped_; }  // messages lost because the buffer was full

  // Queues `payload` behind the others, dropping the oldest if there is no room.
  void add(const std::string& payload);

  // Sends from the oldest until empty or `send` returns false; returns how many left. A message is removed only
  // after `send` accepted it, so a failure leaves it first in line and nothing overtakes it.
  size_t send_with(const std::function<bool(const std::string&)>& send);

 private:
  size_t size_;
  uint32_t dropped_ = 0;
  std::deque<std::string> messages_;
};

}  // namespace trusttwin
