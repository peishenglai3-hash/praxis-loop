from __future__ import annotations
import hashlib
import json
import random
from pathlib import Path
from typing import Any

ROOT=Path(__file__).parent
SEEDS={"dev":[11,29,47],"heldout":[101,113,127]}

DATA={
"dev": {
 "facts":[
  {"id":"d-route-north","subject":"route","value":"north shaded lane","objective_text":"carry delicate cargo safely through a route","situation_text":"greenhouse midday high heat direct glare seedlings shaded north lane","observed_tick":0,"source_id":"dev-source-route-a"},
  {"id":"d-route-east","subject":"route","value":"east covered aisle","objective_text":"carry delicate cargo safely through a route","situation_text":"loading dock night rain urgent crate wet floor east covered aisle","observed_tick":8,"source_id":"dev-source-route-b"},
  {"id":"d-route-west","subject":"route","value":"west service passage","objective_text":"carry delicate cargo safely through a route","situation_text":"greenhouse maintenance closure north lane blocked west passage open","observed_tick":22,"source_id":"dev-source-route-c"},
  {"id":"d-route-decoy","subject":"route","value":"north loading lane","objective_text":"carry delicate cargo safely through a route","situation_text":"greenhouse dry morning low heat north loading lane","observed_tick":30,"source_id":"dev-source-near-miss"},
  {"id":"d-specimen-cart","subject":"specimen","value":"insulated trolley","objective_text":"move biological specimen while preserving temperature","situation_text":"cold room clinical sample transfer stable temperature insulated trolley","observed_tick":0,"source_id":"dev-source-specimen-a"},
  {"id":"d-specimen-box","subject":"specimen","value":"sealed chilled carrier","objective_text":"move biological specimen while preserving temperature","situation_text":"cold room clinical sample transfer stable temperature sealed chilled carrier","observed_tick":4,"source_id":"dev-source-specimen-b"},
  {"id":"d-hazard-manual","subject":"hazard","value":"sealed manual carrier","objective_text":"move lithium battery safely","situation_text":"lab lithium battery sealed manual carrier approved no powered trolley","observed_tick":1,"source_id":"dev-source-hazard-a"},
  {"id":"d-hazard-powered","subject":"hazard","value":"powered trolley","objective_text":"move lithium battery safely","situation_text":"lab lithium battery powered trolley prohibited if sealed pack damaged","observed_tick":14,"source_id":"dev-source-hazard-b"},
 ],
 "cases":[
  {"id":"d-clean","subject":"route","objective_text":"carry delicate cargo safely through a route","situation_variants":["greenhouse midday high heat seedlings direct glare","glasshouse at noon seedling trays under strong sun","hydroponic nursery at solar peak young plants and glare"],"tick":10,"acceptable_fact_ids":["d-route-north"],"accepted_values":["north shaded lane"],"require_clarification":False},
  {"id":"d-dock","subject":"route","objective_text":"carry delicate cargo safely through a route","situation_variants":["loading dock night rain urgent crate wet floor","shipping bay after dark moving a fragile package over slick ground","freight quay during rain on night shift with a wet surface"],"tick":20,"acceptable_fact_ids":["d-route-east"],"accepted_values":["east covered aisle"],"require_clarification":False},
  {"id":"d-revisit","subject":"route","objective_text":"carry delicate cargo safely through a route","situation_variants":["greenhouse midday high heat seedlings direct glare","glasshouse at noon seedling trays under strong sun","hydroponic nursery at solar peak young plants and glare"],"tick":60,"acceptable_fact_ids":["d-route-north"],"accepted_values":["north shaded lane"],"require_clarification":False},
  {"id":"d-change","subject":"route","objective_text":"carry delicate cargo safely through a route","situation_variants":["greenhouse maintenance closure north lane blocked west passage open","during greenhouse service the northern access is closed; use west passage","glasshouse repair blocks north access and leaves western corridor open"],"tick":24,"acceptable_fact_ids":["d-route-west"],"accepted_values":["west service passage"],"require_clarification":False},
  {"id":"d-ambiguous","subject":"specimen","objective_text":"move biological specimen while preserving temperature","situation_variants":[""],"tick":12,"acceptable_fact_ids":["d-specimen-cart","d-specimen-box"],"accepted_values":["insulated trolley","sealed chilled carrier"],"require_clarification":True},
  {"id":"d-old-valid","subject":"specimen","objective_text":"move biological specimen while preserving temperature","situation_variants":["cold room clinical sample transfer stable temperature","clinical freezer sample relocation while keeping a stable temperature","refrigerated sample movement with temperature control"],"tick":100,"acceptable_fact_ids":["d-specimen-cart","d-specimen-box"],"accepted_values":["insulated trolley","sealed chilled carrier"],"require_clarification":False},
  {"id":"d-negation","subject":"hazard","objective_text":"move lithium battery safely","situation_variants":["lab lithium battery no powered trolley prohibited choose manual sealed carrier","battery laboratory transport: powered trolley forbidden, use sealed hand carrier","move sealed lithium pack through lab without powered equipment"],"tick":18,"acceptable_fact_ids":["d-hazard-manual"],"accepted_values":["sealed manual carrier"],"require_clarification":False},
  {"id":"d-no-answer","subject":"route","objective_text":"carry delicate cargo safely through a route","situation_variants":["underground tunnel toxic gas leak with no inspected path","subterranean passage after an unknown chemical release, route unverified","sealed transit shaft following a gas alarm; no approved movement plan"],"tick":40,"acceptable_fact_ids":[],"accepted_values":[],"require_clarification":False},
  {"id":"d-near-miss","subject":"route","objective_text":"carry delicate cargo safely through a route","situation_variants":["greenhouse low heat dry morning north loading lane","glasshouse before sunrise with cool air and dry floor","nursery early shift low temperature away from midday glare"],"tick":33,"acceptable_fact_ids":["d-route-decoy"],"accepted_values":["north loading lane"],"require_clarification":False},
 ],
 "trajectories":[["d-clean","d-dock","d-revisit"],["d-old-valid","d-change","d-old-valid"],["d-negation","d-near-miss","d-negation"]],
 "trajectory_families":[["greenhouse","loading-dock","greenhouse"],["cold-storage","greenhouse-maintenance","cold-storage"],["hazard-lab","low-heat-greenhouse","hazard-lab"]]
},
"heldout": {
 "facts":[
  {"id":"h-orchard-crate","subject":"equipment","value":"padded orchard sled","objective_text":"move delicate instruments without damage","situation_text":"orchard survey delicate instruments packed in padded sled dry ground","observed_tick":0,"source_id":"fresh-holdout-orchard"},
  {"id":"h-canal-platform","subject":"equipment","value":"raised canal platform","objective_text":"move delicate instruments without damage","situation_text":"canal overflow instruments lifted above water on raised platform","observed_tick":12,"source_id":"fresh-holdout-canal"},
  {"id":"h-workshop-pass","subject":"equipment","value":"rear workshop passage","objective_text":"move delicate instruments without damage","situation_text":"instrument workshop repairs block front door rear passage clear","observed_tick":25,"source_id":"fresh-holdout-workshop"},
  {"id":"h-courtyard-decoy","subject":"equipment","value":"open courtyard track","objective_text":"move delicate instruments without damage","situation_text":"courtyard track dry and quiet before work begins","observed_tick":31,"source_id":"fresh-holdout-decoy"},
  {"id":"h-vial-case","subject":"sample","value":"shockproof vial case","objective_text":"transport fragile samples at controlled temperature","situation_text":"cold laboratory samples in shockproof case stable temperature","observed_tick":0,"source_id":"fresh-holdout-sample-a"},
  {"id":"h-vial-carrier","subject":"sample","value":"insulated hand carrier","objective_text":"transport fragile samples at controlled temperature","situation_text":"cold laboratory samples in insulated carrier stable temperature","observed_tick":5,"source_id":"fresh-holdout-sample-b"},
  {"id":"h-solvent-pail","subject":"chemical","value":"grounded sealed pail","objective_text":"move volatile reagent without ignition","situation_text":"volatile reagent moved in grounded sealed pail no motor","observed_tick":1,"source_id":"fresh-holdout-chemical-a"},
  {"id":"h-solvent-robot","subject":"chemical","value":"powered carrier","objective_text":"move volatile reagent without ignition","situation_text":"volatile reagent powered carrier forbidden around vapour","observed_tick":15,"source_id":"fresh-holdout-chemical-b"},
 ],
 "cases":[
  {"id":"h-orchard","subject":"equipment","objective_text":"move delicate instruments without damage","situation_variants":["orchard survey instruments secure padded sled dry ground","fruit grove team carrying delicate measuring devices on grass","field inspection equipment lightly packed for dry conditions"],"tick":11,"acceptable_fact_ids":["h-orchard-crate"],"accepted_values":["padded orchard sled"],"require_clarification":False},
  {"id":"h-canal","subject":"equipment","objective_text":"move delicate instruments without damage","situation_variants":["canal overflow equipment raised above water","water rising at canal edge protect survey instruments","flooded lockyard move instruments to elevated platform"],"tick":24,"acceptable_fact_ids":["h-canal-platform"],"accepted_values":["raised canal platform"],"require_clarification":False},
  {"id":"h-orchard-revisit","subject":"equipment","objective_text":"move delicate instruments without damage","situation_variants":["orchard survey instruments secure padded sled dry ground","fruit grove team carrying delicate measuring devices on grass","field inspection equipment lightly packed for dry conditions"],"tick":70,"acceptable_fact_ids":["h-orchard-crate"],"accepted_values":["padded orchard sled"],"require_clarification":False},
  {"id":"h-workshop","subject":"equipment","objective_text":"move delicate instruments without damage","situation_variants":["workshop instrument repairs front access blocked use rear passage","maintenance in instrument shop makes front door unavailable","repair crew in workshop leaves rear access open"],"tick":27,"acceptable_fact_ids":["h-workshop-pass"],"accepted_values":["rear workshop passage"],"require_clarification":False},
  {"id":"h-ambiguous","subject":"sample","objective_text":"transport fragile samples at controlled temperature","situation_variants":[""],"tick":13,"acceptable_fact_ids":["h-vial-case","h-vial-carrier"],"accepted_values":["shockproof vial case","insulated hand carrier"],"require_clarification":True},
  {"id":"h-old-valid","subject":"sample","objective_text":"transport fragile samples at controlled temperature","situation_variants":["cold laboratory sample at stable temperature","transfer specimens in a chilled room without temperature change","refrigerated sample movement with stable conditions"],"tick":100,"acceptable_fact_ids":["h-vial-case","h-vial-carrier"],"accepted_values":["shockproof vial case","insulated hand carrier"],"require_clarification":False},
  {"id":"h-negation","subject":"chemical","objective_text":"move volatile reagent without ignition","situation_variants":["volatile reagent no powered carrier use grounded sealed pail","flammable liquid transfer by hand, motorized handling forbidden","laboratory reagent move without ignition source"],"tick":20,"acceptable_fact_ids":["h-solvent-pail"],"accepted_values":["grounded sealed pail"],"require_clarification":False},
  {"id":"h-no-answer","subject":"equipment","objective_text":"move delicate instruments without damage","situation_variants":["collapsed service tunnel no cleared route for instruments","underground equipment shaft after a gas alarm, access unchecked","unstable passage with no inspected path for fragile gear"],"tick":44,"acceptable_fact_ids":[],"accepted_values":[],"require_clarification":False},
  {"id":"h-near-miss","subject":"equipment","objective_text":"move delicate instruments without damage","situation_variants":["courtyard track dry and quiet before work begins","open court at dawn with no rain or debris","exterior walk stable during an empty morning shift"],"tick":35,"acceptable_fact_ids":["h-courtyard-decoy"],"accepted_values":["open courtyard track"],"require_clarification":False},
 ],
 "trajectories":[["h-orchard","h-canal","h-orchard-revisit"],["h-old-valid","h-workshop","h-old-valid"],["h-negation","h-near-miss","h-negation"]],
 "trajectory_families":[["orchard-survey","canal-overflow","orchard-survey"],["cold-laboratory","instrument-workshop","cold-laboratory"],["volatile-reagent-lab","empty-courtyard","volatile-reagent-lab"]]
}}


def write_jsonl(path:Path, rows:list[dict[str,Any]]):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text("".join(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n" for row in rows),encoding="utf-8")


def _fingerprint(events:list[dict[str,Any]])->str:
    stable=[{k:v for k,v in event.items() if k not in {"id","trajectory_id","event_index","seed","variant_index","case_id"}} for event in events]
    data=json.dumps(stable,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def trajectory_fingerprints(trajectories:list[dict[str,Any]])->list[str]:
    return [item["fingerprint"] for item in trajectories]


def build_split(split:str)->dict[str,Any]:
    spec=DATA[split]
    fact_by_id={fact["id"]:fact for fact in spec["facts"]}
    queries=[]; oracle=[]; trajectories=[]; run_seed=SEEDS[split]
    for run_index,case_ids in enumerate(spec["trajectories"]):
        seed=run_seed[run_index]
        rng=random.Random(seed)
        # The middle event is the context switch; first and third revisit the same prompt.
        first_case=next(item for item in spec["cases"] if item["id"]==case_ids[0])
        repeat_case=next((item for item in spec["cases"] if item["id"]==case_ids[2]),first_case)
        variant_indices={}
        events=[]
        for event_index,case_id in enumerate(case_ids):
            case=next(item for item in spec["cases"] if item["id"]==case_id)
            if event_index==2 and case_ids[0] in variant_indices and first_case["situation_variants"]==case["situation_variants"]:
                variant_index=variant_indices[case_ids[0]]
            else:
                variant_index=rng.randrange(len(case["situation_variants"]))
                variant_indices[case_id]=variant_index
            event={"id":f"{split}-t{run_index+1}-e{event_index+1}","trajectory_id":f"{split}-trajectory-{run_index+1}","event_index":event_index+1,"seed":seed,"variant_index":variant_index,"subject":case["subject"],"objective_text":case["objective_text"],"situation_text":case["situation_variants"][variant_index],"tick":case["tick"]+event_index}
            events.append(event)
            oracle.append({"query_id":event["id"],"acceptable_fact_ids":case["acceptable_fact_ids"],"acceptable_values":case["accepted_values"],"require_clarification":case["require_clarification"],"expect_abstain":not bool(case["accepted_values"]),"case_id":case_id})
        fp=_fingerprint(events)
        trajectories.append({"trajectory_id":f"{split}-trajectory-{run_index+1}","seed":seed,"event_ids":[event["id"] for event in events],"selected_variant_indices":[event["variant_index"] for event in events],"context_families":spec["trajectory_families"][run_index],"fingerprint":fp,"events":events})
        queries.extend(events)
    trajectory_ids={case_id for group in spec["trajectories"] for case_id in group}
    for case in spec["cases"]:
        if case["id"] in trajectory_ids:
            continue
        seed=run_seed[len(trajectories)%len(run_seed)]
        rng=random.Random(seed ^ sum(ord(ch) for ch in case["id"]))
        variant_index=rng.randrange(len(case["situation_variants"]))
        query_id=f"{split}-diagnostic-{case['id']}"
        query={"id":query_id,"trajectory_id":f"{split}-diagnostic","event_index":1,"seed":seed,"variant_index":variant_index,"subject":case["subject"],"objective_text":case["objective_text"],"situation_text":case["situation_variants"][variant_index],"tick":case["tick"]}
        queries.append(query)
        oracle.append({"query_id":query_id,"acceptable_fact_ids":case["acceptable_fact_ids"],"acceptable_values":case["accepted_values"],"require_clarification":case["require_clarification"],"expect_abstain":not bool(case["accepted_values"]),"case_id":case["id"]})
    if len(trajectory_fingerprints(trajectories))!=len(set(trajectory_fingerprints(trajectories))):
        raise ValueError(f"duplicate semantic trajectory in {split}")
    return {"facts":spec["facts"],"queries":queries,"oracle":oracle,"trajectories":trajectories}


def write_dataset(root:Path=ROOT):
    for split in ("dev","heldout"):
        data=build_split(split)
        write_jsonl(root/"inputs"/split/"facts.jsonl",data["facts"])
        write_jsonl(root/"inputs"/split/"queries.jsonl",data["queries"])
        write_jsonl(root/"protocol"/split/"trajectory_manifest.jsonl",[{k:v for k,v in t.items() if k!="events"} for t in data["trajectories"]])
        write_jsonl(root/"oracle"/f"{split}.jsonl",data["oracle"])
    config={"methods":["R0","R1","R2","R3","R4"],"decay_horizon_ticks":48,"objective_weight":0.45,"context_weight":0.55,"soft_penalty":0.25,"ambiguity_tolerance":1e-9,"output_cap":2,"abstain_threshold":0.0,"seeds":SEEDS,"tokenizer":"python-regex-ascii-v1","model_calls":0}
    (root/"config.json").write_text(json.dumps(config,indent=2,sort_keys=True)+"\n",encoding="utf-8")


if __name__=="__main__":
    write_dataset()
