from __future__ import annotations
import hashlib, json
from pathlib import Path
ROOT=Path(__file__).parent

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    code=hashlib.sha256()
    for name in ("w50_e01.py","run_probe.py","build_dataset.py","experiment.json"):
        code.update(name.encode("utf-8")); code.update((ROOT/name).read_bytes())
    inputs={split:{name:digest(ROOT/"inputs"/split/name) for name in ("facts.jsonl","queries.jsonl")} for split in ("dev","heldout")}
    manifest={"stage":"dev-complete-heldout-frozen","runtime_code_config_sha256":code.hexdigest(),"inputs":inputs,"oracle_included":False}
    (ROOT/"freeze.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps(manifest,sort_keys=True))

if __name__=="__main__": main()
