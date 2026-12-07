import unittest
from w50_e01 import Fact, Query, retrieve, compose_two_hop


class ProbeContractTests(unittest.TestCase):
    def setUp(self):
        self.facts = [
            Fact("a", "route", "north lane", "carry fragile cargo safely", "greenhouse noon seedling heat", 0, "src-a"),
            Fact("b", "route", "east aisle", "carry fragile cargo safely", "loading dock night cargo wet floor", 2, "src-b"),
        ]

    def test_e2_suppression_is_per_query_and_reversible(self):
        a = Query("qa", "route", "carry fragile cargo safely", "greenhouse noon seedling", 5)
        b = Query("qb", "route", "carry fragile cargo safely", "loading dock night cargo", 6)
        first = retrieve(self.facts, a, "E2")
        retrieve(self.facts, b, "E2")
        again = retrieve(self.facts, a, "E2")
        self.assertEqual(first["fact_id"], "a")
        self.assertEqual(again["fact_id"], first["fact_id"])
        self.assertEqual(first["suppressed_ids"], ["b"])

    def test_e1_long_idle_fades_access_without_mutating_facts(self):
        q = Query("q", "route", "carry fragile cargo safely", "greenhouse noon seedling", 100)
        before = [(f.id, f.created_tick, f.value) for f in self.facts]
        result = retrieve(self.facts, q, "E1", decay_horizon=48)
        after = [(f.id, f.created_tick, f.value) for f in self.facts]
        self.assertIsNone(result["fact_id"])
        self.assertEqual(before, after)

    def test_e0_uses_fixed_insertion_tie_break(self):
        tied = [
            Fact("first", "route", "alpha", "same objective", "greenhouse common", 0, "src-1"),
            Fact("second", "route", "beta", "same objective", "greenhouse common", 0, "src-2"),
        ]
        result = retrieve(tied, Query("q", "route", "same objective", "greenhouse", 1), "E0")
        self.assertEqual(result["fact_id"], "first")

    def test_two_hop_result_is_marked_inferred_with_provenance(self):
        facts = [
            Fact("edge-1", "heat_alert", "shade_lane", "", "", 0, "src-1"),
            Fact("edge-2", "shade_lane", "lower_exposure", "", "", 0, "src-2"),
        ]
        result = compose_two_hop(facts, "heat_alert", "lower_exposure")
        self.assertEqual(result["status"], "inferred")
        self.assertEqual(result["value"], "shade_lane")
        self.assertEqual(result["source_ids"], ["src-1", "src-2"])


if __name__ == "__main__":
    unittest.main()
