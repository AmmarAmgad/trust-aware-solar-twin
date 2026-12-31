#include "outbox.h"

namespace trusttwin {

void Outbox::add(const std::string& payload) {
  if (messages_.size() == size_) {
    messages_.pop_front();
    ++dropped_;
  }
  messages_.push_back(payload);
}

size_t Outbox::send_with(const std::function<bool(const std::string&)>& send) {
  size_t sent = 0;
  while (!messages_.empty() && send(messages_.front())) {
    messages_.pop_front();
    ++sent;
  }
  return sent;
}

}  // namespace trusttwin
