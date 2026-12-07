from __future__ import annotations
import hashlib
import json
import platform
from pathlib import Path

CODE=("e02.py","e03.py","run_e03.py","evaluate_e03.py","build_e03_data.py","freeze_e03.py","test_e03.py")
DATA=("inputs/e02/config.json","inputs/e02/dev.jsonl","inputs/e02/heldout.jsonl","inputs/e03/graph.json","freeze-e02.json","results/e02/dev.jsonl","results/e02/dev-ledger.jsonl","results/e02/dev-states.json","results/e02/dev-summary.json","results/e02/heldout.jsonl","results/e02/heldout-ledger.jsonl","results/e02/heldout-states.json","results/e02/heldout-summary.json","results/e03/dev.jsonl","results/e03/dev-rule-ledger.jsonl","results/e03/dev-windows.json","results/e03/dev-summary.json")

def sha256(path:Path)->str: return hashlib.sha256(path.read_bytes()).hexdigest()

def inventory(root:Path)->dict[str,str]:
    out={}
    for rel in CODE+DATA:
        path=root/rel
        if not path.is_file(): raise FileNotFoundError(f"E03 freeze input missing: {rel}")
        out[rel]=sha256(path)
    return out

def create_e03_manifest(root:Path)->dict:
    from evaluate_e03 import evaluate
    from evaluate_e02 import evaluate as evaluate_e02
    from freeze_e02 import verify_e02_heldout
    from verify_e02_replay import verify as verify_e02
    verify_e02_heldout(root)
    current=evaluate("dev",root)
    saved=json.loads((root/"results/e03/dev-summary.json").read_text(encoding="utf-8"))
    heldout_current=evaluate_e02("heldout",root)
    heldout_saved=json.loads((root/"results/e02/heldout-summary.json").read_text(encoding="utf-8"))
    dev_replay=verify_e02("dev",root); heldout_replay=verify_e02("heldout",root)
    if saved!=current or heldout_saved!=heldout_current or not dev_replay["state_and_output_match"] or not heldout_replay["state_and_output_match"]: raise ValueError("E03 freeze refused: fresh dev evaluation, E02 heldout evaluation, or replay is invalid")
    hashes=inventory(root)
    return {"schema":"PX-W50.1-E03-FREEZE-v1","stage":"dev-evaluated-heldout-frozen","python_version":platform.python_version(),"platform":platform.platform(),"dev_attestation":{"summary_sha256":sha256(root/"results/e03/dev-summary.json"),"run_sha256":sha256(root/"results/e03/dev.jsonl"),"e02_dev_replay_verified":True,"e02_heldout_evaluation_verified":True,"e02_heldout_replay_verified":True},"file_hashes":hashes,"heldout_e02_ledger_included":True,"oracle_access":"none; E03 generator/evaluator do not read a correctness oracle","model_calls":0,"os_sandbox":False}

def verify_e03_heldout(root:Path)->dict:
    path=root/"freeze-e03.json"
    if not path.is_file(): raise FileNotFoundError("E03 heldout refused: freeze-e03.json missing")
    manifest=json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("schema")!="PX-W50.1-E03-FREEZE-v1" or manifest.get("stage")!="dev-evaluated-heldout-frozen": raise ValueError("E03 heldout refused: incomplete freeze")
    if manifest.get("python_version")!=platform.python_version(): raise ValueError("E03 heldout refused: Python version mismatch")
    attestation=manifest.get("dev_attestation",{})
    if not attestation.get("e02_dev_replay_verified") or not attestation.get("e02_heldout_evaluation_verified") or not attestation.get("e02_heldout_replay_verified") or attestation.get("summary_sha256")!=sha256(root/"results/e03/dev-summary.json") or attestation.get("run_sha256")!=sha256(root/"results/e03/dev.jsonl"): raise ValueError("E03 heldout refused: dev/replay attestation missing or changed")
    if manifest.get("file_hashes")!=inventory(root): raise ValueError("E03 heldout refused: code, graph, or E02 source ledger changed")
    return manifest

def verify_e03_full(root:Path)->dict: return verify_e03_heldout(root)

def main():
    root=Path(__file__).parent; manifest=create_e03_manifest(root)
    (root/"freeze-e03.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"stage":manifest["stage"],"frozen_files":len(manifest["file_hashes"]),"python_version":manifest["python_version"]},sort_keys=True))

if __name__=="__main__": main()
