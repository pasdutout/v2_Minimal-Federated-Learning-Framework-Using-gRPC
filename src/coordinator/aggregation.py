from collections.abc import Iterable

from src.models.training_result import TrainingResult


def sample_weighted_average(results: Iterable[TrainingResult]) -> float:
    result_list = tuple(results)
    if not result_list:
        raise ValueError("At least one training result is required")

    total_samples = sum(result.sample_count for result in result_list)
    if total_samples <= 0:
        raise ValueError("Total sample count must be positive")

    weighted_sum = sum(
        result.local_parameter * result.sample_count for result in result_list
    )
    return weighted_sum / total_samples
