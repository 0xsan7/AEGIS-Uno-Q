#include <Arduino.h>
#include <Arduino_RouterBridge.h>
#include <zephyr/kernel.h>
#include "safety_policy.h"

static aegis::SafetyPolicy policy;
static struct k_spinlock policyLock;
static struct k_thread safetyThread;
static int32_t watchdogTripTick = -1;
K_THREAD_STACK_DEFINE(safetyStack, 2048);

// Only the dedicated safety thread writes LEDs after initial setup. No external
// output pins are configured. The simulated actuator is policy's integer only.
static void indicate(aegis::State state) {
  digitalWrite(LED3_R, HIGH);
  digitalWrite(LED3_G, HIGH);
  digitalWrite(LED3_B, HIGH);
  digitalWrite(state == aegis::SAFE ? LED3_G :
               state == aegis::RUNNING ? LED3_B : LED3_R, LOW);
}

static void safetyTask(void *, void *, void *) {
  int32_t shown = -1;
  for (;;) {
    const k_spinlock_key_t key = k_spin_lock(&policyLock);
    const uint64_t now = static_cast<uint64_t>(k_uptime_get());
    const auto previousState = policy.state();
    policy.tick(now);
    const aegis::State state = policy.state();
    if (previousState != aegis::FAULT_LATCHED && policy.fault() == aegis::HEARTBEAT_TIMEOUT) {
      watchdogTripTick = static_cast<int32_t>(now & 0x7fffffffU);
    }
    k_spin_unlock(&policyLock, key);
    if (shown != state) {
      indicate(state);
      shown = state;
    }
    k_sleep(K_MSEC(1));
  }
}

static aegis::Ack handleSafety(int32_t version, int32_t id, int32_t op,
                              int32_t value, int32_t observed) {
  const k_spinlock_key_t key = k_spin_lock(&policyLock);
  const aegis::Ack ack = policy.request(static_cast<uint64_t>(k_uptime_get()),
                                      version, id, op, value, observed);
  k_spin_unlock(&policyLock, key);
  return ack;
}

// This diagnostic cannot evaluate expiry. Only safetyTask records a trip here.
static int32_t readWatchdogTripTick() {
  const k_spinlock_key_t key = k_spin_lock(&policyLock);
  const int32_t tick = watchdogTripTick;
  k_spin_unlock(&policyLock, key);
  return tick;
}

static aegis::Snapshot readSnapshot() {
  const k_spinlock_key_t key = k_spin_lock(&policyLock);
  const auto status = policy.snapshot(static_cast<uint64_t>(k_uptime_get()));
  k_spin_unlock(&policyLock, key);
  return status;
}

void setup() {
  pinMode(LED3_R, OUTPUT);
  digitalWrite(LED3_R, HIGH);
  pinMode(LED3_G, OUTPUT);
  digitalWrite(LED3_G, HIGH);
  pinMode(LED3_B, OUTPUT);
  digitalWrite(LED3_B, HIGH);
  indicate(aegis::SAFE);
  // Static storage: no allocation or Bridge dependency in the expiry task.
  k_thread_create(&safetyThread, safetyStack, K_THREAD_STACK_SIZEOF(safetyStack),
                  safetyTask, nullptr, nullptr, nullptr, 0, 0, K_NO_WAIT);
  if (!Bridge.begin() || !Bridge.provide_safe("aegis.watchdog_tick", readWatchdogTripTick) ||
      !Bridge.provide_safe("aegis.snapshot", readSnapshot) ||
      !Bridge.provide_safe("aegis.safety", handleSafety)) {
    const k_spinlock_key_t key = k_spin_lock(&policyLock);
    policy.latch(aegis::STARTUP);
    k_spin_unlock(&policyLock, key);
  }
}

void loop() {
  // __loopHook services provide_safe; expiry has its own MCU thread.
  k_sleep(K_MSEC(1));
}
