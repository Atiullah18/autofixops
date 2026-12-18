# AutoFixOps

AI-powered CI/CD pipeline that detects failing builds, explains the root cause and suggests a patch.

## Run it
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload        # open http://localhost:8000
# optional: export ANTHROPIC_API_KEY=sk-ant-...  (otherwise the built-in rule engine is used)
```
Or: `docker compose up --build` (dashboard on :8000, Prometheus on :9090).

## Demo flow
1. Pick "Division by zero" in the dashboard and press **Push commit**.
2. Watch the train stop at Test, detour through AI diagnosis, and show the fix.
3. Open the diagnosis, review the diff, press **Mark fix applied**.

## Real CI
`.github/workflows/ci.yml` runs tests; on a failing pull request, `scripts/ai_review.py` posts the diagnosis as a PR comment.
Add `ANTHROPIC_API_KEY` as a repo secret. `pytest` fails on purpose (`test_empty_cart`) so you can demo it.
