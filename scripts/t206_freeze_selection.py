"""Freeze T206 validation selection when its Gate passes."""
import argparse,hashlib,json,torch
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument("--validation",required=True);p.add_argument("--output",required=True);a=p.parse_args()
gate=json.loads((ROOT/"artifacts/t206/validation_gate.json").read_text())
if not gate["gate"]["passed"]:raise RuntimeError("validation Gate failed")
result={"task":"T206","selected_candidate":gate["selected_candidate"],"validation_metrics":gate["metrics"],
"selection_rule":"fixed validation-only lexicographic","expected_holdout_sha256":"6ebbf73780ccb6734a020cb1d69102176f26a0c011c8dfdbcd77416d17bbdf9a",
"checkpoints":[]}
for row in gate["selected_runs"]:
 path=ROOT/row["checkpoint"];result["checkpoints"].append({"seed":row["seed"],"path":row["checkpoint"],
 "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"validation":row["metrics"]})
payload=json.dumps(result,sort_keys=True,separators=(",",":")).encode();result["selection_sha256"]=hashlib.sha256(payload).hexdigest()
out=ROOT/a.output
if out.exists():raise FileExistsError("selection already frozen")
out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n");print("T206 selection frozen")
