import unittest
from pathlib import Path

from e02 import apply_feedback,initial_state,replay_ledger,select_output,state_hash

ROOT=Path(__file__).parent


class RelationLedgerTests(unittest.TestCase):
    def setUp(self):
        self.facts=[
            {"relation_id":"main","subject":"delivery","predicate":"route","value":"main","status":"active","confidence":0.8,"source_id":"map-main"},
            {"relation_id":"alt","subject":"delivery","predicate":"route","value":"alternate","status":"dormant","confidence":0.5,"source_id":"map-alt"},
        ]

    def event(self,event_id,observed,confidence,updates,source="field-report"):
        return {"event_id":event_id,"available_at":observed,"observed_at":observed,"confidence":confidence,"source_id":source,"trigger":"test event","text":"route report","updates":[{"relation_id":rid,"status":status} for rid,status in updates]}

    def test_ledger_replay_restores_state_and_provenance(self):
        state=initial_state(self.facts)
        state,e1=apply_feedback(state,self.event("close",4,0.9,[("main","suppressed"),("alt","active")]))
        state,e2=apply_feedback(state,self.event("reopen",8,0.9,[("main","active"),("alt","dormant")],"inspection"))
        replayed=replay_ledger(self.facts,[e1,e2])
        self.assertEqual(state_hash(state),state_hash(replayed))
        self.assertEqual(e1["changes"][0]["old"]["status"],"active")
        self.assertEqual(e1["changes"][0]["new"]["status"],"suppressed")
        self.assertEqual(e1["source_id"],"field-report")

    def test_low_confidence_and_stale_feedback_fail_closed(self):
        state=initial_state(self.facts)
        state,low=apply_feedback(state,self.event("noise",1,0.2,[("main","suppressed")]))
        self.assertFalse(low["accepted"]); self.assertEqual(low["reason"],"below_confidence_threshold")
        state,_=apply_feedback(state,self.event("close",4,0.9,[("main","suppressed")]))
        state,stale=apply_feedback(state,self.event("late-old",3,0.95,[("main","active")]))
        self.assertFalse(stale["accepted"]); self.assertEqual(stale["reason"],"stale_observation")
        self.assertEqual(state["main"]["status"],"suppressed")

    def test_repeated_false_feedback_increases_confidence_and_is_a_known_risk(self):
        state=initial_state(self.facts)
        state,first=apply_feedback(state,self.event("false-1",1,0.78,[("main","suppressed")]))
        first_confidence=state["main"]["confidence"]
        state,second=apply_feedback(state,self.event("false-2",2,0.85,[("main","suppressed")]))
        self.assertTrue(first["accepted"] and second["accepted"])
        self.assertGreater(state["main"]["confidence"],first_confidence)
        self.assertEqual(state["main"]["status"],"suppressed")

    def test_feedback_transaction_is_bounded_to_two_relations(self):
        state=initial_state(self.facts)
        event=self.event("too-many",1,0.9,[("main","active"),("alt","active"),("other","active")])
        with self.assertRaises(ValueError): apply_feedback(state,event)

    def test_relation_selection_is_scoped_to_query_context(self):
        facts=[
            {"relation_id":"room-a","subject":"delivery","predicate":"route","context":"room-a","value":"north","status":"active","confidence":0.8,"source_id":"map-a"},
            {"relation_id":"room-b","subject":"delivery","predicate":"route","context":"room-b","value":"south","status":"active","confidence":0.8,"source_id":"map-b"},
        ]
        state=initial_state(facts)
        result=select_output(state,{"subject":"delivery","predicate":"route","context":"room-a","output_cap":2})
        self.assertEqual(result["active_relation_ids"],["room-a"])

    def test_runtime_reads_one_split_as_a_stream_without_oracle_dependency(self):
        source=(ROOT/"run_e02.py").read_text(encoding="utf-8")
        self.assertIn("iter_jsonl_hashed(input_path,input_digest)",source)
        self.assertIn("f\"{args.split}.jsonl\"",source)
        self.assertNotIn("sha256(input_path)",source)
        self.assertNotIn("oracle/",source)
        self.assertIn("future_input_records_parsed_before_step\":False",source)

    def test_stream_hash_matches_exact_file_bytes(self):
        import hashlib
        import tempfile
        from e02 import iter_jsonl_hashed
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"stream.jsonl"; path.write_bytes(b'{"n":1}\n\n{"n":2}\n')
            digest=hashlib.sha256(); rows=list(iter_jsonl_hashed(path,digest))
            self.assertEqual(rows,[{"n":1},{"n":2}])
            self.assertEqual(digest.hexdigest(),hashlib.sha256(path.read_bytes()).hexdigest())


if __name__=="__main__": unittest.main()
