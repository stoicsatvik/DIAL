"""Controlled simulation, not live LLM evaluation. No network or recorded commands."""
import json, time, statistics, random
from pathlib import Path

class Environment:
    def __init__(self, users, allowed):
        self.users = users
        self.allowed = allowed
        self.calls = 0
    def lookup(self, email):
        self.calls += 1
        return self.users.get(email)
    def details(self, uid):
        self.calls += 1
        if uid not in self.allowed:
            return None
        return {"id": uid, "status": "active"}

def execute(env, email, compiled):
    decisions = 1  # scripted decision boundary, not an LLM call
    uid = env.lookup(email)
    if uid is None:
        return None, decisions
    if not compiled:
        decisions += 1
    return env.details(uid), decisions

def main():
    rng = random.Random(42)
    cases = []
    for i in range(10000):
        users = {"customer@example.test": str(i)}
        allowed = {str(i)} if rng.random() < .8 else set()
        email = "customer@example.test" if rng.random() < .8 else "missing@example.test"
        cases.append((users, allowed, email))
    totals = {k: {"decisions":0,"tools":0,"correct":0,"ns":[]} for k in ("baseline","compiled")}
    for i,(users,allowed,email) in enumerate(cases):
        uid = users.get(email)
        expected = {"id":uid,"status":"active"} if uid in allowed else None
        outputs = []
        for compiled in (bool(i%2), not bool(i%2)):
            env = Environment(users,allowed)
            start = time.perf_counter_ns()
            result, decisions = execute(env,email,compiled)
            elapsed = time.perf_counter_ns()-start
            t = totals["compiled" if compiled else "baseline"]
            t["decisions"] += decisions
            t["tools"] += env.calls
            t["correct"] += result == expected
            t["ns"].append(elapsed)
            outputs.append(result)
        assert outputs[0] == outputs[1] == expected
    for t in totals.values():
        t["median_local_ns"] = statistics.median(t.pop("ns"))
    report = {"cases":len(cases),"results":totals,"mode":"controlled scripted simulation","actual_llm_calls":0,"actual_api_cost_usd":0,"limitations":"Synthetic identities and permissions; pattern motivated by historical identity lookup chains, not replay of original tasks. Decision boundaries are proxies only. Local latency excludes model and network. No live reliability or cost improvement established."}
    Path("reports").mkdir(exist_ok=True)
    Path("reports/paired.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
if __name__ == "__main__":
    main()
