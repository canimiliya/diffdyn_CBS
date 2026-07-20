"""One-shot deterministic PPO and random final-holdout evaluation."""
import argparse,json,random,statistics,sys
from pathlib import Path
import torch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"src"))
from diffguide_cbs.ppo import PPOActor,PPOPrimitiveEnv,evaluate_policy
from diffguide_cbs.tasksets import load_apg_task_set
def save(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
p=argparse.ArgumentParser();p.add_argument("--selection",required=True);p.add_argument("--final-holdout",required=True)
p.add_argument("--random-trials",type=int,default=10);p.add_argument("--output",required=True);a=p.parse_args()
out=ROOT/a.output;lock=out/"final_holdout_access.lock"
if lock.exists():raise FileExistsError("final holdout already accessed")
lock.write_text("T206 one-shot access started\n")
selection=json.loads((ROOT/a.selection).read_text());tasks=load_apg_task_set(ROOT/a.final_holdout)
manifest=json.loads((ROOT/a.final_holdout/"manifest.json").read_text())
if manifest["dataset_sha256"]!=selection["expected_holdout_sha256"]:raise RuntimeError("holdout hash mismatch")
maps={m.map_id:m for m in tasks.maps};ppo=[]
for item in selection["checkpoints"]:
 actor=PPOActor();actor.load_state_dict(torch.load(ROOT/item["path"],weights_only=False)["actor_state_dict"])
 row=evaluate_policy(actor,tasks.test,maps);row["seed"]=item["seed"];row.pop("rows");ppo.append(row)
random_rows=[]
for seed in range(20690,20700):
 rng=random.Random(seed);rows=[]
 for task in tasks.test:
  env=PPOPrimitiveEnv(maps[task.map_id],task,max_decisions=16);total=0
  while True:
   _,r,t,z,info=env.step(rng.randrange(5));total+=r
   if t or z:
    rows.append({"family":task.family.value,"success":info["reason"]=="goal",
     "static":info["static_violation"],"spacetime":info["spacetime_violation"],"dynamics":info["dynamics_violation"]});break
 random_rows.append({"seed":seed,"success_rate":sum(x["success"] for x in rows)/128,
 "family_success_rates":{f:sum(x["success"] for x in rows if x["family"]==f)/32 for f in sorted({x["family"] for x in rows})}})
mean=statistics.mean(x["success_rate"] for x in ppo);random_mean=statistics.mean(x["success_rate"] for x in random_rows)
families={f:statistics.mean(x["family_metrics"][f]["success_rate"] for x in ppo) for f in ppo[0]["family_metrics"]}
random_f={f:statistics.mean(x["family_success_rates"][f] for x in random_rows) for f in families}
static=statistics.mean(x["static_violation_rate"] for x in ppo);space=statistics.mean(x["spacetime_violation_rate"] for x in ppo)
dynamics=statistics.mean(x["dynamics_violation_rate"] for x in ppo)
gate={"success":mean>=.1,"random_difference":mean-random_mean>=.05,
"families":sum(families[f]>random_f[f] for f in families)>=2,"dynamics":dynamics==0,
"safety":statistics.mean(x["any_safety_violation_rate"] for x in ppo)<=.6}
gate["passed"]=all(gate.values())
result={"ppo_by_seed":ppo,"ppo_mean":mean,"ppo_std_population":statistics.pstdev(x["success_rate"] for x in ppo),
"random_trials":random_rows,"random_mean":random_mean,"random_std_population":statistics.pstdev(x["success_rate"] for x in random_rows),
"difference":mean-random_mean,"ppo_family":families,"random_family":random_f,"static_violation_rate":static,
"spacetime_violation_rate":space,"dynamics_violation_rate":dynamics,"quality_gate":gate,
"holdout_sha256":manifest["dataset_sha256"]}
save(out/"final_holdout_results.json",result);save(out/"ppo_quality_gate.json",gate)
save(out/"random_baseline.json",{"trials":random_rows,"mean":random_mean})
apg=json.loads((ROOT/"artifacts/t205_repair/holdout/final_comparison.json").read_text())
comparison={"holdout_sha256":manifest["dataset_sha256"],"APG":{"success":apg["apg_mean"],"family":{k:v["apg_mean"] for k,v in apg["family"].items()}},
"PPO":{"success":mean,"family":families},"note":"APG uses differentiable soft mixtures; PPO uses sampled categorical primitives; no search integration."}
save(out/"apg_ppo_comparison.json",comparison)
(out/"apg_ppo_comparison.md").write_text(f"# APG/PPO 并列结果\n\nAPG success: {apg['apg_mean']:.6f}\n\nPPO success: {mean:.6f}\n\n本任务未比较搜索扩展数，也未接入 MotionPrimitiveAStar。\n")
print("T206 final holdout",gate)
