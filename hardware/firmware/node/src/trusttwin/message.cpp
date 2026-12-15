#include "message.h"

namespace trusttwin {
namespace {

bool is_sig_hex(const std::string& s) {
  if (s.size() != 64) return false;
  for (char c : s) {
    if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) return false;
  }
  return true;
}

}  // namespace

std::string reading_topic(const std::string& site_id, const std::string& device_id) {
  return "twin/v1/" + site_id + "/" + device_id + "/reading";
}

std::string reading_payload(const std::string& canonical, const std::string& sig_hex) {
  if (canonical.empty() || !is_sig_hex(sig_hex)) return "";
  return canonical + "\nsig=" + sig_hex;
}

std::string payload_one_line(const std::string& payload) {
  std::string s = payload;
  for (char& c : s) {
    if (c == '\n') c = ' ';
  }
  return s;
}

}  // namespace trusttwin
