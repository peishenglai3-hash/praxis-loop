from __future__ import annotations
import json
from collections import defaultdict
from pathlib import Path
from e02 import apply_feedback,initial_state,read_json,read_jsonl,replay_ledger,select_output,state_hash

ROOT=Path(__file__).parent

def verify(split:str,root:Path=ROOT)->dict:
    stream=read_jsonl(root/"inputs"/"e02"/f"{split}.jsonl"); config=read_json(root/"inputs"/"e02"/"config.json")
    episodes=[]; current=None
    for row in stream:
        if row["type"]=="episode_start": current={"episode_id":row["episode_id"],"facts":row["facts"],"events":[],"queries":[]}
        elif row["type"]=="feedback": current["events"].append(row["event"])
        elif row["type"]=="query": current["queries"].append(row["query"])
        elif row["type"]=="episode_end": episodes.append(current); current=None
    ledger=read_jsonl(root/"results"/"e02"/f"{split}-ledger.jsonl")
    predictions=read_jsonl(root/"results"/"e02"/f"{split}.jsonl")
    snapshots=json.loads((root/"results"/"e02"/f"{split}-states.json").read_text(encoding="utf-8"))
    ledger_by_episode=defaultdict(list)
    prediction_by_key={}
    for row in ledger: ledger_by_episode[row["episode_id"]].append(row)
    for row in predictions:
        if row.get("type")=="prediction":
            p=row["prediction"]
            if p["arm"]=="S2": prediction_by_key[(p["episode_id"],p["query_id"])]=p
    replayed=0; checked_outputs=0
    for episode in episodes:
        eid=episode["episode_id"]; facts=episode["facts"]
        expected_ids=[event["event_id"] for event in episode["events"]]
        saved=ledger_by_episode[eid]
        if [row["event_id"] for row in saved]!=expected_ids: raise ValueError(f"ledger event inventory/order mismatch for {eid}")
        restored=replay_ledger(facts,saved,config["confidence_threshold"],config["max_relations_per_update"])
        snap=snapshots[eid]
        if state_hash(restored)!=snap["s2_final_state_hash"] or restored!=snap["s2_final_state"]: raise ValueError(f"final snapshot replay mismatch for {eid}")
        state=initial_state(facts); index=0
        for query in sorted(episode["queries"],key=lambda q:(q["tick"],q["query_id"])):
            visible=[event for event in episode["events"] if int(event["available_at"])<=int(query["tick"])]
            while index<len(visible):
                state,_=apply_feedback(state,visible[index],config["confidence_threshold"],config["max_relations_per_update"]); index+=1
            result=select_output(state,query); pred=prediction_by_key.get((eid,query["query_id"]))
            if pred is None or pred["state_hash"]!=result["state_hash"] or pred["active_relation_ids"]!=result["active_relation_ids"]: raise ValueError(f"replayed query output mismatch for {eid}/{query['query_id']}")
            checked_outputs+=1
        replayed+=len(saved)
    if set(ledger_by_episode)!=set(e["episode_id"] for e in episodes): raise ValueError("ledger has unknown episode ids")
    return {"split":split,"episodes_replayed":len(episodes),"ledger_events_replayed":replayed,"query_outputs_checked":checked_outputs,"state_and_output_match":True,"oracle_opened":False}

def main():
    import argparse
    parser=argparse.ArgumentParser(); parser.add_argument("--split",choices=("dev","heldout"),required=True); args=parser.parse_args()
    print(json.dumps(verify(args.split),sort_keys=True))

if __name__=="__main__": main()
