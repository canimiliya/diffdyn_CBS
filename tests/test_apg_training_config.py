import pytest

from diffguide_cbs.apg import (
    APGCurriculumConfig, APGCurriculumStage, APGTrainingConfig,
)


def values():
    return dict(
        config_id="a", learning_rate=1e-3, weight_decay=0., batch_size=4,
        curriculum=APGCurriculumConfig((APGCurriculumStage(4, 2),)),
        temperature=.8, max_gradient_norm=1., validation_interval=1,
        log_interval=1, training_seeds=(1, 2))


def test_valid_training_config() -> None:
    assert APGTrainingConfig(**values()).training_seeds == (1, 2)


@pytest.mark.parametrize("name,value", [
    ("config_id", ""), ("learning_rate", 0), ("learning_rate", True),
    ("weight_decay", -1), ("batch_size", 0), ("temperature", float("nan")),
    ("max_gradient_norm", 0), ("validation_interval", 0), ("log_interval", True),
    ("training_seeds", ()), ("training_seeds", (1, 1)),
    ("training_seeds", (True,)),
])
def test_training_config_rejects_invalid(name, value) -> None:
    with pytest.raises((TypeError, ValueError)):
        APGTrainingConfig(**{**values(), name: value})
