"""Small reusable functions for respiratory sound analysis.

Uses NumPy, pandas, SciPy and FFmpeg (ffprobe/ffmpeg).
Course basis: filtering, local energy, spectral analysis
"""
import json
import subprocess
import numpy as np
import pandas as pd
from scipy import signal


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


def load_onsets(path):
    """Read and validate the new video timestamp format."""
    df = pd.read_csv(path, sep=r'\s+')
    t = df['time_s'].to_numpy(dtype=float)
    if (len(t) < 2 or not np.isfinite(t).all() or t[0] < 0
            or np.any(np.diff(t) <= 0)
            or not np.array_equal(df['cycle'], np.arange(1, len(t)+1))):
        raise ValueError(f'Invalid cycle annotations: {path}')
    return t


def count_windows(times, duration, window_s):
    """Count timestamps in complete, nonoverlapping [start, end) windows."""
    starts = np.arange(int(np.floor(duration/window_s))) * window_s
    ends = starts + window_s
    times = np.sort(np.asarray(times))
    counts = np.searchsorted(times, ends) - np.searchsorted(times, starts)
    return pd.DataFrame({'start_s': starts, 'end_s': ends,
                         'center_s': (starts+ends)/2, 'count': counts,
                         'rr_bpm': counts*60/window_s})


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
