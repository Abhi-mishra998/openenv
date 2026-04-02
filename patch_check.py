from fastapi.testclient import TestClient
from server.app import app

client = TestClient(app)

print("--- Testing /reset and /state ---")
r1 = client.post("/reset")

r2 = client.get("/state")
print("STATE: ", r2.json())

print("--- Testing /step Native ---")
# Using the NEW expected bare payload that the user validated
r3 = client.post("/step", json={"message": "analyze_query"})
print("STEP STATUS: ", r3.status_code)
print("STEP JSON:", r3.json())
