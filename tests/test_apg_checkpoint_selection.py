import json

import torch

from diffguide_cbs.apg import (
    APGValidationMetrics, choose_best_validation, load_checkpoint, save_checkpoint,
    write_frozen_selection,
)


def metric(update=1, success=.1, goal=.2, position=1., loss=2.):
    return APGValidationMetrics("a", 1, update, loss, loss, 0, 0, 0, 0, 0,
                                success, goal, 0, 0, 0, position, 0)


def test_validation_selection_tie_break_order() -> None:
    assert choose_best_validation((metric(success=.1), metric(success=.2))).success_rate == .2
    assert choose_best_validation((metric(goal=.2), metric(goal=.3))).goal_reach_rate == .3
    assert choose_best_validation((metric(position=2), metric(position=1))).mean_terminal_position_error == 1
    assert choose_best_validation((metric(loss=2), metric(loss=1))).total_loss == 1
    assert choose_best_validation((metric(update=2), metric(update=1))).update_index == 1


def test_checkpoint_round_trip_and_frozen_selection(tmp_path) -> None:
    state = {"weight": torch.tensor([1., 2.])}
    digest = save_checkpoint(
        tmp_path / "best.pt", policy_state=state,
        optimizer_state={"step": 1}, metadata={"dataset_sha256": "abc"})
    loaded = load_checkpoint(tmp_path / "best.pt")
    torch.testing.assert_close(loaded["policy_state"]["weight"], state["weight"])
    assert len(digest) == 64 and loaded["metadata"]["dataset_sha256"] == "abc"
    path = tmp_path / "frozen.json"
    write_frozen_selection(path, {"selected_config_id": "a"})
    assert json.loads(path.read_text())["test_evaluated"] is False
    try:
        write_frozen_selection(path, {"selected_config_id": "b"})
        assert False
    except FileExistsError:
        pass
