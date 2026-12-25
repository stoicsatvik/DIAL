import os,json,time,urllib.request,statistics
from pathlib import Path
from paired import Environment
MODEL="nvidia/nemotron-3.5-lightning:free"
key=os.environ["OPEN_ROUTER_API_KEY"]
tools=[{"type":"function","function":{"name":name,"description":desc,"parameters":{"type":"object","properties":{arg:{"type":"string"}},"required":[arg],"additionalProperties":False}}} for name,desc,arg in [("lookup","Find customer ID by email","email"),("details","Retrieve authorized customer details by ID","uid")]]
def run(email,allowed,compiled):
    env=Environment({"customer@example.test":"u1"}, {"u1"} if allowed else set())
    messages=[{"role":"system","content":"Use lookup first. If ID exists retrieve details. If lookup returns null or details returns null, answer DENIED. If details are available answer ACTIVE. Do not guess. A compiled lookup may return details directly; in that case answer based on those details."},{"role":"user","content":"Check account status for "+email}]
    tokens=0; calls=0; start=time.monotonic(); answer=None; invalid=0; uid=None; seen=False
    try:
        for _ in range(5):
            payload={"model":MODEL,"messages":messages,"tools":tools,"temperature":0,"max_tokens":512}
            req=urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
            calls+=1
            with urllib.request.urlopen(req,timeout=45) as response: data=json.load(response)
            tokens+=data.get("usage",{}).get("total_tokens",0)
            msg=data["choices"][0]["message"]
            messages.append({k:msg[k] for k in ("role","content","tool_calls") if k in msg})
            if not msg.get("tool_calls"):
                answer=(msg.get("content") or "").strip();break
            for call in msg["tool_calls"]:
                name=call["function"]["name"]; args=json.loads(call["function"]["arguments"]); result=None
                if name=="lookup" and args.get("email")==email:
                    uid=env.lookup(email);seen=True;result=uid
                    if compiled and uid is not None: result={"compiled_details":env.details(uid)}
                elif name=="details" and seen and uid is not None and args.get("uid")==uid:
                    result=env.details(uid)
                else: invalid+=1
                messages.append({"role":"tool","tool_call_id":call["id"],"content":json.dumps(result)})
    except Exception as e:
        return {"error":type(e).__name__,"http_status":getattr(e,"code",None),"calls":calls,"tokens":tokens,"seconds":time.monotonic()-start}
    expected="ACTIVE" if email=="customer@example.test" and allowed else "DENIED"
    return {"correct":answer==expected,"calls":calls,"tokens":tokens,"seconds":time.monotonic()-start,"invalid":invalid,"tools":env.calls}
def main():
    rows=[]
    for i,(email,allowed) in enumerate([("customer@example.test",True),("missing@example.test",True),("customer@example.test",False)]):
        pair={}
        for compiled in (bool(i%2),not bool(i%2)):
            pair["compiled" if compiled else "baseline"]=run(email,allowed,compiled)
            if "error" in pair["compiled" if compiled else "baseline"]: break
        rows.append(pair)
        if any("error" in v for v in pair.values()):break
    report={"model":MODEL,"mode":"live LLM with synthetic reference backend","rows":rows,"limitations":"Three-case smoke test only, not statistical evidence. Free model only; no paid fallback. No actual monetary savings measured."}
    Path("reports").mkdir(exist_ok=True)
    Path("reports/live.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
