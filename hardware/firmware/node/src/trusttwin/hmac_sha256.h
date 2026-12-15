// HMAC-SHA256 (RFC 2104), the MAC every node signs its readings with (contract C2: 32 bytes over the canonical
// string). Built on our own SHA-256 so the host tests check the exact code the board runs.
#pragma once

#include <cstddef>
#include <cstdint>

#include "sha256.h"

namespace trusttwin {

// HMAC-SHA256 of `msg` under `key`. Keys longer than one block are hashed first, as RFC 2104 says. The key is
// wiped from this function's stack before it returns; callers own their copy.
void hmac_sha256(const uint8_t* key, size_t key_len, const uint8_t* msg, size_t msg_len, uint8_t out[kSha256Bytes]);

}  // namespace trusttwin
