"""Offline respiratory rate estimation from spirometer audio

"""
import json
import subprocess
import numpy as np
import pandas as pd
from scipy import signal
from scipy.signal import find_peaks

# Parameters selected during the experiments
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
AGREEMENT_FACTOR = 1.25
HARMONIC_TOL = 0.15
MIN_RELATIVE_HEIGHT = 0.50
WINDOW_S = 20
HOP_S = 5
SECONDARY_WINDOW_S = 30



# 1. Audio loading and preprocessing

def load_audio(path):
    """Decode native-rate mono audio to float samples; no peak normalization."""
    path = str(path)
    meta = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'a:0',
        '-show_entries', 'stream=sample_rate,channels', '-of', 'json', path
    ]))['streams'][0]
    fs, channels = int(meta['sample_rate']), int(meta['channels'])
    if channels != 1:
        raise ValueError(f'Expected mono audio, got {channels} channels: {path}')
    # Decode at the original sampling rate.
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', path,
                                   '-map', '0:a:0', '-f', 'f32le', 'pipe:1'])
    x = np.frombuffer(raw, dtype='<f4').copy()
    if not len(x) or not np.isfinite(x).all():
        raise ValueError(f'Empty or invalid audio: {path}')
    return x, fs


def bandpass(x, fs, band, order=3):
    """Offline Butterworth bandpass; order is the design order."""
    sos = signal.butter(order, band, btype='bandpass', fs=fs, output='sos')
    return signal.sosfiltfilt(sos, x)


def local_rms(x, fs, frame_s=0.01, smooth_s=0.35):
    """Frame energy, centered Hann smoothing, then square root.

    Return frame-center times, RMS amplitude and actual envelope sample rate.
    Reflection padding avoids zero-padding attenuation at boundaries.
    """
    n = max(1, round(fs*frame_s))
    # Ignore the final incomplete frame.
    blocks = x[:len(x)//n*n].reshape(-1, n)
    power = np.mean(blocks**2, axis=1, dtype=np.float64)
    env_fs = fs/n
    m = max(3, round(smooth_s*env_fs))
    m += (m % 2 == 0)
    w = np.hanning(m)
    w /= w.sum()
    # Centered smoothing avoids shifting the envelope in time.
    smoothed = np.convolve(np.pad(power, m//2, mode='reflect'), w, mode='valid')
    return (np.arange(len(power))+.5)/env_fs, np.sqrt(np.maximum(smoothed, 0)), env_fs


# 2. Original autocorrelation

def autocorrelation(x, fs, max_lag_s=10):
    """Mean-removed, energy-normalized ACF at nonnegative lags."""
    y = np.asarray(x, dtype=float) - np.mean(x)
    ac = signal.correlate(y, y, mode='full', method='fft')[len(y)-1:]
    n = min(len(ac), int(max_lag_s*fs)+1)
    ac = ac[:n]
    if ac[0] > 0:
        ac = ac/ac[0]
    else:
        ac[:] = np.nan
    return np.arange(n)/fs, ac


def estimate_acf_rate(envelope, fs, lag_range=(0.5, 8.0)):
    """Estimate breaths/min from the strongest positive ACF peak.

    Search only up to half the window length to retain enough overlap.
    Return rate, selected lag and normalized ACF height (NaN if no peak).
    """
    lag, ac = autocorrelation(envelope, fs, max_lag_s=lag_range[1])
    peaks, _ = signal.find_peaks(ac)
    max_lag = min(lag_range[1], len(envelope)/(2*fs))
    peaks = peaks[(lag[peaks] >= lag_range[0]) & (lag[peaks] <= max_lag)
                  & (ac[peaks] > 0)]
    if len(peaks) == 0:
        return np.nan, np.nan, np.nan
    k = peaks[np.argmax(ac[peaks])]
    return 60/lag[k], lag[k], ac[k]


# 3. Acoustic event detection

def detect_breath_peaks(envelope, fs, min_distance_s=1.5,
                        prominence_fraction=0.45, local_window_s=None):
    """Detect dominant acoustic peaks, not necessarily inspiration onsets.

    Compare peak prominence with the 10th-90th percentile amplitude range
    of the whole envelope or a centered local window. Uses audio only.
    Return accepted peak indices and a table of all candidates.
    """
    e = np.asarray(envelope, dtype=float)
    peaks, props = signal.find_peaks(e, distance=max(1, round(min_distance_s*fs)),
                                    prominence=0)
    if local_window_s is None:
        scale = np.full(len(peaks), np.percentile(e, 90)-np.percentile(e, 10))
    else:
        half = max(1, round(local_window_s*fs/2))
        scale = []
        for p in peaks:
            segment = e[max(0, p-half):min(len(e), p+half+1)]
            scale.append(np.percentile(segment, 90)-np.percentile(segment, 10))
        scale = np.asarray(scale)
    prominence = props['prominences']
    relative = np.divide(prominence, scale, out=np.zeros_like(prominence), where=scale > 0)
    accepted = relative >= prominence_fraction
    candidates = pd.DataFrame({'peak_index': peaks, 'prominence': prominence,
                               'relative_prominence': relative, 'accepted': accepted})
    return peaks[accepted], candidates


def suppress_close_peaks(peaks, prominence, min_gap_s, fs):
    """Keep stronger candidates when two peaks are too close.

    min_gap_s may be a scalar or one value per candidate. For a pair,
    use the smaller gap to allow changes in respiratory rate.
    Return positions in the original candidate array, in time order.
    """
    peaks = np.asarray(peaks, dtype=int)
    gap = np.broadcast_to(min_gap_s, peaks.shape)
    kept = []
    for i in np.argsort(-np.asarray(prominence), kind='stable'):
        if all(abs(peaks[i]-peaks[j])/fs >= min(gap[i], gap[j]) for j in kept):
            kept.append(i)
    return np.array(sorted(kept), dtype=int)


def interval_rate(times, start, end):
    """Rate from the median interval with both events in [start, end)."""
    times = np.asarray(times)
    inside = times[(times >= start) & (times < end)]
    return 60 / np.median(np.diff(inside)) if len(inside) >= 2 else np.nan


# 4. Event-guided autocorrelation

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


# 5. Complete pipeline

def analyze_signal(x, fs, duration_s=None, *, use_bandpass=True,
                   use_hybrid=False, use_guided_acf=True,
                   window_s=WINDOW_S, hop_s=HOP_S):
    """Return rate table, acoustic event times (s), and RMS envelope table."""
    x = np.asarray(x)
    if x.ndim != 1 or not np.isfinite(x).all() or fs != FS:
        raise ValueError('Expected finite mono samples at 48 kHz')
    if window_s not in (WINDOW_S, SECONDARY_WINDOW_S):
        raise ValueError('Use a 20 or 30 s window')
    if not np.isfinite(hop_s) or hop_s <= 0 or hop_s > window_s:
        raise ValueError('Hop must be positive and no longer than the window')
    if duration_s is None:
        duration_s = len(x) / fs
    if not np.isfinite(duration_s) or duration_s < window_s or round(duration_s * fs) > len(x):
        raise ValueError('Requested duration must fit the audio and at least one window')

    # Crop, optionally filter, and extract the envelope.
    x = x[:round(duration_s * fs)]
    if use_bandpass:
        x = bandpass(x, fs, BANDPASS_HZ, BANDPASS_ORDER)
    t, e, env_fs = local_rms(x, fs, FRAME_S, SMOOTH_S)

    # Detect candidates and construct the independent fixed event guide.
    peaks, candidates = detect_breath_peaks(
        e, env_fs, MIN_DISTANCE_S, PROMINENCE_FRACTION, LOCAL_WINDOW_S)
    prominence = candidates.loc[candidates.accepted, 'prominence'].to_numpy()
    kept = suppress_close_peaks(peaks, prominence, FIXED_GAP_S, env_fs)
    fixed_events = t[peaks[kept]]
    events = fixed_events

    # Optional hybrid counting: original ACF controls the minimum gap.
    # The guided ACF still uses fixed_events, avoiding circular dependence.
    if use_hybrid:
        n_window = round(ACF_WINDOW_S * env_fs)
        gaps = []
        for p in peaks:
            start = int(np.clip(p - n_window//2, 0, len(e) - n_window))
            _, period, _ = estimate_acf_rate(e[start:start+n_window], env_fs, LAG_RANGE)
            gap = max(MIN_DISTANCE_S, PERIOD_FRACTION * period) if np.isfinite(period) else MIN_DISTANCE_S
            gaps.append(gap)
        kept = suppress_close_peaks(peaks, prominence, gaps, env_fs)
        events = t[peaks[kept]]

    # Estimate rates and counts within complete windows.
    rows = []
    for start in np.arange(0, duration_s - window_s + 1e-9, hop_s):
        end = start + window_s
        segment = e[(t >= start) & (t < end)]
        rr, period, strength = estimate_acf_rate(segment, env_fs, LAG_RANGE)
        count = int(np.sum((events >= start) & (events < end)))
        rate, selected_period, selected_strength = rr, period, strength
        decision = 'Original ACF'
        guide = np.nan
        if use_guided_acf:
            guide = interval_rate(fixed_events, start, end)
            rate, selected_period, selected_strength, decision = estimate_guided_acf_rate(
                segment, env_fs, guide, LAG_RANGE)
        rows.append({
            'window_s': window_s, 'start_s': start, 'end_s': end,
            'center_s': (start + end)/2,
            'acf_bpm': rr, 'acf_period_s': period, 'acf_strength': strength,
            'event_bpm': interval_rate(events, start, end),
            'event_count': count, 'count_bpm': 60*count/window_s,
            'rate_bpm': rate, 'rate_period_s': selected_period,
            'rate_strength': selected_strength, 'decision': decision,
            'guide_event_bpm': guide,
        })
    return pd.DataFrame(rows), events, pd.DataFrame({'time_s': t, 'rms': e})


def analyze_audio(path, duration_s=None, **options):
    """Load a recording and run the complete pipeline."""
    x, fs = load_audio(path)
    return analyze_signal(x, fs, duration_s, **options)

