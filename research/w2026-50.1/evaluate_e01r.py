from __future__ import annotations
import argparse
import hashlib
import json
import platform
from collections import defaultdict
from pathlib import Path
from typing import Any
from freeze import runtime_manifest_payload, sha256, verify_full_manifest

ROOT=Path(__file__).parent
METHODS=("R0","R1","R2","R3","R4")
ORDERS=("normal","reversed")


def read_jsonl(path:Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _accepted(record:dict[str,Any], oracle:dict[str,Any])->bool:
    values=record.get("values",[])
    fact_ids=record.get("candidate_ids",[])
    if not isinstance(values,list) or not isinstance(fact_ids,list) or len(values)!=len(fact_ids):
        return False
    returned=set(fact_ids)
    acceptable=set(oracle["acceptable_fact_ids"])
    if oracle["expect_abstain"]:
        return record["status"]=="abstain" and not values and not fact_ids
    if oracle["require_clarification"]:
        return record["status"]=="clarify" and returned==acceptable
    return bool(returned) and returned.issubset(acceptable) and record["status"] in {"answer","clarify"}


def revisit_metrics(first:dict[str,Any], revisit:dict[str,Any], first_oracle:dict[str,Any], revisit_oracle:dict[str,Any])->dict[str,bool]:
    same=(first.get("status"),first.get("values"))==(revisit.get("status"),revisit.get("values"))
    same_sources=first.get("source_ids")==revisit.get("source_ids")
    first_ok=_accepted(first,first_oracle)
    revisit_ok=_accepted(revisit,revisit_oracle)
    return {"same_result":same,"same_sources":same_sources,"first_correct":first_ok,"revisit_correct":revisit_ok,"both_correct":first_ok and revisit_ok}


def validate_prediction_matrix(query_ids:list[str], methods:list[str], records:list[dict[str,Any]], orders=ORDERS)->None:
    expected={(qid,method,order) for qid in query_ids for method in methods for order in orders}
    seen=set()
    for record in records:
        key=(record.get("query_id"),record.get("method"),record.get("order_variant"))
        if key not in expected:
            raise ValueError(f"unknown prediction row: {key}")
        if key in seen:
            raise ValueError(f"duplicate prediction row: {key}")
        seen.add(key)
    missing=expected-seen
    if missing:
        raise ValueError(f"missing prediction rows: {sorted(missing)[:5]}")


def validate_equivalence_matrix(query_ids:list[str], rows:list[dict[str,Any]], orders=ORDERS)->None:
    expected={(qid,order) for qid in query_ids for order in orders}
    seen=set()
    for row in rows:
        key=(row.get("query_id"),row.get("order_variant"))
        if key not in expected:
            raise ValueError(f"unknown equivalence row: {key}")
        if key in seen:
            raise ValueError(f"duplicate equivalence row: {key}")
        seen.add(key)
        equal=row.get("r3_ranked_ids")==row.get("context_first_ranked_ids")
        if row.get("equal") is not equal:
            raise ValueError(f"invalid equivalence assertion for {key}")
    missing=expected-seen
    if missing:
        raise ValueError(f"missing equivalence rows: {sorted(missing)[:5]}")


def validate_run_metadata(split:str, run_meta:dict[str,Any]|None, root:Path)->None:
    if run_meta is None:
        raise ValueError("run metadata missing")
    actual=runtime_manifest_payload(root,split)
    facts_hash=sha256(root/"inputs"/split/"facts.jsonl")
    queries_hash=sha256(root/"inputs"/split/"queries.jsonl")
    expected={
        "split":split,
        "python_version":platform.python_version(),
        "runtime_code_config_sha256":actual["runtime_code_config_sha256"],
        "runtime_input_hashes":actual["runtime_split_hashes"],
        "fact_count":len(read_jsonl(root/"inputs"/split/"facts.jsonl")),
        "query_count":len(read_jsonl(root/"inputs"/split/"queries.jsonl")),
        "methods":list(METHODS),
        "oracle_opened":False,
        "model_calls":0,
        "facts_sha256_before":facts_hash,
        "facts_sha256_after":facts_hash,
        "queries_sha256":queries_hash,
        "raw_store_unchanged":True,
    }
    for key,value in expected.items():
        if run_meta.get(key)!=value:
            raise ValueError(f"run metadata mismatch for {key}")


def semantic_query_fingerprint(query:dict[str,Any])->str:
    stable={k:v for k,v in query.items() if k not in {"id","trajectory_id","event_index","seed","variant_index","tick"}}
    raw=json.dumps(stable,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def evaluate_split(split:str, root:Path=ROOT)->dict[str,Any]:
    if split=="heldout":
        verify_full_manifest(root)
    queries=read_jsonl(root/"inputs"/split/"queries.jsonl")
    facts=read_jsonl(root/"inputs"/split/"facts.jsonl")
    oracle_rows=read_jsonl(root/"oracle"/f"{split}.jsonl")
    oracle={row["query_id"]:row for row in oracle_rows}
    if set(oracle)!=set(q["id"] for q in queries):
        raise ValueError("oracle/query ID set mismatch")
    raw=read_jsonl(root/"results"/"e01r"/f"{split}.jsonl")
    run_rows=[row["run"] for row in raw if row.get("type")=="run"]
    if len(run_rows)!=1 or any(row.get("type") not in {"run","prediction","equivalence"} for row in raw):
        raise ValueError("result file must contain exactly one run row and only known row types")
    run_meta=run_rows[0]
    records=[row["prediction"] for row in raw if row.get("type")=="prediction"]
    eq_rows=[row for row in raw if row.get("type")=="equivalence"]
    validate_prediction_matrix([q["id"] for q in queries],list(METHODS),records)
    validate_equivalence_matrix([q["id"] for q in queries],eq_rows)
    validate_run_metadata(split,run_meta,root)
    by_key={(r["query_id"],r["method"],r["order_variant"]):r for r in records}
    fact_by_id={f["id"]:f for f in facts}
    for record in records:
        ids=record.get("candidate_ids",[])
        values=record.get("values",[])
        sources=record.get("source_ids",[])
        scores=record.get("scores",[])
        if not all(isinstance(items,list) for items in (ids,values,sources,scores)) or not (len(ids)==len(values)==len(sources)==len(scores)):
            raise ValueError(f"prediction arrays have inconsistent lengths for {(record['query_id'],record['method'],record['order_variant'])}")
        if len(set(ids))!=len(ids):
            raise ValueError(f"duplicate candidate ids in prediction for {record['query_id']}")
        if record.get("status")=="abstain" and ids:
            raise ValueError(f"abstention has candidates for {record['query_id']}")
        for fid,value,source in zip(ids,values,sources):
            if fid not in fact_by_id or fact_by_id[fid]["value"]!=value or fact_by_id[fid]["source_id"]!=source:
                raise ValueError(f"candidate/value/source provenance mismatch for {record['query_id']}")
    stats={m:{"events":0,"correct":0,"abstained":0,"clarification_count":0,"false_positive":0,"false_suppression":0,"source_mismatches":0,"returned_candidate_count":0,"unsupported_candidate_count":0,"unsupported_candidate_events":0,"candidate_records_scanned":0,"objective_token_checks":0,"situation_token_checks":0,"decay_multiplications":0,"suppression_comparisons":0,"score_operations":0,"sort_items":0} for m in METHODS}
    cases=[]
    for query in queries:
        expected=oracle[query["id"]]
        for method in METHODS:
            record=by_key[(query["id"],method,"normal")]
            ok=_accepted(record,expected)
            s=stats[method]
            s["events"]+=1; s["correct"]+=int(ok); s["abstained"]+=int(record["status"]=="abstain"); s["clarification_count"]+=int(record["status"]=="clarify")
            s["false_positive"]+=int(expected["expect_abstain"] and record["status"]!="abstain")
            unsupported=sum(fid not in set(expected["acceptable_fact_ids"]) for fid in record.get("candidate_ids",[]))
            s["returned_candidate_count"]+=len(record.get("candidate_ids",[]))
            s["unsupported_candidate_count"]+=unsupported
            s["unsupported_candidate_events"]+=int(unsupported>0)
            s["false_suppression"]+=int(bool(set(record["suppressed_ids"]) & set(expected["acceptable_fact_ids"])))
            for key,value in record["operation_counts"].items():
                s[key]+=value
            mismatch=False
            for fid,source in zip(record["candidate_ids"],record["source_ids"]):
                if fid not in fact_by_id or fact_by_id[fid]["source_id"]!=source:
                    mismatch=True
            s["source_mismatches"]+=int(mismatch)
            cases.append({"query_id":query["id"],"method":method,"status":record["status"],"values":record["values"],"acceptable_values":expected["acceptable_values"],"correct":ok,"false_positive":expected["expect_abstain"] and record["status"]!="abstain","false_suppression":bool(set(record["suppressed_ids"]) & set(expected["acceptable_fact_ids"])),"suppressed_ids":record["suppressed_ids"],"candidate_ids":record["candidate_ids"],"source_ids":record["source_ids"],"operation_counts":record["operation_counts"]})
    for method,s in stats.items():
        s["accuracy_over_events"]=s["correct"]/s["events"] if s["events"] else 0.0
        s["candidate_precision"]=(s["returned_candidate_count"]-s["unsupported_candidate_count"])/s["returned_candidate_count"] if s["returned_candidate_count"] else None
    order_sensitivity={}
    for method in METHODS:
        changed=0
        for query in queries:
            a=by_key[(query["id"],method,"normal")]; b=by_key[(query["id"],method,"reversed")]
            changed+=int((a["status"],a["values"])!=(b["status"],b["values"]))
        order_sensitivity[method]={"queries_changed":changed,"queries_total":len(queries)}
    manifest=read_jsonl(root/"protocol"/split/"trajectory_manifest.jsonl")
    fingerprints=[item["fingerprint"] for item in manifest]
    revisits=[]
    for trajectory in manifest:
        ids=trajectory["event_ids"]
        if len(ids)<3: continue
        first_id,last_id=ids[0],ids[-1]
        for method in METHODS:
            first=by_key[(first_id,method,"normal")]; last=by_key[(last_id,method,"normal")]
            metric=revisit_metrics(first,last,oracle[first_id],oracle[last_id])
            metric.update({"trajectory_id":trajectory["trajectory_id"],"method":method,"first_query_id":first_id,"revisit_query_id":last_id})
            revisits.append(metric)
    ambiguity=[case for case in cases if oracle[case["query_id"]]["require_clarification"]]
    eq_mismatch=[row for row in eq_rows if not row["equal"]]
    return {
      "split":split,"scope":"synthetic lexical mechanism comparison; no Praxis Loop/model execution",
      "run":run_meta,"fact_count":len(facts),"event_count":len(queries),"semantic_query_fingerprint_count":len({semantic_query_fingerprint(q) for q in queries}),
      "trajectory_count":len(manifest),"unique_trajectory_fingerprint_count":len(set(fingerprints)),"trajectory_fingerprints":fingerprints,
      "context_family_count":len({family for item in manifest for family in item.get("context_families",[])}),
      "method_summary":stats,"order_sensitivity":order_sensitivity,
      "r3_lexicographic_equivalence":{"checks":len(eq_rows),"mismatches":len(eq_mismatch),"all_equal":not eq_mismatch},
      "revisit_metrics":revisits,"ambiguity":{"cases":len({c["query_id"] for c in ambiguity}),"method_decisions":[{k:c[k] for k in ("query_id","method","status","values","correct")} for c in ambiguity]},
      "cases":cases,"prediction_rows":len(records),
    }


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--split",choices=("dev","heldout"),required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    result=evaluate_split(args.split)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"split":args.split,"summary":result["method_summary"],"trajectories":result["trajectory_count"],"unique_trajectories":result["unique_trajectory_fingerprint_count"],"r3_equivalence":result["r3_lexicographic_equivalence"],"revisits_correct":sum(r["both_correct"] for r in result["revisit_metrics"]),"revisit_pairs":len(result["revisit_metrics"])},sort_keys=True))


if __name__=="__main__": main()
