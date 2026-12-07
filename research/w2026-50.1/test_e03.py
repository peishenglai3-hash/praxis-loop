import unittest
from pathlib import Path

from e03 import advance_idle_clock,analyze_relation_conflicts,check_candidate,generate_relation_chains,relation_chains,run_window

ROOT=Path(__file__).parent

class BoundedSchedulerTests(unittest.TestCase):
    def setUp(self):
        self.edges=[
            {"source":"a","target":"b","source_id":"edge-ab","normal_support":0.2},
            {"source":"b","target":"c","source_id":"edge-bc","normal_support":0.8},
        ]

    def test_two_hop_candidate_is_provenanced_but_remains_unverified(self):
        candidates=relation_chains(self.edges)
        self.assertEqual(len(candidates),1)
        check=check_candidate(candidates[0],{"edge-ab","edge-bc"})
        self.assertEqual(check["status"],"unverified_relation_candidate")
        self.assertEqual(candidates[0]["source_ids"],["edge-ab","edge-bc"])

    def test_generation_work_is_bounded_and_reports_truncation(self):
        candidates,work=generate_relation_chains(self.edges,max_pair_visits=1)
        self.assertEqual(work["edge_pair_visits"],1)
        self.assertEqual(work["generation_truncated"],1)
        self.assertEqual(work["edge_index_records"],len(self.edges))
        self.assertEqual(work["generation_ops"],len(self.edges)+1)
        candidates,work=generate_relation_chains(self.edges,max_pair_visits=4,max_operations=1)
        self.assertEqual(candidates,[])
        self.assertEqual(work["generation_ops"],1)
        self.assertEqual(work["index_build_truncated"],1)

    def test_window_cap_and_total_cap_are_enforced(self):
        pool=relation_chains(self.edges)
        task={"trigger_by_strategy":{"T1":"idle"},"trigger_sources":{"T1":[]}}
        run=run_window("T1","idle-window",pool,{"edge-ab","edge-bc"},task,max_checks=20,remaining_total=1)
        self.assertEqual(run["checks_executed"],1)
        self.assertLessEqual(run["checks_executed"],2)

    def test_conflict_trigger_requires_same_time_opposing_sources(self):
        def ledger(event_id,status,tick,source):
            return {"accepted":True,"event_id":event_id,"source_id":source,"event":{"event_id":event_id,"source_id":source,"observed_at":tick,"context":"room","updates":[{"relation_id":"r1","status":status}],"resolves_conflict_ids":[]},"changes":[{"relation_id":"r1","old":{"source_ids":["base"]}}]}
        sequential=[ledger("close","suppressed",1,"a"),ledger("reopen","active",2,"b")]
        conflicts,stats=analyze_relation_conflicts(sequential)
        self.assertEqual(conflicts,[])
        self.assertEqual(stats["same_time_conflicting_pairs"],0)
        simultaneous=[ledger("close","suppressed",1,"a"),ledger("open","active",1,"b")]
        conflicts,stats=analyze_relation_conflicts(simultaneous)
        self.assertEqual(len(conflicts),1)
        self.assertEqual(stats["candidate_conflicts"],1)
        resolved=simultaneous+[dict(ledger("adjudicate","active",2,"c"),event={**ledger("adjudicate","active",2,"c")["event"],"resolves_conflict_ids":["close","open"]})]
        self.assertEqual(analyze_relation_conflicts(resolved)[0],[])

    def test_conflict_operation_budget_covers_row_claim_pair_and_resolution_scans(self):
        def ledger(event_id,status,tick,source):
            return {"accepted":True,"episode_id":"ep","event_id":event_id,"source_id":source,"event":{"event_id":event_id,"source_id":source,"observed_at":tick,"context":"room","updates":[{"relation_id":"r1","status":status}],"resolves_conflict_ids":[]},"changes":[{"relation_id":"r1","old":{"source_ids":["base"]}}]}
        rows=[ledger("close","suppressed",1,"a"),ledger("open","active",1,"b")]
        candidates,stats=analyze_relation_conflicts(rows,max_claims=8,max_pair_comparisons=8,max_operations=5,max_ledger_rows=8,max_resolution_checks=8)
        self.assertLessEqual(stats["generation_ops"],5)
        self.assertEqual(stats["generation_ops"],stats["ledger_rows_scanned"]+stats["relation_change_records_scanned"]+stats["accepted_relation_claims_examined"]+stats["resolution_ids_scanned"]+stats["conflict_pair_comparisons"]+stats["resolution_event_checks"])
        self.assertEqual(candidates,[])

    def test_idle_clock_advances_each_virtual_tick_before_triggering(self):
        result=advance_idle_clock(12,91,100)
        self.assertTrue(result["opened"])
        self.assertEqual(result["clock_steps"],91)
        self.assertEqual(result["trigger_checks"],91)
        self.assertEqual(result["logical_now_tick"],103)

    def test_runner_has_no_oracle_dependency(self):
        source=(ROOT/"run_e03.py").read_text(encoding="utf-8")
        self.assertNotIn("oracle/",source)
        self.assertNotIn("apply_rule_feedback",source)
        self.assertIn('"status":"NO_ACTION"',source)


if __name__=="__main__": unittest.main()
