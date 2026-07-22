from diffguide_cbs.core import State2D
from diffguide_cbs.search import FocalCandidate, build_focal


def make_candidate(node_id: int, f_a: float) -> FocalCandidate:
    return FocalCandidate(
        node_id=node_id,
        state_key=(node_id,),
        state=State2D(float(node_id), 0.0, 0.0, 0.0, 0),
        g=f_a,
        h=0.0,
        anchor_score=f_a,
        insertion_sequence=node_id,
    )


def reference_membership(
    candidates: list[FocalCandidate], weight: float
) -> tuple[float, float, tuple[int, ...]]:
    valid = sorted(
        (item for item in candidates if item.anchor_score == item.anchor_score),
        key=lambda item: item.node_id,
    )
    f_a_min = min(item.anchor_score for item in valid)
    threshold = weight * f_a_min
    epsilon = 8.0 * 2.220446049250313e-16 * max(1.0, abs(f_a_min), abs(threshold))
    focal = tuple(
        item.node_id
        for item in valid
        if item.anchor_score <= threshold + epsilon
    )
    return f_a_min, threshold, focal


def test_production_membership_matches_independent_reference() -> None:
    candidates = [
        make_candidate(4, 1.50),
        make_candidate(2, 1.00),
        make_candidate(3, 1.20),
        make_candidate(1, 1.25),
    ]
    expected_min, expected_threshold, expected_ids = reference_membership(candidates, 1.2)
    snapshot = build_focal(candidates, weight=1.2)
    assert snapshot.f_a_min == expected_min
    assert snapshot.threshold == expected_threshold
    assert tuple(item.node_id for item in snapshot.focal) == expected_ids
