from t205_helpers import tiny_system


def test_tiny_training_records_initial_periodic_best_and_final() -> None:
    _, _, trainer = tiny_system(updates=4)
    result = trainer.train()
    assert result.parameters_changed
    assert len(result.training_metrics) == 4
    assert result.validation_metrics[0].update_index == 0
    assert result.final_validation.update_index == 4
    assert result.best_validation in result.validation_metrics
