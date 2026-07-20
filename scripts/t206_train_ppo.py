"""Train one preregistered T206 PPO run using train and validation only."""
from __future__ import annotations
import argparse, hashlib, json, sys, time
from dataclasses import asdict
from pathlib import Path
import torch
torch.set_num_threads(1)
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/"src"))
from diffguide_cbs.ppo import PPOConfig,PPORewardConfig,PPOTrainer,evaluate_policy
from diffguide_cbs.tasksets import load_apg_task_set
EXPECTED_HEAD="d1054cd215e51b3f3ddc5f4d7e75af2754094bec"
DATA_SHA="8529cd69a45d24df66e97895b801fdb42c574c7359e911426593be574090d74f"

def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,sort_keys=True,indent=2)+"\n",encoding="utf-8")
def main():
    p=argparse.ArgumentParser();p.add_argument("--config",required=True);p.add_argument("--seed",type=int,required=True)
    p.add_argument("--updates",type=int,required=True);p.add_argument("--train-root",default="data/apg_tasks/v1")
    p.add_argument("--validation-root",default="data/apg_tasks/v1");p.add_argument("--output",required=True)
    p.add_argument("--device",default="cpu");p.add_argument("--resume",action="store_true");a=p.parse_args()
    if a.resume: raise ValueError("resume requires a separately verified complete run and is disabled")
    if "final_holdout" in a.train_root or "final_holdout" in a.validation_root:
        raise ValueError("train/validation scripts reject final holdout")
    if a.train_root != a.validation_root or a.device!="cpu": raise ValueError("T206 requires shared v1 root and CPU")
    manifest=json.loads((ROOT/a.train_root/"manifest.json").read_text())
    if manifest["dataset_sha256"]!=DATA_SHA: raise RuntimeError("Task Set v1 hash mismatch")
    raw=json.loads((ROOT/a.config).read_text()); config=PPOConfig(**raw,total_updates=a.updates,seed=a.seed)
    if config.candidate_id not in ("p1","p2","p3") or a.seed not in (20601,20602,20603):
        raise ValueError("run not preregistered")
    task_set=load_apg_task_set(ROOT/a.train_root);maps={m.map_id:m for m in task_set.maps}
    trainer=PPOTrainer(config,task_set.train,task_set.validation,maps)
    initial_actor={k:v.clone() for k,v in trainer.actor.state_dict().items()}
    initial_critic={k:v.clone() for k,v in trainer.critic.state_dict().items()}
    out=ROOT/a.output;out.mkdir(parents=True,exist_ok=False); metrics=[]; validations=[]
    started=time.perf_counter()
    for update in range(a.updates):
        row=trainer.update(update); metrics.append(row)
        if (update+1)%50==0 or update+1==a.updates:
            validation=evaluate_policy(trainer.actor,task_set.validation,maps)
            validation["global_update"]=update+1; validations.append(validation)
            checkpoint={"actor_state_dict":trainer.actor.state_dict(),"critic_state_dict":trainer.critic.state_dict(),
                "optimizer_state_dict":trainer.optimizer.state_dict(),"config":asdict(config),
                "reward_config":asdict(PPORewardConfig()),"seed":a.seed,"global_update":update+1,
                "curriculum_horizon":config.horizon(update),"actor_parameter_count":20997,
                "critic_parameter_count":20481,"train_dataset_hash":DATA_SHA,
                "code_head":EXPECTED_HEAD,"validation":validation}
            torch.save(checkpoint,out/f"checkpoint_{update+1:04d}.pt")
            print(config.candidate_id,a.seed,update+1,validation["success_rate"],flush=True)
    write(out/"training_metrics.json",metrics);write(out/"validation_metrics.json",validations)
    delta=lambda old,new: float(torch.sqrt(sum((new[k]-old[k]).square().sum() for k in old)))
    summary={"candidate_id":config.candidate_id,"seed":a.seed,"total_updates":a.updates,
      "environment_transitions":a.updates*config.rollout_size,
      "optimizer_steps":a.updates*config.update_epochs*(config.rollout_size//config.minibatch_size),
      "actor_parameter_count":20997,"critic_parameter_count":20481,
      "actor_parameter_delta_norm":delta(initial_actor,trainer.actor.state_dict()),
      "critic_parameter_delta_norm":delta(initial_critic,trainer.critic.state_dict()),
      "all_training_metrics_finite":all(all(isinstance(v,(int,float)) and torch.isfinite(torch.tensor(v))
          for v in row.values()) for row in metrics),"wall_seconds":time.perf_counter()-started}
    write(out/"run_summary.json",summary)
if __name__=="__main__":main()
