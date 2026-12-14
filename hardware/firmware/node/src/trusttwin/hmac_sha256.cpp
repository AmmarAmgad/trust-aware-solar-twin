#include "hmac_sha256.h"

#include <cstring>

namespace trusttwin {
namespace {

// memset can be optimised away for a buffer that is never read again; a volatile write cannot.
void wipe(uint8_t* p, size_t n) {
  volatile uint8_t* v = p;
  while (n--) *v++ = 0;
}

}  // namespace

void hmac_sha256(const uint8_t* key, size_t key_len, const uint8_t* msg, size_t msg_len, uint8_t out[kSha256Bytes]) {
  uint8_t block_key[kSha256BlockBytes] = {};
  if (key_len > kSha256BlockBytes) {
    sha256(key, key_len, block_key);
  } else if (key_len > 0) {
    std::memcpy(block_key, key, key_len);
  }

  uint8_t pad[kSha256BlockBytes];
  uint8_t inner[kSha256Bytes];

  for (size_t i = 0; i < kSha256BlockBytes; ++i) pad[i] = block_key[i] ^ 0x36;
  Sha256 in;
  in.update(pad, sizeof pad);
  in.update(msg, msg_len);
  in.finish(inner);

  for (size_t i = 0; i < kSha256BlockBytes; ++i) pad[i] = block_key[i] ^ 0x5c;
  Sha256 outer;
  outer.update(pad, sizeof pad);
  outer.update(inner, sizeof inner);
  outer.finish(out);

  wipe(block_key, sizeof block_key);
  wipe(pad, sizeof pad);
  wipe(inner, sizeof inner);
}

}  // namespace trusttwin
