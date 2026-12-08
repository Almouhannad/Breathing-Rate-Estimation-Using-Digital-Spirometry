# Final respiratory estimation pipeline

`pipeline.py` contains all signal processing steps developed in notebooks 01-10 of the `respiratory_signal_analysis` folder. It is independent of the notebook directory and requires no video labels or calibration during estimation.

## Pipeline

```mermaid
flowchart TD
    A[48 kHz mono audio] --> B[Optional bandpass: 100-1600 Hz]
    B --> C[Local RMS envelope]
    C --> D[Windowed autocorrelation]
    C --> E[Local prominence peak detection]
    E --> F[Fixed 2 s peak separation]
    F --> G[Fixed event interval guide]
    D --> H[Original or event-guided ACF selection]
    G --> H
    H --> I[Respiratory rate]
    E --> J[Fixed or adaptive peak separation]
    D -. Original local ACF for adaptive gap .-> J
    J --> K[Acoustic event times and breath count]
```

### 1. Audio acquisition and filtering

Decode mono audio at 48 kHz using FFmpeg. Crop to the nominal duration (60 s baseline or 180 s recovery in the experiments). Optionally apply a zero-phase Butterworth bandpass (100-1600 Hz, design order 3). Do not normalize the audio amplitude (we might need those differences to study the recovery behavior).

### 2. Envelope extraction

Calculate mean squared amplitude in non-overlapping 10 ms frames. Smooth the frame power with a normalized 350 ms Hann window, using reflection padding, then take the square root:

$$
p[k]=\frac{1}{480}\sum_{n=0}^{479}x[480k+n]^2,\qquad e[k]=\sqrt{(p*h)[k]}.
$$

The resulting envelope has a sampling rate of 100 Hz and represents acoustic activity.

### 3. Autocorrelation

Remove the mean from the envelope within each analysis window and compute its energy-normalized autocorrelation:

$$
r[\ell]=\frac{\sum_{k=0}^{N-1-\ell}y[k]y[k+\ell]}{\sum_{k=0}^{N-1}y[k]^2},\qquad y[k]=e[k]-\bar e.
$$

Search for positive local maxima at lags of 0.5-8 s (up to half the window length). The original estimator selects the strongest peak. Convert its lag in seconds to breaths/min: $RR=60/T$.

### 4. Event detection

Find acoustic peaks at least 1.5 s apart. Accept peaks with prominence at least $0.45(Q_{90}-Q_{10})$, where the percentiles are calculated in a centered 8 s neighborhood. Suppress weaker accepted peaks that are too close to stronger ones.

- Fixed separation: 2 s.
- Optional hybrid separation: $d_i=\max(1.5,0.65\widehat T_i)$, using the original ACF period in a local 20 s window. Use the smaller of the two gaps when comparing a pair of peaks. If ACF fails, use 1.5 s.

The retained peaks provide acoustic event times, counts and a median-interval rate. They are not necessarily inspiration onsets.

### 5. Event-guided ACF

Inhalation and exhalation can produce two similar acoustic events per cycle. The strongest ACF peak can therefore correspond to half a cycle or multiple cycles.

The fixed detector supplies an independent interval-based rate, $RR_{event}=60/\operatorname{median}(\Delta t_i)$, using events within the current window. When the original ACF and event rates disagree by more than a factor of 1.25, look for an alternative ACF peak that meets all three conditions:

- Lag ratio relative to the original peak is within 15% of 2 or 3 (larger lag divided by smaller lag).
- ACF height is at least 50% of the original peak height.
- Candidate rate is within a factor of 1.25 of the event rate.

Choose the eligible candidate minimizing $|\ln(RR_j/RR_{event})|$, breaking ties with ACF height. Otherwise retain the original rate. A missing ACF peak yields NaN. The guide always uses fixed events, even when hybrid counting is enabled, to avoid circular dependence.

### 6. Windowing and outputs

Use complete 20 s windows with a 5 s hop for plotting recovery trends. Use a 20 s hop for non-overlapping evaluation. The 30 s alternative is retained. All windows are half-open intervals `[start, end)` and rates are assigned to their centers. No estimate is generated for a partial window.

## Usage

Dependencies: NumPy, pandas, SciPy and FFmpeg (including ffprobe on PATH).

From the repository root:

```python
from final_pipeline.pipeline import analyze_audio

rates, events, envelope = analyze_audio(
    'data/first/Fonti/01/after/fonti_01_01_a.mp3',
    duration_s=180,
    use_bandpass=True,
    use_guided_acf=True,
    use_hybrid=False,
    window_s=20,
    hop_s=5,
)

print(rates[['center_s', 'rate_bpm', 'event_count']])
print('Total detected events:', len(events))
```

For already loaded mono floating-point samples, use `analyze_signal(x, fs, ...)` with the same options.

| Option | Default | Description |
|---|---|---|
| `duration_s` | Full audio | Nominal analysis duration |
| `use_bandpass` | `True` | Enable 100-1600 Hz filtering |
| `use_guided_acf` | `True` | Enable harmonic-aware ACF selection |
| `use_hybrid` | `False` | Enable adaptive rather than fixed event separation |
| `window_s` | `20` | Window duration (20 or 30 s) |
| `hop_s` | `5` | Window step in seconds; use `window_s` for non-overlapping windows |

All algorithm constants are at the top of `pipeline.py`. The defaults reproduce the selected recovery configuration; other options are available for comparison. Arbitrary new settings have not been evaluated.

### Returned values

- `rates`: DataFrame with window timestamps, `rate_bpm` (selected ACF), `acf_bpm` (original ACF), `event_bpm` (median event interval rate), `event_count`, `count_bpm`, selected and original ACF lags/heights, `guide_event_bpm` and the selection `decision`.
- `events`: NumPy array of acoustic peak timestamps in seconds. Use `len(events)` for total count, not the sum of overlapping window counts.
- `envelope`: DataFrame with `time_s` and `rms`.

Undefined rates are NaN. Agreement between methods is not a guarantee of accuracy.

## Limitations

The pipeline is offline and was studied on only two participants. Fixed 2 s separation may suppress genuine events at higher rates. Incorrect event guidance, coughing and weak periodicity can cause large errors. Audio-video alignment is uncertain.