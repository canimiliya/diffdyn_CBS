"""Twenty-update PPO smoke run without test or holdout access."""
from __future__ import annotations
import argparse,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument("--seed",type=int,default=20600);p.add_argument("--updates",type=int,default=20);p.add_argument("--output",required=True);a=p.parse_args()
if a.seed!=20600 or a.updates!=20: raise ValueError("demo is fixed to seed 20600 and 20 updates")
# Use the same implementation with a demo-authorized seed through an in-process copy
import json,sys,torch
sys.path.insert(0,str(ROOT/"src"))
from diffguide_cbs.ppo import PPOConfig,PPOTrainer,evaluate_policy
from diffguide_cbs.tasksets import load_apg_task_set
task_set=load_apg_task_set(ROOT/"data/apg_tasks/v1");maps={m.map_id:m for m in task_set.maps}
config=PPOConfig("p1",3e-4,.01,update_epochs=2,minibatch_size=32,num_envs=8,
 rollout_decisions_per_env=8,total_updates=20,seed=20600)
trainer=PPOTrainer(config,task_set.train[:32],task_set.validation[:8],maps)
ai=[x.clone() for x in trainer.actor.parameters()];ci=[x.clone() for x in trainer.critic.parameters()]
rows=[trainer.update(i) for i in range(20)];validation=evaluate_policy(trainer.actor,task_set.validation[:8],maps)
out=ROOT/a.output;out.mkdir(parents=True,exist_ok=True)
result={"actor_changed":any(not torch.equal(x,y) for x,y in zip(ai,trainer.actor.parameters())),
"critic_changed":any(not torch.equal(x,y) for x,y in zip(ci,trainer.critic.parameters())),
"last_metrics":rows[-1],"validation":validation}
(out/"result.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print("T206 PPO demo completed",result["last_metrics"],validation["success_rate"])
