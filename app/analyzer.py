"""Reads a failing CI log and returns a diagnosis + suggested patch.
Uses the Claude API when ANTHROPIC_API_KEY is set, else a built-in rule engine."""
import os, json, httpx

RULES = [
    ("ZeroDivisionError", "Division by zero in average_price",
     "qty can be 0 (empty cart) and nothing guards the division.", 94, "sample_app/calc.py",
     [("ctx", "def average_price(total, qty):"), ("del", "    return total / qty"),
      ("add", "    if qty == 0:"), ("add", "        return 0.0"), ("add", "    return total / qty")]),
    ("KeyError", "Missing 'coupon' key in order payload",
     "Orders without a coupon raise KeyError because the code indexes the dict directly.", 89, "sample_app/calc.py",
     [("ctx", "def coupon_code(order):"), ("del", "    return order['coupon'].upper()"),
      ("add", "    code = order.get('coupon')"), ("add", "    return code.upper() if code else None")]),
    ("ModuleNotFoundError", "Dependency 'redis' is not installed",
     "The code imports redis but it is missing from requirements.txt, so CI cannot import it.", 97, "requirements.txt",
     [("ctx", "httpx==0.28.1"), ("add", "redis==5.2.1")]),
]

PROMPT = ("You are a senior DevOps engineer. Read this failing CI log. Reply with ONLY JSON: "
          '{"title":str,"cause":str,"file":str,"confidence":0-100,"diff":[{"t":"ctx|add|del","s":str}]}\n\nLOG:\n')


def ask_claude(log):
    r = httpx.post("https://api.anthropic.com/v1/messages", timeout=40,
                   headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
                   json={"model": os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6"), "max_tokens": 900,
                         "messages": [{"role": "user", "content": PROMPT + log[-6000:]}]})
    txt = r.json()["content"][0]["text"]
    d = json.loads(txt[txt.find("{"): txt.rfind("}") + 1])
    d["engine"] = "Claude"
    return d


def analyze(log, use_ai=True):
    if use_ai and os.getenv("ANTHROPIC_API_KEY"):
        try:
            return ask_claude(log)
        except Exception as e:  # fall back, never break the pipeline
            print("Claude call failed:", e)
    for key, title, cause, conf, file, diff in RULES:
        if key in log:
            return {"title": title, "cause": cause, "file": file, "confidence": conf,
                    "diff": [{"t": t, "s": s} for t, s in diff], "engine": "Rule engine"}
    return {"title": "Unknown failure", "cause": "No known pattern matched. Check the last lines of the log.",
            "file": "", "confidence": 20, "diff": [], "engine": "Rule engine"}
