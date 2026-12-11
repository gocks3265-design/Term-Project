import argparse
import csv
from io import BytesIO, StringIO
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
import numpy as np
import soundfile as sf


# Add (audio path, start in seconds, target duration in seconds) for each song.
TRACKS = [
    (
        Path.home() / "Downloads" / (
            "Chopin_-_Impromptu_No._4_in_C-sharp_minor,_Op._66_"
            "'Fantaisie-Impromptu'_(Frank_Levy).flac"
        ),
        9.0,
        8.0,
    ),
    (Path.home() / "Downloads" / "Sousa's__The_Stars_and_Stripes_Forever__-_United_States_Marine_Band_(2017).ogg", 4.0, 8.0),
]

SEARCH_SECONDS = 1.25
FADE_LENGTHS_MS = (0, 20, 150, 300)
REPETITIONS = 4


def detect_onsets(samples, sample_rate):
    hop = round(0.01 * sample_rate)
    blocks = samples[:len(samples) // hop * hop].reshape(-1, hop, samples.shape[1])
    rms = np.sqrt(np.mean(blocks ** 2, axis=(1, 2)))
    rise = np.maximum(np.diff(rms, prepend=rms[0]), 0)
    threshold = max(np.quantile(rise, 0.8), rise.max() * 0.04)
    peaks = np.flatnonzero(
        (rise[1:-1] > threshold)
        & (rise[1:-1] >= rise[:-2])
        & (rise[1:-1] > rise[2:])
    ) + 1

    spaced_peaks = []
    for peak in peaks:
        if not spaced_peaks or peak - spaced_peaks[-1] >= 8:
            spaced_peaks.append(peak)
        elif rise[peak] > rise[spaced_peaks[-1]]:
            spaced_peaks[-1] = peak

    return np.asarray(spaced_peaks, dtype=int) * hop


def make_loop(segment, fade_frames):
    if fade_frames == 0:
        return np.concatenate([segment] * REPETITIONS, axis=0)

    fade_in = np.linspace(0.0, 1.0, fade_frames)[:, None]
    seam = segment[-fade_frames:] * (1.0 - fade_in) + segment[:fade_frames] * fade_in
    middle = segment[fade_frames:-fade_frames]
    parts = [segment[:fade_frames]]
    for _ in range(REPETITIONS - 1):
        parts.extend((middle, seam))
    parts.extend((middle, segment[-fade_frames:]))
    return np.concatenate(parts, axis=0)


def save_wav(path, samples, sample_rate):
    with BytesIO() as buffer:
        sf.write(buffer, samples, sample_rate, format="WAV", subtype="PCM_16")
        data = buffer.getvalue()
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)


def save_variants(folder, label, segment, sample_rate):
    save_wav(folder / f"{label}_sample.wav", segment, sample_rate)
    for fade_ms in FADE_LENGTHS_MS:
        fade_frames = round(fade_ms * sample_rate / 1000)
        loop = make_loop(segment, fade_frames)
        save_wav(folder / f"{label}_{fade_ms}ms.wav", loop, sample_rate)


def measure_seam(onsets, end, reference_gap, sample_rate):
    # At 0 ms fade, the next copy's first onset occurs at end + onsets[0].
    last_onset = onsets[onsets < end][-1]
    seam_gap = end + onsets[0] - last_onset
    error_percent = 100 * abs(seam_gap - reference_gap) / reference_gap
    return float(seam_gap / sample_rate * 1000), float(error_percent)


def save_rhythm_comparison(results, comparisons):
    if not comparisons:
        return

    fig = Figure(figsize=(max(7, len(comparisons) * 2), 4.5), layout="constrained")
    FigureCanvasAgg(fig)
    ax = fig.subplots()
    positions = np.arange(len(comparisons))
    width = 0.34

    with (results / "rhythm_comparison.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("track", "cut", "end_seconds", "reference_gap_ms",
                         "seam_gap_ms", "rhythm_error_percent"))
        for index, (track, reference_ms, cuts) in enumerate(comparisons):
            for label, end, seam_ms, error in cuts:
                writer.writerow((track, label, round(end, 4), round(reference_ms, 3),
                                 round(seam_ms, 3), round(error, 3)))

    for label, offset, color in (("fixed", -width / 2, "#456AA0"),
                                 ("auto", width / 2, "#D27B35")):
        errors = [{cut[0]: cut[3] for cut in cuts}.get(label, np.nan)
                  for _, _, cuts in comparisons]
        bars = ax.bar(positions + offset, errors, width, label=label.title(), color=color)
        ax.bar_label(bars, fmt="%.1f%%", padding=3)

    ax.set_xticks(positions, [track.split("_", 1)[0][:24] for track, _, _ in comparisons])
    ax.set_ylabel("Seam rhythm error (%)")
    ax.set_title("Fixed vs. automatic cut (0 ms crossfade)")
    ax.margins(y=0.18)
    ax.legend()
    fig.savefig(results / "rhythm_comparison.png", dpi=160)


def process_track(path, start_seconds, target_seconds, results):
    with sf.SoundFile(path) as audio:
        sample_rate = audio.samplerate
        start = round(start_seconds * sample_rate)
        target = round(target_seconds * sample_rate)
        search = round(SEARCH_SECONDS * sample_rate)
        fade = max(2, round(max(FADE_LENGTHS_MS) * sample_rate / 1000))
        if start < 0 or target <= 2 * fade or start + target > audio.frames:
            raise ValueError("Start or duration falls outside the audio.")
        audio.seek(start)
        samples = audio.read(target + search + round(0.1 * sample_rate), always_2d=True)

    onsets = detect_onsets(samples, sample_rate)
    first_intervals = np.diff(onsets[:5])
    candidates = []
    for index, onset in enumerate(onsets):
        end = onset - round(0.01 * sample_rate)
        if abs(end - target) > search or end <= 2 * fade:
            continue

        count = min(len(first_intervals), index)
        if count == 0:
            continue
        ending_intervals = np.diff(onsets[index - count:index + 1])
        rhythm_error = float(np.mean(
            np.abs(ending_intervals - first_intervals[:count]) / first_intervals[:count]
        ))
        distance = abs(end - target) / search
        score = rhythm_error + 0.2 * distance
        candidates.append((score, end, rhythm_error, distance))

    candidates.sort()
    folder = results / f"{path.stem[:45]}_{start_seconds:g}s_{target_seconds:g}s"
    folder.mkdir(parents=True, exist_ok=True)
    with StringIO(newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("end_seconds", "score", "rhythm_error", "target_distance"))
        for score, end, rhythm_error, distance in candidates:
            writer.writerow((round(start_seconds + end / sample_rate, 4), score,
                             rhythm_error, distance))

        csv_data = file.getvalue().encode("utf-8")

    csv_path = folder / "candidates.csv"
    if not csv_path.exists() or csv_path.read_bytes() != csv_data:
        csv_path.write_bytes(csv_data)

    save_variants(folder, "fixed", samples[:target], sample_rate)
    reference_gap = np.median(first_intervals) if len(first_intervals) else None
    cuts = []
    if reference_gap is not None and onsets[0] < target:
        seam_ms, error = measure_seam(onsets, target, reference_gap, sample_rate)
        cuts.append(("fixed", start_seconds + target / sample_rate, seam_ms, error))

    if not candidates:
        print(f"{path.name} | No suitable automatic end. Saved fixed variants.")
        return (path.name, reference_gap / sample_rate * 1000, cuts) if cuts else None

    _, best_end, _, _ = candidates[0]
    save_variants(folder, "auto", samples[:best_end], sample_rate)

    print(f"{path.name} | fixed {start_seconds + target / sample_rate:.3f}s"
          f" | auto {start_seconds + best_end / sample_rate:.3f}s"
          f" | {len(candidates)} candidates")
    seam_ms, error = measure_seam(onsets, best_end, reference_gap, sample_rate)
    cuts.append(("auto", start_seconds + best_end / sample_rate, seam_ms, error))
    return path.name, reference_gap / sample_rate * 1000, cuts


def main():
    parser = argparse.ArgumentParser(description="Compare fixed and automatic audio loops.")
    parser.add_argument("--track", nargs=3, action="append",
                        metavar=("FILE", "START", "DURATION"))
    args = parser.parse_args()
    tracks = args.track or TRACKS
    results = Path(__file__).with_name("loop_comparison")
    failed = False
    comparisons = []
    for filename, start, duration in tracks:
        try:
            comparison = process_track(Path(filename), float(start), float(duration), results)
            if comparison is not None:
                comparisons.append(comparison)
        except (OSError, ValueError, RuntimeError) as error:
            print(f"{filename}: {error}")
            failed = True
    save_rhythm_comparison(results, comparisons)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())

