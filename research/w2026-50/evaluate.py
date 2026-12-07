from __future__ import annotations
import argparse
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate predictions against evaluator-only synthetic answers")
    parser.add_argument("--split", choices=("dev", "heldout"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    oracle = {item["query_id"]: item for item in read_jsonl(ROOT / "oracle" / f"{args.split}.jsonl")}
    files = sorted((ROOT / "results" / args.split).glob("*.json"))
    if len(files) != 6:
        raise SystemExit(f"expected 6 run files for {args.split}, found {len(files)}")
    summaries = defaultdict(lambda: {"n":0,"correct":0,"abstained":0,"elapsed_ns":0,"candidate_records_scanned":0,"objective_token_checks":0,"situation_token_checks":0,"decay_multiplications":0,"suppression_comparisons":0,"sort_items":0})
    cases, runs, composition = [], [], []
    e2_reversible = []
    for path in files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        run = payload["run"]
        runs.append({k:run[k] for k in ("split","seed","sequence","python","code_config_sha256","facts_sha256_before","facts_sha256_after","same_raw_store_before_after")})
        if not run["same_raw_store_before_after"]:
            raise SystemExit(f"raw store changed in {path}")
        by_policy_run = defaultdict(dict)
        for record in payload["records"]:
            qid = record["query_id"]
            prediction = record["prediction"]
            expected = oracle[qid]["expected_value"]
            if record["kind"] == "compose":
                composition.append({"run":path.stem,"query_id":qid,"status":prediction["status"],"value":prediction["value"],"expected":expected,"correct":prediction["value"] == expected,"source_ids":prediction["source_ids"],"operation_counts":prediction["operation_counts"]})
                continue
            policy = record["policy"]
            stats = summaries[policy]
            stats["n"] += 1
            stats["correct"] += prediction["value"] == expected
            stats["abstained"] += prediction["value"] is None
            stats["elapsed_ns"] += record["elapsed_ns"]
            for key, value in prediction["operation_counts"].items():
                stats[key] += value
            case = {"query_id":qid,"run":path.stem,"policy":policy,"scene":record["scene"],"phase":record["phase"],"predicted":prediction["value"],"expected":expected,"correct":prediction["value"] == expected,"status":prediction["status"],"suppressed_ids":prediction["suppressed_ids"],"elapsed_ns":record["elapsed_ns"],"operation_counts":prediction["operation_counts"]}
            cases.append(case)
            if record["phase"] == "task":
                by_policy_run[policy][record["scene"], record["query_id"].rsplit("-step",1)[-1]] = prediction["value"]
        e2 = by_policy_run["E2"]
        first_scene = "A" if run["sequence"] == "ABA" else "B"
        first = e2.get((first_scene,"1"))
        third = e2.get((first_scene,"3"))
        e2_reversible.append({"run":path.stem,"scene_revisited":first_scene,"first_result":first,"revisit_result":third,"same_result":first == third,"both_expected":first is not None and first == third})
    policy_summary = {}
    for policy, stats in summaries.items():
        policy_summary[policy] = {**stats,"accuracy":stats["correct"] / stats["n"] if stats["n"] else 0.0,"mean_elapsed_ns":stats["elapsed_ns"] / stats["n"] if stats["n"] else 0.0}
    task_free = [case for case in cases if case["phase"] == "after_task_free_interval"]
    result = {
        "split":args.split,
        "scope":"synthetic retrieval mechanism only; not a Praxis Loop or model execution",
        "run_count":len(runs),
        "policy_summary":policy_summary,
        "task_free_probe_summary":{policy:{"n":sum(c["policy"]==policy for c in task_free),"correct":sum(c["policy"]==policy and c["correct"] for c in task_free),"abstained":sum(c["policy"]==policy and c["status"]=="abstained" for c in task_free)} for policy in ("E0","E1","E2")},
        "e2_reversibility":e2_reversible,
        "composition":composition,
        "unique_code_config_hashes":sorted({run["code_config_sha256"] for run in runs}),
        "raw_store_unchanged_all_runs":all(run["same_raw_store_before_after"] for run in runs),
        "run_ids":[path.stem for path in files],
        "run_integrity":"all raw fact stores unchanged before/after",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"output":str(args.output),"split":args.split,"runs":len(runs),"policy_summary":policy_summary,"task_free_probe_summary":result["task_free_probe_summary"],"composition_correct_runs":sum(item["correct"] for item in composition),"composition_runs":len(composition),"e2_reversible_runs":sum(item["same_result"] for item in e2_reversible)}, sort_keys=True))


if __name__ == "__main__":
    main()
