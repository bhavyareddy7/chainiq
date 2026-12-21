import requests
import json
import os
import sys

BASE = "http://127.0.0.1:8000"
results = []
conversation_id = None
file_id = None

def record(name, success, detail=""):
    status = "PASS" if success else "FAIL"
    results.append((name, status, str(detail)))
    print(f"[{status}] {name}")
    if detail:
        print("       ", str(detail)[:500])

def request(method, path, **kwargs):
    return requests.request(
        method,
        BASE + path,
        timeout=180,
        **kwargs
    )

print("\n======================================")
print(" CHAINIQ AUTOMATED BACKEND TEST")
print("======================================\n")

# 1. Backend health
try:
    r = request("GET", "/health")
    record("Backend health", r.status_code == 200, r.text)
except Exception as e:
    record("Backend health", False, e)
    sys.exit(1)

# 2. API documentation
try:
    r = request("GET", "/openapi.json")
    record("OpenAPI documentation", r.status_code == 200)
    api = r.json()
except Exception as e:
    record("OpenAPI documentation", False, e)
    sys.exit(1)

# 3. Main business APIs
for path in ["/vendors", "/orders", "/analytics/delivery"]:
    try:
        r = request("GET", path)
        record("GET " + path, r.status_code == 200, r.text[:300])
    except Exception as e:
        record("GET " + path, False, e)

# 4. Create conversation
try:
    schema = api["paths"]["/assistant/conversations"]["post"]
    r = request("POST", "/assistant/conversations")
    record("Create conversation", r.status_code in (200, 201), r.text)

    if r.status_code in (200, 201):
        data = r.json()
        conversation_id = (
            data.get("conversation_id")
            or data.get("id")
        )
except Exception as e:
    record("Create conversation", False, e)

# 5. Prepare test document
test_file = os.path.join(
    os.path.expanduser("~"),
    "Desktop",
    "chainiq-test.txt"
)

if not os.path.exists(test_file):
    with open(test_file, "w", encoding="utf-8") as f:
        f.write(
            "CHAINIQ test document. "
            "Vendor Demo Vendor 09 has a delayed purchase order. "
            "Please analyse this document."
        )

# 6. Upload document
if conversation_id is not None:
    try:
        with open(test_file, "rb") as f:
            r = request(
                "POST",
                "/assistant/upload",
                files={"file": ("chainiq-test.txt", f, "text/plain")},
                data={"conversation_id": str(conversation_id)}
            )

        record("Upload document", r.status_code in (200, 201), r.text)

        if r.status_code in (200, 201):
            data = r.json()
            file_id = (
                data.get("file_id")
                or data.get("id")
            )
    except Exception as e:
        record("Upload document", False, e)
else:
    record("Upload document", False, "Conversation creation did not return an ID")

# 7. Ask question about document
if file_id is not None:
    try:
        r = request(
            "POST",
            f"/assistant/files/{file_id}/ask",
            json={"question": "What does this document say about the vendor and delayed order?"}
        )
        record("Document question answering", r.status_code == 200, r.text)
    except Exception as e:
        record("Document question answering", False, e)
else:
    record("Document question answering", False, "No uploaded file ID")

# 8. List uploaded files
try:
    r = request("GET", "/assistant/files")
    record("List uploaded files", r.status_code == 200, r.text[:500])
except Exception as e:
    record("List uploaded files", False, e)

# 9. Read alert settings
try:
    r = request("GET", "/assistant/alerts/settings")
    record("Read alert settings", r.status_code == 200, r.text[:500])
except Exception as e:
    record("Read alert settings", False, e)

# 10. Read alerts
try:
    r = request("GET", "/assistant/alerts")
    record("Read alerts", r.status_code == 200, r.text[:500])
except Exception as e:
    record("Read alerts", False, e)

# 11. Read activity
try:
    r = request("GET", "/assistant/activity")
    record("Read activity", r.status_code == 200, r.text[:500])
except Exception as e:
    record("Read activity", False, e)

# 12. Voice command processing
try:
    operation = api["paths"]["/assistant/voice/command"]["post"]
    schema_ref = operation.get("requestBody", {}).get("content", {}).get(
        "application/json", {}
    ).get("schema", {})

    if "$ref" in schema_ref:
        name = schema_ref["$ref"].split("/")[-1]
        schema = api["components"]["schemas"][name]
        props = schema.get("properties", {})
        key = next(iter(props), "command")
    else:
        key = "command"

    r = request(
        "POST",
        "/assistant/voice/command",
        json={key: "Generate dashboard"}
    )
    record("Voice command processing", r.status_code == 200, r.text)
except Exception as e:
    record("Voice command processing", False, e)

# 13. Check dashboard, image and report endpoint availability
for path in [
    "/assistant/dashboard",
    "/assistant/images/generate",
    "/assistant/reports"
]:
    exists = path in api.get("paths", {})
    record("Endpoint registered: " + path, exists)

# Final summary
print("\n======================================")
print(" TEST SUMMARY")
print("======================================")

passed = sum(1 for _, status, _ in results if status == "PASS")
failed = sum(1 for _, status, _ in results if status == "FAIL")

print("Total tests:", len(results))
print("Passed:", passed)
print("Failed:", failed)

print("\nDetailed report:")

with open("chainiq_test_report.txt", "w", encoding="utf-8") as f:
    for name, status, detail in results:
        line = f"{status} | {name} | {detail}\n"
        f.write(line)
        print(line[:500].rstrip())

print("\nReport saved: chainiq_test_report.txt")
print("======================================")
