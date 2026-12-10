#pragma once

#include <array>
#include <cstdint>
#include <limits>

namespace aegis {
enum State : int32_t { SAFE = 0, RUNNING = 1, FAULT_LATCHED = 2 };
enum Fault : int32_t { NONE = 0, HEARTBEAT_TIMEOUT = 1, STARTUP = 2, CLOCK = 3 };
enum Operation : int32_t { STATUS = 0, HEARTBEAT = 1, ARM = 2, SET = 3, STOP = 4 };
enum Status : int32_t {
  OK = 0, VERSION = 1, SEQUENCE = 2, STALE = 3, RATE = 4,
  OPERATION = 5, PRECONDITION = 6, RANGE = 7, INCREASE = 8, LATCHED = 9
};
using Ack = std::array<int32_t, 11>;
using Snapshot = std::array<int32_t, 5>;

// No transport, GPIO, allocations or wall-clock dependency. Firmware serializes
// access and injects MCU uptime; tests execute this exact policy with fake time.
class SafetyPolicy {
 public:
  static constexpr uint64_t TIMEOUT_MS = 1500;
  static constexpr uint32_t FRESH_MS = 500;
  static constexpr uint64_t MIN_INTERVAL_MS = 20;
  static constexpr int32_t MAX_OUTPUT = 60;
  static constexpr int32_t MAX_INCREASE = 10;

  void latch(Fault cause) {
    if (state_ == FAULT_LATCHED) return;
    output_ = 0;
    lease_ = false;
    fault_ = cause;
    state_ = FAULT_LATCHED;
  }

  void tick(uint64_t now) {
    if (now < last_time_) latch(CLOCK);
    last_time_ = now;
    if (lease_ && now - heartbeat_ >= TIMEOUT_MS) latch(HEARTBEAT_TIMEOUT);
  }

  Ack request(uint64_t now, int32_t version, int32_t id, int32_t op,
              int32_t value, int32_t observed) {
    tick(now);  // Expiry wins even when the incoming message is a heartbeat.
    if (version != 1) return reply(now, id, VERSION);
    if (op == STATUS) {
      return reply(now, id, (id == 0 && value == 0 && observed == 0) ? OK : SEQUENCE);
    }
    if (state_ == FAULT_LATCHED) return reply(now, id, LATCHED);
    if (id <= 0 || last_id_ == INT_MAX_VALUE || id != last_id_ + 1)
      return reply(now, id, SEQUENCE);
    const uint32_t age = (static_cast<uint32_t>(now & TICK_MASK) -
                          static_cast<uint32_t>(observed)) & TICK_MASK;
    if (observed < 0 || age > FRESH_MS) return reply(now, id, STALE);
    if (!(op == STOP && value == 0) && admitted_ && now - admission_ < MIN_INTERVAL_MS)
      return reply(now, id, RATE);
    last_id_ = id;
    admission_ = now;
    admitted_ = true;
    Status status = OK;
    if (op < HEARTBEAT || op > STOP || (op != SET && value != 0)) {
      status = OPERATION;
    } else if (op == HEARTBEAT) {
      heartbeat_ = now;
      lease_ = true;
    } else if (op == ARM) {
      if (state_ != SAFE || !lease_) status = PRECONDITION;
      else state_ = RUNNING;  // SAFE invariant already guarantees output == 0.
    } else if (op == STOP) {
      output_ = 0;
      state_ = SAFE;
      lease_ = false;
    } else if (state_ != RUNNING) {
      status = PRECONDITION;
    } else if (value < 0 || value > 100 || value > MAX_OUTPUT) {
      status = RANGE;
    } else if (value - output_ > MAX_INCREASE) {
      status = INCREASE;
    } else {
      output_ = value;
    }
    if (status == OK && accepted_ < INT_MAX_VALUE) ++accepted_;
    return reply(now, id, status);
  }

  State state() const { return state_; }
  Fault fault() const { return fault_; }
  // Observe the policy without running expiry or changing its clock.
  Snapshot snapshot(uint64_t now) const {
    return {state_, output_, fault_, heartbeatAge(now), lease_ ? 1 : 0};
  }

 private:
  static constexpr uint32_t TICK_MASK = 0x7fffffffU;
  static constexpr int32_t INT_MAX_VALUE = std::numeric_limits<int32_t>::max();
  int32_t heartbeatAge(uint64_t now) const {
    if (!lease_) return -1;
    const uint64_t age = now >= heartbeat_ ? now - heartbeat_ : 0;
    return static_cast<int32_t>(
        age > static_cast<uint64_t>(INT_MAX_VALUE) ? INT_MAX_VALUE : age);
  }
  Ack reply(uint64_t now, int32_t id, Status status) const {
    return {1, id, status, state_, output_, fault_, last_id_, accepted_,
            heartbeatAge(now), static_cast<int32_t>(now & TICK_MASK), lease_ ? 1 : 0};
  }
  State state_ = SAFE;
  Fault fault_ = NONE;
  int32_t output_ = 0, last_id_ = 0, accepted_ = 0;
  bool lease_ = false, admitted_ = false;
  uint64_t heartbeat_ = 0, admission_ = 0, last_time_ = 0;
};
}  // namespace aegis
