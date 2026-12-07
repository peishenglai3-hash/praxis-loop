from __future__ import annotations
import argparse
import hashlib
import json
import platform
import time
from pathlib import Path
from e01r import METHODS, predict, r3_ranked_ids, context_first_ranked_ids
from freeze import runtime_manifest_payload, verify_heldout_manifest, sha256

ROOT=Path(__file__).parent

def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

def digest_bytes(value:bytes)->str:
    return hashlib.sha256(value).hexdigest()

def main():
    parser=argparse.ArgumentParser(description="Run E01-R prediction; heldout is fail-closed")
    parser.add_argument("--split",choices=("dev","heldout"),required=True)
    args=parser.parse_args()
    if args.split=="heldout":
        verify_heldout_manifest(ROOT)
    facts_path=ROOT/"inputs"/args.split/"facts.jsonl"
    queries_path=ROOT/"inputs"/args.split/"queries.jsonl"
    facts_hash_before=sha256(facts_path)
    query_hash=sha256(queries_path)
    facts=read_jsonl(facts_path)
    queries=read_jsonl(queries_path)
    config=json.loads((ROOT/"config.json").read_text(encoding="utf-8"))
    meta=runtime_manifest_payload(ROOT,args.split)
    run={"split":args.split,"python_version":platform.python_version(),"runtime_code_config_sha256":meta["runtime_code_config_sha256"],"runtime_input_hashes":meta["runtime_split_hashes"],"fact_count":len(facts),"query_count":len(queries),"methods":list(METHODS),"oracle_opened":False,"model_calls":0}
    output=[{"type":"run","run":run}]
    for order in ("normal","reversed"):
        ordered_facts=facts if order=="normal" else list(reversed(facts))
        for query in queries:
            algorithm_query={key:query[key] for key in ("id","subject","objective_text","situation_text","tick")}
            for method in METHODS:
                started=time.perf_counter_ns()
                result=predict(ordered_facts,algorithm_query,method,config)
                elapsed=time.perf_counter_ns()-started
                result.update({"order_variant":order,"trajectory_id":query["trajectory_id"],"event_index":query["event_index"],"elapsed_ns":elapsed})
                output.append({"type":"prediction","prediction":result})
            r3=r3_ranked_ids(ordered_facts,algorithm_query)
            lex=context_first_ranked_ids(ordered_facts,algorithm_query)
            output.append({"type":"equivalence","query_id":query["id"],"order_variant":order,"r3_ranked_ids":r3,"context_first_ranked_ids":lex,"equal":r3==lex})
    facts_hash_after=sha256(facts_path)
    run["facts_sha256_before"]=facts_hash_before
    run["facts_sha256_after"]=facts_hash_after
    run["queries_sha256"]=query_hash
    run["raw_store_unchanged"]=facts_hash_before==facts_hash_after
    out=ROOT/"results"/"e01r"/f"{args.split}.jsonl"
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text("".join(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n" for row in output),encoding="utf-8")
    print(json.dumps({"split":args.split,"queries":len(queries),"prediction_rows":len(queries)*len(METHODS)*2,"equivalence_checks":len(queries)*2,"runtime_code_config_sha256":meta["runtime_code_config_sha256"],"output":str(out),"raw_store_unchanged":facts_hash_before==facts_hash_after},sort_keys=True))

if __name__=="__main__": main()
