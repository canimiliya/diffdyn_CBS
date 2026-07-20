from pathlib import Path
import torch
from diffguide_cbs.ppo import PPOConfig, PPOTrainer, evaluate_policy
from diffguide_cbs.tasksets import load_apg_task_set

ROOT=Path(__file__).resolve().parents[1]
def test_two_update_training_closes_loop():
    task_set=load_apg_task_set(ROOT/"data/apg_tasks/v1")
    maps={m.map_id:m for m in task_set.maps}
    config=PPOConfig("p1",3e-4,.01,update_epochs=2,minibatch_size=16,
                     num_envs=4,rollout_decisions_per_env=8,total_updates=2)
    trainer=PPOTrainer(config,task_set.train[:8],task_set.validation[:4],maps)
    before=[p.detach().clone() for p in trainer.actor.parameters()]
    rows=[trainer.update(i) for i in range(2)]
    assert all(torch.isfinite(torch.tensor(list(row.values()))).all() for row in rows)
    assert any(not torch.equal(a,b) for a,b in zip(before,trainer.actor.parameters()))
    assert evaluate_policy(trainer.actor,task_set.validation[:4],maps)["count"] == 4
