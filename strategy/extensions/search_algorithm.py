from typing import List, Tuple, Union, Sequence
import numpy as np


class StabilityType:
    ABSOLUTE_DEVIATION = "absolute_deviation"
    PERCENTAGE_DEVIATION = "percentage_deviation"
    STANDARD_DEVIATION = "standard_deviation"


def log(text: str, verbose: bool) -> None:
    if verbose:
        print(text)


def find_stable_plateaus(
    performance_data: Sequence[float],
    stability_type: StabilityType,
    stability_threshold: float,
) -> List[Tuple[int, int]]:
    """Find stable performance plateaus in the given performance data."""
    stable_regions = []
    start_index = 0
    std_dev = np.std(performance_data)

    for i in range(1, len(performance_data) - 1):
        prev_diff = np.abs(performance_data[i] - performance_data[i - 1])
        next_diff = np.abs(performance_data[i + 1] - performance_data[i])

        if stability_type is StabilityType.ABSOLUTE_DEVIATION:
            if prev_diff <= stability_threshold and next_diff <= stability_threshold:
                continue
        elif stability_type is StabilityType.PERCENTAGE_DEVIATION:
            prev_diff = np.abs(
                (performance_data[i] - performance_data[i - 1])
                / performance_data[i - 1]
            )
            next_diff = np.abs(
                (performance_data[i + 1] - performance_data[i]) / performance_data[i]
            )
            if prev_diff <= stability_threshold and next_diff <= stability_threshold:
                continue
        elif stability_type is StabilityType.STANDARD_DEVIATION:
            if (
                prev_diff <= stability_threshold * std_dev
                and next_diff <= stability_threshold * std_dev
            ):
                continue

        if i - start_index > 1:
            stable_regions.append((start_index, i))
        start_index = i + 1

    if len(performance_data) - start_index > 1:
        stable_regions.append((start_index, len(performance_data) - 1))

    return stable_regions


def search_optimal_parameter_from_plateaus(
    parameter_data: Sequence[Union[int, float]],
    performance_data: Sequence[float],
    stable_region: Tuple[int, int],
) -> Tuple[Union[int, float], float]:
    """Searches for the optimal parameter value within a stable plateau."""
    start_idx, end_idx = stable_region
    performance_data_region = performance_data[start_idx:end_idx]
    optimal_param_idx = np.argmax(performance_data_region) + start_idx
    optimal_param = parameter_data[optimal_param_idx]
    max_performance_metric = np.max(performance_data_region)
    return optimal_param, max_performance_metric


def search_optimal_parameter_from_default(
    parameter_data: Sequence[Union[int, float]],
    performance_data: Sequence[float],
    default_param: Union[int, float],
) -> Tuple[Union[int, float], float]:
    """Searches for the optimal parameter value using the default parameter."""
    param_values = np.array(parameter_data)
    default_param_idx = np.where(param_values == default_param)[0][0]
    default_performance_metric = performance_data[default_param_idx]
    return default_param, default_performance_metric


def search_optimal_parameter_from_peak(
    parameter_data: Sequence[Union[int, float]], performance_data: Sequence[float]
) -> Tuple[Union[int, float], float]:
    """Searches for the optimal parameter value using the peak performance."""
    peak_performance_idx = np.argmax(performance_data)
    optimal_param = parameter_data[peak_performance_idx]
    peak_performance_metric = performance_data[peak_performance_idx]
    return optimal_param, peak_performance_metric


def search_optimal_parameter(
    parameter_data: Sequence[Union[int, float]],
    performance_data: Sequence[float],
    stability_type: StabilityType = StabilityType.PERCENTAGE_DEVIATION,
    stability_threshold: float = 0.1,
    peak_search: bool = False,
    default_param: Union[int, float] = None,
    verbose: bool = False,
) -> Tuple[List, Union[int, float], float]:
    """Searches for the optimal parameter value."""
    for param, metric in zip(parameter_data, performance_data):
        format_param = f"{float(param):.2f}" if isinstance(param, float) else param
        log(f"{format_param} --> {metric:.4f}", verbose)

    stable_regions = find_stable_plateaus(
        performance_data, stability_type, stability_threshold
    )

    if stable_regions:
        log(f"Stable regions found: {stable_regions}", verbose)
        optimal_param_value = None
        optimal_performance_metric = 0
        for region in stable_regions:
            param, metric = search_optimal_parameter_from_plateaus(
                parameter_data, performance_data, region
            )
            if metric > optimal_performance_metric:
                optimal_param_value = param
                optimal_performance_metric = metric
    else:
        log(f"No stable regions found", verbose)
        if peak_search:
            (
                optimal_param_value,
                optimal_performance_metric,
            ) = search_optimal_parameter_from_peak(parameter_data, performance_data)
        else:
            (
                optimal_param_value,
                optimal_performance_metric,
            ) = search_optimal_parameter_from_default(
                parameter_data, performance_data, default_param
            )

    log(f"Optimal parameter: {optimal_param_value}", verbose)
    log(f"Optimal performance metric: {optimal_performance_metric:.4f}", verbose)

    return stable_regions, optimal_param_value, optimal_performance_metric
