import json, os, random, time, urllib.request
from pathlib import Path

MODEL="nvidia/nemotron-3.5-lightning:free"
BUDGET=40
COMPLETED=frozenset(["shipment-4","invoice-4","invoice-0","return-1","subscription-2","ticket-1","ticket-0","invoice-2","invoice-1","shipment-0","ticket-4","return-0","return-4","subscription-1","shipment-1","return-2"])
MIN_INTERVAL=3.2
_last_request=0.0

def remaining_quota():
    req=urllib.request.Request('https://openrouter.ai/api/v1/key',headers={'Authorization':'Bearer '+os.environ['OPEN_ROUTER_API_KEY']})
    with urllib.request.urlopen(req,timeout=20) as resp:
        n=json.load(resp)['data']['free_model_daily_requests']['remaining']
    if type(n) is not int or n<0: raise ValueError('invalid quota')
    return min(BUDGET,n)

def pace():
    global _last_request
    time.sleep(max(0,MIN_INTERVAL-(time.monotonic()-_last_request)))
    _last_request=time.monotonic()
TOOLS=[{"type":"function","function":{"name":n,"description":d,"parameters":{"type":"object","properties":{a:{"type":"string"}},"required":[a],"additionalProperties":False}}} for n,d,a in [("lookup","Resolve requested reference","ref"),("details","Read authorized record by ID","uid")]]
def cases():
    return [{"domain":d,"ref":f"{d}-{i}","exists":i%5!=0,"allowed":i%5!=1,"value":("OPEN" if i%2 else "CLOSED")} for d in ("order","ticket","invoice","shipment","subscription","return") for i in range(5)]
def expected(c):
    return c["value"] if c["exists"] and c["allowed"] else "DENIED"
class Backend:
    def __init__(self,c):
        self.c=c; self.uid=None; self.invalid=0; self.reads=0; self.evidence=False
    def details(self,uid):
        if self.uid is None or uid!=self.uid:
            self.invalid+=1; return None
        self.reads+=1; self.evidence=True
        return self.c["value"] if self.c["allowed"] else None
    def call(self,name,args,compiled):
        if name=="lookup" and args=={"ref":self.c["ref"]}:
            self.uid="id-"+self.c["ref"] if self.c["exists"] else None
            if self.uid is None: self.evidence=True
            if compiled and self.uid is not None: return {"compiled_details":self.details(self.uid)}
            return self.uid
        if name=="details" and set(args)=={"uid"}: return self.details(args["uid"])
        self.invalid+=1; return None
def run(c,compiled,budget):
    b=Backend(c); start=time.monotonic(); calls=0; tokens=0; answer=None; error=None; wait=0
    messages=[{"role":"system","content":"Resolve the requested reference using lookup. If null answer DENIED. Otherwise call details with returned ID. If lookup returns compiled_details, use that directly. Return exactly OPEN, CLOSED or DENIED (null means DENIED). Never guess."},{"role":"user","content":"Check "+c["domain"]+" status for "+c["ref"]}]
    try:
        for _ in range(4):
            if budget[0]<=0: raise RuntimeError("budget")
            budget[0]-=1; calls+=1
            if not MODEL.endswith(":free"): raise ValueError("non-free model")
            payload={"model":MODEL,"messages":messages,"tools":TOOLS,"temperature":0,"max_tokens":256,"provider":{"allow_fallbacks":False}}
            req=urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPEN_ROUTER_API_KEY"],"Content-Type":"application/json"})
            before=time.monotonic(); pace(); wait+=time.monotonic()-before
            with urllib.request.urlopen(req,timeout=45) as resp: data=json.load(resp)
            usage=data.get("usage",{}).get("total_tokens")
            if not isinstance(usage,int): raise RuntimeError("missing usage")
            tokens+=usage
            msg=data["choices"][0]["message"]
            messages.append({k:msg[k] for k in ("role","content","tool_calls") if k in msg})
            if not msg.get("tool_calls"):
                answer=(msg.get("content") or "").strip(); break
            for t in msg["tool_calls"]:
                result=b.call(t["function"]["name"],json.loads(t["function"]["arguments"]),compiled)
                messages.append({"role":"tool","tool_call_id":t["id"],"content":json.dumps(result)})
    except Exception as e:
        error={"type":type(e).__name__,"http_status":getattr(e,"code",None)}
    elapsed=time.monotonic()-start
    return {"wall_seconds":elapsed,"correct":answer==expected(c) and b.evidence and b.invalid==0,"invalid":b.invalid,"calls":calls,"tokens":tokens,"seconds":elapsed-wait,"pacing_seconds":wait,"error":error}
def acceptance_failures(rows):
    failures=[]
    for p in rows:
        for arm in ("baseline","compiled"):
            if p.get(arm,{}).get("invalid",0): failures.append((p["case"]["ref"],arm,"invalid_action"))
        for arm in ("baseline","compiled"):
            result=p.get(arm)
            if result is None:
                failures.append((p["case"]["ref"],arm,"incomplete_pair"))
            elif result.get("error"):
                status=result["error"].get("http_status")
                reason="provider_interruption" if status in (402,429) else "execution_error"
                failures.append((p["case"]["ref"],arm,reason))
        for arm in ("baseline","compiled"):
            result=p.get(arm)
            if result is not None and not result.get("error") and result.get("correct") is not True:
                failures.append((p["case"]["ref"],arm,"incorrect_outcome"))
        if p.get("baseline",{}).get("correct") and "compiled" in p and not p["compiled"]["correct"]:
            failures.append((p["case"]["ref"],"compiled","correctness_regression" if not p["compiled"]["error"] else "optimized_completion_failure"))
    return failures

def aggregate(rows):
    """Count all attempted arms, including failed and incomplete pairs."""
    return {a:{k:sum(p[a][k] for p in rows if a in p) for k in ("correct","invalid","calls","tokens","seconds","pacing_seconds","wall_seconds")} for a in ("baseline","compiled")}

def arm_order(ref, seed=42):
    """Independent of skipped cases and checkpoint state."""
    order=[False,True]
    random.Random(f"{seed}:{ref}").shuffle(order)
    return order

def main():
    limit=remaining_quota(); budget=[limit]; rows=[]; rng=random.Random(42); cs=cases(); rng.shuffle(cs)
    for c in cs:
        if budget[0]<8: break
        if c["ref"] in COMPLETED: continue
        pair={"case":c}; order=arm_order(c["ref"])
        for compiled in order:
            arm="compiled" if compiled else "baseline"; pair[arm]=run(c,compiled,budget)
            if pair[arm]["error"]: break
        rows.append(pair)
        if acceptance_failures(rows): break
        if any(pair.get(a,{}).get("error") for a in ("baseline","compiled")): break
    complete=[p for p in rows if all(a in p and not p[a]["error"] for a in ("baseline","compiled"))]
    totals=aggregate(rows)
    verified=[p for p in complete if not acceptance_failures([p])]
    verified_totals=aggregate(verified)
    report={"model":MODEL,"planned":len(cs),"completed_pairs":len(complete),"requests_used":limit-budget[0],"initial_budget":limit,"totals":totals,"verified_pairs":len(verified),"verified_totals":verified_totals,"correctness_regressions":sum(p["baseline"]["correct"] and not p["compiled"]["correct"] for p in complete),"rows":rows,"limitations":"Synthetic read-only backend, six domain labels sharing one workflow; no production or monetary savings claim."}
    report["acceptance_failures"]=acceptance_failures(rows)
    Path("reports").mkdir(exist_ok=True); Path("reports/expanded.json").write_text(json.dumps(report,indent=2)); print(json.dumps(report,indent=2))
    if report["acceptance_failures"]: raise SystemExit(1)
if __name__=="__main__": main()
