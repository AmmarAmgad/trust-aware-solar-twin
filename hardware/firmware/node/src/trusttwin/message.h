// The MQTT payload and topic a node publishes: message format v1 (C1, docs/message-spec.md) and the topic tree
// (C16, broker/acl-policy.md), both owned by P0.3.
//
// The payload is the canonical string (canonical.h), one LF, then `sig=<64 lowercase hex>`. The topic is
// twin/v1/<site_id>/<device_id>/reading: one scope per device, so main and reference never share a topic.
#pragma once

#include <string>

#include "canonical.h"

namespace trusttwin {

std::string reading_topic(const std::string& site_id, const std::string& device_id);

// The payload for a canonical string and its signature, or "" when `canonical` is empty or `sig_hex` is not
// 64 lowercase hex characters (nothing unsigned or half-signed is ever built).
std::string reading_payload(const std::string& canonical, const std::string& sig_hex);

// The payload on one line for the serial log: each LF becomes a space. v1 values never contain whitespace, so
// hardware/esp32sim/sim.py turns the spaces back into LFs and gets the exact payload.
std::string payload_one_line(const std::string& payload);

}  // namespace trusttwin
