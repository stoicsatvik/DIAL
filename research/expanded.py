import json, os, random, time, urllib.request
from pathlib import Path

MODEL="nvidia/nemotron-3.5-lightning:free"
BUDGET=240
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
    b=Backend(c); start=time.monotonic(); calls=0; tokens=0; answer=None; error=None
    messages=[{"role":"system","content":"Resolve the requested reference using lookup. If null answer DENIED. Otherwise call details with returned ID. If lookup returns compiled_details, use that directly. Return exactly OPEN, CLOSED or DENIED (null means DENIED). Never guess."},{"role":"user","content":"Check "+c["domain"]+" status for "+c["ref"]}]
    try:
        for _ in range(4):
            if budget[0]<=0: raise RuntimeError("budget")
            budget[0]-=1; calls+=1
            payload={"model":MODEL,"messages":messages,"tools":TOOLS,"temperature":0,"max_tokens":256}
            req=urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPEN_ROUTER_API_KEY"],"Content-Type":"application/json"})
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
    return {"correct":answer==expected(c) and b.evidence and b.invalid==0,"invalid":b.invalid,"calls":calls,"tokens":tokens,"seconds":time.monotonic()-start,"error":error}
def main():
    budget=[BUDGET]; rows=[]; rng=random.Random(42); cs=cases(); rng.shuffle(cs)
    for c in cs:
        pair={"case":c}; order=[False,True]; rng.shuffle(order)
        for compiled in order:
            arm="compiled" if compiled else "baseline"; pair[arm]=run(c,compiled,budget)
            if pair[arm]["error"]: break
        rows.append(pair)
        if any(pair.get(a,{}).get("error") for a in ("baseline","compiled")): break
    complete=[p for p in rows if all(a in p and not p[a]["error"] for a in ("baseline","compiled"))]
    totals={a:{k:sum(p[a][k] for p in complete) for k in ("correct","invalid","calls","tokens","seconds")} for a in ("baseline","compiled")}
    report={"model":MODEL,"planned":len(cs),"completed_pairs":len(complete),"requests_used":BUDGET-budget[0],"totals":totals,"correctness_regressions":sum(p["baseline"]["correct"] and not p["compiled"]["correct"] for p in complete),"rows":rows,"limitations":"Synthetic read-only backend, six domain labels sharing one workflow; no production or monetary savings claim."}
    Path("reports").mkdir(exist_ok=True); Path("reports/expanded.json").write_text(json.dumps(report,indent=2)); print(json.dumps(report,indent=2))
if __name__=="__main__": main()
