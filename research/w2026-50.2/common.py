import hashlib
import json
from pathlib import Path

def canon(v):
    return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)

def digest(v):
    return hashlib.sha256(canon(v).encode()).hexdigest()

def load(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))

def save(p,v):
    p=Path(p); p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(canon(v)+'\n',encoding='utf-8')

def rows(p):
    return [json.loads(s) for s in Path(p).read_text(encoding='utf-8').splitlines() if s]

def write_rows(p,values):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(''.join(canon(x)+'\n' for x in values),encoding='utf-8')
