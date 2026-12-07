from __future__ import annotations
import hashlib
import json
from typing import Any

STRATEGIES=("T0","T1","B","C")

def advance_idle_clock(last_external_activity_tick:int,idle_gap_ticks:int,max_steps:int)->dict[str,int|bool]:
    last=int(last_external_activity_tick); gap=int(idle_gap_ticks); cap=int(max_steps)
    if gap<1 or cap<0: raise ValueError("idle-clock gap and step cap must be positive/non-negative")
    tick=last; steps=0; opened=False
    while steps<cap:
        tick+=1; steps+=1
        if tick-last>=gap:
            opened=True; break
    return {"last_external_activity_tick":last,"logical_now_tick":tick,"idle_gap_ticks":gap,"clock_steps":steps,"trigger_checks":steps,"opened":opened}

def _candidate_id(kind:str,parts:list[str])->str:
    raw=(kind+"|"+"|".join(parts)).encode("utf-8")
    return kind+":"+hashlib.sha256(raw).hexdigest()[:12]

def generate_relation_chains(edges:list[dict[str,Any]],max_pair_visits:int|None=None,max_operations:int|None=None,max_edges:int|None=None)->tuple[list[dict[str,Any]],dict[str,int]]:
    if max_edges is not None and len(edges)>max_edges: raise ValueError("E03 edge inventory exceeds its bounded input cap")
    operation_cap=float("inf") if max_operations is None else max(0,int(max_operations))
    direct=set(); target_frequency={}; index_visits=0
    for edge in edges:
        if index_visits>=operation_cap:
            return [],{"edge_index_records":index_visits,"edge_pair_visits":0,"candidate_chains_generated":0,"index_build_truncated":1,"generation_truncated":1,"generation_ops":index_visits}
        index_visits+=1
        direct.add((edge["source"],edge["target"]))
        target_frequency[edge["target"]]=target_frequency.get(edge["target"],0)+1
    pair_cap=float("inf") if max_pair_visits is None else max(0,int(max_pair_visits))
    pair_cap=min(pair_cap,max(0,operation_cap-index_visits))
    result=[]; visits=0; truncated=False
    for first in edges:
        for second in edges:
            if visits>=pair_cap:
                truncated=True; break
            visits+=1
            if first["target"]!=second["source"] or first["source"]==second["target"]: continue
            if (first["source"],second["target"]) in direct: continue
            sources=[first["source_id"],second["source_id"]]
            cid=_candidate_id("chain",[first["source"],first["target"],second["target"],*sources])
            support=min(float(first["normal_support"]),float(second["normal_support"]))
            novelty=1.0/(1.0+target_frequency.get(second["target"],0))
            result.append({"candidate_id":cid,"kind":"two_hop_chain","subject":first["source"],"predicate":"reachable_via","object":second["target"],"intermediate":first["target"],"source_ids":sources,"normal_support":support,"novelty":novelty})
        if truncated: break
    unique={candidate["candidate_id"]:candidate for candidate in result}
    diagnostics={"edge_index_records":index_visits,"edge_pair_visits":visits,"candidate_chains_generated":len(unique),"index_build_truncated":0,"generation_truncated":int(truncated),"generation_ops":index_visits+visits}
    return [unique[cid] for cid in sorted(unique)],diagnostics

def relation_chains(edges:list[dict[str,Any]])->list[dict[str,Any]]:
    return generate_relation_chains(edges)[0]

def analyze_relation_conflicts(ledger_rows:list[dict[str,Any]],max_claims:int|None=None,max_pair_comparisons:int|None=None,max_operations:int|None=None,max_ledger_rows:int|None=None,max_resolution_checks:int|None=None,max_changes_per_row:int=2,max_resolution_ids_per_event:int=4)->tuple[list[dict[str,Any]],dict[str,int]]:
    operation_cap=float("inf") if max_operations is None else max(0,int(max_operations))
    row_cap=len(ledger_rows) if max_ledger_rows is None else max(0,int(max_ledger_rows))
    claims={}; examined=0; row_visits=0; change_visits=0; resolution_id_visits=0
    row_truncated=len(ledger_rows)>row_cap; claim_truncated=False; operation_truncated=False
    resolution_events=[]
    for row in ledger_rows[:row_cap]:
        if row_visits+change_visits+examined+resolution_id_visits>=operation_cap:
            operation_truncated=True; break
        row_visits+=1
        if not row.get("accepted"): continue
        event=row["event"]; changes=row.get("changes",[])
        if len(changes)>max_changes_per_row: raise ValueError("E03 ledger row exceeds bounded relation-change count")
        base_by_relation={}
        for change in changes:
            if row_visits+change_visits+examined+resolution_id_visits>=operation_cap:
                operation_truncated=True; break
            change_visits+=1
            base_by_relation[change["relation_id"]]=change["old"].get("source_ids",[])
        if operation_truncated: break
        resolve_ids=event.get("resolves_conflict_ids",[])
        if len(resolve_ids)>max_resolution_ids_per_event: raise ValueError("E03 resolution event exceeds bounded identifier count")
        if resolve_ids:
            if row_visits+change_visits+examined+resolution_id_visits+len(resolve_ids)>operation_cap:
                operation_truncated=True; break
            resolution_id_visits+=len(resolve_ids)
            resolution_events.append((int(event["observed_at"]),set(resolve_ids)))
        for update in event.get("updates",[]):
            if max_claims is not None and examined>=max_claims:
                claim_truncated=True; break
            if row_visits+change_visits+examined+resolution_id_visits>=operation_cap:
                operation_truncated=True; break
            examined+=1
            key=(row.get("episode_id"),update["relation_id"],event.get("context"),int(event["observed_at"]))
            claims.setdefault(key,[]).append({"episode_id":row.get("episode_id"),"relation_id":update["relation_id"],"context":event.get("context"),"observed_at":int(event["observed_at"]),"status":update["status"],"event_id":event["event_id"],"source_id":event["source_id"],"base_source_ids":base_by_relation.get(update["relation_id"],[])})
        if claim_truncated or operation_truncated: break
    candidates=[]; pairs=0; resolved=0; comparisons=0; resolution_checks=0; pair_truncated=False; resolution_truncated=False
    base_ops=row_visits+change_visits+examined+resolution_id_visits
    for (episode_id,relation,context,observed_at),items in sorted(claims.items()):
        for i,left in enumerate(items):
            for right in items[i+1:]:
                if (max_pair_comparisons is not None and comparisons>=max_pair_comparisons) or base_ops+comparisons+resolution_checks>=operation_cap:
                    pair_truncated=True; break
                comparisons+=1
                if left["status"]==right["status"] or left["source_id"]==right["source_id"]: continue
                pairs+=1
                pair_ids={left["event_id"],right["event_id"]}
                later_resolution=False
                for resolution_tick,resolution_ids in resolution_events:
                    if max_resolution_checks is not None and resolution_checks>=max_resolution_checks:
                        resolution_truncated=True; break
                    if base_ops+comparisons+resolution_checks>=operation_cap:
                        resolution_truncated=True; break
                    resolution_checks+=1
                    if resolution_tick>observed_at and pair_ids.issubset(resolution_ids):
                        later_resolution=True; break
                if resolution_truncated:
                    pair_truncated=True; break
                if later_resolution:
                    resolved+=1; continue
                sources=list(dict.fromkeys(left["base_source_ids"]+right["base_source_ids"]+[left["event_id"],left["source_id"],right["event_id"],right["source_id"]]))
                cid=_candidate_id("conflict",[str(episode_id),relation,str(context),str(observed_at),left["event_id"],right["event_id"],left["status"],right["status"]])
                candidates.append({"candidate_id":cid,"kind":"concurrent_relation_conflict","episode_id":episode_id,"subject":relation,"predicate":"status_claim","context":context,"object":f"{left['status']} versus {right['status']}","source_ids":sources,"event_ids":[left["event_id"],right["event_id"]],"observed_at":observed_at,"normal_support":1.0,"novelty":0.0})
            if pair_truncated: break
        if pair_truncated: break
    unique={candidate["candidate_id"]:candidate for candidate in candidates}
    result=[unique[cid] for cid in sorted(unique)]
    generation_ops=base_ops+comparisons+resolution_checks
    diagnostics={"ledger_rows_scanned":row_visits,"ledger_row_budget_truncated":int(row_truncated),"relation_change_records_scanned":change_visits,"accepted_relation_claims_examined":examined,"claim_budget_truncated":int(claim_truncated),"resolution_ids_scanned":resolution_id_visits,"conflict_pair_comparisons":comparisons,"pair_budget_truncated":int(pair_truncated),"resolution_event_checks":resolution_checks,"resolution_budget_truncated":int(resolution_truncated),"operation_budget_truncated":int(operation_truncated),"same_time_conflicting_pairs":pairs,"resolved_conflict_pairs":resolved,"candidate_conflicts":len(result),"claims_not_in_conflict_candidate":max(0,examined-2*len(result)),"generation_ops":generation_ops}
    return result,diagnostics

def relation_conflicts(ledger_rows:list[dict[str,Any]])->list[dict[str,Any]]:
    return analyze_relation_conflicts(ledger_rows)[0]

def check_candidate(candidate:dict[str,Any],source_catalog:set[str])->dict[str,Any]:
    missing=sorted(set(candidate["source_ids"])-source_catalog)
    if missing: return {"status":"rejected_missing_source","missing_source_ids":missing}
    if candidate["kind"]=="concurrent_relation_conflict": return {"status":"conflict_requires_human_review","missing_source_ids":[]}
    if candidate["kind"]=="two_hop_chain": return {"status":"unverified_relation_candidate","missing_source_ids":[]}
    return {"status":"rejected_unknown_candidate_type","missing_source_ids":[]}

def rank_chain_candidates(candidates:list[dict[str,Any]],rules:dict[str,Any])->list[dict[str,Any]]:
    weight=float(rules["C"]["novelty_weight"])
    return sorted(candidates,key=lambda c:(-((1.0-weight)*c["normal_support"]+weight*c["novelty"]),c["candidate_id"]))

def run_window(strategy:str,window_id:str,queue:list[dict[str,Any]],source_catalog:set[str],task:dict[str,Any],max_checks:int=2,remaining_total:int=8,generation_ops:int=0)->dict[str,Any]:
    limit=max(0,min(2,int(max_checks),int(remaining_total)))
    rows=[]
    for candidate in queue[:limit]:
        check=check_candidate(candidate,source_catalog)
        rows.append({"window_id":window_id,"strategy":strategy,"trigger":task["trigger_by_strategy"][strategy],"trigger_source_ids":task["trigger_sources"].get(strategy,[]),"candidate":candidate,"check":check,"oracle_opened":False})
    return {"window_id":window_id,"strategy":strategy,"queue_size":len(queue),"checks_executed":len(rows),"checks":rows,"queue_overflow":len(queue)>len(rows),"generation_ops":generation_ops}

def rule_state_hash(rules:dict[str,Any])->str:
    return hashlib.sha256(json.dumps(rules,sort_keys=True,separators=(",",":")).encode("utf-8")).hexdigest()
