def moving_average(data, window_size=5):
    """
    Làm mượt tín hiệu bằng trung bình trượt.
    """
    if len(data) < window_size:
        return list(data)

    smoothed = []
    for i in range(len(data)):
        start = max(0, i - window_size + 1)
        window = data[start:i + 1]
        smoothed.append(sum(window) / len(window))
    return smoothed


def detect_peaks(signal, times, min_interval=0.4, prominence_threshold=None):
    """
    Tìm cực đại cục bộ đơn giản.

    signal: danh sách giá trị tín hiệu
    times: danh sách thời gian tương ứng
    min_interval: khoảng cách thời gian tối thiểu giữa 2 peak
    prominence_threshold: ngưỡng biên độ tối thiểu để loại peak giả
    """
    if len(signal) < 3 or len(signal) != len(times):
        return []

    peak_times = []
    last_peak_time = -1e9

    for i in range(1, len(signal) - 1):
        is_peak = signal[i] > signal[i - 1] and signal[i] > signal[i + 1]
        if not is_peak:
            continue

        if prominence_threshold is not None:
            local_prominence = signal[i] - 0.5 * (signal[i - 1] + signal[i + 1])
            if local_prominence < prominence_threshold:
                continue

        if (times[i] - last_peak_time) >= min_interval:
            peak_times.append(times[i])
            last_peak_time = times[i]

    return peak_times


def compute_cycle_from_peaks(peak_times):
    """
    Chu kỳ = khoảng thời gian giữa 2 peak gần nhất.
    """
    if len(peak_times) < 2:
        return None
    return peak_times[-1] - peak_times[-2]