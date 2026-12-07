from __future__ import annotations
import argparse
import hashlib
import json
import platform
import time
from pathlib import Path
from w50_e01 import Fact, Query, compose_two_hop, read_jsonl, retrieve

ROOT = Path(__file__).parent


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def code_digest() -> str:
    digest = hashlib.sha256()
    for name in ("w50_e01.py", "run_probe.py", "build_dataset.py", "experiment.json"):
        path = ROOT / name
        digest.update(name.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one isolated W50 synthetic E01 session")
    parser.add_argument("--split", choices=("dev", "heldout"), required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--sequence", choices=("ABA", "BAB"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    input_dir = ROOT / "inputs" / args.split
    facts_path = input_dir / "facts.jsonl"
    queries_path = input_dir / "queries.jsonl"
    facts_raw = read_jsonl(str(facts_path))
    facts = [Fact.from_dict(item) for item in facts_raw]
    queries = read_jsonl(str(queries_path))
    config = json.loads((ROOT / "experiment.json").read_text(encoding="utf-8"))
    run_id = f"{args.split}-seed{args.seed}-{args.sequence}"
    direct_queries = [q for q in queries if q.get("run_id") == run_id]
    composition_queries = [q for q in queries if q.get("kind") == "compose"]
    if len(direct_queries) != 4 or len(composition_queries) != 1:
        raise SystemExit(f"unexpected input count for {run_id}: {len(direct_queries)} direct, {len(composition_queries)} composition")

    store_before = sha256(facts_path)
    queries_hash = sha256(queries_path)
    code_hash = code_digest()
    freeze_path = ROOT / "freeze.json"
    if args.split == "heldout" and freeze_path.exists():
        frozen = json.loads(freeze_path.read_text(encoding="utf-8"))
        actual_inputs = {split: {name: sha256(ROOT / "inputs" / split / name) for name in ("facts.jsonl", "queries.jsonl")} for split in ("dev", "heldout")}
        if frozen["runtime_code_config_sha256"] != code_hash or frozen["inputs"] != actual_inputs:
            raise SystemExit("frozen code/config/input hash mismatch; held-out run refused")
    records = []
    for raw_query in direct_queries:
        query = Query.from_dict({key: raw_query[key] for key in ("id", "subject", "objective_text", "situation_text", "tick")})
        for policy in ("E0", "E1", "E2"):
            started = time.perf_counter_ns()
            result = retrieve(facts, query, policy, decay_horizon=config["decay_horizon_ticks"])
            elapsed = time.perf_counter_ns() - started
            records.append({"query_id":query.id,"kind":"direct","policy":policy,"phase":raw_query["phase"],"seed":args.seed,"sequence":args.sequence,"scene":raw_query["scene"],"tick":query.tick,"idle_gap_ticks":raw_query.get("idle_gap_ticks",0),"queries_during_gap":raw_query.get("queries_during_gap",0),"writes_during_gap":raw_query.get("writes_during_gap",0),"prediction":result,"elapsed_ns":elapsed})
    comp_query = composition_queries[0]
    started = time.perf_counter_ns()
    comp = compose_two_hop(facts, comp_query["start"], comp_query["goal"])
    elapsed = time.perf_counter_ns() - started
    records.append({"query_id":comp_query["id"],"kind":"compose","policy":"E3_TWO_HOP","prediction":comp,"elapsed_ns":elapsed})
    store_after = sha256(facts_path)
    payload = {
        "run": {"split":args.split,"seed":args.seed,"sequence":args.sequence,"python":platform.python_version(),"code_config_sha256":code_hash,"facts_sha256_before":store_before,"facts_sha256_after":store_after,"queries_sha256":queries_hash,"same_raw_store_before_after":store_before == store_after,"fact_count":len(facts),"direct_query_count":len(direct_queries),"task_free_gap_claim":"simulated clock advance only; no runtime call or write"},
        "records":records,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
    print(json.dumps({"output":str(args.output),"split":args.split,"seed":args.seed,"sequence":args.sequence,"records":len(records),"code_config_sha256":code_hash,"facts_sha256":store_before,"queries_sha256":queries_hash,"raw_store_unchanged":store_before == store_after}, sort_keys=True))


if __name__ == "__main__":
    main()
