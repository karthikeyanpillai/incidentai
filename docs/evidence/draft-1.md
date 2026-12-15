# Sandbox draft 1 · Discount

REST readback on 2026-12-14T17:39:44.422264+00:00 confirmed an open, unmerged draft. The remote Python files matched the candidate. This is a sanitized point-in-time record from a private repository.

Base `4fd4820182ac5cb9ad56c1cf9029158787bd4f0b`  
Head `a6207332a1c121d99af8c34df20af881c5847e2e`

## Docker replay

Stage | Exit | Observed outcome | Seconds
---|---:|---|---:
baseline | 0 | 5 passed | 9.156
regression | 1 | 1 failed (expected before the repair) | 1.203
regression | 0 | 1 passed | 1.297
suite | 0 | 6 passed | 1.375
ruff | 0 | Exit status only | 0.375
bandit | 0 | Exit status only | 0.578

## Reviewed change

```diff
--- a/service.py
+++ b/service.py
@@ -16,7 +16,7 @@
 
 @app.get("/discount")
 def discount(price: float, percent: float):
-    return price * percent / 100
+    return price - (price * percent / 100)
 
 
 @app.get("/average")
--- /dev/null
+++ b/test_incident.py
@@ -0,0 +1,9 @@
+from fastapi.testclient import TestClient
+
+from service import app
+
+
+def test_incident():
+    client = TestClient(app, raise_server_exceptions=False)
+    response = client.get("/discount?price=100&percent=20")
+    assert response.status_code == 200 and response.json() == 80
```
