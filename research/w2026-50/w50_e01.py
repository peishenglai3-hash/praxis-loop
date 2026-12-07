"""Minimal synthetic retrieval/composition probe for Praxis W50 E01.

The runtime reads only facts and query prompts. Expected answers live in a
separate evaluator-only file and are never imported here.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any, Iterable

TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class Fact:
    id: str
    subject: str
    value: str
    objective_text: str
    situation_text: str
    created_tick: int
    source_id: str

    @classmethod
    def from_dict(cls, item: dict[str, Any]) -> "Fact":
        return cls(**item)


@dataclass(frozen=True)
class Query:
    id: str
    subject: str
    objective_text: str
    situation_text: str
    tick: int

    @classmethod
    def from_dict(cls, item: dict[str, Any]) -> "Query":
        return cls(**item)


def tokens(text: str) -> set[str]:
    return set(TOKEN_RE.findall(text.lower()))


def overlap(left: str, right: str) -> tuple[int, int]:
    """Return exact token intersection count and membership-check count."""
    a, b = tokens(left), tokens(right)
    return len(a & b), len(a)


def retrieve(
    facts: list[Fact],
    query: Query,
    policy: str,
    *,
    decay_horizon: int = 48,
) -> dict[str, Any]:
    if policy not in {"E0", "E1", "E2"}:
        raise ValueError(f"unknown policy: {policy}")
    if decay_horizon <= 0:
        raise ValueError("decay_horizon must be positive")

    scored: list[dict[str, Any]] = []
    objective_checks = 0
    situation_checks = 0
    decay_ops = 0
    for insertion_index, fact in enumerate(facts):
        if fact.subject != query.subject:
            continue
        objective_hits, checks = overlap(query.objective_text, fact.objective_text)
        objective_checks += checks
        if policy == "E2":
            situation_hits, checks = overlap(query.situation_text, fact.situation_text)
            situation_checks += checks
        else:
            situation_hits = 0
        objective_score = float(objective_hits)
        age = max(0, query.tick - fact.created_tick)
        if policy == "E1":
            objective_score *= max(0.0, 1.0 - (age / decay_horizon))
            decay_ops += 1
        scored.append({
            "fact_id": fact.id,
            "source_id": fact.source_id,
            "value": fact.value,
            "insertion_index": insertion_index,
            "objective_score": objective_score,
            "situation_hits": situation_hits,
            "age_ticks": age,
            "suppressed": False,
        })

    suppressed_ids: list[str] = []
    if policy == "E2" and scored and tokens(query.situation_text):
        best_context = max(item["situation_hits"] for item in scored)
        if best_context > 0:
            for item in scored:
                if item["situation_hits"] < best_context:
                    item["suppressed"] = True
                    suppressed_ids.append(item["fact_id"])

    available = [item for item in scored if not item["suppressed"]]
    available = [item for item in available if item["objective_score"] > 0]
    available.sort(key=lambda item: (-item["objective_score"], item["insertion_index"]))
    winner = available[0] if available else None
    return {
        "query_id": query.id,
        "policy": policy,
        "fact_id": winner["fact_id"] if winner else None,
        "source_id": winner["source_id"] if winner else None,
        "value": winner["value"] if winner else None,
        "status": "retrieved" if winner else "abstained",
        "suppressed_ids": suppressed_ids,
        "candidate_count": len(scored),
        "returned_count": 1 if winner else 0,
        "operation_counts": {
            "candidate_records_scanned": len(facts),
            "objective_token_checks": objective_checks,
            "situation_token_checks": situation_checks,
            "decay_multiplications": decay_ops,
            "suppression_comparisons": len(scored) if policy == "E2" else 0,
            "sort_items": len(available),
        },
    }


def compose_two_hop(facts: Iterable[Fact], start: str, goal: str) -> dict[str, Any]:
    """Return a transparent two-edge inference; no target answer is consulted."""
    facts = list(facts)
    checked = 0
    for first in facts:
        if first.subject != start:
            continue
        for second in facts:
            checked += 1
            if second.subject == first.value and second.value == goal:
                return {
                    "status": "inferred",
                    "value": first.value,
                    "source_ids": [first.source_id, second.source_id],
                    "fact_ids": [first.id, second.id],
                    "operation_counts": {"edge_pairs_checked": checked},
                }
    return {
        "status": "no_chain",
        "value": None,
        "source_ids": [],
        "fact_ids": [],
        "operation_counts": {"edge_pairs_checked": checked},
    }


def read_jsonl(path: str) -> list[dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]
