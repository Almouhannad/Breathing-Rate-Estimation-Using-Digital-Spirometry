"""Frozen offline respiratory estimator

Methods: autocorrelation, local energy, event detection
Dependencies: NumPy, pandas, SciPy (see helpers.py)
"""
import numpy as np
import pandas as pd
from helpers import (bandpass, local_rms, estimate_acf_rate, detect_breath_peaks,
                     suppress_close_peaks, interval_rate)

FS = 48_000
BANDPASS_HZ = (100, 1600)
BANDPASS_ORDER = 3
FRAME_S = 0.01
SMOOTH_S = 0.35
LAG_RANGE = (0.5, 8.0)
MIN_DISTANCE_S = 1.5
PROMINENCE_FRACTION = 0.45
LOCAL_WINDOW_S = 8.0
FIXED_GAP_S = 2.0
ACF_WINDOW_S = 20
PERIOD_FRACTION = 0.65
WINDOW_S = 20
HOP_S = 5
SECONDARY_WINDOW_S = 30


def estimate_recording(x, fs, duration_s, use_hybrid=False, use_bandpass=False):
    """Return the envelope and acoustic event times for the nominal recording.

    use_hybrid=False: fixed 2 s minimum separation (default).
    use_hybrid=True: adaptive separation based on local ACF periods.
    use_bandpass=False: raw audio (default).
    use_bandpass=True: zero-phase Butterworth bandpass (100-1600 Hz).
    """
    if fs != FS:
        raise ValueError(f'Expected {FS} Hz, got {fs} Hz')
    n = round(duration_s * fs)
    if len(x) < n or n < fs * WINDOW_S:
        raise ValueError('Recording is too short for the specified duration')

    x = x[:n]
    if use_bandpass:
        x = bandpass(x, fs, BANDPASS_HZ, order=BANDPASS_ORDER)

    # No amplitude normalization
    t, e, env_fs = local_rms(x, fs, FRAME_S, SMOOTH_S)
    peaks, candidates = detect_breath_peaks(
        e, env_fs, MIN_DISTANCE_S, PROMINENCE_FRACTION, LOCAL_WINDOW_S)
    prominence = candidates.loc[candidates.accepted, 'prominence'].to_numpy()
    if use_hybrid:
        # Estimate the local period around each accepted peak
        n_window = round(ACF_WINDOW_S * env_fs)
        gaps = []
        for p in peaks:
            start = int(np.clip(p - n_window//2, 0, len(e) - n_window))
            _, period, _ = estimate_acf_rate(e[start:start+n_window], env_fs, LAG_RANGE)
            # Fall back to the initial minimum distance if ACF fails
            gap = max(MIN_DISTANCE_S, PERIOD_FRACTION * period) if np.isfinite(period) else MIN_DISTANCE_S
            gaps.append(gap)
    else:
        gaps = FIXED_GAP_S

    kept = suppress_close_peaks(peaks, prominence, gaps, env_fs)
    return t, e, env_fs, t[peaks[kept]]


def estimate_windows(t, e, env_fs, events, duration_s, window_s=WINDOW_S):
    """Rate and event count in complete windows, starting at time zero."""
    if window_s not in (WINDOW_S, SECONDARY_WINDOW_S):
        raise ValueError('Use the frozen primary or secondary window length')
    rows = []
    for start in np.arange(0, duration_s - window_s + 1e-9, HOP_S):
        end = start + window_s
        mask = (t >= start) & (t < end)
        rr, period, strength = estimate_acf_rate(e[mask], env_fs, LAG_RANGE)
        count = np.sum((events >= start) & (events < end))
        rows.append({'window_s': window_s, 'start_s': start, 'end_s': end,
                     'center_s': (start + end)/2, 'acf_bpm': rr,
                     'acf_period_s': period, 'acf_strength': strength,
                     'event_bpm': interval_rate(events, start, end),
                     'event_count': int(count), 'count_bpm': 60*count/window_s})
    return pd.DataFrame(rows)