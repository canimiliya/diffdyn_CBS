"""Validation-only checkpoint and candidate selection for T206."""
import argparse, json, math, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def save(p,x): p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def key(v):
 return (-v["success_rate"],v["static_violation_rate"],v["spacetime_violation_rate"],
 v["dynamics_violation_rate"],v["terminal_position_error_mean"],
 v["terminal_velocity_error_mean"],-v["mean_return"],v["global_update"])
p=argparse.ArgumentParser();p.add_argument("--runs-root",required=True);p.add_argument("--output",required=True);a=p.parse_args()
if "final_holdout" in a.runs_root or "test" in a.runs_root:raise ValueError("validation rejects test/holdout")
root=ROOT/a.runs_root; out=ROOT/a.output; selected={}; summaries={}
for candidate in ("p1","p2","p3"):
 rows=[]
 for seed in (20601,20602,20603):
  run=root/candidate/f"seed_{seed}"
  values=json.loads((run/"validation_metrics.json").read_text())
  best=min(values,key=key); checkpoint=run/f"checkpoint_{best['global_update']:04d}.pt"
  rows.append({"seed":seed,"checkpoint":str(checkpoint.relative_to(ROOT)).replace("\\","/"),"metrics":best})
 selected[candidate]=rows
 metrics=("success_rate","any_safety_violation_rate","terminal_position_error_mean","terminal_velocity_error_mean","dynamics_violation_rate")
 agg={name:sum(row["metrics"][name] for row in rows)/3 for name in metrics}
 agg["family_success_rates"]={family:sum(row["metrics"]["family_metrics"][family]["success_rate"] for row in rows)/3
  for family in rows[0]["metrics"]["family_metrics"]}
 summaries[candidate]=agg
def ckey(item):
 name,v=item; return (-v["success_rate"],v["any_safety_violation_rate"],
 -sum(x>0 for x in v["family_success_rates"].values()),v["terminal_position_error_mean"],
 v["terminal_velocity_error_mean"],name)
chosen=min(summaries.items(),key=ckey)[0]; rows=selected[chosen]; metric=summaries[chosen]
training=[]
for row in rows:
 run=root/chosen/f"seed_{row['seed']}";training.extend(json.loads((run/"training_metrics.json").read_text()))
gate={"mean_validation_success_at_least_10_percent":metric["success_rate"]>=.1,
"mean_any_safety_violation_at_most_60_percent":metric["any_safety_violation_rate"]<=.6,
"at_least_two_families_positive":sum(x>0 for x in metric["family_success_rates"].values())>=2,
"all_metrics_finite":all(math.isfinite(float(v)) for r in training for v in r.values()),
"dynamics_violation_zero":metric["dynamics_violation_rate"]==0,
"final_clip_fraction_at_most_60_percent":sum(r["clip_fraction"] for r in training[-600:])/600<=.6,
"ratio_mean_80_percent_in_range":sum(.8<=r["ratio_mean"]<=1.2 for r in training)/len(training)>=.8}
gate["passed"]=all(gate.values())
save(out/"checkpoint_selection.json",selected);save(ROOT/"artifacts/t206/candidate_summary.json",summaries)
save(ROOT/"artifacts/t206/validation_gate.json",{"selected_candidate":chosen,"metrics":metric,"gate":gate,
"selected_runs":rows});print(chosen,gate)
