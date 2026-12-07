from pathlib import Path
import json
from freeze import create_manifest

ROOT=Path(__file__).parent

def main():
    manifest=create_manifest(ROOT)
    (ROOT/"freeze.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"stage":manifest["stage"],"runtime_code_config_sha256":manifest["runtime_code_config_sha256"],"frozen_files":len(manifest["file_hashes"]),"python_version":manifest["python_version"]},sort_keys=True))

if __name__=="__main__": main()
