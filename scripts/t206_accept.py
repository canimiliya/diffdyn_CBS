"""Validate complete T206 evidence without training or holdout access."""
import argparse,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument("--artifacts",required=True);a=p.parse_args()
art=ROOT/a.artifacts
required=("baseline_git.txt","baseline_pytest.txt","third_party_baseline.txt",
"preregistration.json","candidate_summary.json","validation_gate.json")
if any(not (art/name).is_file() for name in required):raise RuntimeError("missing baseline or validation evidence")
runs=list((art/"runs").glob("p*/seed_*/run_summary.json"))
if len(runs)!=9:raise RuntimeError(f"expected 9 runs, found {len(runs)}")
for path in runs:
 row=json.loads(path.read_text())
 if row["total_updates"]!=1000 or row["environment_transitions"]!=256000:raise RuntimeError("run budget mismatch")
 if row["actor_parameter_count"]!=20997 or row["critic_parameter_count"]!=20481:raise RuntimeError("parameter mismatch")
 if not row["all_training_metrics_finite"] or row["actor_parameter_delta_norm"]<=0 or row["critic_parameter_delta_norm"]<=0:
  raise RuntimeError("invalid training result")
gate=json.loads((art/"validation_gate.json").read_text())["gate"]
if gate["passed"]:
 for name in ("frozen_selection.json","final_holdout_access.lock","final_holdout_results.json",
              "random_baseline.json","ppo_quality_gate.json","apg_ppo_comparison.json"):
  if not (art/name).is_file():raise RuntimeError(f"missing final evidence {name}")
 final=json.loads((art/"final_holdout_results.json").read_text())
 if final["holdout_sha256"]!="6ebbf73780ccb6734a020cb1d69102176f26a0c011c8dfdbcd77416d17bbdf9a":
  raise RuntimeError("holdout hash mismatch")
 print("T206 PPO training and quality validation passed" if final["quality_gate"]["passed"]
       else "T206 BLOCKED_PPO_MODEL_QUALITY")
else: print("T206 BLOCKED_PPO_MODEL_QUALITY")
