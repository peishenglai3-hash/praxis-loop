from __future__ import annotations
import argparse
import hashlib
import json
import platform
from pathlib import Path
from e02 import ARMS,apply_feedback,initial_state,iter_jsonl_hashed,lexical_retrieval_state,select_output,state_hash,write_jsonl
from freeze_e02 import verify_e02_heldout

ROOT=Path(__file__).parent

def sha256(path:Path)->str: return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description="Stream synthetic E02 relation-state events into three bounded arms")
    parser.add_argument("--split",choices=("dev","heldout"),required=True); args=parser.parse_args()
    if args.split=="heldout": verify_e02_heldout(ROOT)
    input_path=ROOT/"inputs"/"e02"/f"{args.split}.jsonl"; config_path=ROOT/"inputs"/"e02"/"config.json"
    config=json.loads(config_path.read_text(encoding="utf-8"))
    input_digest=hashlib.sha256()
    output=[{"type":"run","run":{"split":args.split,"python_version":platform.python_version(),"config_sha256":sha256(config_path),"code_sha256":sha256(ROOT/"e02.py"),"runner_sha256":sha256(ROOT/"run_e02.py"),"arms":list(ARMS),"data_streamed_one_record_at_a_time":True,"future_input_records_parsed_before_step":False,"oracle_opened":False,"model_calls":0,"os_sandbox":False}}]
    ledger_rows=[]; snapshots={}; visible_queries=0; episode_count=0
    current=None; pending_s2_cost=0
    for row in iter_jsonl_hashed(input_path,input_digest):
        kind=row.get("type")
        if kind=="episode_start":
            if current is not None: raise ValueError("nested E02 episode stream")
            current={"episode_id":row["episode_id"],"facts":row["facts"],"base":initial_state(row["facts"]),"states":{arm:initial_state(row["facts"]) for arm in ARMS},"visible_events":[],"episode_ledger":[],"last_tick":-1}
            pending_s2_cost=0; episode_count+=1
        elif kind=="feedback":
            if current is None or row["episode_id"]!=current["episode_id"]: raise ValueError("feedback outside its E02 episode")
            event=row["event"]
            if int(event["available_at"])<current["last_tick"]: raise ValueError("feedback arrived before the already processed query tick")
            current["visible_events"].append(event)
            current["states"]["S2"],entry=apply_feedback(current["states"]["S2"],event,config["confidence_threshold"],config["max_relations_per_update"])
            entry.update({"episode_id":current["episode_id"],"split":args.split})
            ledger_rows.append(entry); current["episode_ledger"].append(entry); pending_s2_cost+=entry["cost_ops"]
        elif kind=="query":
            if current is None or row["episode_id"]!=current["episode_id"]: raise ValueError("query outside its E02 episode")
            query=row["query"]
            if int(query["tick"])<current["last_tick"]: raise ValueError("E02 query time moved backwards")
            if any(int(event["available_at"])>int(query["tick"]) for event in current["visible_events"]): raise ValueError("future feedback entered a query step")
            for arm in ARMS:
                if arm=="S0":
                    state,scans=lexical_retrieval_state(current["facts"],current["visible_events"],query)
                    result=select_output(state,query); work={"feedback_records_visible":len(current["visible_events"]),"feedback_transactions_applied":0,"compute_ops":scans+len(state)}
                elif arm=="S1":
                    result=select_output(current["base"],query)
                    work={"feedback_records_visible":len(current["visible_events"]),"feedback_transactions_applied":0,"compute_ops":len(current["base"])}
                else:
                    result=select_output(current["states"]["S2"],query)
                    work={"feedback_records_visible":len(current["visible_events"]),"feedback_transactions_applied":len(current["episode_ledger"]),"compute_ops":pending_s2_cost+len(current["states"]["S2"])}
                output.append({"type":"prediction","prediction":{"split":args.split,"episode_id":current["episode_id"],"query_id":query["query_id"],"counterfactual_pair":query["counterfactual_pair"],"arm":arm,"context":query["context"],"active_relation_ids":result["active_relation_ids"],"values":result["values"],"source_ids":result["source_ids"],"state_hash":result["state_hash"],"access_and_work":work}})
                visible_queries+=1
            current["last_tick"]=int(query["tick"]); pending_s2_cost=0
        elif kind=="episode_end":
            if current is None or row["episode_id"]!=current["episode_id"]: raise ValueError("unmatched E02 episode end")
            eid=current["episode_id"]; snapshots[eid]={"base_state_hash":state_hash(current["base"]),"s2_final_state":current["states"]["S2"],"s2_final_state_hash":state_hash(current["states"]["S2"]),"s2_ledger_event_count":len(current["episode_ledger"]),"query_count":sum(1 for out in output if out.get("type")=="prediction" and out["prediction"]["episode_id"]==eid and out["prediction"]["arm"]=="S2")}
            current=None
        else: raise ValueError(f"unknown E02 stream record type: {kind}")
    if current is not None: raise ValueError("unterminated E02 episode stream")
    output[0]["run"].update({"episode_count":episode_count,"prediction_count":visible_queries,"input_sha256":input_digest.hexdigest()})
    out_path=ROOT/"results"/"e02"/f"{args.split}.jsonl"
    write_jsonl(out_path,output); write_jsonl(ROOT/"results"/"e02"/f"{args.split}-ledger.jsonl",ledger_rows)
    (ROOT/"results"/"e02"/f"{args.split}-states.json").write_text(json.dumps(snapshots,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"split":args.split,"episodes":episode_count,"prediction_rows":visible_queries,"ledger_rows":len(ledger_rows),"data_streamed_one_record_at_a_time":True,"oracle_opened":False,"model_calls":0},sort_keys=True))

if __name__=="__main__": main()
