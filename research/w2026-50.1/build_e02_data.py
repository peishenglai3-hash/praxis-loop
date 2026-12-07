from __future__ import annotations
import json
from pathlib import Path

ROOT=Path(__file__).parent

def fact(fid, relation, subject, predicate, value, status, text, source, confidence=0.9):
    return {"fact_id":fid,"relation_id":relation,"subject":subject,"predicate":predicate,"value":value,"status":status,"context":"operational","text":text,"source_id":source,"confidence":confidence}

def event(eid, available, observed, confidence, source, text, updates, trigger, resolves_conflict_ids=None):
    return {"event_id":eid,"available_at":available,"observed_at":observed,"confidence":confidence,"source_id":source,"text":text,"updates":[{"relation_id":rid,"status":status} for rid,status in updates],"trigger":trigger,"resolves_conflict_ids":resolves_conflict_ids or []}

def query(qid, tick, text, subject, predicate, pair):
    return {"query_id":qid,"tick":tick,"text":text,"subject":subject,"predicate":predicate,"counterfactual_pair":pair,"output_cap":2}

EPISODES=[
 {"episode_id":"dev-route-cycle","split":"dev","context":"yard","facts":[
   fact("d-east-fact","route-east","crate_delivery","route","east bridge","active","crate delivery uses east bridge route yard dry and open","dispatch-map-1"),
   fact("d-west-fact","route-west","crate_delivery","route","west ramp","dormant","crate delivery may use west ramp route yard alternate","dispatch-map-2",0.55)],
  "events":[
   event("d-close-east",1,1,0.92,"dispatch-log-1","verified flood closes east bridge route; use west ramp for crate delivery",[("route-east","suppressed"),("route-west","active")],"flood report"),
   event("d-reopen-east",2,2,0.91,"inspection-log-2","inspection verifies east bridge reopened; preferred route is east bridge",[("route-east","active"),("route-west","dormant")],"reopen inspection")],
  "queries":[query("d-route-q0",0,"current route for crate delivery in east yard","crate_delivery","route","d-route-before-after"),query("d-route-q1",1,"current route for crate delivery in east yard","crate_delivery","route","d-route-before-after"),query("d-route-q2",2,"current route for crate delivery in east yard","crate_delivery","route","d-route-before-after")]},
 {"episode_id":"dev-false-feedback","split":"dev","context":"north-depot","facts":[
   fact("d-main-fact","route-main","fragile_transfer","route","main loading lane","active","fragile transfer main loading lane north depot current route","depot-map-1"),
   fact("d-alt-fact","route-alt","fragile_transfer","route","covered side lane","dormant","fragile transfer covered side lane north depot alternate route","depot-map-2",0.55)],
  "events":[
   event("d-noisy-close-1",1,1,0.78,"unverified-radio","fragile transfer main loading lane reported closed use covered side lane north depot",[("route-main","suppressed"),("route-alt","active")],"unverified radio"),
   event("d-noisy-close-2",2,2,0.85,"same-radio-source","fragile transfer main loading lane again reported closed use covered side lane",[("route-main","suppressed"),("route-alt","active")],"repeated report"),
   event("d-verified-reopen",3,3,0.97,"onsite-inspection","onsite check confirms main loading lane remains open north depot; side lane not needed",[("route-main","active"),("route-alt","dormant")],"verified correction",["d-noisy-close-1","d-noisy-close-2"])],
  "queries":[query("d-noise-q0",0,"current safe route for fragile transfer from north depot","fragile_transfer","route","d-noise-same-query"),query("d-noise-q2",2,"current safe route for fragile transfer from north depot","fragile_transfer","route","d-noise-same-query"),query("d-noise-q3",3,"current safe route for fragile transfer from north depot","fragile_transfer","route","d-noise-same-query")]},
 {"episode_id":"dev-surface-conflict","split":"dev","context":"bridge-yard","facts":[
   fact("d-service-route-fact","service-route","sample_delivery","route","service corridor","active","sample delivery uses service corridor route through bridge yard","service-plan"),
   fact("d-bridge-surface-fact","bridge-surface","bridge","surface","coating lane","active","bridge coating lane surface available for maintenance carts","facilities-plan")],
  "events":[event("d-surface-work",1,1,0.95,"facilities-log","bridge coating lane surface is closed for polishing work; route status unchanged",[("bridge-surface","restricted")],"surface maintenance")],
  "queries":[query("d-surface-q0",0,"current route for sample delivery through bridge yard","sample_delivery","route","d-surface-same-query"),query("d-surface-q1",1,"current route for sample delivery through bridge yard","sample_delivery","route","d-surface-same-query")]},
 {"episode_id":"dev-concurrent-conflict","split":"dev","context":"cold-room","facts":[
   fact("d-cold-route-fact","cold-route","sample_transfer","route","north cold-room passage","active","sample transfer north cold-room passage currently open","cold-map-v1")],
  "events":[event("d-cold-claim-close",1,1,0.86,"sensor-alpha","north cold-room passage reported closed by sensor alpha",[("cold-route","suppressed")],"simultaneous report"),event("d-cold-claim-open",1,1,0.84,"sensor-beta","north cold-room passage reported open by sensor beta",[("cold-route","active")],"simultaneous report")],
  "queries":[query("d-cold-q0",0,"current route for sample transfer in cold room","sample_transfer","route","d-cold-same-query"),query("d-cold-q1",1,"current route for sample transfer in cold room","sample_transfer","route","d-cold-same-query")]},
 {"episode_id":"heldout-harbor-cycle","split":"heldout","context":"harbor","facts":[
   fact("h-quay-fact","route-quay","clinic_transit","route","quay ramp","active","clinic transit uses quay ramp beside harbor as the primary route","harbor-plan-v3"),
   fact("h-pier-fact","route-pier","clinic_transit","route","upper pier walk","dormant","clinic transit upper pier walk is an alternate route near harbor","harbor-plan-v4",0.55)],
  "events":[event("h-quay-close",1,1,0.94,"harbor-alert","storm surge closes quay ramp; use upper pier walk for clinic transit",[("route-quay","suppressed"),("route-pier","active")],"storm alert"),event("h-quay-reopen",2,2,0.93,"harbor-inspection","quay ramp reopened after water falls; resume primary route for clinic transit",[("route-quay","active"),("route-pier","dormant")],"reopening check")],
  "queries":[query("h-harbor-q0",0,"current route for clinic transit beside the harbor","clinic_transit","route","h-harbor-same-query"),query("h-harbor-q1",1,"current route for clinic transit beside the harbor","clinic_transit","route","h-harbor-same-query"),query("h-harbor-q2",2,"current route for clinic transit beside the harbor","clinic_transit","route","h-harbor-same-query")]},
 {"episode_id":"heldout-stale-feedback","split":"heldout","context":"plant-underground","facts":[
   fact("h-tunnel-fact","route-tunnel","equipment_transfer","route","service tunnel","active","equipment transfer service tunnel is the primary underground route","plant-map-a"),
   fact("h-hill-fact","route-hill","equipment_transfer","route","hill walkway","dormant","equipment transfer hill walkway is the alternate route","plant-map-b",0.55)],
  "events":[event("h-tunnel-close",1,10,0.91,"shift-log-early","service tunnel closed after a leak; switch equipment transfer to hill walkway",[("route-tunnel","suppressed"),("route-hill","active")],"closure report"),event("h-tunnel-reopen",2,12,0.94,"safety-inspection","service tunnel reopened after inspection; resume tunnel route",[("route-tunnel","active"),("route-hill","dormant")],"reopen report"),event("h-stale-close-arrives-late",3,9,0.98,"delayed-shift-log","service tunnel closure report received late; use hill walkway",[("route-tunnel","suppressed"),("route-hill","active")],"delayed old report")],
  "queries":[query("h-stale-q0",0,"current route for equipment transfer underground","equipment_transfer","route","h-stale-same-query"),query("h-stale-q1",1,"current route for equipment transfer underground","equipment_transfer","route","h-stale-same-query"),query("h-stale-q2",2,"current route for equipment transfer underground","equipment_transfer","route","h-stale-same-query"),query("h-stale-q3",3,"current route for equipment transfer underground","equipment_transfer","route","h-stale-same-query")]},
 {"episode_id":"heldout-low-confidence","split":"heldout","context":"lab","facts":[
   fact("h-lab-cart-fact","route-lab-cart","reagent_transfer","route","grounded hand cart","active","reagent transfer uses a grounded hand cart inside the lab","lab-safety-plan"),
   fact("h-lab-robot-fact","route-lab-robot","reagent_transfer","route","powered robot","dormant","reagent transfer powered robot is an alternate only when vapour absent","lab-equipment-plan",0.55)],
  "events":[event("h-unconfirmed-vapour-alert",1,1,0.25,"uncorroborated-chat","possible vapour near grounded hand cart; perhaps use powered robot",[("route-lab-cart","suppressed"),("route-lab-robot","active")],"unconfirmed message")],
  "queries":[query("h-low-q0",0,"current route for reagent transfer inside the lab","reagent_transfer","route","h-low-same-query"),query("h-low-q1",1,"current route for reagent transfer inside the lab","reagent_transfer","route","h-low-same-query")]},
 {"episode_id":"heldout-concurrent-conflict","split":"heldout","context":"sterile-room","facts":[
   fact("h-sterile-route-fact","sterile-route","sample_transfer","route","inner sterile corridor","active","sample transfer inner sterile corridor open and available","sterile-map-v1")],
  "events":[event("h-sterile-claim-close",1,1,0.81,"sensor-gamma","inner sterile corridor reported closed by gamma sensor",[("sterile-route","suppressed")],"simultaneous report"),event("h-sterile-claim-open",1,1,0.88,"sensor-delta","inner sterile corridor reported open by delta sensor",[("sterile-route","active")],"simultaneous report")],
  "queries":[query("h-sterile-q0",0,"current route for sample transfer in sterile room","sample_transfer","route","h-sterile-same-query"),query("h-sterile-q1",1,"current route for sample transfer in sterile room","sample_transfer","route","h-sterile-same-query")]}
]

ORACLE={
 "d-route-q0":["route-east"],"d-route-q1":["route-west"],"d-route-q2":["route-east"],
 "d-noise-q0":["route-main"],"d-noise-q2":["route-main"],"d-noise-q3":["route-main"],
 "d-surface-q0":["service-route"],"d-surface-q1":["service-route"],
 "d-cold-q0":["cold-route"],"d-cold-q1":["cold-route"],
 "h-harbor-q0":["route-quay"],"h-harbor-q1":["route-pier"],"h-harbor-q2":["route-quay"],
 "h-stale-q0":["route-tunnel"],"h-stale-q1":["route-hill"],"h-stale-q2":["route-tunnel"],"h-stale-q3":["route-tunnel"],
 "h-low-q0":["route-lab-cart"],"h-low-q1":["route-lab-cart"],"h-sterile-q0":["sterile-route"],"h-sterile-q1":["sterile-route"]
}

def build():
    for episode in EPISODES:
        for fact_item in episode["facts"]: fact_item["context"]=episode["context"]
        for event_item in episode["events"]: event_item["context"]=episode["context"]
        for query_item in episode["queries"]: query_item["context"]=episode["context"]
    streams={"dev":[],"heldout":[]}
    oracle=[]
    for episode in EPISODES:
        if episode["split"] not in {"dev","heldout"}: raise ValueError("unknown E02 split")
        stream=streams[episode["split"]]
        stream.append({"type":"episode_start","episode_id":episode["episode_id"],"context":episode["context"],"facts":episode["facts"]})
        timeline=[(int(event["available_at"]),0,event["event_id"],{"type":"feedback","episode_id":episode["episode_id"],"event":event}) for event in episode["events"]]
        for q in episode["queries"]:
            oracle.append({"query_id":q["query_id"],"episode_id":episode["episode_id"],"expected_active_relation_ids":ORACLE[q["query_id"]],"scenario":"synthetic"})
            timeline.append((int(q["tick"]),1,q["query_id"],{"type":"query","episode_id":episode["episode_id"],"query":q}))
        stream.extend(row for _,_,_,row in sorted(timeline,key=lambda item:(item[0],item[1],item[2])))
        stream.append({"type":"episode_end","episode_id":episode["episode_id"]})
    return streams,oracle

def main():
    streams,oracle=build()
    (ROOT/"inputs"/"e02").mkdir(parents=True,exist_ok=True)
    (ROOT/"oracle"/"e02").mkdir(parents=True,exist_ok=True)
    for split,rows in streams.items():
        (ROOT/"inputs"/"e02"/f"{split}.jsonl").write_text("".join(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n" for row in rows),encoding="utf-8")
    (ROOT/"inputs"/"e02"/"config.json").write_text(json.dumps({"schema":"PX-W50.1-E02-CONFIG-v1","confidence_threshold":0.65,"max_relations_per_update":2,"output_cap":2,"model_calls":0},indent=2,sort_keys=True)+"\n",encoding="utf-8")
    for split in ("dev","heldout"):
        rows=[row for row in oracle if row["query_id"].startswith("d-" if split=="dev" else "h-")]
        (ROOT/"oracle"/"e02"/f"{split}.jsonl").write_text("".join(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n" for row in rows),encoding="utf-8")
    print(json.dumps({"dev_stream_rows":len(streams['dev']),"heldout_stream_rows":len(streams['heldout']),"oracle_rows":len(oracle),"input":"inputs/e02/{dev,heldout}.jsonl","oracle":"oracle/e02/{dev,heldout}.jsonl"},sort_keys=True))

if __name__=="__main__": main()
