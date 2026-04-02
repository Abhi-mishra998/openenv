import pytest
import sys
import os

# Add the project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "server")))

from server.environment import DbreEnvironment
from models import DbreAction, DbreState

def test_state_before_reset():
    env = DbreEnvironment()
    state = env.state
    assert isinstance(state, DbreState)
    assert state.status == "not_initialized"
    assert state.lifecycle_stage == "NOT_INITIALIZED"
    assert state.system_health == 0.0
    assert "Call reset() first" in state.message

def test_environment_reset():
        env = DbreEnvironment()
        obs = env.reset(episode_id="1")
        assert len(obs.logs) > 0
        assert not obs.done
        assert obs.reward == 0.0
        assert env.sim_state["cpu"] == 31.0
        assert env.lifecycle_stage == "DIAGNOSING"

def test_invalid_action():
    env = DbreEnvironment()
    env.reset(episode_id="1")
    obs = env.step(DbreAction(message="inspect_logs", reasoning="test"))
    assert "cpu_usage" in obs.metadata["metrics"]  # Verify structure

def test_repeated_actions_penalty():
    env = DbreEnvironment()
    env.reset(episode_id="1")
    
    # First and second calls are okay (no extra penalty, just base efficiency penalty)
    env.step(DbreAction(message="inspect_logs", reasoning="test"))
    env.step(DbreAction(message="inspect_logs", reasoning="test"))
    
    # Third call should trigger inefficiency penalty
    obs = env.step(DbreAction(message="inspect_logs"))
    assert "Repeated action 'inspect_logs' detected" in obs.last_action_feedback
    # Base reward for inspect_logs (0.2 if new signal, but 0.0 if redundant)
    # Plus repeated penalty (-0.3)
    # Plus efficiency penalty (-0.02 * step_count)
    assert obs.reward < -0.3

def test_verify_without_fix():
    env = DbreEnvironment()
    env.reset(episode_id="1")
    
    obs = env.step(DbreAction(message="verify_recovery"))
    assert "Verification failed" in obs.last_action_feedback
    assert not env.verified
    assert not obs.done
    assert obs.reward < 0

def test_degradation_over_time():
    env = DbreEnvironment()
    env.reset(episode_id="1")
    initial_health = env.system_health
    
    # Take 5 steps
    for _ in range(5):
        env.step(DbreAction(message="inspect_logs", reasoning="test"))
        
    # Health should have decreased significantly
    assert env.system_health < initial_health - 0.5 # 0.05 * (1+2+3+4+5) = 0.75, but we also have metrics degradation

def test_root_cause_vs_symptom():
    env = DbreEnvironment()
    env.reset(episode_id="1")
    
    # Symptom fix
    obs = env.step(DbreAction(message="scale_resources"))
    assert env.sim_state["symptom_fixed"]
    assert not env.sim_state["root_cause_fixed"]
    assert obs.reward > 0 # Minor progress +0.1 - efficiency penalty

    # Now diagnose
    env.step(DbreAction(message="analyze_query"))
    assert env.sim_state["diagnosed"]
    
    # Root cause fix
    obs = env.step(DbreAction(message="add_index"))
    assert env.sim_state["root_cause_fixed"]
    assert obs.reward > 0.4 # Correct resolution +0.5 - efficiency penalty

def test_environment_verification_required():
    env = DbreEnvironment()
    env.reset(episode_id="1") # Task 1: slow_query
    
    # Diagnosis
    env.step(DbreAction(message="analyze_query"))
    assert env.sim_state["diagnosed"]
    
    # Fix root cause
    obs = env.step(DbreAction(message="add_index"))
    assert env.sim_state["root_cause_fixed"]
    assert env.sim_state["resolved"]
    assert not obs.done # Should NOT be done yet because verification is missing
    
    # Verify
    obs = env.step(DbreAction(message="verify_recovery"))
    assert env.sim_state["verified"]
    assert obs.done
    assert obs.reward > 0.5
    assert env.lifecycle_stage == "TERMINATED"

def test_environment_max_steps():
    env = DbreEnvironment()
    env.reset(episode_id="1")
    
    for _ in range(14):
        obs = env.step(DbreAction(message="inspect_logs"))
        assert not obs.done
        
    obs = env.step(DbreAction(message="inspect_logs"))
    assert obs.done # Max steps reached (15)

def test_metric_correlation_system():
    env = DbreEnvironment()
    env.reset(episode_id="1") # Task 1: slow_query, initial cpu=30, lat=40, locks=0
    
    initial_metrics = env.metrics.copy()
    initial_health = env.system_health

    # Simulate a slow query scenario
    # The environment's step method will apply degradation and correlations.
    # We will manually set metrics to simulate the effects of a slow query.

    # First, ensure high CPU and latency are simulated
    env.metrics["cpu_usage"] = 90.0
    env.metrics["latency_ms"] = 300.0
    env.metrics["lock_wait_count"] = 0 # No locks initially

    # Simulate one step to trigger degradation and correlation logic
    # The action itself doesn't matter for this specific test as we are directly manipulating metrics
    obs = env.step(DbreAction(message="inspect_logs")) 

    # Assertions for correlation:
    # 1. High CPU should increase deadlock_probability and latency
    # GEMINI.md: "if cpu > threshold: deadlock_probability += 0.3"
    # and implicitly, high CPU itself can increase latency
    assert env.metrics["deadlock_probability"] >= 0.3 # Direct correlation should add at least 0.3

    # GEMINI.md: "if slow_query: cpu += 15, latency += 20"
    # Our initial CPU is 90, lat is 300. We check if latency increased significantly.
    # The step() method also has its own degradation factors.
    # We'll focus on the *relative* increase caused by correlations.
    # The initial_metrics["latency_ms"] for task 1 is 40.0, so we expect it to be higher than 40+20.
    # But we overrode it to 300.0, so we check against that.
    assert env.metrics["latency_ms"] > 300.0 + 20.0 # Check for increase beyond base manual setting

    # Now simulate lock contention
    env.metrics["lock_wait_count"] = 5
    initial_latency_after_cpu = env.metrics["latency_ms"]

    # Simulate another step to apply lock correlation
    obs = env.step(DbreAction(message="check_locks")) # Action chosen doesn't matter

    # Assertions for lock correlation:
    # GEMINI.md: "if locks: latency += 30" (per lock)
    assert env.metrics["latency_ms"] > initial_latency_after_cpu + (30.0 * 5) # Expect increase due to locks

    # Also, verify that health score reflects these issues
    # The system_health update happens AFTER metrics are modified in step()
    # so we check the health score after the step that modified metrics.
    assert env.metrics["health_score"] < initial_health # Health should have decreased
