import requests
import json

BASE_URL = "http://localhost:8000"

def test_reset():
    print("\nTesting /reset...")
    resp = requests.post(f"{BASE_URL}/reset", params={"episode_id": "1"})
    data = resp.json()
    print(f"Status: {resp.status_code}")
    obs = data.get("observation", {})
    meta = obs.get("metadata", {})
    
    # Check for truth leakage
    leaked_keys = ["final_score", "verified", "optimal_steps", "efficiency_penalty"]
    leaks = [k for k in leaked_keys if k in meta]
    if leaks:
        print(f"❌ Truth leakage detected in metadata: {leaks}")
    else:
        print("✅ No truth leakage in metadata.")
    
    print(f"Metadata: {json.dumps(meta, indent=2)}")

def test_state():
    print("\nTesting /state...")
    resp = requests.get(f"{BASE_URL}/state")
    print(f"Status: {resp.status_code}")
    if resp.status_code == 200:
        data = resp.json()
        print(f"State: {json.dumps(data, indent=2)}")
        if data.get("lifecycle_stage") == "DIAGNOSING":
            print("✅ lifecycle_stage is correctly set to 'DIAGNOSING'.")
        else:
             print(f"❌ lifecycle_stage is '{data.get('lifecycle_stage')}', expected 'DIAGNOSING'.")
    else:
        print(f"❌ /state failed with {resp.status_code}")

def test_step_validation():
    print("\nTesting /step validation...")
    # Missing reasoning
    resp = requests.post(f"{BASE_URL}/step", json={"message": "inspect_logs"})
    print(f"Missing reasoning status: {resp.status_code}")
    if resp.status_code == 422:
        print(f"Error message: {resp.json().get('detail')}")
        expected = 'Invalid request format. Expected: {"message": "<action>", "reasoning": "<string>"}'
        if resp.json().get('detail') == expected:
            print("✅ Error message matches expected schema.")
        else:
            print("❌ Error message mismatch.")
    else:
        print(f"❌ Expected 422, got {resp.status_code}")

def test_valid_step():
    print("\nTesting valid /step...")
    resp = requests.post(f"{BASE_URL}/step", json={
        "message": "inspect_logs",
        "reasoning": "Inspecting logs to identify initial system state and error patterns."
    })
    print(f"Status: {resp.status_code}")
    if resp.status_code == 200:
        print("✅ Valid step accepted.")
    else:
        print(f"❌ Valid step failed with {resp.status_code}: {resp.text}")

if __name__ == "__main__":
    try:
        # Check if server is up
        requests.get(BASE_URL)
        test_reset()
        test_state()
        test_step_validation()
        test_valid_step()
    except requests.exceptions.ConnectionError:
        print("❌ Server is not running at http://localhost:8000. Start it first with 'python server/app.py'.")
