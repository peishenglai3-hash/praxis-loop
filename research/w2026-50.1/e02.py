from __future__ import annotations
import hashlib
import json
import re
from copy import deepcopy
from typing import Any

ARMS=("S0","S1","S2")
_TOKEN=re.compile(r"[a-z0-9]+")

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

def iter_jsonl(path):
    with path.open("r",encoding="utf-8") as handle:
        for line in handle:
            if line.strip(): yield json.loads(line)

def iter_jsonl_hashed(path,digest):
    """Parse one input record at a time while hashing only the bytes already read."""
    with path.open("rb") as handle:
        for raw_line in handle:
            digest.update(raw_line)
            if raw_line.strip(): yield json.loads(raw_line.decode("utf-8"))

def write_jsonl(path, rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text("".join(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n" for row in rows),encoding="utf-8")

def initial_state(facts:list[dict[str,Any]])->dict[str,dict[str,Any]]:
    state={}
    for fact in facts:
        rid=fact["relation_id"]
        if rid in state: raise ValueError(f"duplicate relation in initial facts: {rid}")
        state[rid]={"relation_id":rid,"subject":fact["subject"],"predicate":fact["predicate"],"context":fact.get("context"),"value":fact["value"],"status":fact["status"],"confidence":float(fact["confidence"]),"version":0,"latest_observed_at":-1,"source_ids":[fact["source_id"]]}
    return state

def state_hash(state:dict[str,dict[str,Any]])->str:
    payload=[state[rid] for rid in sorted(state)]
    raw=json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()

def apply_feedback(state:dict[str,dict[str,Any]], event:dict[str,Any], confidence_threshold:float=0.65, max_updates:int=2)->tuple[dict[str,dict[str,Any]],dict[str,Any]]:
    new=deepcopy(state)
    updates=event.get("updates",[])
    touched=[item.get("relation_id") for item in updates]
    if not updates or len(updates)>max_updates or len(touched)!=len(set(touched)):
        raise ValueError("feedback must contain 1..max_updates unique relation updates")
    if any(rid not in new for rid in touched): raise ValueError("feedback references an unknown relation")
    before=state_hash(state)
    reason="accepted"
    accepted=True
    if float(event["confidence"])<confidence_threshold:
        accepted=False; reason="below_confidence_threshold"
    elif any(int(event["observed_at"])<int(new[rid]["latest_observed_at"]) for rid in touched):
        accepted=False; reason="stale_observation"
    changes=[]
    if accepted:
        for update in updates:
            rid=update["relation_id"]; current=new[rid]
            old={"status":current["status"],"confidence":current["confidence"],"version":current["version"],"latest_observed_at":current["latest_observed_at"],"source_ids":list(current["source_ids"])}
            requested=update["status"]
            if requested not in {"active","dormant","suppressed","restricted"}: raise ValueError(f"unsupported relation status: {requested}")
            if requested==current["status"]:
                current["confidence"]=min(0.99,current["confidence"]+float(event["confidence"])*0.10)
            else:
                current["status"]=requested
                current["confidence"]=float(event["confidence"])
            current["version"]+=1
            current["latest_observed_at"]=int(event["observed_at"])
            if event["source_id"] not in current["source_ids"]: current["source_ids"].append(event["source_id"])
            changes.append({"relation_id":rid,"old":old,"new":{"status":current["status"],"confidence":current["confidence"],"version":current["version"],"latest_observed_at":current["latest_observed_at"],"source_ids":list(current["source_ids"])}})
    ledger={"event_id":event["event_id"],"event":deepcopy(event),"accepted":accepted,"reason":reason,"changes":changes,"source_id":event["source_id"],"trigger":event["trigger"],"available_at":event["available_at"],"observed_at":event["observed_at"],"cost_ops":1+3*len(updates),"before_state_hash":before,"after_state_hash":state_hash(new)}
    return new,ledger

def replay_ledger(facts:list[dict[str,Any]], rows:list[dict[str,Any]], confidence_threshold:float=0.65, max_updates:int=2)->dict[str,dict[str,Any]]:
    state=initial_state(facts); seen=set()
    for saved in rows:
        if saved["event_id"] in seen: raise ValueError("duplicate event id in ledger")
        seen.add(saved["event_id"])
        if state_hash(state)!=saved["before_state_hash"]: raise ValueError("ledger pre-state hash mismatch")
        state,actual=apply_feedback(state,saved["event"],confidence_threshold,max_updates)
        for key in ("accepted","reason","changes","cost_ops","before_state_hash","after_state_hash"):
            if actual[key]!=saved[key]: raise ValueError(f"ledger replay mismatch for {key} at {saved['event_id']}")
    return state

def tokens(text:str)->set[str]:
    return set(_TOKEN.findall(text.casefold()))

def lexical_retrieval_state(facts:list[dict[str,Any]], visible_events:list[dict[str,Any]], query:dict[str,Any])->tuple[dict[str,dict[str,Any]],int]:
    state=initial_state(facts); qtokens=tokens(query["text"]); scans=0; fact_by_relation={}
    choices={}
    for fact in facts:
        scans+=1
        fact_by_relation[fact["relation_id"]]=fact
        if fact["subject"]!=query["subject"] or fact["predicate"]!=query["predicate"] or fact.get("context")!=query.get("context"): continue
        doc_tokens=tokens(fact["text"]); score=len(qtokens & doc_tokens)/max(1,len(qtokens))
        choices[fact["relation_id"]]=(score,0,fact["source_id"],fact["status"])
    for event in visible_events:
        for update in event["updates"]:
            scans+=1
            fact=fact_by_relation.get(update["relation_id"])
            if fact is None: raise ValueError("retrieval event references unknown relation")
            if fact["subject"]!=query["subject"] or fact["predicate"]!=query["predicate"] or fact.get("context")!=query.get("context"): continue
            score=len(qtokens & tokens(event["text"]))/max(1,len(qtokens))
            candidate=(score,int(event["available_at"]),event["source_id"],update["status"])
            if candidate[:3]>choices[fact["relation_id"]][:3]: choices[fact["relation_id"]]=candidate
    for rid,choice in choices.items():
        state[rid]["status"]=choice[3]
        state[rid]["source_ids"]=[choice[2]]
    return state,scans

def select_output(state:dict[str,dict[str,Any]],query:dict[str,Any])->dict[str,Any]:
    active=[state[rid] for rid in sorted(state) if state[rid]["subject"]==query["subject"] and state[rid]["predicate"]==query["predicate"] and state[rid].get("context")==query.get("context") and state[rid]["status"]=="active"]
    active=active[:int(query.get("output_cap",2))]
    return {"active_relation_ids":[r["relation_id"] for r in active],"values":[r["value"] for r in active],"source_ids":[source for r in active for source in r["source_ids"]],"state_hash":state_hash(state)}
