def compute_cadence_from_stride_time(stride_time):
    """
    Ước lượng cadence (steps/min) từ stride time (giây).
    stride_time ở đây là chu kỳ cùng chân.
    cadence = 120 / stride_time
    """
    if stride_time is None or stride_time <= 1e-6:
        return None
    return 120.0 / stride_time


def compute_mean_cadence(left_cycle, right_cycle):
    """
    Tính cadence trung bình từ chu kỳ trái/phải.
    """
    cadences = []

    left_cad = compute_cadence_from_stride_time(left_cycle)
    right_cad = compute_cadence_from_stride_time(right_cycle)

    if left_cad is not None:
        cadences.append(left_cad)

    if right_cad is not None:
        cadences.append(right_cad)

    if not cadences:
        return None

    return sum(cadences) / len(cadences)


def compute_symmetry_index(left_value, right_value):
    """
    Symmetry Index (%) theo công thức:
    SI = |L - R| / ((L + R)/2) * 100

    Càng gần 0 càng đối xứng.
    """
    if left_value is None or right_value is None:
        return None

    mean_value = (left_value + right_value) / 2.0
    if abs(mean_value) < 1e-6:
        return None

    return abs(left_value - right_value) / mean_value * 100.0