# Sandbox draft 2 · Pagination

REST readback on 2026-12-15T08:11:54.354851+00:00 confirmed an open, unmerged draft. The remote Python files matched the candidate. This is a sanitized point-in-time record from a private repository.

Base `4fd4820182ac5cb9ad56c1cf9029158787bd4f0b`  
Head `1dd6f6ab9be9c8320bcc4f5976bbe57df2e3b288`

## Docker replay

Stage | Exit | Observed outcome | Seconds
---|---:|---|---:
baseline | 0 | 5 passed | 8.094
regression | 1 | 1 failed (expected before the repair) | 1.109
regression | 0 | 1 passed | 0.985
suite | 0 | 6 passed | 1.015
ruff | 0 | Exit status only | 0.297
bandit | 0 | Exit status only | 0.484
publication_suite | 0 | 6 passed | 1.016

## Reviewed change

```diff
--- a/service.py
+++ b/service.py
@@ -28,4 +28,4 @@
 @app.get("/page")
 def page(start: int):
     items = [1, 2, 3]
-    return items[start:-1]
+    return items[start:]
--- /dev/null
+++ b/tests/test_pagination.py
@@ -0,0 +1,9 @@
+from fastapi.testclient import TestClient
+
+from service import app
+
+
+def test_incident():
+    client = TestClient(app, raise_server_exceptions=False)
+    response = client.get("/page?start=2")
+    assert response.status_code == 200 and response.json() == [3]
```
