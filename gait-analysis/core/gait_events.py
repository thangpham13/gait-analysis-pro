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


def detect_troughs(signal, times, min_interval=0.4, prominence_threshold=None):
    """
    Tìm cực tiểu cục bộ đơn giản (dùng để xác định toe-off).

    Logic giống detect_peaks nhưng đảo chiều so sánh:
    một điểm là trough nếu thấp hơn cả 2 điểm lân cận.

    signal: danh sách giá trị tín hiệu
    times: danh sách thời gian tương ứng
    min_interval: khoảng cách thời gian tối thiểu giữa 2 trough
    prominence_threshold: ngưỡng biên độ tối thiểu để loại trough giả
    """
    if len(signal) < 3 or len(signal) != len(times):
        return []

    trough_times = []
    last_trough_time = -1e9

    for i in range(1, len(signal) - 1):
        is_trough = signal[i] < signal[i - 1] and signal[i] < signal[i + 1]
        if not is_trough:
            continue

        if prominence_threshold is not None:
            local_prominence = 0.5 * (signal[i - 1] + signal[i + 1]) - signal[i]
            if local_prominence < prominence_threshold:
                continue

        if (times[i] - last_trough_time) >= min_interval:
            trough_times.append(times[i])
            last_trough_time = times[i]

    return trough_times


def compute_cycle_from_peaks(peak_times):
    """
    Chu kỳ = khoảng thời gian giữa 2 peak gần nhất.
    """
    if len(peak_times) < 2:
        return None
    return peak_times[-1] - peak_times[-2]


def compute_phase_durations(peak_times, trough_times):
    """
    Tính stance/swing của chu kỳ bước gần nhất đã hoàn thành.

    Quy ước:
    - peak (ankle x đạt cực đại) = heel-strike, bắt đầu giai đoạn STANCE.
    - trough (ankle x đạt cực tiểu) = toe-off, bắt đầu giai đoạn SWING.
    - Một chu kỳ hoàn chỉnh: peak_truoc -> trough -> peak_sau.

    Args:
        peak_times: list thời gian các heel-strike đã phát hiện
        trough_times: list thời gian các toe-off đã phát hiện

    Returns:
        dict {
            "cycle_time": float,
            "stance_time": float,
            "swing_time": float,
            "stance_percent": float,
            "swing_percent": float,
        }
        hoặc None nếu chưa đủ dữ liệu để xác định một chu kỳ hoàn chỉnh.
    """
    if len(peak_times) < 2 or len(trough_times) < 1:
        return None

    # Tìm chu kỳ hoàn chỉnh gần nhất nhất có chứa đúng 1 trough nằm giữa
    for i in range(len(peak_times) - 1, 0, -1):
        peak_before = peak_times[i - 1]
        peak_after = peak_times[i]

        candidates = [t for t in trough_times if peak_before < t < peak_after]
        if not candidates:
            continue

        trough_time = candidates[0]
        cycle_time = peak_after - peak_before
        stance_time = trough_time - peak_before
        swing_time = peak_after - trough_time

        if cycle_time <= 1e-6:
            return None

        return {
            "cycle_time": cycle_time,
            "stance_time": stance_time,
            "swing_time": swing_time,
            "stance_percent": stance_time / cycle_time * 100.0,
            "swing_percent": swing_time / cycle_time * 100.0,
        }

    return None


def get_current_phase_label(peak_times, trough_times):
    """
    Trả về pha hiện tại của chân ("STANCE" hoặc "SWING") dựa trên
    sự kiện gần nhất đã phát hiện (peak hay trough xảy ra sau cùng).

    Returns:
        "STANCE", "SWING", hoặc None nếu chưa có sự kiện nào.
    """
    last_peak = peak_times[-1] if peak_times else None
    last_trough = trough_times[-1] if trough_times else None

    if last_peak is None and last_trough is None:
        return None

    # Nếu peak xảy ra sau trough gần nhất (hoặc chưa có trough nào)
    # -> đang trong giai đoạn STANCE (vừa heel-strike, chưa toe-off)
    if last_trough is None or (last_peak is not None and last_peak > last_trough):
        return "STANCE"

    return "SWING"