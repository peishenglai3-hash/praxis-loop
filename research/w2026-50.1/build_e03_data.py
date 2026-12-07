from __future__ import annotations
import json
from pathlib import Path

ROOT=Path(__file__).parent
GRAPH={
 "schema":"PX-W50.1-E03-GRAPH-v1",
 "max_checks_per_window":2,
 "max_total_checks":8,
 "max_edges_per_window":16,
 "max_edge_pair_visits_per_generation_window":24,
 "max_ledger_claims_per_conflict_window":16,
 "max_ledger_rows_per_conflict_window":16,
 "max_conflict_pair_comparisons_per_window":8,
 "max_resolution_checks_per_window":16,
 "max_generation_ops_per_window":48,
 "max_total_generation_ops":256,
 "idle_gap_ticks":91,
 "max_idle_clock_steps":100,
 "idle_clock_basis":"latest E02 feedback available_at; no external feedback arrives during the virtual idle window",
 "execution_mode":"synchronous_simulated_windows",
 "task":{"task_id":"external-transfer-question","from":"orchard","to":"lab","text":"does the orchard connect to the instrument lab?","trigger":"external task arrived"},
 "edges":[
  {"edge_id":"edge-orchard-canal","source":"orchard","target":"canal","predicate":"leads_to","normal_support":0.80,"source_id":"map-orchard-1"},
  {"edge_id":"edge-canal-lab","source":"canal","target":"lab","predicate":"leads_to","normal_support":0.80,"source_id":"map-canal-2"},
  {"edge_id":"edge-lab-depot","source":"lab","target":"depot","predicate":"leads_to","normal_support":0.62,"source_id":"map-lab-3"},
  {"edge_id":"edge-gallery-canal","source":"gallery","target":"canal","predicate":"leads_to","normal_support":0.20,"source_id":"map-gallery-4"},
  {"edge_id":"edge-dock-canal","source":"dock","target":"canal","predicate":"leads_to","normal_support":0.52,"source_id":"map-dock-5"},
  {"edge_id":"edge-yard-gallery","source":"yard","target":"gallery","predicate":"leads_to","normal_support":0.36,"source_id":"map-yard-6"},
  {"edge_id":"edge-canal-storage","source":"canal","target":"storage","predicate":"leads_to","normal_support":0.40,"source_id":"map-storage-7"},
  {"edge_id":"edge-gallery-lab-known","source":"gallery","target":"lab","predicate":"leads_to","normal_support":0.40,"source_id":"map-gallery-lab-8"}
 ],
 "initial_rules":{"C":{"novelty_weight":0.65,"version":0}}
}

def main():
    path=ROOT/"inputs"/"e03"/"graph.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(GRAPH,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"input":str(path),"edges":len(GRAPH["edges"]),"max_checks_per_window":GRAPH["max_checks_per_window"],"max_total_checks":GRAPH["max_total_checks"]},sort_keys=True))

if __name__=="__main__": main()
