// SHA-256 (FIPS 180-4) in plain C++, no hardware and no library calls.
//
// Why our own instead of mbedTLS: the same source then builds for the ESP32 and for the host tests, so CI checks the
// exact code the board runs, and the firmware does not depend on an mbedTLS API that Arduino-ESP32 4.x removed
// (decision 0010). One message a second needs no hardware acceleration.
#pragma once

#include <cstddef>
#include <cstdint>

namespace trusttwin {

constexpr size_t kSha256Bytes = 32;
constexpr size_t kSha256BlockBytes = 64;

class Sha256 {
 public:
  Sha256();
  void update(const uint8_t* data, size_t len);
  // Writes the 32-byte digest. The object must not be updated again afterwards.
  void finish(uint8_t out[kSha256Bytes]);

 private:
  void compress(const uint8_t block[kSha256BlockBytes]);

  uint32_t state_[8];
  uint8_t buffer_[kSha256BlockBytes];
  size_t buffered_;
  uint64_t total_bytes_;
};

// One-shot digest of `len` bytes.
void sha256(const uint8_t* data, size_t len, uint8_t out[kSha256Bytes]);

}  // namespace trusttwin
