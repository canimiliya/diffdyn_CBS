from diffguide_cbs.core import State2D
from diffguide_cbs.continuation import effective_state_hash


def test_cache_key_reuses_only_identical_effective_queries():
    state = State2D(px=0.0, py=0.0, vx=0.0, vy=0.0, t=0)
    goal = State2D(px=1.0, py=1.0, vx=0.0, vy=0.0, t=0)
    kwargs = dict(
        position_tolerance=0.125, velocity_tolerance=0.25, h_plan=4.0,
        map_hash="map", constraint_hash="constraints", dynamics_hash="dynamics",
        primitive_hash="primitives", quantization_hash="quantization",
    )
    assert effective_state_hash(state=state, goal=goal, **kwargs) == effective_state_hash(
        state=state, goal=goal, **dict(kwargs)
    )
    changed = dict(kwargs, constraint_hash="different-constraints")
    assert effective_state_hash(state=state, goal=goal, **kwargs) != effective_state_hash(
        state=state, goal=goal, **changed
    )
