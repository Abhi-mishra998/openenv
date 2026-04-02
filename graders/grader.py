import sys
sys.path.insert(0, ".")
sys.path.insert(0, "./tasks")
sys.path.insert(0, "./graders")
def grade(state_info) -> float:
    # Support both Env instance and State dictionary/model
    if hasattr(state_info, "current_task"):
        difficulty = state_info.current_task.difficulty.lower()
        steps = state_info._core_state.step_count
        action_history = state_info.actions_history
    else:
        # Dictionary handling
        difficulty = state_info.get("difficulty", "easy").lower()
        steps = state_info.get("step_count", 0)
        action_history = state_info.get("action_history", [])
    
    trace = [str(t).lower() for t in action_history]

    # Map task difficulty to integers
    if difficulty == "easy":
        task_id = 1
    elif difficulty == "medium":
        task_id = 2
    else:
        task_id = 3

    # Rule: Perfect score (1.000) for optimal step counts per USER requirement
    # EASY: 4 steps | MEDIUM: 4 steps | HARD: 5 steps
    optimal_steps = {1: 4, 2: 4, 3: 5}
    
    # Identify essential actions for resolution
    if task_id == 1:
        essential = ["inspect_logs", "add_index", "verify_recovery"]
    elif task_id == 2:
        essential = ["inspect_logs", "optimize_query", "verify_recovery"]
    else: # HARD
        essential = ["check_locks", "kill_query", "optimize_query", "verify_recovery"]

    #Award perfect score if optimal steps and all essential actions present
    if steps <= optimal_steps.get(task_id, 8):
        if all(a in trace for a in essential):
            return 1.000

    # Fallback/Penalty logic for non-optimal or incomplete runs
    base = 0.900
    penalty = (steps - optimal_steps.get(task_id, 4)) * 0.050 if steps > optimal_steps.get(task_id, 4) else 0.0
    
    for a in essential:
        if a not in trace:
            penalty += 0.200
            
    score = max(0.000, min(1.000, base - penalty))
    return round(score, 4)

