import pytest
import sys
sys.path.insert(0, '..')
from server.environment import DbreEnvironment
from models import DbreAction
from unittest.mock import MagicMock, AsyncMock
import asyncio

def test_structured_metrics():
    env = DbreEnvironment()
    obs = env.reset()
    
    assert "metrics" in obs.metadata
    metrics = obs.metadata["metrics"]
    assert "cpu_usage" in metrics
    assert "latency_ms" in metrics
    assert "health_score" in metrics
    assert "lock_wait_count" in metrics
    
    # Take an action that should change metrics
    obs = env.step(DbreAction(message="restart_db", reasoning="test"))
    new_metrics = obs.metadata["metrics"]
    assert new_metrics["cpu_usage"] > metrics["cpu_usage"]
    assert new_metrics["health_score"] < metrics["health_score"]

def test_task_metadata():
    env = DbreEnvironment()
    obs = env.reset()
    
    assert "task_type" in obs.metadata
    assert "difficulty" in obs.metadata
    assert obs.metadata["task_type"] in ["slow_query_diagnosis", "performance_tuning", "dual_root_cause_incident"]



def test_success_criteria_enforcement():
    env = DbreEnvironment()
    env.reset(episode_id="1") # Task 1: slow_query
    
    # Try verify_recovery early
    obs = env.step(DbreAction(message="verify_recovery", reasoning="test"))
    assert not obs.done
    assert "Verification failed" in obs.last_action_feedback
    
    # Resolve properly
    env.step(DbreAction(message="inspect_logs", reasoning="test"))
    env.step(DbreAction(message="analyze_query", reasoning="test"))
    env.step(DbreAction(message="add_index", reasoning="test")) # remediation for task 1
    
    assert env.resolved
    
    # Still need verify_recovery to finish (unless steps reach limit)
    obs = env.step(DbreAction(message="check_locks", reasoning="test"))
    assert not obs.done
    
    # Now verify_recovery
    obs = env.step(DbreAction(message="verify_recovery", reasoning="test"))
    assert obs.done
    assert env.verified
    assert obs.metadata["final_score"] is not None

if __name__ == "__main__":
    pytest.main([__file__])
