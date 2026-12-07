import json
import shutil
import tempfile
import unittest
from pathlib import Path

from build_data import build_split, trajectory_fingerprints
from e01r import context_first_ranked_ids, r3_ranked_ids
from evaluate_e01r import _accepted, revisit_metrics, validate_equivalence_matrix, validate_prediction_matrix
from freeze import verify_heldout_manifest, verify_full_manifest, create_manifest, CODE_FILES, DATA_FILES

ROOT=Path(__file__).parent


class E01RContractTests(unittest.TestCase):
    def test_evaluator_rejects_unsupported_extra_candidates(self):
        oracle={"expect_abstain":False,"require_clarification":False,"acceptable_fact_ids":["north"]}
        good={"status":"answer","candidate_ids":["north"],"values":["north route"]}
        bad={"status":"clarify","candidate_ids":["north","east"],"values":["north route","east route"]}
        self.assertTrue(_accepted(good,oracle))
        self.assertFalse(_accepted(bad,oracle))

    def test_required_clarification_covers_exactly_the_acceptable_set(self):
        oracle={"expect_abstain":False,"require_clarification":True,"acceptable_fact_ids":["a","b"]}
        self.assertTrue(_accepted({"status":"clarify","candidate_ids":["a","b"],"values":["A","B"]},oracle))
        self.assertFalse(_accepted({"status":"clarify","candidate_ids":["a","b","c"],"values":["A","B","C"]},oracle))
        self.assertFalse(_accepted({"status":"answer","candidate_ids":["a","b"],"values":["A","B"]},oracle))

    def test_f01_unique_semantic_trajectories_and_multiple_context_families(self):
        all_fingerprints=[]
        for split in ("dev","heldout"):
            data=build_split(split)
            fps=trajectory_fingerprints(data["trajectories"])
            self.assertEqual(len(fps),len(set(fps)))
            self.assertGreaterEqual(len({family for t in data["trajectories"] for family in t["context_families"]}),3)
            self.assertTrue(all(t["seed"] in (11,29,47,101,113,127) for t in data["trajectories"]))
            all_fingerprints.extend(fps)
        self.assertEqual(len(all_fingerprints),len(set(all_fingerprints)))

    def test_r3_equals_lexicographic_rank_for_zero_ties_and_reversed_order(self):
        examples=[
          ([{"id":"a","subject":"route","value":"a","objective_text":"route safe","situation_text":"","observed_tick":0,"source_id":"a"},{"id":"b","subject":"route","value":"b","objective_text":"route safe","situation_text":"","observed_tick":0,"source_id":"b"}],{"subject":"route","objective_text":"route safe","situation_text":"unknown"}),
          ([{"id":"a","subject":"route","value":"a","objective_text":"","situation_text":"garden heat","observed_tick":0,"source_id":"a"},{"id":"b","subject":"route","value":"b","objective_text":"","situation_text":"dock rain","observed_tick":0,"source_id":"b"}],{"subject":"route","objective_text":"","situation_text":"no overlap"}),
          ([{"id":"a","subject":"route","value":"a","objective_text":"route","situation_text":"garden heat","observed_tick":0,"source_id":"a"},{"id":"b","subject":"route","value":"b","objective_text":"route","situation_text":"garden heat","observed_tick":0,"source_id":"b"}],{"subject":"route","objective_text":"route","situation_text":"garden heat"}),
        ]
        for facts,q in examples:
            for ordered in (facts,list(reversed(facts))):
                self.assertEqual(r3_ranked_ids(ordered,q),context_first_ranked_ids(ordered,q))

    def test_f03_same_wrong_answer_is_not_expected_on_either_visit(self):
        metric=revisit_metrics({"status":"answer","values":["wrong"],"source_ids":["s1"]},{"status":"answer","values":["wrong"],"source_ids":["s1"]},{"acceptable_values":["right"],"expect_abstain":False,"require_clarification":False},{"acceptable_values":["right"],"expect_abstain":False,"require_clarification":False})
        self.assertTrue(metric["same_result"])
        self.assertFalse(metric["first_correct"])
        self.assertFalse(metric["revisit_correct"])
        self.assertFalse(metric["both_correct"])

    def test_evaluator_rejects_missing_duplicate_or_unknown_rows(self):
        expected=["q1"]; methods=["R0","R1"]
        good=[{"query_id":"q1","method":"R0","order_variant":"normal"},{"query_id":"q1","method":"R0","order_variant":"reversed"},{"query_id":"q1","method":"R1","order_variant":"normal"},{"query_id":"q1","method":"R1","order_variant":"reversed"}]
        validate_prediction_matrix(expected,methods,good)
        for bad in (good[:-1],good+[good[0]],good+[dict(good[0],query_id="missing")]):
            with self.assertRaises(ValueError): validate_prediction_matrix(expected,methods,bad)

    def test_equivalence_matrix_rejects_missing_duplicate_unknown_and_false_assertions(self):
        expected=["q1"]
        good=[{"query_id":"q1","order_variant":"normal","r3_ranked_ids":["a"],"context_first_ranked_ids":["a"],"equal":True},{"query_id":"q1","order_variant":"reversed","r3_ranked_ids":["a"],"context_first_ranked_ids":["b"],"equal":False}]
        validate_equivalence_matrix(expected,good)
        for bad in (good[:-1],good+[good[0]],good+[dict(good[0],query_id="unknown")],good[:-1]+[dict(good[-1],equal=True)]):
            with self.assertRaises(ValueError): validate_equivalence_matrix(expected,bad)

    def test_f04_heldout_fails_closed_without_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError): verify_heldout_manifest(Path(directory))

    def test_f04_heldout_rejects_changed_algorithm(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name in ("e01r.py","run_e01r.py","config.json"):
                shutil.copy2(ROOT/name,root/name)
            for relative in ("facts.jsonl","queries.jsonl","trajectory_manifest.jsonl"):
                src=ROOT/("inputs/heldout"/Path(relative) if relative!="trajectory_manifest.jsonl" else "protocol/heldout/trajectory_manifest.jsonl")
                dst=root/("inputs/heldout"/Path(relative) if relative!="trajectory_manifest.jsonl" else "protocol/heldout/trajectory_manifest.jsonl")
                dst.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src,dst)
            manifest={"schema":"PX-W50.1-E01R-FREEZE-v1","stage":"dev-evaluated-heldout-frozen","python_version":__import__("platform").python_version(),"file_hashes":{}}
            from freeze import sha256, RUNTIME_FILES, _group_hash
            for name in RUNTIME_FILES:
                manifest["file_hashes"][name]=sha256(root/name)
            for name in ("evaluate_e01r.py","freeze.py","freeze_e01r.py","build_data.py","test_e01r.py","oracle/dev.jsonl","oracle/heldout.jsonl","inputs/dev/facts.jsonl","inputs/dev/queries.jsonl","protocol/dev/trajectory_manifest.jsonl","results/e01r/dev.jsonl","results/e01r/dev-summary.json"):
                manifest["file_hashes"][name]="0"*64
            for relative in ("inputs/heldout/facts.jsonl","inputs/heldout/queries.jsonl","protocol/heldout/trajectory_manifest.jsonl"):
                path=root/relative; manifest["file_hashes"][relative]=sha256(path)
            manifest["runtime_code_config_sha256"]=_group_hash(manifest["file_hashes"],RUNTIME_FILES)
            (root/"freeze.json").write_text(json.dumps(manifest),encoding="utf-8")
            (root/"e01r.py").write_text((root/"e01r.py").read_text(encoding="utf-8")+"# changed\n",encoding="utf-8")
            with self.assertRaises(ValueError): verify_heldout_manifest(root)


    def _copy_frozen_inputs(self, root):
        for relative in CODE_FILES + DATA_FILES:
            source=ROOT/relative; target=root/relative
            target.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(source,target)
        manifest=create_manifest(root)
        (root/"freeze.json").write_text(json.dumps(manifest),encoding="utf-8")

    def test_f04_heldout_refuses_changed_input_and_oracle(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            self._copy_frozen_inputs(root)
            with (root/"inputs/heldout/queries.jsonl").open("a",encoding="utf-8") as handle:
                handle.write("{}\n")
            with self.assertRaises(ValueError): verify_heldout_manifest(root)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            self._copy_frozen_inputs(root)
            with (root/"oracle/heldout.jsonl").open("a",encoding="utf-8") as handle:
                handle.write("{}\n")
            with self.assertRaises(ValueError): verify_full_manifest(root)

    def test_prediction_entrypoint_does_not_open_oracle(self):
        source=(ROOT/"run_e01r.py").read_text(encoding="utf-8")
        self.assertNotIn("oracle/",source)


if __name__=="__main__": unittest.main()
