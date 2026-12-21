"""LoRA/QLoRA plan validation tests."""
import pytest

from adapter_training_plan import AdapterTrainingPlan


def test_lora_plan():
    plan = AdapterTrainingPlan(model_id="example/model", dataset_id="dataset-v1").validate()
    assert plan["method"] == "lora"
    assert plan["quantization_bits"] is None
    assert plan["effective_batch_size"] == 8
    assert plan["status"] == "validated_plan_only"


def test_qlora_plan():
    plan = AdapterTrainingPlan(model_id="example/model", dataset_id="dataset-v1", method="qlora").validate()
    assert plan["quantization_bits"] == 4
    assert plan["requires_gpu_worker"] is True


@pytest.mark.parametrize("changes", [
    {"rank": 3},
    {"alpha": 2},
    {"dropout": 1.0},
    {"learning_rate": 0.1},
    {"epochs": 0},
    {"batch_size": 0},
    {"max_sequence_length": 64},
    {"dataset_id": ""},
    {"model_id": ""},
])
def test_invalid_config(changes):
    with pytest.raises(ValueError):
        AdapterTrainingPlan(**({"model_id": "example/model", "dataset_id": "dataset-v1"} | changes)).validate()
