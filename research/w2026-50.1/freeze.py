from __future__ import annotations
import hashlib
import json
import platform
from pathlib import Path

CODE_FILES=("e01r.py","run_e01r.py","build_data.py","evaluate_e01r.py","freeze.py","freeze_e01r.py","test_e01r.py","config.json")
DATA_FILES=tuple(f"inputs/{split}/{name}" for split in ("dev","heldout") for name in ("facts.jsonl","queries.jsonl")) + tuple(f"protocol/{split}/trajectory_manifest.jsonl" for split in ("dev","heldout")) + tuple(f"oracle/{split}.jsonl" for split in ("dev","heldout")) + ("results/e01r/dev.jsonl","results/e01r/dev-summary.json")
RUNTIME_FILES=("e01r.py","run_e01r.py","config.json")


def sha256(path:Path)->str:
    digest=hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda:handle.read(65536),b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect_hashes(root:Path)->dict[str,str]:
    hashes={}
    for relative in CODE_FILES+DATA_FILES:
        path=root/relative
        if not path.is_file():
            raise FileNotFoundError(f"required frozen input missing: {relative}")
        hashes[relative]=sha256(path)
    return hashes


def runtime_manifest_payload(root:Path,split:str)->dict:
    hashes={}
    for relative in RUNTIME_FILES+(f"inputs/{split}/facts.jsonl",f"inputs/{split}/queries.jsonl",f"protocol/{split}/trajectory_manifest.jsonl"):
        path=root/relative
        if not path.is_file():
            raise FileNotFoundError(f"runtime input missing: {relative}")
        hashes[relative]=sha256(path)
    return {"runtime_code_config_sha256":_group_hash(hashes,RUNTIME_FILES),"runtime_split_hashes":hashes,"python_version":platform.python_version()}


def _group_hash(hashes:dict[str,str],names)->str:
    digest=hashlib.sha256()
    for name in names:
        digest.update(name.encode("utf-8")); digest.update(hashes[name].encode("ascii"))
    return digest.hexdigest()


def create_manifest(root:Path)->dict:
    hashes=collect_hashes(root)
    return {"schema":"PX-W50.1-E01R-FREEZE-v1","stage":"dev-evaluated-heldout-frozen","baseline_commit":"f6572740dcbfcd4c5838b62476005db3df986596","source_main_at_start":"8bc83272f2915034f71b62c863ffe4fdae3cd7b8","holdout_status":"fresh replacement; prior exposed split invalidated after evaluator audit","holdout_seeds":[101,113,127],"python_version":platform.python_version(),"platform":platform.platform(),"runtime_code_config_sha256":_group_hash(hashes,RUNTIME_FILES),"file_hashes":hashes,"oracle_access":"evaluator-only; predictor does not open oracle files","model_calls":0}


def verify_heldout_manifest(root:Path)->dict:
    path=root/"freeze.json"
    if not path.is_file():
        raise FileNotFoundError("heldout execution refused: freeze.json missing")
    manifest=json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("schema")!="PX-W50.1-E01R-FREEZE-v1" or manifest.get("stage")!="dev-evaluated-heldout-frozen" or manifest.get("holdout_status")!="fresh replacement; prior exposed split invalidated after evaluator audit":
        raise ValueError("heldout execution refused: invalid or incomplete freeze manifest")
    hashes=manifest.get("file_hashes",{})
    required=set(CODE_FILES+DATA_FILES)
    missing=required-set(hashes)
    if missing:
        raise ValueError(f"heldout execution refused: manifest missing frozen files {sorted(missing)}")
    if manifest.get("python_version")!=platform.python_version():
        raise ValueError("heldout execution refused: Python version mismatch")
    for relative in RUNTIME_FILES+(f"inputs/heldout/facts.jsonl",f"inputs/heldout/queries.jsonl","protocol/heldout/trajectory_manifest.jsonl"):
        actual=sha256(root/relative)
        if hashes.get(relative)!=actual:
            raise ValueError(f"heldout execution refused: runtime/input hash mismatch for {relative}")
    if manifest.get("runtime_code_config_sha256")!=_group_hash(hashes,RUNTIME_FILES):
        raise ValueError("heldout execution refused: runtime code/config digest mismatch")
    return manifest


def verify_full_manifest(root:Path)->dict:
    path=root/"freeze.json"
    if not path.is_file():
        raise FileNotFoundError("heldout evaluation refused: freeze.json missing")
    manifest=json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("schema")!="PX-W50.1-E01R-FREEZE-v1" or manifest.get("stage")!="dev-evaluated-heldout-frozen" or manifest.get("holdout_status")!="fresh replacement; prior exposed split invalidated after evaluator audit":
        raise ValueError("heldout evaluation refused: invalid freeze manifest")
    if manifest.get("python_version")!=platform.python_version():
        raise ValueError("heldout evaluation refused: Python version mismatch")
    for relative,expected in manifest.get("file_hashes",{}).items():
        if not (root/relative).is_file() or sha256(root/relative)!=expected:
            raise ValueError(f"heldout evaluation refused: frozen artifact mismatch for {relative}")
    if set(manifest.get("file_hashes",{}))!=set(CODE_FILES+DATA_FILES):
        raise ValueError("heldout evaluation refused: frozen file inventory mismatch")
    return manifest
