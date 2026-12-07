from __future__ import annotations
import argparse
import hashlib
import json
from collections import Counter,defaultdict
from pathlib import Path
from e02 import ARMS,read_json,read_jsonl
from freeze_e02 import verify_e02_full

ROOT=Path(__file__).parent

def parse_stream(rows):
    episodes=[]; current=None
    for row in rows:
        if row["type"]=="episode_start":
            if current is not None: raise ValueError("nested E02 input episode")
            current={"episode_id":row["episode_id"],"facts":row["facts"],"events":[],"queries":[]}
        elif row["type"]=="feedback":
            if current is None or row["episode_id"]!=current["episode_id"]: raise ValueError("feedback input outside episode")
            current["events"].append(row["event"])
        elif row["type"]=="query":
            if current is None or row["episode_id"]!=current["episode_id"]: raise ValueError("query input outside episode")
            query=row["query"]
            if any(int(event["available_at"])>int(query["tick"]) for event in current["events"]): raise ValueError("future feedback precedes a query in input stream")
            current["queries"].append(query)
        elif row["type"]=="episode_end":
            if current is None or row["episode_id"]!=current["episode_id"]: raise ValueError("unmatched episode end in E02 input")
            episodes.append(current); current=None
        else: raise ValueError("unknown E02 input record")
    if current is not None: raise ValueError("unterminated E02 input episode")
    return episodes

def evaluate(split:str,root:Path=ROOT)->dict:
    if split=="heldout": verify_e02_full(root)
    input_path=root/"inputs"/"e02"/f"{split}.jsonl"; config_path=root/"inputs"/"e02"/"config.json"
    inp=read_jsonl(input_path); episodes=parse_stream(inp); config=read_json(config_path)
    expected_rows=read_jsonl(root/"oracle"/"e02"/f"{split}.jsonl")
    expected={r["query_id"]:r for r in expected_rows}
    query_by_id={q["query_id"]:(e,q) for e in episodes for q in e["queries"]}
    if set(expected)!=set(query_by_id): raise ValueError("E02 oracle/query inventory mismatch")
    raw=read_jsonl(root/"results"/"e02"/f"{split}.jsonl")
    run_rows=[r["run"] for r in raw if r.get("type")=="run"]
    records=[r["prediction"] for r in raw if r.get("type")=="prediction"]
    if len(run_rows)!=1 or any(r.get("type") not in {"run","prediction"} for r in raw): raise ValueError("E02 result inventory malformed")
    run=run_rows[0]
    input_hash=hashlib.sha256(input_path.read_bytes()).hexdigest()
    config_hash=hashlib.sha256(config_path.read_bytes()).hexdigest()
    code_hash=hashlib.sha256((root/"e02.py").read_bytes()).hexdigest()
    runner_hash=hashlib.sha256((root/"run_e02.py").read_bytes()).hexdigest()
    if run.get("split")!=split or run.get("input_sha256")!=input_hash or run.get("config_sha256")!=config_hash or run.get("code_sha256")!=code_hash or run.get("runner_sha256")!=runner_hash or run.get("oracle_opened") is not False or run.get("model_calls")!=0 or run.get("data_streamed_one_record_at_a_time") is not True or run.get("future_input_records_parsed_before_step") is not False:
        raise ValueError("E02 run metadata does not match code/input state")
    if run.get("episode_count")!=len(episodes) or run.get("prediction_count")!=len(expected)*len(ARMS): raise ValueError("E02 run row counts mismatch")
    expected_keys={(qid,arm) for qid in expected for arm in ARMS}
    seen={}
    for rec in records:
        key=(rec.get("query_id"),rec.get("arm"))
        if key not in expected_keys: raise ValueError(f"unknown E02 prediction row {key}")
        if key in seen: raise ValueError(f"duplicate E02 prediction row {key}")
        seen[key]=rec
        episode,query=query_by_id[rec["query_id"]]
        relation_map={f["relation_id"]:f for f in episode["facts"]}
        ids=rec.get("active_relation_ids",[]); values=rec.get("values",[]); sources=rec.get("source_ids",[])
        if len(ids)>int(query["output_cap"]) or len(ids)!=len(values) or len(set(ids))!=len(ids): raise ValueError("E02 candidate output malformed")
        for rid,value in zip(ids,values):
            if rid not in relation_map or relation_map[rid]["value"]!=value or relation_map[rid].get("context")!=query.get("context"): raise ValueError("E02 relation/value/context provenance mismatch")
        visible_events=[ev for ev in episode["events"] if int(ev["available_at"])<=int(query["tick"])]
        allowed_sources={f["source_id"] for f in episode["facts"]}|{ev["source_id"] for ev in visible_events}
        if any(source not in allowed_sources for source in sources): raise ValueError("E02 output cites unknown source")
        if rec.get("context")!=query.get("context"): raise ValueError("E02 prediction context mismatch")
        if rec.get("access_and_work",{}).get("feedback_records_visible")!=sum(int(ev["available_at"])<=int(query["tick"]) for ev in episode["events"]): raise ValueError("arms did not receive the same visible feedback horizon")
    missing=expected_keys-set(seen)
    if missing: raise ValueError(f"missing E02 predictions: {sorted(missing)}")
    summaries={arm:{"queries":0,"correct":0,"mismatches":[],"compute_ops":0,"abstentions":0} for arm in ARMS}
    details=[]
    for qid,oracle in expected.items():
        for arm in ARMS:
            rec=seen[(qid,arm)]; stats=summaries[arm]
            actual=set(rec["active_relation_ids"]); wanted=set(oracle["expected_active_relation_ids"])
            correct=actual==wanted
            stats["queries"]+=1; stats["correct"]+=int(correct); stats["compute_ops"]+=int(rec["access_and_work"]["compute_ops"])
            stats["abstentions"]+=int(not actual)
            if not correct: stats["mismatches"].append({"query_id":qid,"expected":sorted(wanted),"actual":sorted(actual)})
            details.append({"query_id":qid,"episode_id":oracle["episode_id"],"arm":arm,"expected":sorted(wanted),"actual":sorted(actual),"correct":correct,"state_hash":rec["state_hash"],"access_and_work":rec["access_and_work"]})
    for stats in summaries.values(): stats["accuracy_over_queries"]=stats["correct"]/stats["queries"] if stats["queries"] else 0.0
    pair_groups=defaultdict(list)
    for episode in episodes:
        for q in episode["queries"]: pair_groups[(episode["episode_id"],q["counterfactual_pair"])].append(q)
    counterfactual=[]
    for (episode_id,pair_id),queries in pair_groups.items():
        if len(queries)<2: continue
        query_texts={q["text"] for q in queries}
        if len(query_texts)!=1: raise ValueError(f"counterfactual pair is not the same query text: {pair_id}")
        for arm in ARMS:
            observed=[seen[(q["query_id"],arm)]["active_relation_ids"] for q in queries]
            expected_sets=[expected[q["query_id"]]["expected_active_relation_ids"] for q in queries]
            counterfactual.append({"episode_id":episode_id,"pair_id":pair_id,"arm":arm,"query_count":len(queries),"observed_distinct_outputs":len({tuple(x) for x in observed}),"expected_distinct_outputs":len({tuple(x) for x in expected_sets}),"history_sensitive":len({tuple(x) for x in observed})>1,"oracle_history_changes":len({tuple(x) for x in expected_sets})>1})
    ledger=read_jsonl(root/"results"/"e02"/f"{split}-ledger.jsonl")
    reason_counts=Counter(row["reason"] for row in ledger)
    changed_relations=sum(len(row["changes"]) for row in ledger)
    return {"split":split,"scope":"synthetic, rule-based relation-state prototype; not Praxis Loop/model evidence","episode_count":len(episodes),"query_count":len(expected),"prediction_rows":len(records),"method_summary":summaries,"counterfactual_pairs":counterfactual,"ledger":{"entries":len(ledger),"changed_relation_records":changed_relations,"accepted":sum(row["accepted"] for row in ledger),"rejected":sum(not row["accepted"] for row in ledger),"reasons":dict(reason_counts),"cost_ops":sum(row["cost_ops"] for row in ledger)},"details":details,"run":run}

def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--split",choices=("dev","heldout"),required=True); args=parser.parse_args()
    summary=evaluate(args.split)
    out=ROOT/"results"/"e02"/f"{args.split}-summary.json"
    out.write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"split":args.split,"methods":{k:{"correct":v["correct"],"queries":v["queries"],"accuracy":v["accuracy_over_queries"],"compute_ops":v["compute_ops"]} for k,v in summary["method_summary"].items()},"ledger":summary["ledger"],"counterfactual_pairs":len(summary["counterfactual_pairs"])},sort_keys=True))

if __name__=="__main__": main()
