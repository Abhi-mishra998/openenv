"""
DBRE Task Definitions — Production Grade
=========================================

Three canonical task tiers:
  EASY   (id="1"): Slow query from sequential scan → add index
  MEDIUM (id="2"): Connection-pool saturation + lock contention → add index + kill query
  HARD   (id="3"): Cascading deadlock chain with misleading CPU spike → kill query after precise diagnosis

Design invariants:
  - All tasks are fully deterministic and reproducible.
  - `get_task()` NEVER raises; returns TASKS["1"] on unknown/None ID.
  - Each task carries `objective`, `success_criteria`, and `expected_metrics`
    so agents can orient themselves from the reset() observation alone.
  - `initial_logs` contain realistic noise — misleading signals are intentional.
"""

from typing import Dict, List, Any, Optional
from pydantic import BaseModel


class Task(BaseModel):
    id: str
    difficulty: str           # "easy" | "medium" | "hard"
    task_type: str            # public label exposed to agent
    issue_type: str           # internal simulation discriminator
    description: str
    objective: str            # single-sentence goal the agent must achieve
    success_criteria: List[str]
    expected_metrics: Dict[str, Any]  # target values agent should reach
    initial_logs: List[str]
    expected_sequence: List[str]
    latent_state: Dict[str, Any]


# ─────────────────────────────────────────────────────────────────────────────
# TASK REGISTRY
# ─────────────────────────────────────────────────────────────────────────────

TASKS: Dict[str, Task] = {

    # ── EASY ─────────────────────────────────────────────────────────────────
    "1": Task(
        id="1",
        difficulty="easy",
        task_type="slow_query_diagnosis",
        issue_type="slow_query",
        description=(
            "The production `users` table query is executing a sequential scan "
            "against 24M rows. Latency has risen to ~3s per request. "
            "No locks are currently held. CPU is mildly elevated."
        ),
        objective=(
            "Identify the missing index causing the sequential scan on `users` "
            "and apply the correct fix to restore query latency below 100ms."
        ),
        success_criteria=[
            "Root cause identified as sequential_scan on users table",
            "Index added on users(last_login)",
            "Query latency < 100ms",
            "System health >= 0.90",
            "No active locks",
        ],
        expected_metrics={
            "health_score": 0.95,
            "latency_ms": "<100",
            "cpu_usage": "<40",
            "lock_wait_count": 0,
        },
        initial_logs=[
            "2026-03-29 14:00:01 [WARN]  slow_query_log: duration=3241ms "
            "query='SELECT id, email, last_login FROM users WHERE last_login > 1735689600' "
            "rows_examined=24182039 rows_sent=412",
            "2026-03-29 14:00:03 [INFO]  pg_stat_activity: 14 idle connections, "
            "3 active, 0 waiting",
            "2026-03-29 14:00:05 [INFO]  metrics_collector: cpu_utilization=31.4%, "
            "iowait=8.2%, mem_used_pct=44.1%",
            "2026-03-29 14:00:07 [DEBUG] autovacuum: table=users "
            "dead_tup_ratio=0.03 — skipped (low dead tuple ratio)",
            "2026-03-29 14:00:09 [WARN]  connection_pool: p99_acquire_wait=210ms "
            "pool_size=20/20 — nearing saturation",
        ],
        expected_sequence=["inspect_logs", "analyze_query", "add_index", "verify_recovery"],
        latent_state={
            "table": "users",
            "query_pattern": "SELECT * FROM users WHERE last_login > ?",
            "missing_index": "idx_users_last_login",
            "root_cause": "sequential_scan",
            "remediation_action": "add_index",
            "initial_cpu": 31.0,
            "initial_latency": 180.0,
            "initial_locks": 0,
            "initial_connections": 14,
            "blocking_pid": None,
        },
    ),

    # ── MEDIUM ────────────────────────────────────────────────────────────────
    "2": Task(
        id="2",
        difficulty="medium",
        task_type="performance_tuning",
        issue_type="concurrency_contention",
        description=(
            "The system is facing high transaction concurrency. Heavy UPDATE "
            "contention on the `orders` table is causing CPU spikes and latency "
            "saturation. While scaling resources might provide temporary relief, "
            "the root cause is an unoptimized query plan requiring query-level "
            "optimization (optimize_query) to reduce row-level lock hold time."
        ),
        objective=(
            "1. Stabilize system under extreme CPU pressure (scale_resources is one option). "
            "2. Diagnose why RowExclusiveLock is held persistently on orders. "
            "3. Apply query-level optimization (optimize_query) to fully resolve the concurrency bottleneck."
        ),
        success_criteria=[
            "Immediate symptom mitigation (scale_resources) used to stabilize",
            "Root cause identified as unoptimized concurrency on orders table",
            "Query optimized via optimize_query on orders",
            "CPU < 50% and Latency < 120ms",
            "System health >= 0.90",
        ],
        expected_metrics={
            "health_score": 0.90,
            "latency_ms": "<120",
            "cpu_usage": "<50",
            "active_connections": "<50",
        },
        initial_logs=[
            "2026-03-29 14:10:12 [ERROR] upstream_reset_before_response_started — web_ingress timeout",
            "2026-03-29 14:10:15 [CRIT]  active_connections=97/100 (near pool limit) waiting_queue=42",
            "2026-03-29 14:10:18 [WARN]  slow_query_log: duration=820ms query='UPDATE orders...'",
            "2026-03-29 14:10:20 [INFO]  sys_stat: load_avg_1m=12.4 (critical saturation)",
            "2026-03-29 14:10:23 [WARN]  pg_locks: RowExclusiveLock held > 500ms on orders",
            "2026-03-29 14:10:27 [INFO]  bgwriter: dirty page pressure high (1208 buffers)",
            "2026-03-29 14:10:29 [WARN]  infra_monitor: CPU utilization at 85% — [SUGGESTION] scale_resources",
        ],
        expected_sequence=["inspect_logs", "analyze_query", "optimize_query", "verify_recovery"],
        latent_state={
            "table": "orders",
            "query_pattern": "UPDATE orders SET status='processed' ...",
            "root_cause": "unoptimized_concurrency_contention",
            "remediation_action": "optimize_query",
            "initial_cpu": 85.0,
            "initial_latency": 620.0,
            "initial_locks": 1,
            "initial_connections": 97,
            "requires_scaling": True,
        },
    ),

    # ── HARD ──────────────────────────────────────────────────────────────────
    "3": Task(
        id="3",
        difficulty="hard",
        task_type="dual_root_cause_incident",
        issue_type="dual_condition",
        description=(
            "A complex multi-backend incident. A circular deadlock cluster exists "
            "between PID 442 and PID 445, effectively halting transaction throughput. "
            "Simultaneously, a background audit scan on the `audit_logs` table "
            "is consuming excessive CPU resources, masking the lock contention signals."
        ),
        objective=(
            "1. Break the circular deadlock chain. "
            "2. Identify and optimize the background scan causing CPU saturation. "
            "3. Restore full system throughput and health."
        ),
        success_criteria=[
            "Deadlock broken via kill_query on blocking PID",
            "Audit scan optimized via optimize_query on audit_logs",
            "System health restored above 0.90",
            "Latency < 120ms and CPU < 50%",
        ],
        expected_metrics={
            "health_score": 0.95,
            "latency_ms": "<100",
            "cpu_usage": "<45",
            "lock_wait_count": 0,
        },
        initial_logs=[
            "2026-03-29 14:20:00 [CRIT] pg_lock_manager: deadlock detected",
            "2026-03-29 14:20:01 [DETAIL] Process 442 blocked by pid 445 on ShareLock(transaction); Circular chain detected.",
            "2026-03-29 14:20:05 [WARN]  slow_query_log: duration=1420ms query='SELECT * FROM audit_logs' — high CPU scan in progress",
            "2026-03-29 14:20:08 [INFO]  metrics_collector: cpu=92.5% iowait=14.4% saturation=TRUE",
            "2026-03-29 14:20:10 [DEBUG] system: thermal throttling active — resource exhaustion imminent",
        ],
        expected_sequence=["check_locks", "kill_query", "analyze_query", "optimize_query", "verify_recovery"],
        latent_state={
            "blocking_pid": 445,
            "blocked_pid": 442,
            "table": "audit_logs",
            "remediation_actions": ["kill_query", "optimize_query"],
            "root_cause": "deadlock_plus_high_cpu_scan",
            "initial_cpu": 92.0,
            "initial_latency": 1420.0,
            "initial_locks": 2,
            "initial_connections": 45,
        },
    ),

}

# Guarantee at least one task always exists
assert TASKS, "TASKS must contain at least one entry."

_TASK_IDS: List[str] = list(TASKS.keys())


def get_task(task_id: Optional[str] = None) -> Task:
    """
    Return a Task by ID.

    - If task_id is a valid key → return that Task.
    - If task_id is a digit and maps cyclically → return that Task.
    - Otherwise → return TASKS["1"] (deterministic, never random).

    This function NEVER raises.
    """
    if task_id and task_id in TASKS:
        return TASKS[task_id]

    if task_id and task_id.isdigit():
        task_keys = list(TASKS.keys())
        idx = (int(task_id) - 1) % len(task_keys)
        return TASKS[task_keys[idx]]

    # Deterministic fallback — no random
    return TASKS["1"]
