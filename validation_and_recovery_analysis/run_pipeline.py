"""Build the window-level audio rate table from the repository data directory."""
from pathlib import Path
import argparse
import shutil

import pandas as pd
from final_pipeline.pipeline import load_audio, analyze_signal, FS


def recording_manifest(project):
    project = Path(project)
    rows = []
    for session, session_id, exercise_s in [('first', '01', 60), ('second', '02', 120)]:
        for participant in ['Fonti', 'Izel']:
            for trial in ['01', '02', '03']:
                for phase, folder, nominal_s in [('b', 'before', 60), ('a', 'after', 180)]:
                    rec = f'{participant.lower()}_{session_id}_{trial}_{phase}'
                    directory = Path('data') / session / participant / trial / folder
                    rows.append(dict(rec=rec, subject=participant.lower(), exercise_s=exercise_s,
                                     rep=int(trial), phase=phase, nominal_s=nominal_s,
                                     audio_rel=directory / f'{rec}.mp3',
                                     label_rel=directory / f'{rec}_labels.txt'))
    manifest = pd.DataFrame(rows)
    missing = [str(p) for col in ['audio_rel', 'label_rel'] for p in manifest[col]
               if not (project / p).is_file()]
    if missing:
        raise FileNotFoundError('Missing required dataset files:\n' + '\n'.join(missing))
    return manifest


def build_audio_rates(project, duration_mode='nominal', *, manifest=None):
    """Recompute the CSV using the final, bandpassed, fixed-event guided estimator."""
    project = Path(project)
    if duration_mode not in ('nominal', 'full'):
        raise ValueError('duration_mode must be nominal or full')
    for exe in ('ffmpeg', 'ffprobe'):
        if shutil.which(exe) is None:
            raise RuntimeError(f'{exe} must be installed and on PATH')
    if manifest is None:
        manifest = recording_manifest(project)
    tables = []
    for r in manifest.itertuples(index=False):
        x, fs = load_audio(project / r.audio_rel)
        duration_s = float(r.nominal_s) if duration_mode == 'nominal' else len(x) / fs
        if fs != FS or len(x) < round(duration_s * fs):
            raise ValueError(f'Expected 48 kHz audio covering {duration_s:g} s: {r.audio_rel}')
        rates, events, _ = analyze_signal(
            x, fs, duration_s=duration_s, use_bandpass=True,
            use_guided_acf=True, use_hybrid=False, window_s=20, hop_s=5,
        )
        rates = rates.assign(file=r.audio_rel.name, subject=r.subject,
                             exercise_s=r.exercise_s, rep=r.rep, phase=r.phase,
                             duration_s=duration_s, total_events=len(events))
        tables.append(rates)
        del x
    audio = pd.concat(tables, ignore_index=True)
    audio.to_csv(project / 'audio_rates.csv', index=False)
    return audio


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--duration-mode', choices=['nominal', 'full'], default='nominal')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    audio = build_audio_rates(root, args.duration_mode)
    print(f'Wrote audio_rates.csv ({len(audio)} windows, {audio.file.nunique()} recordings).')
