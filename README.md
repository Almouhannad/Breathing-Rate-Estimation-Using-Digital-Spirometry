# Breathing Rate Estimation Using Digital Spirometry

**Biomedical Signal Processing - Project 6, 2026/27**  
Pázmány Péter Catholic University (PPKE), Faculty of Information Technology and Bionics (ITK)

**Authors:** Almouhannad Hafez, Gergely Fontos, Izel Maria Avila Rodriguez

This project develops an offline respiratory rate (RR) estimator from respiratory audio recorded using a digital spirometer, validates it against manually annotated video measurements, and applies it to the study of respiratory recovery after physical exercise. The input to the estimator is **audio**, not a direct spirometric airflow or volume signal.

The repository preserves the development experiments as well as the final implementation and the reproducible validation and recovery analysis. The primary estimator combines autocorrelation of a local RMS envelope with acoustic event timing to resolve ambiguities caused by multiple acoustic events within a breathing cycle.

**Start here:** [Pipeline documentation](final_pipeline/README.md) · [Technical report](final_pipeline/documentation/pipeline_report.pdf) · [Final validation and recovery notebook](validation_and_recovery_analysis/audio_validation_analysis_v3.ipynb)

## 1. Project objectives and experimental design

1. Investigate the time-domain and frequency-domain characteristics of respiratory audio and develop an estimator using methods covered in the Biomedical Signal Processing course.
2. Evaluate the audio-derived respiratory rate against a video-derived reference, including failure modes and differences in signal quality.
3. Apply the estimator to compare respiratory recovery after two durations of the same exercise and examine repeatability across trials.

Two participants completed three repetitions of each of two jumping-jack conditions (60 s and 120 s), giving 12 trials and 24 paired audio/video recordings. Exercise was paced at a target metronome setting of 120 beats/min. The manipulation was exercise **duration**, not an independently measured physiological intensity.

| Condition | Exercise duration | Trials per participant | Baseline analysis duration | Recovery analysis duration |
| --- | ---: | ---: | ---: | ---: |
| `first` | 60 s | 3 | 60 s | 180 s |
| `second` | 120 s | 3 | 60 s | 180 s |

The baseline and recovery durations in this table are the **nominal analysis durations**; the recordings may contain additional samples. Recovery time is measured from the start of the recovery recording, which follows a short setup delay after exercise cessation. Video annotations mark the onset of inhalation, one timestamp per respiratory cycle.

The [experimental protocol](experimental_protocol/README.md) and its [dated report](experimental_protocol/15112026_protocol_report/report.pdf) document the original planning stage, including provisional timings and exercise choices. The table above describes the experiment used in the analysis, rather than the earlier provisional protocol.

## 2. Repository map

```text
.
├── README.md
├── experimental_protocol/          # Original measurement plan
├── data/                          # Local dataset (not tracked by Git)
│   ├── first/                     # 60 s exercise condition
│   └── second/                    # 120 s exercise condition
├── pilot_experiments/                   # Stage 1: initial count-based pilot experiments
│   └── 01–07 notebooks
├── estimator_development/   # Stage 2: timestamp-based estimator development
│   ├── 01–10 notebooks
│   ├── helpers.py
│   ├── estimator.py
│   ├── acf_refinement.py
│   └── estimator_v2.py
├── final_pipeline/                # Standalone final audio estimator
│   ├── pipeline.py
│   ├── README.md
│   ├── diagram/                   # Pipeline drawings and illustrations
│   └── documentation/            # Technical report, LaTeX source and figures
├── labeler/                       # Supporting manual video annotation tools
│   ├── breath_labeler.html
│   ├── breath_labeler.py
│   └── README.md
└── validation_and_recovery_analysis/
    ├── run_pipeline.py             # Batch processing of all recordings
    ├── audio_validation_analysis_v3.ipynb
    └── Breathing rate during recovery from exercise results.docx
```

The two development directories represent successive stages of the project: `pilot_experiments/` contains the first investigations using coarse breath-count labels, while `estimator_development/` contains the later investigations using individual inhalation onset timestamps. Neither directory is needed to run the standalone final estimator or the final evaluation notebook.

| If you want to… | Start with |
| --- | --- |
| Reproduce the final evaluation and recovery analysis | [`audio_validation_analysis_v3.ipynb`](validation_and_recovery_analysis/audio_validation_analysis_v3.ipynb) |
| Estimate RR from one audio recording | [`final_pipeline/pipeline.py`](final_pipeline/pipeline.py) |
| Understand the final algorithm and parameters | [`final_pipeline/README.md`](final_pipeline/README.md) |
| Understand the design decisions and development history | [`pipeline_report.pdf`](final_pipeline/documentation/pipeline_report.pdf) |
| Follow the experiments in chronological order | [`pilot_experiments/`](pilot_experiments/) → [`estimator_development/`](estimator_development/) |
| Annotate a new reference video manually | [`labeler/`](labeler/) |

## 3. Installation

### 3.1 Clone the repository and create an environment

Python **3.12** is recommended (the analysis notebook metadata records Python 3.12). Install Git and Python, then run:

```bash
git clone https://github.com/Almouhannad/Breathing-Rate-Estimation-Using-Digital-Spirometry.git
cd Breathing-Rate-Estimation-Using-Digital-Spirometry
python -m venv .venv
```

Activate the virtual environment:

```bash
# Linux / macOS (bash or zsh)
source .venv/bin/activate
```

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Install the Python dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
# Or install the dependencies directly:
# python -m pip install numpy scipy pandas matplotlib jupyterlab ipykernel nbconvert
```

| Dependency | Purpose |
| --- | --- |
| NumPy | Numerical operations and array processing |
| SciPy | Filtering, peak detection, ACF, spectral analysis, statistics and curve fitting |
| pandas | Dataset manifests, labels, window-level estimates and result tables |
| Matplotlib | Figures and signal/recovery visualizations |
| JupyterLab / IPykernel | Interactive notebook execution |

Only NumPy, SciPy and pandas are required by the standalone estimator (in addition to FFmpeg and FFprobe for file decoding). The additional packages are needed for notebook-based analysis. Select the virtual environment's Python interpreter when opening notebooks (for example, in VS Code or JupyterLab). The `BSP-ITK` kernel name in the saved metadata does not require an environment with that exact name.

### 3.2 Install FFmpeg (required)

The code calls the **FFmpeg and FFprobe executables** through Python's `subprocess` module. FFprobe reads the native sampling rate and channel count; FFmpeg decodes audio to floating-point PCM samples without resampling or peak normalization. A Python package named `ffmpeg` or `ffmpeg-python` does not replace these executables.

Install FFmpeg using a package manager or a build from [ffmpeg.org](https://ffmpeg.org/download.html):

```bash
# Ubuntu / Debian
sudo apt update && sudo apt install ffmpeg

# Fedora
sudo dnf install ffmpeg
# If unavailable, use your distribution's supported FFmpeg package source.

# macOS (Homebrew)
brew install ffmpeg
```

On Windows, download an FFmpeg build, extract it, and add its `bin` directory to the `PATH` environment variable. Alternatively, install it with `winget install --id Gyan.FFmpeg -e` where Winget is available. Restart your terminal or notebook application after changing PATH.

Verify both programs from the same environment used to launch Jupyter:

```bash
ffmpeg -version
ffprobe -version
python -c "import shutil; print(shutil.which('ffmpeg')); print(shutil.which('ffprobe'))"
```

Both Python checks should return executable paths, not `None`. The input audio must already be mono at 48,000 Hz; the final estimator rejects incompatible input rather than silently resampling it.

### 3.3 Optional tools

- A modern browser for `breath_labeler.html`, or [mpv](https://mpv.io/) for the Python labeler on a compatible system (see Section 8). Neither is required to reproduce the final analysis with existing labels.
- [diagrams.net](https://www.diagrams.net/) to edit the `.drawio` source.
- A LaTeX installation (e.g. TeX Live or MiKTeX, with `latexmk`) to rebuild the technical/protocol reports. Their existing PDFs can be read without LaTeX.

## 4. Dataset setup

The raw recordings and labels are stored separately from the public Git repository; the root `data/` directory is excluded by `.gitignore`. Obtain the dataset from the project team through the approved sharing channel. Audio and video contain potentially identifying information; do not redistribute recordings without the participants' consent.

Place the **contents of the dataset** in a directory called `data` at the repository root, not in a notebook folder or an extra nested `data/data/` directory. Preserve the directory names, case, and file names exactly:

```text
data/
├── first/
│   ├── Fonti/
│   │   ├── 01/
│   │   │   ├── before/
│   │   │   │   ├── fonti_01_01_b.mp3
│   │   │   │   ├── fonti_01_01_b.MOV
│   │   │   │   └── fonti_01_01_b_labels.txt
│   │   │   └── after/
│   │   │       ├── fonti_01_01_a.mp3
│   │   │       ├── fonti_01_01_a.MOV
│   │   │       └── fonti_01_01_a_labels.txt
│   │   ├── 02/ ...
│   │   └── 03/ ...
│   └── Izel/ ...
└── second/
    ├── Fonti/ ...
    └── Izel/ ...
```

Every combination of session (`first`, `second`), participant (`Fonti`, `Izel`), trial (`01`, `02`, `03`) and phase (`before`, `after`) must be present. The corresponding filenames use the pattern `<participant>_<session>_<trial>_<phase>`:

| Component | Convention |
| --- | --- |
| Participant in filename | `fonti` or `izel` (lowercase) |
| Session ID | `01` = first / 60 s; `02` = second / 120 s |
| Trial ID | `01`, `02`, `03` |
| Phase | `b` = before (baseline); `a` = after (recovery) |
| `.mp3` | Respiratory audio, native 48 kHz mono |
| `.MOV` | Reference video for manual annotation |
| `_labels.txt` | Inhalation onset timestamps from the corresponding video |

For example, `data/second/Izel/03/after/izel_02_03_a.mp3` is the recovery recording of Izel's third 120-s trial. Its label file has the same stem followed by `_labels.txt`.

The final evaluation requires 24 MP3 files and their 24 matching label files. Videos are needed only to inspect or recreate the manual annotations. The label files are tab-separated and use the following format (illustrative values):

```text
cycle	time_s	time_hms
1	1.234	00:00:01.234
2	4.200	00:00:04.200
3	7.350	00:00:07.350
```

`time_s` is the timestamp in seconds from the start of the video. Timestamps must be finite, strictly increasing and nonnegative, with at least two per file. The analysis supports a global or recording-specific audio–video offset; zero offset is the default assumption, not a measured synchronization accuracy.

## 5. Reproduce the final results

**The final notebook is the main entry point.** It discovers the project root, validates the expected file manifest, recomputes the audio rates from the raw recordings, loads the video labels, and runs the validation and recovery analyses. There is no need to run the earlier notebooks or manually provide a precomputed `audio_rates.csv`.

From the repository root with the environment activated:

```bash
python -m jupyter lab
```

Open [`validation_and_recovery_analysis/audio_validation_analysis_v3.ipynb`](validation_and_recovery_analysis/audio_validation_analysis_v3.ipynb), select the installed Python kernel, inspect Section 1 (Configuration), and use **Restart Kernel and Run All Cells**.

The same notebook can be executed non-interactively from the repository root:

```bash
python -m jupyter nbconvert --to notebook --execute \
  --ExecutePreprocessor.timeout=-1 \
  --output audio_validation_analysis_v3.executed.ipynb \
  validation_and_recovery_analysis/audio_validation_analysis_v3.ipynb
```

(On Windows PowerShell, enter the command on one line rather than using `\` as a line continuation.)

### 5.1 Analysis settings

| Notebook setting | Value / role |
| --- | --- |
| `DURATION_MODE` | `full` in the supplied updated notebook; `nominal` crops to 60 s baseline and 180 s recovery |
| `EVAL_HOP_S` | 20 s; select non-overlapping windows for agreement metrics |
| `MIN_COVERAGE` | 0.8; minimum valid video-interval coverage |
| `AV_OFFSET_S` | 0.0 s; optional global synchronization offset |
| `AV_OFFSET_PER_FILE` | Optional per-recording offset overrides |
| `PHYS_SOURCE` | `audio` by default for detailed recovery analysis; `video` available for comparison |
| `SAVE_FIGS` | `True`; save report figures |

**Duration convention:** use the same duration mode when comparing runs. With 20 s windows and a 5 s hop, nominal mode yields 504 complete sliding windows (9 baseline and 33 recovery windows per trial) and 144 non-overlapping evaluation windows before reference exclusions. The supplied notebook's saved full-recording output contains 553 sliding windows, including 144 on the non-overlapping evaluation grid. Full mode can include time beyond the nominal protocol and may change recovery features. The acoustic-feature section additionally caps its analyzed duration at 180 s per recording. Do not mix results obtained under different duration settings without documenting the difference.

### 5.2 Generated files

| Output | Location |
| --- | --- |
| Window-level audio rates and metadata | `audio_rates.csv` at the repository root (regenerated on every notebook run) |
| Validation and recovery tables | Notebook output cells |
| Report-ready figures | `validation_and_recovery_analysis/figures/audio/` (PNG and PDF when `SAVE_FIGS=True`) |

To regenerate just the audio table without executing the notebook, use this command **from the repository root**:

```bash
python -c "from pathlib import Path; from validation_and_recovery_analysis.run_pipeline import build_audio_rates; build_audio_rates(Path.cwd(), 'full')"
```

Replace `full` with `nominal` for cropped recordings. This command calls the batch-processing function directly with the correct project root. The current script's direct command-line entry point resolves its own directory as the root, so use the function invocation above unless that entry point has been corrected.

## 6. Final respiratory rate pipeline

![Overview of the respiratory rate estimation pipeline](final_pipeline/diagram/overview.png)

The implementation is located in [`final_pipeline/pipeline.py`](final_pipeline/pipeline.py) and does not import the development notebooks or their helper modules. Video labels are not used in audio-rate inference; they are used separately to evaluate it.

### 6.1 Signal processing stages

1. **Audio decoding and preprocessing.** Decode the native-rate mono audio and optionally crop to the requested duration; retain original amplitude scaling. Apply an optional third-order-design Butterworth bandpass (100–1600 Hz) using forward–backward zero-phase filtering.
2. **Envelope extraction.** Calculate mean-square amplitude in non-overlapping 10 ms frames (480 samples). Smooth frame power with a normalized 350 ms Hann window and reflection padding, then take the square root. The resulting RMS envelope is sampled at 100 Hz.
3. **Periodicity estimation.** Compute the mean-removed, energy-normalized ACF in each complete analysis window. Select the strongest eligible positive local maximum between 0.5 and 8 s, additionally limited to half the window length. Convert its lag into RR using `60 / period`.
4. **Acoustic event detection.** Identify envelope peaks at least 1.5 s apart and retain peaks with prominence at least 45% of the local 10th–90th percentile range (8 s neighborhood). Suppress weaker nearby peaks using a fixed 2 s separation. The median interval between events within a window provides the event guide.
5. **Event-guided ACF selection.** If the initial ACF rate and guide disagree by more than a symmetric factor of 1.25, test alternative positive ACF peaks. An alternative must have a lag ratio within 15% of 2 or 3 relative to the original lag, at least 50% of the original peak height, and a rate within a factor of 1.25 of the guide. Select the candidate with the smallest absolute log-rate ratio to the guide, breaking ties by ACF height. If none qualifies or the guide is missing, retain the original estimate. If no eligible original ACF peak exists, return `NaN`.
6. **Window-level outputs.** Return the selected and original ACF rates, event-interval and event-count rates, selection diagnostics, acoustic event times, and the RMS envelope. Rates are associated with window centers.

An optional period-aware event-spacing mode is retained for comparison. Its minimum separation is `max(1.5, 0.65 × local ACF period)` seconds (1.5 s fallback). The ACF guide always uses fixed-spacing events to avoid circular dependence. The optional hybrid mode is disabled in the reported primary configuration.

### 6.2 Selected configuration

| Parameter | Value |
| --- | --- |
| Sampling rate | 48,000 Hz |
| Bandpass | Enabled, 100–1600 Hz, order 3 (design order) |
| RMS frames / Hann smoothing | 10 ms / 350 ms |
| Envelope sampling rate | 100 Hz |
| Primary window / trend hop | 20 s / 5 s |
| Non-overlapping evaluation hop | 20 s |
| Secondary window option | 30 s |
| ACF lag range | 0.5–8 s, bounded by half the window |
| Candidate minimum distance / fixed gap | 1.5 s / 2 s |
| Local prominence fraction / neighborhood | 0.45 / 8 s |
| Event guidance | Enabled |
| Agreement factor / harmonic tolerance / relative peak height | 1.25 / 15% / 0.50 |
| Hybrid event spacing | Disabled |

### 6.3 Run the estimator on one recording

Run this example in Python from the repository root (or in a notebook whose import path includes the repository root):

```python
from final_pipeline.pipeline import analyze_audio

rates, events, envelope = analyze_audio(
    "data/first/Fonti/01/after/fonti_01_01_a.mp3",
    duration_s=180,
    use_bandpass=True,
    use_guided_acf=True,
    use_hybrid=False,
    window_s=20,
    hop_s=5,
)

print(rates[["center_s", "rate_bpm", "acf_bpm", "event_bpm", "decision"]])
print("Total acoustic events:", len(events))
```

For already decoded 48 kHz mono samples, use `analyze_signal(x, fs, ...)` with the same options. Omit `duration_s` to analyze the full input, or set `hop_s=20` for a non-overlapping evaluation grid. Only complete windows are returned. The estimator is offline (non-causal filtering and centered processing).

| Returned object / field | Description |
| --- | --- |
| `rates` | DataFrame with one row per complete window |
| `rate_bpm` | Primary selected ACF estimate (guided by default) |
| `acf_bpm` | Original strongest-peak ACF estimate |
| `event_bpm` | Rate from median within-window acoustic event intervals |
| `count_bpm` | Rate from the number of acoustic events per window |
| `acf_period_s`, `acf_strength` | Original ACF lag and normalized peak height |
| `rate_period_s`, `rate_strength` | Selected ACF lag and peak height |
| `guide_event_bpm`, `decision` | Fixed-event guide and decision reason |
| `events` | Array of detected acoustic peak timestamps, not necessarily inhalation onsets |
| `envelope` | DataFrame containing `time_s` and `rms` |

Do not sum counts across overlapping windows to obtain a recording-level event count. Use `len(events)` instead.

See the [detailed pipeline diagram](final_pipeline/diagram/detailed.png), [synthetic example](final_pipeline/diagram/synthetic-example.png), [editable drawing](final_pipeline/diagram/breathing-rate-pipeline.drawio), and [technical report](final_pipeline/documentation/pipeline_report.pdf) for additional explanations.

## 7. Development experiments and analysis notebooks

### 7.1 Stage 1 - initial pilot experiments (`pilot_experiments/`)

These notebooks investigate the raw signal and compare initial methods using the first Izel baseline/recovery pair. The initial reference consisted of breath counts in consecutive 10 s windows, rather than individual onset timestamps.

| Notebook | Purpose |
| --- | --- |
| [01_data_exploration](pilot_experiments/01_data_exploration.ipynb) | Audio metadata, waveform, signal statistics, Welch PSD and time–frequency inspection |
| [02_filter_design](pilot_experiments/02_filter_design.ipynb) | Butterworth bandpass candidates, frequency responses and retained signal power |
| [03_envelope_extraction](pilot_experiments/03_envelope_extraction.ipynb) | RMS, local energy and Hilbert envelope comparisons; smoothing sensitivity |
| [04_respiratory_event_detection](pilot_experiments/04_respiratory_event_detection.ipynb) | Initial envelope peak detection and breath-count errors |
| [05_spectral_rate_estimation](pilot_experiments/05_spectral_rate_estimation.ipynb) | Frequency-domain and autocorrelation-based periodicity estimation |
| [06_calibrated_event_counting](pilot_experiments/06_calibrated_event_counting.ipynb) | Baseline-derived event-count calibration and its limitations |
| [07_parameter_sensitivity](pilot_experiments/07_parameter_sensitivity.ipynb) | Sensitivity to detection and calibration parameters |

The pilot experiments motivated the transition to individual inhalation onset annotations, which provide a more informative reference for investigating missed events, multiple acoustic events and periodicity errors.

**Historical reproducibility:** notebooks 04–07 expect the original pilot count-label CSVs `data/first/Izel/01/before/izel_01_01_b.csv` and `data/first/Izel/01/after/izel_01_01_a.csv`, with columns `start_time`, `end_time` and `breath_count`. These files are not part of the current timestamp-label dataset layout. Restore the original CSVs to reproduce the historical results exactly. New counts derived from the later annotations can support a new analysis but need not match the original counts. This does not affect the final analysis workflow.

### 7.2 Stage 2 - estimator development (`estimator_development/`)

The second series uses timestamp-based labels. It develops a more robust estimator, evaluates a frozen original configuration on other trials, investigates its failures, and introduces the event-guided correction.

| Notebook | Purpose |
| --- | --- |
| [01_cycle_exploration](estimator_development/01_cycle_exploration.ipynb) | Respiratory cycle exploration using onset timestamps and acoustic signals |
| [02_acf_rate_estimation](estimator_development/02_acf_rate_estimation.ipynb) | Windowed ACF estimation and comparison with video-derived periods |
| [03_respiratory_event_detection](estimator_development/03_respiratory_event_detection.ipynb) | Local prominence-based acoustic event detection |
| [04_period_aware_event_detection](estimator_development/04_period_aware_event_detection.ipynb) | Fixed versus locally adaptive peak separation |
| [05_estimator_robustness](estimator_development/05_estimator_robustness.ipynb) | Sensitivity to preprocessing and estimator settings |
| [06_final_estimator](estimator_development/06_final_estimator.ipynb) | Freeze the original estimator before testing on other trials |
| [07_independent_validation](estimator_development/07_independent_validation.ipynb) | Evaluate the frozen original estimator on ten other trials |
| [08_acf_failure_analysis](estimator_development/08_acf_failure_analysis.ipynb) | Examine harmonic ambiguities and other ACF failures |
| [09_event_guided_acf](estimator_development/09_event_guided_acf.ipynb) | Develop the constrained event-guided ACF peak selection |
| [10_guided_acf_reevaluation](estimator_development/10_guided_acf_reevaluation.ipynb) | Re-evaluate the refined estimator and compare configurations |

Supporting modules: `helpers.py` contains shared signal-processing and reference utilities; `estimator.py` contains the original frozen estimator; `acf_refinement.py` implements harmonic-aware peak selection; `estimator_v2.py` integrates the refinement. The standalone implementation in `final_pipeline/pipeline.py` consolidates the selected processing stages.

The independent-validation stage applies to the **original frozen estimator**, not to the final guided estimator, which was subsequently refined using observations from the dataset. The final dataset evaluation is retrospective.

### 7.3 Running the development notebooks

These notebooks use paths such as `Path('../data/first/Fonti/01')` and, in Stage 2, import helper modules from their own directory. Keep both notebook directories directly under the repository root and execute each notebook with its own directory as the working directory. For example, from the root:

```bash
cd estimator_development
python -m jupyter lab
```

Open the desired notebook and run its cells from top to bottom. Start in `pilot_experiments/` instead for the first series. The final evaluation notebook has its own root-discovery logic (Section 5).

### 7.4 Final validation and recovery analysis

[`audio_validation_analysis_v3.ipynb`](validation_and_recovery_analysis/audio_validation_analysis_v3.ipynb) is the consolidated analysis, with the following sections:

| Sections | Analysis |
| --- | --- |
| 1–2 | Configuration, dataset manifest, regenerate window-level estimates and load onset labels |
| 3 | Internal agreement between audio estimator paths and ACF decision diagnostics |
| 4–6 | Video-derived reference, estimator accuracy, Bland–Altman agreement and recording-level time courses |
| 7 | Compare physiological outcomes derived independently from audio rates and video references |
| 8 | Detailed recovery analysis: baseline-relative changes, peak timing, duration effects, repeatability, variability and signal quality |
| 9 | Acoustic RMS, per-breath energy and power, Welch PSD, band powers, spectrograms and exploratory rate–energy analysis |
| 10 | Interpretation guide and limitations |

#### Video reference and agreement

The reference rate is computed from consecutive annotated onset intervals. Each interval's rate (`60 / interval duration`) is weighted by its temporal overlap with the evaluation window. Intervals outside 0.6–1.7 times the centered seven-interval running median are flagged as suspicious and omitted. At least 80% of the window must be covered by valid intervals. This reference-quality rule may also exclude genuine respiratory variability.

The four estimator paths are compared on the non-overlapping 20 s grid using MAE, RMSE, bias, MAPE, availability, proportions within ±1 and ±2 breaths/min, concordance correlation coefficient (CCC), and gross multiplicative errors (operationally defined as estimate/reference ≥1.6 or ≤0.625). Bland–Altman limits of agreement account for repeated windows grouped by recording. The results are descriptive given the small participant sample.

#### Recovery analysis

Recovery is expressed relative to the median baseline RR of the same trial. Overlapping 20 s windows advancing every 5 s are used for time courses. The analysis computes early, peak and late baseline-relative rate changes, time to peak, integrated signed excess breaths, and exploratory recovery-time and post-peak decay measures. Full mode uses the available complete windows, so the late window need not be exactly 160–180 s.

Section 8 applies additional **audio-only** temporal outlier screening when `PHYS_SOURCE='audio'`: within each recording, estimates ≥1.6 or ≤0.625 times their centered five-window running median are masked (minimum three observations). This is separate from the primary estimator and its video-based validation; it does not replace estimates with video values. The saved analysis removed 12 of 551 finite audio estimates for this part. Section 7 compares audio and video before this extra screening. The screening may also remove genuine rate changes.

Section 9 revisits the raw audio and uses the video onsets to define individual breath intervals for acoustic feature analysis. It examines baseline-relative intensity and spectral changes, in addition to RR. Acoustic energy and power are **uncalibrated proxies**, not direct measurements of airflow, tidal volume or minute ventilation; the combined rate–energy index is exploratory. This label-dependent feature analysis is distinct from the label-free RR estimator.

## 8. Manual video annotation tools

[`labeler/`](labeler/) contains lightweight, AI-assisted utilities created to mark the videos manually. They are supporting tools for producing reference data, not automatic breath detectors or part of the audio estimation algorithm.

**Browser version:** open `labeler/breath_labeler.html` locally in a modern browser, load a supported video, press `m` at each inhalation onset, and download the resulting `_labels.txt` file. Existing labels can be loaded for review. The browser processes video locally; playback depends on supported codecs. Frame stepping uses the configured FPS (30 by default).

**Python version:** the supplied `breath_labeler.py` uses Python's standard library and mpv's Unix-domain socket IPC. On a compatible Unix-like system with `mpv` on PATH, run from the root:

```bash
python labeler/breath_labeler.py "data/first/Fonti/01/before/fonti_01_01_b.MOV"
```

It accepts files or a directory of videos, writes labels beside each video, and resumes existing marks. The browser version is recommended on Windows because the supplied Python implementation uses Unix-domain sockets; older instructions mentioning `MPV_PATH` do not match this version of the script.

| Key | Action |
| --- | --- |
| `m` | Mark the inhalation onset |
| `u` | Undo last mark |
| `Space` | Play / pause |
| `,` / `.` | Step back / forward |
| Left / right arrow | Seek 5 s |
| `[` / `]` | Adjust playback speed |
| `q` | Finish current video / proceed to next |

The output format is shared between the two tools. Millisecond timestamp formatting does not imply millisecond annotation or synchronization accuracy. The labels already supplied with the dataset can be used without rerunning either tool.

## 9. Main findings

The saved final analysis contains 142 valid non-overlapping evaluation windows out of 144. All four estimator paths produced estimates on these windows. The reference rates ranged from 14.7 to 29.6 breaths/min.

| Estimator | MAE (bpm) | RMSE (bpm) | Bias (bpm) | Within ±2 bpm | Gross errors |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Event-guided ACF (primary)** | **0.81** | 2.59 | **−0.09** | **95.07%** | 3 |
| Original ACF | 3.33 | 7.98 | +1.94 | 83.80% | 21 |
| Event intervals | 1.04 | **2.02** | −0.52 | 87.32% | **0** |
| Event count | 2.27 | 3.28 | −1.43 | 60.56% | 2 |

The guided approach reduced MAE by approximately 76% relative to the original ACF, with a MAPE of 3.53% and 90.14% of estimates within ±1 bpm. Its 19 corrections improved the absolute error in all 19 corrected evaluation windows in this dataset. Event intervals nevertheless achieved a lower RMSE and no gross errors, showing a trade-off between typical accuracy and robustness to rare large errors. Performance also depended on the participant (MAE 0.25 bpm for Fonti and 1.39 bpm for Izel).

![Final estimator agreement](final_pipeline/documentation/assets/06_final_agreement.png)

The recovery analysis suggests a larger and more persistent baseline-relative RR response after the 120 s exercise condition in both participants. The observed recovery trajectories were not consistently monotonic, with delayed peaks and substantial variation in baseline and response between trials. These are exploratory within-participant observations, not evidence of a universal physiological response or a clinical validation of the estimator.

For details on algorithm development and numerical results, see the [technical report](final_pipeline/documentation/pipeline_report.pdf) and the [final analysis notebook](validation_and_recovery_analysis/audio_validation_analysis_v3.ipynb).

## 10. Reproducibility and limitations

The final workflow is designed to regenerate the audio rate table, validation results and figures from the original MP3 files and supplied onset annotations. To document an exact run, retain the repository commit, dataset/annotation version, duration mode, synchronization offsets, and Python and FFmpeg versions. For example:

```bash
git rev-parse HEAD
python --version
python -m pip freeze
ffmpeg -version
```

The early count-based experiments require their historical pilot CSVs as explained in Section 7.1. The final evaluation does not depend on these files. The main limitations are the two-participant sample, retrospective evaluation of the guided estimator, uncertain manual annotation and synchronization, possible harmonic errors, fixed event spacing near higher rates, and the temporal resolution of 20 s analysis windows. The setup delay also prevents direct observation of the immediate response after exercise. The project is for educational and exploratory research purposes, not clinical use.

## 11. Troubleshooting

| Problem | What to check |
| --- | --- |
| `FileNotFoundError` for recordings or labels | Place `data/` at the repository root and preserve names and capitalization. Check whether a historical notebook requires the original CSV labels. |
| `ffmpeg` or `ffprobe` not found | Install the executables and add their directory to PATH; restart Jupyter or the IDE. |
| `ModuleNotFoundError: final_pipeline` | Run from the repository root or use the final notebook's root discovery. |
| `ModuleNotFoundError: helpers` | Execute the Stage 2 notebook from `estimator_development/`. |
| Expected 48 kHz mono audio | Check the original file and metadata; do not silently substitute resampled/stereo recordings. |
| Different window counts or recovery outcomes | Check `DURATION_MODE`, label version and synchronization offsets; restart and run all cells. |
| Missing report figures | Confirm `SAVE_FIGS=True` and that the analysis directory is writable. |

---

Developed as part of the Biomedical Signal Processing course at PPKE-ITK. See the project reports for scientific background, references and detailed discussion.
