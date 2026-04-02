import sys
sys.path.insert(0, ".")
from client import DbreEnv
from models import DbreAction

def test_local_env():
    try:
        with DbreEnv(base_url="http://localhost:8000").sync() as env:
            print("Resetting environment...")
            result = env.reset()
            obs = result.observation
            print(f"Initial Logs: {obs.logs}")
            print(f"Initial Metadata: {obs.metadata}")
            
            print("\nStepping: inspect_logs")
            result = env.step(DbreAction(message="inspect_logs"))
            obs = result.observation
            print(f"Feedback: {obs.last_action_feedback}")
            print(f"Reward: {result.reward}")
            
            print("\nStepping: analyze_query")
            result = env.step(DbreAction(message="analyze_query"))
            obs = result.observation
            print(f"Feedback: {obs.last_action_feedback}")
            print(f"Reward: {result.reward}")
            print(f"Done: {result.done}")
            print(f"Metadata: {obs.metadata}")
            
            if not result.done:
                # Try to finish it based on task (UPDATED: no check_locks)
                task_id = obs.metadata.get("task_id")
                if task_id == "1": # easy - index
                    print("\nStepping: add_index")
                    result = env.step(DbreAction(message="add_index"))
                elif task_id == "2": # medium  
                    print("\nStepping: add_index")
                    result = env.step(DbreAction(message="add_index"))
                elif task_id == "3": # hard - direct kill_query
                    print("\nStepping: kill_query")  
                    result = env.step(DbreAction(message="kill_query"))
                
                obs = result.observation
                print(f"Final Feedback: {obs.last_action_feedback}")
                print(f"Final Reward: {result.reward}")
                print(f"Final Done: {result.done}")
                print(f"Final Metadata: {obs.metadata}")

    except Exception as e:
        print(f"Error during test: {e}")

if __name__ == "__main__":
    test_local_env()
