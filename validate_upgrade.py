"""
validate_upgrade.py  —  End-to-end validation for all 4 DBRE tasks
====================================================================

Runs the full DBREAgent + PolicyEngine directly against DbreEnvironment
(no server required).  Asserts expected scores for each task.

Usage:
    cd /Users/abhishekmishra/openenv_dbre/dbre_env
    .venv/bin/python validate_upgrade.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from server.environment import DbreEnvironment
from tasks.tasks import TASKS
from server.policy import AgentState, PolicyEngine, EpisodeTracer
from server.reasoning import FeatureExtractor, TaskClassifier
from models import DbreAction


# ─────────────────────────────────────────────────────────────────────────────
# Minimal agent for direct-env runs (no HTTP)
# ─────────────────────────────────────────────────────────────────────────────

class DirectAgent:
    """Thin wrapper that runs PolicyEngine against a live DbreEnvironment."""

    def __init__(self) -> None:
        self._policy    = PolicyEngine()
        self._extractor = FeatureExtractor()
        self._classifier = TaskClassifier()
        self.state: AgentState = AgentState()
        self.tracer: EpisodeTracer = EpisodeTracer()

    def start(self, obs, task_id: str, issue_type: str) -> None:
        meta = getattr(obs, "metadata", {}) or {}
        self.state = AgentState(
            task_id=task_id,
            issue_type=issue_type,
            logs=list(getattr(obs, "logs", []) or []),
            last_feedback=getattr(obs, "last_action_feedback", "") or "",
            metadata=meta,
        )
        self.tracer = EpisodeTracer(task_id=task_id, issue_type=issue_type)

    def update(self, obs, reward: float, done: bool, step: int) -> None:
        meta    = getattr(obs, "metadata", {}) or {}
        metrics = meta.get("metrics") or {}

        self.state.diagnosed        = bool(meta.get("diagnosed",        self.state.diagnosed))
        self.state.resolved         = bool(meta.get("resolved",         self.state.resolved))
        self.state.verified         = bool(meta.get("verified",         self.state.verified))
        self.state.system_health    = float(meta.get("system_health",   self.state.system_health))
        self.state.cpu_usage        = float(metrics.get("cpu_usage",    self.state.cpu_usage))
        self.state.latency_ms       = float(metrics.get("latency_ms",   self.state.latency_ms))
        self.state.lock_wait_count  = int(metrics.get("lock_wait_count", self.state.lock_wait_count))
        self.state.step_count       = step
        self.state.logs             = list(getattr(obs, "logs", []) or [])
        self.state.last_feedback    = getattr(obs, "last_action_feedback", "") or ""
        self.state.metadata         = meta

        if self.state.history:
            last = self.state.history[-1]
            self.tracer.record(
                step=step, action=last, reward=reward,
                reasoning=self.state.last_feedback[:80],
                stage=self.state.current_stage,
                health=self.state.system_health,
                done=done,
            )

    def decide(self):
        action = self._policy.evaluate(self.state)
        if action is not None:
            self.state.history.append(action)
        return action


# ─────────────────────────────────────────────────────────────────────────────
# RUN ONE TASK
# ─────────────────────────────────────────────────────────────────────────────

def run_task(task_id: str) -> dict:
    task = TASKS[task_id]
    env  = DbreEnvironment()
    obs  = env.reset(episode_id=task_id)

    agent = DirectAgent()
    agent.start(obs, task_id=task_id, issue_type=task.issue_type)

    MAX_STEPS = 8
    done = False
    step = 0
    total_reward = 0.0

    while not done and step < MAX_STEPS:
        action = agent.decide()
        if action is None:
            break

        step += 1
        result = env.step(DbreAction(message=action))
        obs    = result
        done   = result.done
        reward = float(result.reward or 0.0)
        total_reward += reward

        agent.update(result, reward, done, step)

    meta        = getattr(result, "metadata", {}) or {}
    final_score = meta.get("final_score")

    agent.tracer.print_summary()

    return {
        "task_id":      task_id,
        "difficulty":   task.difficulty,
        "issue_type":   task.issue_type,
        "steps":        step,
        "total_reward": round(total_reward, 4),
        "final_score":  final_score,
        "verified":     meta.get("verified", False),
        "health":       meta.get("system_health", 0.0),
    }


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    print("\n" + "=" * 64)
    print("DBRE Upgrade Validation  —  All Tasks")
    print("=" * 64)

    results = []
    failures = []

    for task_id in sorted(TASKS.keys()):
        result = run_task(task_id)
        results.append(result)

        score = result["final_score"]
        passed = score is not None and score >= 0.8

        status = "PASS" if passed else "FAIL"
        print(
            f"{status}  Task {task_id} ({result['difficulty']:<6} / {result['issue_type']:<30}) "
            f"score={score}  steps={result['steps']}  verified={result['verified']}"
        )
        if not passed:
            failures.append(task_id)

    print("\n" + "=" * 64)
    if failures:
        print(f"FAILED tasks: {failures}")
        sys.exit(1)
    else:
        print("All tasks PASSED")
        print("=" * 64)


if __name__ == "__main__":
    main()
