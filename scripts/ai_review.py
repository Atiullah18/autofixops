"""CI step: diagnose a failing test log and comment the fix on the pull request."""
import os, sys, httpx
sys.path.insert(0, os.getcwd())
from app.analyzer import analyze

d = analyze(open(sys.argv[1]).read())
diff = "\n".join({"add": "+ ", "del": "- ", "ctx": "  "}[x["t"]] + x["s"] for x in d["diff"])
body = (f"### AutoFixOps diagnosis ({d['engine']}, {d['confidence']}% confidence)\n**{d['title']}**\n\n{d['cause']}\n\n"
        f"Suggested change in `{d['file']}`:\n```diff\n{diff}\n```\nReview before merging. AI suggestions are not auto-applied.")
print(body)
if os.getenv("GITHUB_TOKEN") and os.getenv("PR_NUMBER"):
    httpx.post(f"https://api.github.com/repos/{os.environ['REPO']}/issues/{os.environ['PR_NUMBER']}/comments",
               headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"}, json={"body": body})
