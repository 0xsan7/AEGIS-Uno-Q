#include "safety_policy.h"
#include <functional>
#include <iostream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using namespace aegis;
static void require(bool ok, const char *message) {
  if (!ok) throw std::runtime_error(message);
}
struct Rig {
  SafetyPolicy p;
  uint64_t now = 0;
  Ack query() { return p.request(now, 1, 0, STATUS, 0, 0); }
  Ack send(int32_t op, int32_t value = 0) {
    const auto before = query();
    return p.request(now, 1, before[6] + 1, op, value,
                     static_cast<int32_t>(now & 0x7fffffffU));
  }
  Ack next(int32_t op, int32_t value = 0) { now += 20; return send(op, value); }
  void arm() {
    require(send(HEARTBEAT)[2] == OK, "heartbeat");
    require(next(ARM)[2] == OK, "arm");
  }
};

int main(int argc, char **argv) {
  const std::vector<std::pair<std::string, std::function<void()>>> tests = {
    {"boot_safe", [] {
      Rig r; auto a = r.query();
      require(a == Ack{1,0,0,0,0,0,0,0,-1,0,0}, "boot snapshot");
      r.now = 10000000; require(r.query()[3] == SAFE, "idle has no lease");
    }},
    {"arm_requires_heartbeat", [] {
      Rig r; auto a = r.send(ARM);
      require(a[2] == PRECONDITION && a[3] == SAFE && a[7] == 0 && a[6] == 1, "arm denied");
    }},
    {"normal_arm_set_stop", [] {
      Rig r; r.arm(); auto a = r.next(SET, 10);
      require(a[2] == OK && a[3] == RUNNING && a[4] == 10 && a[7] == 3, "set");
      a = r.send(STOP); require(a[2] == OK && a[3] == SAFE && a[4] == 0 && a[10] == 0, "immediate stop");
      require(r.next(ARM)[2] == PRECONDITION, "stop removes heartbeat eligibility");
      require(r.next(HEARTBEAT)[2] == OK && r.next(ARM)[2] == OK, "explicit rearm");
    }},
    {"output_boundaries", [] {
      for (int32_t v : {-2147483647-1, -1, 0, 1, 10, 11, 59, 60, 61, 99, 100, 101, 2147483647}) {
        Rig r; r.arm(); auto a = r.next(SET, v);
        int expected = v < 0 || v > 60 ? RANGE : v > 10 ? INCREASE : OK;
        require(a[2] == expected, "boundary status");
        require(a[4] == (expected == OK ? v : 0), "boundary output");
      }
    }},
    {"all_outputs_from_each_ramp_level", [] {
      for (int32_t from = 0; from <= 60; from += 10) {
        for (int32_t to = -1; to <= 101; ++to) {
          Rig r; r.arm();
          for (int32_t v = 10; v <= from; v += 10) require(r.next(SET, v)[2] == OK, "ramp");
          auto a = r.next(SET, to);
          int expected = to < 0 || to > 60 ? RANGE : to - from > 10 ? INCREASE : OK;
          require(a[2] == expected && a[4] == (expected == OK ? to : from), "cross-product");
        }
      }
    }},
    {"decrease_and_increment_limits", [] {
      Rig r; r.arm(); for (int v = 10; v <= 60; v += 10) r.next(SET, v);
      require(r.next(SET, 0)[4] == 0, "unbounded safe decrease");
      require(r.next(SET, 11)[2] == INCREASE, "eleven denied");
      require(r.next(SET, 10)[2] == OK, "ten accepted");
    }},
    {"deadline_1499_1500_1501", [] {
      for (uint64_t t : {1499U, 1500U, 1501U}) {
        Rig r; r.arm(); r.next(SET, 10); r.now = t; r.p.tick(t);
        auto a = r.query();
        require(a[3] == (t < 1500 ? RUNNING : FAULT_LATCHED), "deadline state");
        require(a[4] == (t < 1500 ? 10 : 0), "deadline output");
      }
    }},
    {"snapshot_does_not_run_policy", [] {
      Rig r;
      r.arm();
      require(r.next(SET, 10)[2] == OK, "set for snapshot");
      require(r.p.snapshot(1500) == Snapshot{RUNNING, 10, NONE, 1500, 1},
              "snapshot at deadline must leave the expiry decision to the policy");
      require(r.p.snapshot(1499) == Snapshot{RUNNING, 10, NONE, 1499, 1},
              "snapshot must not update the policy clock");
      r.p.tick(1500);
      require(r.p.snapshot(1500) == Snapshot{FAULT_LATCHED, 0, HEARTBEAT_TIMEOUT, -1, 0},
              "snapshot must report the watchdog transition");
    }},
    {"late_heartbeat_cannot_revive", [] {
      Rig r; r.arm(); r.now = 1500; auto a = r.send(HEARTBEAT);
      require(a[2] == LATCHED && a[5] == HEARTBEAT_TIMEOUT && a[7] == 2, "expiry wins");
    }},
    {"heartbeat_renews_at_1499", [] {
      Rig r; r.arm(); r.now = 1499; require(r.send(HEARTBEAT)[2] == OK, "renew");
      r.now = 2998; require(r.query()[3] == RUNNING, "renewed live");
      r.now = 2999; require(r.query()[3] == FAULT_LATCHED, "renewed expiry");
    }},
    {"controls_do_not_renew", [] {
      Rig r; r.arm(); r.now = 1400; require(r.send(SET, 10)[2] == OK, "late set");
      r.now = 1500; require(r.query()[5] == HEARTBEAT_TIMEOUT, "set not heartbeat");
    }},
    {"safe_lease_expiry_and_stop_disarm", [] {
      Rig r; r.send(HEARTBEAT); r.now = 1500; require(r.query()[3] == FAULT_LATCHED, "SAFE lease expires");
      Rig s; s.send(HEARTBEAT); s.next(STOP); s.now = 10000;
      require(s.query()[3] == SAFE && s.query()[10] == 0, "STOP disarms lease");
    }},
    {"all_mutations_rejected_after_fault", [] {
      Rig r; r.arm(); r.now = 1500; auto before = r.query();
      for (int op : {-1, 1, 2, 3, 4, 99}) {
        auto a = r.next(op, 0);
        require(a[2] == LATCHED && a[4] == 0 && a[6] == before[6] && a[7] == before[7], "latched mutation");
      }
      require(r.query()[2] == OK, "query while latched");
    }},
    {"first_fault_and_clock_regression", [] {
      Rig r; r.now = 100; r.arm(); r.now = 99;
      require(r.query()[5] == CLOCK, "backwards clock");
      r.p.latch(STARTUP); require(r.query()[5] == CLOCK, "first cause retained");
      Rig s; s.p.latch(STARTUP); s.now = 9000;
      require(s.query()[5] == STARTUP && s.query()[4] == 0, "startup fault");
    }},
    {"duplicate_and_out_of_order", [] {
      Rig r; r.arm(); r.now = 100; auto before = r.query();
      for (int id : {-2147483647-1, -1, 0, 1, 2, 4, 2147483647}) {
        auto a = r.p.request(r.now, 1, id, SET, 10, 100);
        require(a[2] == SEQUENCE && a[6] == 2 && a[7] == before[7] && a[4] == 0, "sequence rejected");
      }
      require(r.send(SET, 10)[2] == OK, "next ID remains available");
    }},
    {"semantic_rejection_consumes_id_not_count", [] {
      Rig r; r.arm(); auto a = r.next(SET, 61);
      require(a[2] == RANGE && a[6] == 3 && a[7] == 2 && a[4] == 0, "range rejected");
      r.now += 20; require(r.p.request(r.now, 1, 3, SET, 10, r.now)[2] == SEQUENCE, "rejected ID replay");
      require(r.send(SET, 10)[2] == OK, "new ID accepted");
    }},
    {"freshness_500_501_and_future", [] {
      for (int age : {500, 501, -1}) {
        Rig r; r.now = 1000;
        auto a = r.p.request(r.now, 1, 1, HEARTBEAT, 0, 1000-age);
        require(a[2] == (age == 500 ? OK : STALE), "freshness boundary");
      }
      Rig r; require(r.p.request(0, 1, 1, HEARTBEAT, 0, -1)[2] == STALE, "negative stamp");
    }},
    {"wire_tick_wrap_and_long_uptime", [] {
      Rig r; r.now = 0x7fffffffULL - 100; r.arm();
      r.now += 200; require(r.send(HEARTBEAT)[2] == OK, "tick wrap renewal");
      r.now += 1500; require(r.query()[3] == FAULT_LATCHED, "64bit expiry across wrap");
      Rig s; s.now = (1ULL << 40); s.arm(); s.now += 1500;
      require(s.query()[3] == FAULT_LATCHED, "long uptime expiry");
      Rig t; t.now = 0x80000000ULL + 100;
      require(t.p.request(t.now, 1, 1, HEARTBEAT, 0, 0x7fffffff-100)[2] == OK, "old prewrap stamp");
    }},
    {"admission_19_20_and_stop_exemption", [] {
      Rig r; r.send(HEARTBEAT); r.now = 19;
      auto a = r.send(ARM); require(a[2] == RATE && a[6] == 1 && a[7] == 1, "19ms reject");
      r.now = 20; require(r.send(ARM)[2] == OK, "20ms accept");
      require(r.send(STOP)[2] == OK, "STOP no wait");
    }},
    {"invalid_ops_reserved_values_and_version", [] {
      for (int op : {-2147483647-1, -1, 5, 99, 2147483647}) {
        Rig r; auto a = r.send(op);
        require(a[2] == OPERATION && a[7] == 0 && a[4] == 0, "unknown op");
      }
      for (int op : {HEARTBEAT, ARM, STOP}) {
        Rig r; require(r.send(op, 1)[2] == OPERATION, "reserved value");
      }
      Rig r; require(r.p.request(0, 2, 1, HEARTBEAT, 0, 0)[2] == VERSION, "version guard");
      require(r.query()[6] == 0, "version not consumed");
    }},
    {"malformed_typed_status_and_safe_set", [] {
      Rig r;
      for (auto a : {r.p.request(0,1,1,STATUS,0,0), r.p.request(0,1,0,STATUS,1,0), r.p.request(0,1,0,STATUS,0,1)})
        require(a[2] == SEQUENCE && a[6] == 0, "bad status fields");
      require(r.send(SET, 0)[2] == PRECONDITION, "SET forbidden in SAFE");
    }},
    {"rejections_and_queries_do_not_feed", [] {
      Rig r; r.arm();
      for (uint64_t t = 40; t < 1500; t += 20) {
        r.now = t; require(r.send(99)[2] == OPERATION, "rejection"); r.query();
      }
      r.now = 1500; require(r.query()[5] == HEARTBEAT_TIMEOUT, "query/rejection not heartbeat");
    }},
    {"expiry_precedes_stop_and_bad_version", [] {
      Rig r; r.arm(); r.now = 1500;
      require(r.send(STOP)[2] == LATCHED, "late STOP cannot clear");
      Rig s; s.arm(); auto a = s.p.request(1500, 99, 3, HEARTBEAT, 0, 1500);
      require(a[2] == VERSION && a[3] == FAULT_LATCHED && a[5] == HEARTBEAT_TIMEOUT, "expiry before version");
    }},
    {"recovery_only_new_instance", [] {
      Rig r; r.p.latch(STARTUP);
      for (int op = 1; op <= 100; ++op) require(r.next(op)[2] == LATCHED, "no reset opcode");
      Rig fresh; require(fresh.query()[3] == SAFE && fresh.query()[5] == NONE, "boot clears volatile latch");
    }},
    {"deterministic_adversarial_invariants", [] {
      uint32_t seed = 0xAE615U;
      for (int session = 0; session < 100; ++session) {
        Rig r; r.arm();
        for (int i = 0; i < 200; ++i) {
          seed = seed * 1664525U + 1013904223U; r.now += seed % 40;
          const auto before = r.query();
          const int op = static_cast<int>((seed >> 8) % 7);
          const int value = op == SET ? static_cast<int>((seed >> 16) % 130)-10 : 0;
          const auto a = r.send(op, value);
          require(a[4] >= 0 && a[4] <= 60, "range invariant");
          require(a[3] == RUNNING || a[4] == 0, "safe output invariant");
          require(a[2] == OK || a[7] == before[7], "reject count");
          require(before[3] != FAULT_LATCHED || a[3] == FAULT_LATCHED, "latch invariant");
          if (a[2] == OK && op == SET) require(a[4]-before[4] <= 10, "increase invariant");
        }
      }
    }},
  };
  if (argc == 2 && std::string(argv[1]) == "--list") {
    for (const auto &test : tests) std::cout << test.first << '\n';
    return 0;
  }
  int passed = 0;
  for (const auto &test : tests) {
    if (argc == 2 && test.first != argv[1]) continue;
    try { test.second(); ++passed; std::cout << "PASS " << test.first << '\n'; }
    catch (const std::exception &e) { std::cerr << "FAIL " << test.first << ": " << e.what() << '\n'; return 1; }
  }
  if (!passed) return 2;
  std::cout << passed << " C++ policy cases passed\n";
}
