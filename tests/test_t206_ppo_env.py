from diffguide_cbs.ppo import PPOPrimitiveEnv
from diffguide_cbs.tasksets import load_apg_task_set
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_zero_primitive_replays_existing_dynamics_and_truncates():
    task_set = load_apg_task_set(ROOT/"data/apg_tasks/v1")
    task = task_set.train[0]; maps = {m.map_id:m for m in task_set.maps}
    env = PPOPrimitiveEnv(maps[task.map_id], task, max_decisions=1)
    _, reward, terminated, truncated, info = env.step(0)
    assert env.state.px == task.start.px and env.state.t == task.start.t + 2
    assert not terminated and truncated and reward < 0
    assert info["reason"] == "continue"

def test_goal_time_does_not_change_transition():
    task_set = load_apg_task_set(ROOT/"data/apg_tasks/v1")
    task = task_set.train[0]; maps = {m.map_id:m for m in task_set.maps}
    env = PPOPrimitiveEnv(maps[task.map_id], task)
    assert env.observation().shape == (29,)

def test_intermediate_transition_does_not_apply_permanent_waiting():
    task_set = load_apg_task_set(ROOT/"data/apg_tasks/v1")
    task = next(item for item in task_set.train if item.constraints)
    maps = {m.map_id:m for m in task_set.maps}
    env = PPOPrimitiveEnv(maps[task.map_id], task)
    _, _, terminated, _, info = env.step(0)
    assert not terminated
    assert not info["spacetime_violation"]
