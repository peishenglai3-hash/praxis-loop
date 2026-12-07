from __future__ import annotations
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from e02 import read_json,read_jsonl
from e03 import STRATEGIES,analyze_relation_conflicts,check_candidate,generate_relation_chains,rank_chain_candidates,rule_state_hash
from freeze_e03 import verify_e03_full

ROOT=Path(__file__).parent

def sha256(path:Path)->str: return hashlib.sha256(path.read_bytes()).hexdigest()

def evaluate(split:str,root:Path=ROOT)->dict:
    if split=="heldout": verify_e03_full(root)
    graph_path=root/"inputs"/"e03"/"graph.json"; graph=read_json(graph_path)
    ledger_path=root/"results"/"e02"/f"{split}-ledger.jsonl"; e02_ledger=read_jsonl(ledger_path)
    raw=read_jsonl(root/"results"/"e03"/f"{split}.jsonl")
    if len([r for r in raw if r.get("type")=="run"])!=1 or any(r.get("type") not in {"run","check"} for r in raw): raise ValueError("E03 result rows malformed")
    run=next(r["run"] for r in raw if r.get("type")=="run")
    for key,path in (("input_sha256",graph_path),("e02_ledger_sha256",ledger_path),("scheduler_sha256",root/"e03.py"),("runner_sha256",root/"run_e03.py")):
        if run.get(key)!=sha256(path): raise ValueError(f"E03 run metadata mismatch: {key}")
    if run.get("split")!=split or run.get("oracle_opened") is not False or run.get("model_calls")!=0: raise ValueError("E03 run improperly opened an oracle or model")
    checks=[row["check"] for row in raw if row.get("type")=="check"]
    window_payload=json.loads((root/"results"/"e03"/f"{split}-windows.json").read_text(encoding="utf-8"))
    window_map={w["strategy"]:w for w in window_payload["windows"]}
    if set(window_map)!=set(STRATEGIES) or len(window_payload["windows"])!=len(STRATEGIES): raise ValueError("E03 window inventory mismatch")
    e02_stream=read_jsonl(root/"inputs"/"e02"/f"{split}.jsonl")
    e02_facts=[f for row in e02_stream if row.get("type")=="episode_start" for f in row["facts"]]
    e02_events=[row["event"] for row in e02_ledger]
    feedback_ticks=[int(row["event"]["available_at"]) for row in e02_stream if row.get("type")=="feedback"]
    last_activity=max(feedback_ticks,default=0); clock_tick=last_activity; clock_steps=0; idle_opened=False
    while clock_steps<int(graph["max_idle_clock_steps"]):
        clock_tick+=1; clock_steps+=1
        if clock_tick-last_activity>=int(graph["idle_gap_ticks"]): idle_opened=True; break
    if run.get("last_external_activity_tick")!=last_activity or run.get("logical_now_tick")!=clock_tick or run.get("idle_clock_steps")!=clock_steps or run.get("idle_clock_basis")!=graph["idle_clock_basis"]: raise ValueError("E03 run idle clock did not derive from visible feedback history")
    source_catalog={edge["source_id"] for edge in graph["edges"]}|{f["source_id"] for f in e02_facts}|{event["event_id"] for event in e02_events}|{event["source_id"] for event in e02_events}
    task={**graph["task"],"trigger_by_strategy":{"T0":"external_task_arrived","T1":"fixed_order_idle_scan","B":"same_context_same_time_opposing_claims","C":"logical_idle_gap_elapsed"},"trigger_sources":{"T0":[graph["task"]["task_id"]],"T1":[],"B":[],"C":[f"logical-idle-window-{clock_tick}"]}}
    remaining_checks=int(graph["max_total_checks"]); remaining_ops=int(graph["max_total_generation_ops"]); expected_by_strategy={}; diagnostics_by_strategy={}
    pair_cap=int(graph["max_edge_pair_visits_per_generation_window"]); claim_cap=int(graph["max_ledger_claims_per_conflict_window"]); conflict_pair_cap=int(graph["max_conflict_pair_comparisons_per_window"]); ledger_row_cap=int(graph["max_ledger_rows_per_conflict_window"]); resolution_cap=int(graph["max_resolution_checks_per_window"]); edge_cap=int(graph["max_edges_per_window"]); per_window_ops=int(graph["max_generation_ops_per_window"])
    rules=json.loads(json.dumps(graph["initial_rules"]))
    for strategy in STRATEGIES:
        diag={}; generation_cost=0
        if strategy in {"T0","T1"}:
            operation_budget=min(per_window_ops,remaining_ops)
            chains,chain_diag=generate_relation_chains(graph["edges"],pair_cap,operation_budget,edge_cap); diag["chain_generation"]=chain_diag
            generation_cost=chain_diag["generation_ops"]
            if strategy=="T0": queue=sorted((c for c in chains if c["subject"]==task["from"] and c["object"]==task["to"]),key=lambda c:c["candidate_id"])
            else:
                conflict_budget=min(per_window_ops-generation_cost,remaining_ops-generation_cost)
                conflicts,conflict_diag=analyze_relation_conflicts(e02_ledger,claim_cap,conflict_pair_cap,conflict_budget,ledger_row_cap,resolution_cap); diag["conflict_generation"]=conflict_diag
                generation_cost+=conflict_diag["generation_ops"]
                queue=sorted(chains+conflicts,key=lambda c:c["candidate_id"])
        elif strategy=="B":
            operation_budget=min(per_window_ops,remaining_ops)
            queue,diag["conflict_generation"]=analyze_relation_conflicts(e02_ledger,claim_cap,conflict_pair_cap,operation_budget,ledger_row_cap,resolution_cap)
            generation_cost=diag["conflict_generation"]["generation_ops"]
            task["trigger_sources"]["B"]=sorted({source for c in queue for source in c.get("event_ids",[])})
        else:
            if not idle_opened:
                queue=[]; diag["idle_trigger"]={"last_external_activity_tick":last_activity,"logical_now_tick":clock_tick,"idle_gap_ticks":graph["idle_gap_ticks"],"clock_steps":clock_steps,"trigger_checks":clock_steps,"opened":False,"candidate_generation_started_after_trigger":False}
            else:
                operation_budget=min(per_window_ops,remaining_ops)
                chains,chain_diag=generate_relation_chains(graph["edges"],pair_cap,operation_budget,edge_cap)
                queue=rank_chain_candidates(chains,rules)
                generation_cost=chain_diag["generation_ops"]; diag["chain_generation"]=chain_diag
                diag["idle_trigger"]={"last_external_activity_tick":last_activity,"logical_now_tick":clock_tick,"idle_gap_ticks":graph["idle_gap_ticks"],"clock_steps":clock_steps,"trigger_checks":clock_steps,"opened":True,"candidate_generation_started_after_trigger":True}
        expected_count=min(2,int(graph["max_checks_per_window"]),remaining_checks,len(queue))
        selected=queue[:expected_count]
        expected_by_strategy[strategy]=selected; diagnostics_by_strategy[strategy]=diag
        actual_window=window_map[strategy]
        if actual_window.get("queue_size")!=len(queue) or actual_window.get("checks_executed")!=expected_count or actual_window.get("generation_ops")!=generation_cost or actual_window.get("diagnostics")!=diag:
            raise ValueError(f"E03 queue or generation-work mismatch in {strategy}")
        actual=[r for r in checks if r["strategy"]==strategy]
        if len(actual)!=expected_count: raise ValueError(f"E03 check count mismatch in {strategy}")
        for observed,wanted in zip(actual,selected):
            if observed["candidate"]!=wanted: raise ValueError(f"E03 candidate choice mismatch in {strategy}")
            if observed["trigger"]!=task["trigger_by_strategy"][strategy] or observed["trigger_source_ids"]!=task["trigger_sources"].get(strategy,[]): raise ValueError(f"E03 trigger provenance mismatch in {strategy}")
            if observed["check"]!=check_candidate(wanted,source_catalog): raise ValueError("E03 structural check mismatch")
            if observed["oracle_opened"] is not False: raise ValueError("E03 candidate generation used an oracle")
        if generation_cost>per_window_ops: raise ValueError(f"E03 generation budget exceeded in {strategy}")
        remaining_ops-=generation_cost; remaining_checks-=expected_count
    total_ops=sum(w["generation_ops"] for w in window_map.values())
    if total_ops>graph["max_total_generation_ops"] or run.get("total_generation_ops")!=total_ops or run.get("remaining_generation_budget")!=graph["max_total_generation_ops"]-total_ops: raise ValueError("E03 total generation-operation budget mismatch")
    if len(checks)>graph["max_total_checks"] or run.get("total_checks_executed")!=len(checks) or run.get("remaining_check_budget")!=graph["max_total_checks"]-len(checks): raise ValueError("E03 total candidate-check budget mismatch")
    if run.get("evaluated_rule_state")!=graph["initial_rules"] or run.get("evaluated_rule_state_hash")!=rule_state_hash(graph["initial_rules"]) or run.get("plasticity_proposal_applied_to_evaluated_rules") is not False: raise ValueError("E03 policy comparison was contaminated by a rule update")
    plasticity=window_payload["plasticity_proposal"]; shadow_ledger=read_jsonl(root/"results"/"e03"/f"{split}-rule-ledger.jsonl")
    if plasticity.get("status")!="NO_ACTION" or not plasticity.get("reason") or plasticity["used_in_decision"] is not False or plasticity["evaluated_rules_unchanged"] is not True or plasticity["shadow_rules"]!=graph["initial_rules"] or shadow_ledger:
        raise ValueError("E03 must keep rule state unchanged and record R05 NO_ACTION")
    return {"split":split,"scope":"bounded deterministic scheduler prototype; each strategy is an isolated counterfactual window over a frozen E02 history; C advances one virtual tick and checks the idle trigger per step, then generates candidates only after the threshold; candidate correctness and real background computation remain untested","execution_mode":run["execution_mode"],"logical_idle_gap_ticks":run["idle_gap_ticks"],"idle_clock":{"basis":run["idle_clock_basis"],"last_external_activity_tick":last_activity,"logical_now_tick":clock_tick,"steps_executed":clock_steps,"trigger_checks":clock_steps,"opened":idle_opened},"global_candidate_space":"derived from E02 relation ledger and graph facts within each independent strategy window","windows":{strategy:{"queue_size":window_map[strategy]["queue_size"],"generation_ops":window_map[strategy]["generation_ops"],"checks_executed":window_map[strategy]["checks_executed"],"trigger":checks[[r["strategy"] for r in checks].index(strategy)]["trigger"] if any(r["strategy"]==strategy for r in checks) else task["trigger_by_strategy"][strategy],"candidate_kinds":dict(Counter(r["candidate"]["kind"] for r in checks if r["strategy"]==strategy))} for strategy in STRATEGIES},"total_generation_ops":total_ops,"generation_ops_cap":graph["max_total_generation_ops"],"candidate_checks":len(checks),"candidate_checks_cap":graph["max_total_checks"],"per_window_check_cap":graph["max_checks_per_window"],"source_provenance_complete":True,"plasticity_proposal":{"status":"NO_ACTION","reason":plasticity["reason"],"evaluated_policy_unchanged":True,"used_in_decision":False,"ledger":shadow_ledger},"oracle_opened":False,"model_calls":0,"run":run}

def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--split",choices=("dev","heldout"),required=True); args=parser.parse_args()
    summary=evaluate(args.split)
    out=ROOT/"results"/"e03"/f"{args.split}-summary.json"; out.write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"split":args.split,"windows":summary["windows"],"generation_ops":summary["total_generation_ops"],"checks":summary["candidate_checks"],"plasticity_proposal":summary["plasticity_proposal"]},sort_keys=True))

if __name__=="__main__": main()
