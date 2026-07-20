import json

import pytest

from diffguide_cbs.apg import freeze_preregistration, repair_validation_key


def test_preregistration_is_immutable(tmp_path):
    path = tmp_path / "candidates.json"
    freeze_preregistration(path, {"candidate": "R1"})
    assert json.loads(path.read_text())["preregistration_sha256"]
    with pytest.raises(FileExistsError):
        freeze_preregistration(path, {"candidate": "R2"})


def test_validation_key_prefers_safety_before_position():
    base = dict(success_rate=.2, goal_reach_rate=.3,
                space_time_violation_rate=0., total_loss=1., update_index=10)
    safe = {**base, "static_violation_rate": .1,
            "mean_terminal_position_error": 2.}
    unsafe = {**base, "static_violation_rate": .2,
              "mean_terminal_position_error": 1.}
    assert repair_validation_key(safe) < repair_validation_key(unsafe)
