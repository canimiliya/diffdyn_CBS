import pytest

from diffguide_cbs.core import State2D
from diffguide_cbs.search import FocalCandidate, build_focal, derive_focal_epsilon


def candidate(node_id: int, f_a: float, *, g: float = 1.0) -> FocalCandidate:
    return FocalCandidate(
        node_id=node_id,
        state_key=(node_id,),
        state=State2D(float(node_id), 0.0, 0.0, 0.0, 0),
        g=g,
        h=f_a - g if f_a >= g and f_a != float("inf") else 0.0,
        anchor_score=f_a,
        insertion_sequence=node_id,
    )


def test_membership_uses_current_minimum_and_boundary_tolerance() -> None:
    snapshot = build_focal(
        [candidate(2, 1.5), candidate(1, 1.0), candidate(3, 1.2)], weight=1.2
    )
    assert snapshot.f_a_min == 1.0
    assert snapshot.threshold == pytest.approx(1.2)
    assert [item.node_id for item in snapshot.focal] == [1, 3]
    assert snapshot.epsilon_f == derive_focal_epsilon(1.0, 1.2)


def test_membership_excludes_nonfinite_anchor_scores_and_empty_open_fails() -> None:
    snapshot = build_focal([candidate(1, 1.0), candidate(2, float("inf"))], weight=1.0)
    assert [item.node_id for item in snapshot.valid_open] == [1]
    with pytest.raises(ValueError, match="empty valid OPEN"):
        build_focal([candidate(1, float("nan"))], weight=1.0)


@pytest.mark.parametrize("weight", [0.0, 0.5, -1.0, float("nan"), float("inf")])
def test_weight_must_be_finite_and_at_least_one(weight: float) -> None:
    with pytest.raises((TypeError, ValueError)):
        build_focal([candidate(1, 1.0)], weight=weight)


def test_focal_rebuild_reflects_new_minimum() -> None:
    before = build_focal([candidate(1, 2.0), candidate(2, 2.5)], weight=1.2)
    after = build_focal([candidate(1, 2.0), candidate(2, 2.4), candidate(3, 1.0)], weight=1.2)
    assert [item.node_id for item in before.focal] == [1]
    assert [item.node_id for item in after.focal] == [3]
