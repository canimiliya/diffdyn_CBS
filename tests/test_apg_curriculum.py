import pytest

from diffguide_cbs.apg import APGCurriculum, APGCurriculumConfig, APGCurriculumStage


def test_curriculum_boundaries_and_post_schedule_semantics() -> None:
    curriculum = APGCurriculum(APGCurriculumConfig((
        APGCurriculumStage(4, 2),
        APGCurriculumStage(8, 3),
        APGCurriculumStage(16, 1),
    )))
    assert [curriculum.decision_horizon(i) for i in range(8)] == [4, 4, 8, 8, 8, 16, 16, 16]
    assert curriculum.config.total_scheduled_updates == 6
    assert curriculum.config.min_decision_horizon == 4
    assert curriculum.config.max_decision_horizon == 16
    boundary = curriculum.progress(2)
    assert (boundary.stage_index, boundary.stage_start_update,
            boundary.stage_end_update_exclusive, boundary.stage_update_index) == (1, 2, 5, 0)
    final = curriculum.progress(7)
    assert final.is_final_stage and final.schedule_complete
    assert final.stage_update_index == 2
    assert final.stage_end_update_exclusive == 6


def test_curriculum_is_stateless_and_deterministic() -> None:
    curriculum = APGCurriculum(APGCurriculumConfig((APGCurriculumStage(4, 2),)))
    assert curriculum.progress(9) == curriculum.progress(9)
    assert not hasattr(curriculum, "update_index")


@pytest.mark.parametrize("horizon,updates", [(0, 1), (1, 0), (True, 1), (1, 1.5)])
def test_stage_rejects_invalid_values(horizon: object, updates: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        APGCurriculumStage(horizon, updates)  # type: ignore[arg-type]


def test_config_and_update_index_validation() -> None:
    with pytest.raises(ValueError):
        APGCurriculumConfig(())
    with pytest.raises(TypeError):
        APGCurriculumConfig([APGCurriculumStage(1, 1)])  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        APGCurriculumConfig((APGCurriculumStage(4, 1), APGCurriculumStage(4, 1)))
    curriculum = APGCurriculum(APGCurriculumConfig((APGCurriculumStage(1, 1),)))
    for value in (-1, 1.5, True):
        with pytest.raises((TypeError, ValueError)):
            curriculum.progress(value)  # type: ignore[arg-type]
