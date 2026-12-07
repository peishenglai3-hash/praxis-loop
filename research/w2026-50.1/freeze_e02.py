from __future__ import annotations
import hashlib
import json
import platform
from pathlib import Path

CODE=("e02.py","run_e02.py","evaluate_e02.py","verify_e02_replay.py","build_e02_data.py","freeze_e02.py","test_e02.py")
DATA=("inputs/e02/config.json","inputs/e02/dev.jsonl","inputs/e02/heldout.jsonl","oracle/e02/dev.jsonl","oracle/e02/heldout.jsonl","results/e02/dev.jsonl","results/e02/dev-ledger.jsonl","results/e02/dev-states.json","results/e02/dev-summary.json")

def sha256(path:Path)->str: return hashlib.sha256(path.read_bytes()).hexdigest()

def inventory(root:Path)->dict[str,str]:
    result={}
    for rel in CODE+DATA:
        path=root/rel
        if not path.is_file(): raise FileNotFoundError(f"E02 freeze input missing: {rel}")
        result[rel]=sha256(path)
    return result

def create_e02_manifest(root:Path)->dict:
    from evaluate_e02 import evaluate
    from verify_e02_replay import verify
    current=evaluate("dev",root)
    replay=verify("dev",root)
    saved=json.loads((root/"results/e02/dev-summary.json").read_text(encoding="utf-8"))
    if saved!=current or not replay["state_and_output_match"]: raise ValueError("E02 freeze refused: dev evaluation or ledger replay is stale/invalid")
    hashes=inventory(root)
    return {"schema":"PX-W50.1-E02-FREEZE-v1","stage":"dev-evaluated-heldout-frozen","python_version":platform.python_version(),"platform":platform.platform(),"dev_attestation":{"summary_sha256":sha256(root/"results/e02/dev-summary.json"),"run_sha256":sha256(root/"results/e02/dev.jsonl"),"replay_verified":True},"file_hashes":hashes,"heldout_seed_ids":["heldout-harbor-cycle","heldout-stale-feedback","heldout-low-confidence","heldout-concurrent-conflict"],"oracle_access":"evaluator-only; runner never opens oracle files","model_calls":0,"os_sandbox":False}

def verify_e02_heldout(root:Path)->dict:
    path=root/"freeze-e02.json"
    if not path.is_file(): raise FileNotFoundError("E02 heldout refused: freeze-e02.json missing")
    manifest=json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("schema")!="PX-W50.1-E02-FREEZE-v1" or manifest.get("stage")!="dev-evaluated-heldout-frozen": raise ValueError("E02 heldout refused: incomplete freeze manifest")
    if manifest.get("python_version")!=platform.python_version(): raise ValueError("E02 heldout refused: Python version mismatch")
    attestation=manifest.get("dev_attestation",{})
    if not attestation.get("replay_verified") or attestation.get("summary_sha256")!=sha256(root/"results/e02/dev-summary.json") or attestation.get("run_sha256")!=sha256(root/"results/e02/dev.jsonl"): raise ValueError("E02 heldout refused: dev attestation missing or changed")
    hashes=manifest.get("file_hashes",{}); expected=set(CODE+DATA)
    if set(hashes)!=expected: raise ValueError("E02 heldout refused: frozen inventory mismatch")
    for rel in CODE+DATA:
        path=root/rel
        if not path.is_file(): raise FileNotFoundError(f"E02 frozen file missing: {rel}")
        if not rel.startswith("oracle/e02/") and sha256(path)!=hashes[rel]: raise ValueError(f"E02 heldout refused: frozen file changed: {rel}")
    return manifest

def verify_e02_full(root:Path)->dict:
    manifest=verify_e02_heldout(root)
    if manifest.get("file_hashes")!=inventory(root): raise ValueError("E02 evaluation refused: frozen oracle/evidence hash mismatch")
    return manifest

def main():
    root=Path(__file__).parent
    manifest=create_e02_manifest(root)
    (root/"freeze-e02.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"stage":manifest["stage"],"frozen_files":len(manifest["file_hashes"]),"python_version":manifest["python_version"]},sort_keys=True))

if __name__=="__main__": main()
