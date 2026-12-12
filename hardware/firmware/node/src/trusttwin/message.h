// The MQTT message and topic a node publishes: PROVISIONAL until P0.3 writes message format v1 and the topics
// (contracts C1 and C16). Like canonical.h, everything about the format is here.
//
// The message is one JSON object with the canonical string's fields and `sig`. Measurements are written with the
// exact text of the canonical string (JSON numbers, `null` when missing), so the Verifier rebuilds the canonical
// string from the message's text without any float rounding. Topic: trusttwin/<site_id>/<device_id>/reading, one
// scope per device so the ACL (P2.1) can give main and reference separate topics.
#pragma once

#include <string>

#include "canonical.h"

namespace trusttwin {

std::string reading_topic(const std::string& site_id, const std::string& device_id);

// The JSON message for `r` signed with `sig_hex`, or "" when an identity field is invalid or `sig_hex` is not
// 64 hex characters (nothing unsigned or half-signed is ever built).
std::string message_json(const Reading& r, const std::string& sig_hex);

}  // namespace trusttwin
