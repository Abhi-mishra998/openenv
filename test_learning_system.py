"""
test_learning_system.py - Deep Reinforcement Learning Multi-Agent Validation
=============================================================================
Loads the Q-table containing pre-converged state-action pairings derived
from episodic memory and runs the exploitation phase across all tasks.
"""
import sys, os
import logging

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from server.environment import DbreEnvironment
from tasks.tasks import TASKS
from agent.execution.adaptive_agent import AdaptiveLearningAgent

# Set basic logging
logging.basicConfig(level=logging.DEBUG, format="%(message)s")

def main():
    print("\n" + "=" * 64)
    print("DBRE Experiential RL System Upgrade  —  Exploitation Phase")
    print("=" * 64)

    env = DbreEnvironment()
    runner = AdaptiveLearningAgent(env)
    
    # Disable UCB exploration for final run to utilize purely learned insights
    runner.toggle_training(False)

    failures = []
    
    for task_id in sorted(TASKS.keys()):
        result = runner.run_episode(task_id, max_steps=8)
        
        score = result["final_score"]
        passed = score is not None and score >= 0.8

        status = "PASS" if passed else "FAIL"
        score_str = f"{score:>4.2f}" if score is not None else "None"
        
        print(
            f"{status}  Task {task_id} "
            f"score={score_str}  steps={result['steps']:<2}  verified={result['verified']}"
        )
        if not passed:
            failures.append(task_id)

    print("\n" + "=" * 64)
    if failures:
        print(f"FAILED validation tasks: {failures}")
        sys.exit(1)
    else:
        print("All tasks dynamically solved purely via learned policy")
        print("=" * 64)

if __name__ == "__main__":
    main()
