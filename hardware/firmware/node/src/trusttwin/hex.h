// Lowercase hex encoding for signatures (the message's `sig` field is hex, docs/message-spec.md).
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace trusttwin {

std::string to_hex(const uint8_t* data, size_t len);

// Parses an even-length hex string (either case) into `out`. Returns false, leaving `out` empty, on bad input.
bool from_hex(const std::string& hex, std::vector<uint8_t>& out);

}  // namespace trusttwin
