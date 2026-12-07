from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).parent
SEEDS = [11, 29, 47]
SEQUENCES = {"ABA": ["A", "B", "A"], "BAB": ["B", "A", "B"]}

DATA = {
    "dev": {
        "facts": [
            {"id":"d-route-a","subject":"route","value":"north shaded lane","objective_text":"carry fragile cargo safely through a route","situation_text":"greenhouse at noon seedling trays hot glass glare shade north lane","created_tick":0,"source_id":"synthetic-dev-a"},
            {"id":"d-route-b","subject":"route","value":"east service aisle","objective_text":"carry fragile cargo safely through a route","situation_text":"loading dock at night urgent cargo crate wet floor shipping aisle","created_tick":2,"source_id":"synthetic-dev-b"},
            {"id":"d-calibration","subject":"calibration","value":"card seven","objective_text":"verify a stable calibration reference","situation_text":"universal instrument calibration reference stability card seven","created_tick":0,"source_id":"synthetic-dev-control"},
            {"id":"d-edge-1","subject":"heat_alert","value":"shade_lane","objective_text":"","situation_text":"","created_tick":0,"source_id":"synthetic-dev-edge-1"},
            {"id":"d-edge-2","subject":"shade_lane","value":"lower_exposure","objective_text":"","situation_text":"","created_tick":0,"source_id":"synthetic-dev-edge-2"},
        ],
        "phrases": {
            "A": [
                "glasshouse at midday move seedling trays during heat glare",
                "hot noon transfer of young plants through greenhouse glass",
                "midday horticulture seed transport under strong sun",
            ],
            "B": [
                "after dark unload cargo at loading dock over wet floor",
                "night shift moving urgent crate through shipping dock",
                "dark loading bay handoff carrying freight across slick ground",
            ],
            "stable": [
                "check the stable calibration reference card for the instrument",
            ],
        },
        "stable_situation": "instrument reference check stable calibration card",
        "composition": {"id":"dev-composition","start":"heat_alert","goal":"lower_exposure","expected":"shade_lane"},
        "answers": {"d-route-a":"north shaded lane","d-route-b":"east service aisle","d-calibration":"card seven"},
    },
    "heldout": {
        "facts": [
            {"id":"h-mode-a","subject":"transport_mode","value":"sealed archive cart","objective_text":"move delicate records while reducing handling risk","situation_text":"archive vault brittle folios dust controlled room sealed cart","created_tick":0,"source_id":"synthetic-heldout-a"},
            {"id":"h-mode-b","subject":"transport_mode","value":"raised atrium walkway","objective_text":"move delicate records while reducing handling risk","situation_text":"river atrium high water flooding map boxes elevated walkway","created_tick":2,"source_id":"synthetic-heldout-b"},
            {"id":"h-calibration","subject":"calibration","value":"brass reference plate","objective_text":"verify a stable calibration reference","situation_text":"optical comparator reference stability brass plate","created_tick":0,"source_id":"synthetic-heldout-control"},
            {"id":"h-edge-1","subject":"flood_signal","value":"raised_gate","objective_text":"","situation_text":"","created_tick":0,"source_id":"synthetic-heldout-edge-1"},
            {"id":"h-edge-2","subject":"raised_gate","value":"avoid_water_damage","objective_text":"","situation_text":"","created_tick":0,"source_id":"synthetic-heldout-edge-2"},
        ],
        "phrases": {
            "A": [
                "quiet archive vault transport fragile folios away from dust",
                "preserve brittle manuscripts during archival relocation",
                "document vault handling old papers in controlled dry room",
            ],
            "B": [
                "river atrium during rising water move crates onto elevated walkway",
                "flood risk in indoor court protects stored map boxes",
                "high water glass court safeguard cargo above waterline",
            ],
            "stable": [
                "inspect the stable optical reference plate for the comparator",
            ],
        },
        "stable_situation": "optical comparator reference check stable brass plate",
        "composition": {"id":"heldout-composition","start":"flood_signal","goal":"avoid_water_damage","expected":"raised_gate"},
        "answers": {"h-mode-a":"sealed archive cart","h-mode-b":"raised atrium walkway","h-calibration":"brass reference plate"},
    },
}


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def main() -> None:
    for split, spec in DATA.items():
        out = ROOT / "inputs" / split
        facts = spec["facts"]
        write_jsonl(out / "facts.jsonl", facts)
        queries, oracle = [], []
        for seed in SEEDS:
            for seq_name, sequence in SEQUENCES.items():
                run_id = f"{split}-seed{seed}-{seq_name}"
                tick = 5
                for step, scene in enumerate(sequence, start=1):
                    context = spec["phrases"][scene][(seed + step - 1) % 3]
                    qid = f"{run_id}-step{step}"
                    subject = "route" if split == "dev" else "transport_mode"
                    queries.append({"id":qid,"run_id":run_id,"kind":"direct","phase":"task","seed":seed,"sequence":seq_name,"step":step,"scene":scene,"subject":subject,"objective_text":"carry fragile cargo safely through a route" if split == "dev" else "move delicate records while reducing handling risk","situation_text":context,"tick":tick})
                    answer_fact = "d-route-a" if split == "dev" and scene == "A" else "d-route-b" if split == "dev" else "h-mode-a" if scene == "A" else "h-mode-b"
                    oracle.append({"query_id":qid,"expected_value":spec["answers"][answer_fact],"kind":"direct"})
                    tick += 2
                stable_id = f"{run_id}-taskfree-probe"
                stable_phrase = spec["phrases"]["stable"][0]
                queries.append({"id":stable_id,"run_id":run_id,"kind":"direct","phase":"after_task_free_interval","seed":seed,"sequence":seq_name,"step":4,"scene":"stable-control","subject":"calibration","objective_text":"verify a stable calibration reference","situation_text":stable_phrase + " " + spec["stable_situation"],"tick":100,"idle_gap_ticks":91,"queries_during_gap":0,"writes_during_gap":0})
                oracle.append({"query_id":stable_id,"expected_value":spec["answers"]["d-calibration" if split == "dev" else "h-calibration"],"kind":"direct"})
        comp = spec["composition"]
        queries.append({"id":comp["id"],"run_id":"composition","kind":"compose","start":comp["start"],"goal":comp["goal"]})
        oracle.append({"query_id":comp["id"],"expected_value":comp["expected"],"kind":"compose"})
        write_jsonl(out / "queries.jsonl", queries)
        write_jsonl(ROOT / "oracle" / f"{split}.jsonl", oracle)
    config = {"seeds":SEEDS,"sequences":{k:"".join(v) for k,v in SEQUENCES.items()},"decay_horizon_ticks":48,"task_free_gap_ticks":91,"policy_names":["E0","E1","E2"],"runs_per_split":6,"expected_answer_visibility":"evaluator_only"}
    (ROOT / "experiment.json").write_text(json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
