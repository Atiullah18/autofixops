import asyncio, random, time
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from .analyzer import analyze

app = FastAPI(title="AutoFixOps")
RUNS = Counter("pipeline_runs_total", "Pipeline runs", ["status"])
DIAG = Counter("ai_diagnoses_total", "AI diagnoses", ["engine"])
DUR = Histogram("pipeline_duration_seconds", "Run duration")

STAGES = ["Commit", "Build", "Test", "Deploy", "Monitor"]
OK = ["tests/test_calc.py::test_total PASSED", "tests/test_calc.py::test_average PASSED", "5 passed in 0.41s"]
SCEN = {
    "clean": ("Tidy checkout totals", "main", None),
    "zero": ("Add average price to cart", "feature/cart-average", [
        "tests/test_calc.py::test_total PASSED", "tests/test_calc.py::test_empty_cart FAILED", "",
        "    def average_price(total, qty):", ">       return total / qty",
        "E       ZeroDivisionError: division by zero", "sample_app/calc.py:4: ZeroDivisionError",
        "1 failed, 4 passed in 0.38s"]),
    "key": ("Support optional coupons", "feature/coupons", [
        "tests/test_calc.py::test_coupon FAILED", "",
        "    def coupon_code(order):", ">       return order['coupon'].upper()",
        "E       KeyError: 'coupon'", "sample_app/calc.py:9: KeyError", "1 failed, 4 passed in 0.36s"]),
    "module": ("Cache prices with redis", "feature/price-cache", [
        "ImportError while importing test module 'tests/test_cache.py'.", "    import redis",
        "E   ModuleNotFoundError: No module named 'redis'", "ERROR tests/test_cache.py", "1 error in 0.12s"]),
}
AUTHORS = ["Aarav", "Meera", "Rohan", "Isha", "Kabir"]
runs, counter = [], [130]


def new_run(key, started=None):
    counter[0] += 1
    msg, branch, _ = SCEN[key]
    return {"id": counter[0], "scenario": key, "msg": msg, "branch": branch, "author": random.choice(AUTHORS),
            "sha": "%07x" % random.getrandbits(28), "status": "running", "started": started or time.time(),
            "duration": 0, "stages": {s: "pending" for s in STAGES}, "ai": "idle", "log": [], "diagnosis": None,
            "fixed": False}


def seed():
    keys = ["clean", "zero", "clean", "clean", "key", "clean", "clean", "module", "clean", "clean", "zero", "clean"]
    for i, k in enumerate(keys):
        r = new_run(k, time.time() - (len(keys) - i) * 5400)
        bad = SCEN[k][2]
        r["log"] = ["$ pytest sample_app -q"] + (bad or OK)
        r["duration"] = random.randint(48, 130)
        if bad:
            r["status"], r["ai"] = "failed", "done"
            r["stages"] = dict(Commit="passed", Build="passed", Test="failed", Deploy="skipped", Monitor="skipped")
            r["diagnosis"] = analyze("\n".join(bad), use_ai=False)
            r["fixed"] = i % 2 == 0
        else:
            r["status"] = "passed"
            r["stages"] = {s: "passed" for s in STAGES}
        runs.append(r)
    runs.reverse()


seed()


async def execute(run):
    bad = SCEN[run["scenario"]][2]
    t0 = time.time()
    for s in STAGES:
        run["stages"][s] = "running"
        if s == "Test":
            run["log"] = ["$ pytest sample_app -q"]
        await asyncio.sleep(1.4)
        run["duration"] = int(time.time() - t0)
        if s == "Test" and bad:
            run["stages"][s], run["status"] = "failed", "failed"
            run["log"] += bad
            for later in STAGES[STAGES.index(s) + 1:]:
                run["stages"][later] = "skipped"
            run["ai"] = "running"
            await asyncio.sleep(2)
            run["diagnosis"] = await asyncio.to_thread(analyze, "\n".join(bad))
            DIAG.labels(run["diagnosis"]["engine"]).inc()
            run["ai"] = "done"
            break
        if s == "Test":
            run["log"] += OK
        run["stages"][s] = "passed"
    else:
        run["status"] = "passed"
    RUNS.labels(run["status"]).inc()
    DUR.observe(max(run["duration"], 1))


@app.post("/api/runs")
async def simulate(scenario: str = "zero"):
    if scenario not in SCEN:
        raise HTTPException(400, "Unknown scenario")
    run = new_run(scenario)
    runs.insert(0, run)
    asyncio.create_task(execute(run))
    return run


@app.get("/api/runs")
def list_runs():
    return runs[:30]


@app.post("/api/runs/{rid}/accept")
def accept(rid: int):
    for r in runs:
        if r["id"] == rid:
            r["fixed"] = True
            return r
    raise HTTPException(404, "Run not found")


@app.get("/api/stats")
def stats():
    done = [r for r in runs if r["status"] != "running"]
    failed = [r for r in done if r["status"] == "failed"]
    return {"success": round(100 * (len(done) - len(failed)) / max(len(done), 1)),
            "avg": round(sum(r["duration"] for r in done) / max(len(done), 1)),
            "diagnosed": sum(1 for r in failed if r["diagnosis"]),
            "fixed": sum(1 for r in failed if r["fixed"]),
            "deploys": sum(1 for r in done if r["status"] == "passed"),
            "trend": [1 if r["status"] == "passed" else 0 for r in reversed(done[:14])]}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse("app/static/index.html")
