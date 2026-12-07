from __future__ import annotations
import argparse
import hashlib
import json
import platform
from pathlib import Path
from e02 import read_json,read_jsonl,write_jsonl
from e03 import STRATEGIES,advance_idle_clock,analyze_relation_conflicts,generate_relation_chains,rule_state_hash,run_window,rank_chain_candidates
from freeze_e03 import verify_e03_heldout

ROOT=Path(__file__).parent

def sha256(path:Path)->str: return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description="Run bounded synthetic E03 scheduler windows")
    parser.add_argument("--split",choices=("dev","heldout"),required=True); args=parser.parse_args()
    if args.split=="heldout": verify_e03_heldout(ROOT)
    graph_path=ROOT/"inputs"/"e03"/"graph.json"; graph=read_json(graph_path)
    ledger_path=ROOT/"results"/"e02"/f"{args.split}-ledger.jsonl"; e02_ledger=read_jsonl(ledger_path)
    e02_stream=read_jsonl(ROOT/"inputs"/"e02"/f"{args.split}.jsonl")
    feedback_ticks=[int(row["event"]["available_at"]) for row in e02_stream if row.get("type")=="feedback"]
    last_activity=max(feedback_ticks,default=0)
    idle_clock=advance_idle_clock(last_activity,int(graph["idle_gap_ticks"]),int(graph["max_idle_clock_steps"]))
    e02_facts=[f for row in e02_stream if row.get("type")=="episode_start" for f in row["facts"]]
    e02_events=[row["event"] for row in e02_ledger]
    sources={edge["source_id"] for edge in graph["edges"]}|{f["source_id"] for f in e02_facts}|{event["event_id"] for event in e02_events}|{event["source_id"] for event in e02_events}
    task={**graph["task"],"trigger_by_strategy":{"T0":"external_task_arrived","T1":"fixed_order_idle_scan","B":"same_context_same_time_opposing_claims","C":"logical_idle_gap_elapsed"},"trigger_sources":{"T0":[graph["task"]["task_id"]],"T1":[],"B":[],"C":[f"logical-idle-window-{idle_clock['logical_now_tick']}"]}}
    evaluated_rules=json.loads(json.dumps(graph["initial_rules"]))
    windows=[]; rows=[]; generation_ops_total=0; checks_remaining=int(graph["max_total_checks"]); total_generation_cap=int(graph["max_total_generation_ops"])
    pair_cap=int(graph["max_edge_pair_visits_per_generation_window"]); claim_cap=int(graph["max_ledger_claims_per_conflict_window"])
    conflict_pair_cap=int(graph["max_conflict_pair_comparisons_per_window"]); ledger_row_cap=int(graph["max_ledger_rows_per_conflict_window"])
    resolution_cap=int(graph["max_resolution_checks_per_window"]); edge_cap=int(graph["max_edges_per_window"])
    for strategy in STRATEGIES:
        window_id=f"{strategy}-window"; diagnostics={}
        remaining_generation=max(0,total_generation_cap-generation_ops_total)
        if strategy in {"T0","T1"}:
            operation_budget=min(int(graph["max_generation_ops_per_window"]),remaining_generation)
            chains,chain_diag=generate_relation_chains(graph["edges"],pair_cap,operation_budget,edge_cap)
            diagnostics["chain_generation"]=chain_diag
            generation_cost=chain_diag["generation_ops"]
            if strategy=="T0":
                queue=sorted((c for c in chains if c["subject"]==task["from"] and c["object"]==task["to"]),key=lambda c:c["candidate_id"])
            else:
                conflict_budget=min(max(0,int(graph["max_generation_ops_per_window"])-generation_cost),max(0,remaining_generation-generation_cost))
                conflicts,conflict_diag=analyze_relation_conflicts(e02_ledger,claim_cap,conflict_pair_cap,conflict_budget,ledger_row_cap,resolution_cap)
                diagnostics["conflict_generation"]=conflict_diag
                generation_cost+=conflict_diag["generation_ops"]
                queue=sorted(chains+conflicts,key=lambda c:c["candidate_id"])
        elif strategy=="B":
            operation_budget=min(int(graph["max_generation_ops_per_window"]),remaining_generation)
            queue,diagnostics["conflict_generation"]=analyze_relation_conflicts(e02_ledger,claim_cap,conflict_pair_cap,operation_budget,ledger_row_cap,resolution_cap)
            task["trigger_sources"]["B"]=sorted({source for c in queue for source in c["event_ids"]})
            generation_cost=diagnostics["conflict_generation"]["generation_ops"]
        else:
            if not idle_clock["opened"]:
                queue=[]; generation_cost=0; diagnostics["idle_trigger"]={**idle_clock,"candidate_generation_started_after_trigger":False}
            else:
                # Candidate joins are deliberately created only after the logical idle window opens.
                operation_budget=min(int(graph["max_generation_ops_per_window"]),remaining_generation)
                chains,chain_diag=generate_relation_chains(graph["edges"],pair_cap,operation_budget,edge_cap)
                queue=rank_chain_candidates(chains,evaluated_rules)
                generation_cost=chain_diag["generation_ops"]
                diagnostics["chain_generation"]=chain_diag
                diagnostics["idle_trigger"]={**idle_clock,"candidate_generation_started_after_trigger":True}
        if generation_cost>int(graph["max_generation_ops_per_window"]): raise ValueError("per-window generation operation budget exceeded")
        generation_ops_total+=generation_cost
        result=run_window(strategy,window_id,queue,sources,task,graph["max_checks_per_window"],checks_remaining,generation_cost)
        checks_remaining-=result["checks_executed"]
        result["diagnostics"]=diagnostics
        windows.append({k:v for k,v in result.items() if k!="checks"})
        rows.extend(result["checks"])
    rule_ledger=[]
    plasticity_proposal={"status":"NO_ACTION","reason":"T1 queue overflow is a bounded scheduler-cap signal; no predeclared evidence links it to C novelty ranking, and no independent rule-evaluation task is available.","evaluated_rules_unchanged":evaluated_rules==graph["initial_rules"],"shadow_rules":evaluated_rules,"used_in_decision":False}
    meta={"type":"run","run":{"split":args.split,"python_version":platform.python_version(),"input_sha256":sha256(graph_path),"e02_ledger_sha256":sha256(ledger_path),"scheduler_sha256":sha256(ROOT/"e03.py"),"runner_sha256":sha256(ROOT/"run_e03.py"),"source_e02_ledger_rows":len(e02_ledger),"source_catalog_size":len(sources),"max_checks_per_window":graph["max_checks_per_window"],"max_total_checks":graph["max_total_checks"],"max_generation_ops_per_window":graph["max_generation_ops_per_window"],"max_total_generation_ops":graph["max_total_generation_ops"],"idle_gap_ticks":graph["idle_gap_ticks"],"last_external_activity_tick":last_activity,"logical_now_tick":idle_clock["logical_now_tick"],"idle_clock_steps":idle_clock["clock_steps"],"idle_clock_basis":graph["idle_clock_basis"],"execution_mode":graph["execution_mode"],"oracle_opened":False,"model_calls":0,"total_checks_executed":len(rows),"remaining_check_budget":checks_remaining,"total_generation_ops":generation_ops_total,"remaining_generation_budget":total_generation_cap-generation_ops_total,"evaluated_rule_state":evaluated_rules,"evaluated_rule_state_hash":rule_state_hash(evaluated_rules),"plasticity_proposal_applied_to_evaluated_rules":False}}
    out=[meta]+[{"type":"check","check":row} for row in rows]
    write_jsonl(ROOT/"results"/"e03"/f"{args.split}.jsonl",out)
    write_jsonl(ROOT/"results"/"e03"/f"{args.split}-rule-ledger.jsonl",rule_ledger)
    (ROOT/"results"/"e03"/f"{args.split}-windows.json").write_text(json.dumps({"windows":windows,"plasticity_proposal":plasticity_proposal},indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"split":args.split,"windows":windows,"checks_executed":len(rows),"generation_ops":generation_ops_total,"remaining_generation_budget":total_generation_cap-generation_ops_total,"plasticity_status":plasticity_proposal["status"],"idle_clock":idle_clock,"idle_candidate_generation_after_trigger":next(w for w in windows if w["strategy"]=="C")["diagnostics"].get("idle_trigger",{}).get("candidate_generation_started_after_trigger",False),"oracle_opened":False,"execution_mode":graph["execution_mode"]},sort_keys=True))

if __name__=="__main__": main()
