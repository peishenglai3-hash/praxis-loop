from __future__ import annotations
import re
from typing import Any

TOKEN_RE = re.compile(r"[a-z0-9]+")
METHODS = ("R0", "R1", "R2", "R3", "R4")


def token_set(text: str) -> set[str]:
    return set(TOKEN_RE.findall((text or "").lower()))


def normalized_overlap(left: str, right: str) -> tuple[float, int]:
    a, b = token_set(left), token_set(right)
    if not a and not b:
        return 0.0, 0
    return len(a & b) / len(a | b), len(a)


def _pool(facts: list[dict[str, Any]], query: dict[str, Any]):
    return [(index, fact) for index, fact in enumerate(facts) if fact["subject"] == query["subject"]]


def _features(facts, query, include_context=True):
    pool = _pool(facts, query)
    rows = []
    obj_checks = ctx_checks = 0
    for index, fact in pool:
        objective, checks = normalized_overlap(query["objective_text"], fact["objective_text"])
        obj_checks += checks
        if include_context:
            context, checks = normalized_overlap(query["situation_text"], fact["situation_text"])
            ctx_checks += checks
        else:
            context = 0.0
        rows.append({"fact":fact,"index":index,"objective":objective,"context":context,"age":max(0,int(query.get("tick",0))-int(fact["observed_tick"]))})
    return rows, obj_checks, ctx_checks


def _rank(rows, method, config):
    if not rows:
        return [], []
    best_context = max(row["context"] for row in rows)
    suppressed = []
    scored = []
    for row in rows:
        objective, context = row["objective"], row["context"]
        if method == "R0":
            score = objective
        elif method == "R1":
            score = objective * max(0.0, 1.0 - row["age"] / config["decay_horizon_ticks"])
        elif method == "R2":
            score = config["objective_weight"] * objective + config["context_weight"] * context
        elif method == "R3":
            if best_context > 0 and context < best_context:
                suppressed.append(row["fact"]["id"])
                continue
            score = objective
        elif method == "R4":
            combined = config["objective_weight"] * objective + config["context_weight"] * context
            score = combined - config["soft_penalty"] * max(0.0, best_context - context)
        else:
            raise ValueError(f"unknown method: {method}")
        scored.append({**row,"score":score})
    scored.sort(key=lambda row:(-row["score"],row["index"]))
    return scored, suppressed


def predict(facts: list[dict[str, Any]], query: dict[str, Any], method: str, config: dict[str, Any]) -> dict[str, Any]:
    if method not in METHODS:
        raise ValueError(f"unknown method: {method}")
    use_context = method in ("R2","R3","R4")
    rows, objective_checks, context_checks = _features(facts,query,include_context=use_context)
    ranked,suppressed = _rank(rows,method,config)
    threshold = config.get("abstain_threshold",0.0)
    positive = [row for row in ranked if row["score"] > threshold]
    if not positive:
        chosen=[]; status="abstain"
    else:
        tolerance=config.get("ambiguity_tolerance",1e-9)
        top=positive[0]
        tied=[row for row in positive if abs(row["score"]-top["score"]) <= tolerance]
        if len(tied)>1:
            chosen=tied[:config.get("output_cap",2)]; status="clarify"
        else:
            chosen=[top]; status="answer"
    return {
        "query_id":query["id"],"method":method,"status":status,
        "candidate_ids":[row["fact"]["id"] for row in chosen],
        "values":[row["fact"]["value"] for row in chosen],
        "source_ids":[row["fact"]["source_id"] for row in chosen],
        "scores":[round(row["score"],8) for row in chosen],
        "suppressed_ids":suppressed,
        "candidate_count":len(rows),
        "operation_counts":{
            "candidate_records_scanned":len(facts),
            "objective_token_checks":objective_checks,
            "situation_token_checks":context_checks if method in ("R2","R3","R4") else 0,
            "decay_multiplications":len(rows) if method=="R1" else 0,
            "suppression_comparisons":len(rows) if method=="R3" else 0,
            "score_operations":len(rows),
            "sort_items":len(ranked),
        }
    }


def r3_ranked_ids(facts: list[dict[str,Any]], query: dict[str,Any]) -> list[str]:
    rows,_,_=_features(facts,query,include_context=True)
    ranked,_=_rank(rows,"R3",{"decay_horizon_ticks":48,"objective_weight":0.45,"context_weight":0.55,"soft_penalty":0.25})
    return [row["fact"]["id"] for row in ranked]


def context_first_ranked_ids(facts: list[dict[str,Any]], query: dict[str,Any]) -> list[str]:
    # Compare ordering only after applying the same maximum-context eligibility rule.
    rows,_,_=_features(facts,query,include_context=True)
    if rows:
        best_context=max(row["context"] for row in rows)
        if best_context>0:
            rows=[row for row in rows if row["context"]==best_context]
    rows.sort(key=lambda row:(-row["context"],-row["objective"],row["index"]))
    return [row["fact"]["id"] for row in rows]
