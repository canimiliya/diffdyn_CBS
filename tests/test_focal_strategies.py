import random

from diffguide_cbs.core import State2D
from diffguide_cbs.search import (
    FocalCandidate,
    FocalStrategy,
    build_focal,
    select_focal_candidate,
)


def candidate(
    node_id: int,
    *,
    f_a: float = 1.0,
    insertion: int | None = None,
    geometry: float = 0.0,
    risk: float = 0.0,
) -> FocalCandidate:
    return FocalCandidate(
        node_id=node_id,
        state_key=(node_id,),
        state=State2D(float(node_id), 0.0, 0.0, 0.0, 0),
        g=1.0,
        h=0.0,
        anchor_score=f_a,
        insertion_sequence=node_id if insertion is None else insertion,
        geometry_score=geometry,
        constraint_risk_score=risk,
    )


def test_fifo_geometry_constraint_and_anchor_compatible_keys() -> None:
    items = [
        candidate(3, insertion=1, geometry=2.0, risk=0.5),
        candidate(2, insertion=0, geometry=1.0, risk=0.8),
        candidate(1, insertion=2, geometry=1.0, risk=0.1),
    ]
    snapshot = build_focal(items, weight=1.0)
    assert select_focal_candidate(snapshot, strategy=FocalStrategy.FIFO)[0].node_id == 2
    assert select_focal_candidate(snapshot, strategy=FocalStrategy.GEOMETRY)[0].node_id == 2
    assert select_focal_candidate(snapshot, strategy=FocalStrategy.CONSTRAINT_RISK)[0].node_id == 1
    assert select_focal_candidate(snapshot, strategy=FocalStrategy.ANCHOR_COMPATIBLE)[0].node_id == 1


def test_random_uses_explicit_local_seed_and_stable_candidates() -> None:
    items = [candidate(index) for index in range(5)]
    first = build_focal(items, weight=1.5)
    second = build_focal(items, weight=1.5)
    rng_a = random.Random(17)
    rng_b = random.Random(17)
    sequence_a = [select_focal_candidate(first, strategy="random", rng=rng_a)[0].node_id for _ in range(8)]
    sequence_b = [select_focal_candidate(second, strategy="random", rng=rng_b)[0].node_id for _ in range(8)]
    assert sequence_a == sequence_b
