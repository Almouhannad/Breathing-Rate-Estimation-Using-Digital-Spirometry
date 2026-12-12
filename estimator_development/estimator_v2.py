"""Optional event-guided ACF extension of the frozen estimator.

The original estimator.py and acf_refinement.py remain unchanged.
The guide always uses fixed events, even when hybrid counting is enabled.
"""
from estimator import (estimate_recording, estimate_windows as original_windows,
                       WINDOW_S, LAG_RANGE, MIN_DISTANCE_S, PROMINENCE_FRACTION,
                       LOCAL_WINDOW_S, FIXED_GAP_S)
from helpers import detect_breath_peaks, suppress_close_peaks, interval_rate
from acf_refinement import estimate_guided_acf_rate


def estimate_windows(t, e, env_fs, events, duration_s, window_s=WINDOW_S,
                     use_guided_acf=False):
    """Return original estimates and the selected ACF rate (rate_bpm).

    Original event counts are preserved. The optional guided ACF is independent
    of the hybrid flag because its guide is reconstructed with a fixed gap.
    """
    results = original_windows(t, e, env_fs, events, duration_s, window_s)
    results['rate_bpm'] = results.acf_bpm
    results['rate_period_s'] = results.acf_period_s
    results['rate_strength'] = results.acf_strength
    results['decision'] = 'Original ACF'
    if not use_guided_acf:
        return results

    peaks, candidates = detect_breath_peaks(
        e, env_fs, MIN_DISTANCE_S, PROMINENCE_FRACTION, LOCAL_WINDOW_S)
    prominence = candidates.loc[candidates.accepted, 'prominence'].to_numpy()
    kept = suppress_close_peaks(peaks, prominence, FIXED_GAP_S, env_fs)
    fixed_events = t[peaks[kept]]

    # Do not use the possibly ACF-dependent event times as the guide.
    for i, r in results.iterrows():
        mask = (t >= r.start_s) & (t < r.end_s)
        guide = interval_rate(fixed_events, r.start_s, r.end_s)
        rr, period, strength, reason = estimate_guided_acf_rate(
            e[mask], env_fs, guide, LAG_RANGE)
        results.loc[i, ['rate_bpm', 'rate_period_s', 'rate_strength']] = [rr, period, strength]
        results.loc[i, 'guide_event_bpm'] = guide
        results.loc[i, 'decision'] = reason
    return results
