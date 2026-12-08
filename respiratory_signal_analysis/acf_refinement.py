"""Experimental event-guided ACF peak selection (offline, audio only)."""
import numpy as np
from scipy.signal import find_peaks
from helpers import autocorrelation

# Exploratory decision-rule parameters, not fitted calibration factors.
AGREEMENT_FACTOR = 1.25
HARMONIC_TOL = 0.15
MIN_RELATIVE_HEIGHT = 0.50


def estimate_guided_acf_rate(envelope, fs, event_bpm, lag_range=(0.5, 8.0),
                             agreement_factor=AGREEMENT_FACTOR,
                             harmonic_tol=HARMONIC_TOL,
                             min_relative_height=MIN_RELATIVE_HEIGHT):
    """Return rate, period, ACF height and decision reason.

    Use the original ACF peak unless an event-supported harmonic alternative
    exists. The event rate must come from the independent fixed detector.
    No video timestamps are used.
    """
    lag, ac = autocorrelation(envelope, fs, max_lag_s=lag_range[1])
    peaks, _ = find_peaks(ac)
    max_lag = min(lag_range[1], len(envelope)/(2*fs))
    peaks = peaks[(lag[peaks] >= lag_range[0]) & (lag[peaks] <= max_lag)
                  & (ac[peaks] > 0)]
    if len(peaks) == 0:
        return np.nan, np.nan, np.nan, 'No ACF peak'

    k = peaks[np.argmax(ac[peaks])]
    rr = 60 / lag[k]
    if not np.isfinite(event_bpm) or event_bpm <= 0:
        return rr, lag[k], ac[k], 'No event guide'

    # Symmetric relative agreement: rates within a factor of 1.25.
    if abs(np.log(rr/event_bpm)) <= np.log(agreement_factor):
        return rr, lag[k], ac[k], 'Agreement'

    # Only consider near-integer period multiples or submultiples (2 or 3).
    ratio = lag[peaks] / lag[k]
    ratio = np.maximum(ratio, 1/ratio)
    harmonic = (abs(ratio/2 - 1) <= harmonic_tol) | (abs(ratio/3 - 1) <= harmonic_tol)
    distance = abs(np.log((60/lag[peaks])/event_bpm))
    eligible = harmonic & (ac[peaks] >= min_relative_height*ac[k]) & (distance <= np.log(agreement_factor))
    if not np.any(eligible):
        return rr, lag[k], ac[k], 'Unresolved disagreement'

    alternatives = peaks[eligible]
    # Choose the candidate closest to the event rate; prefer higher ACF on ties.
    j = np.lexsort((-ac[alternatives], distance[eligible]))[0]
    chosen = alternatives[j]
    return 60/lag[chosen], lag[chosen], ac[chosen], 'Harmonic correction'
