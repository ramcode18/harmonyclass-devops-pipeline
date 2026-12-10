from collections import Counter
from pathlib import Path
import re

import audioread
import librosa
import numpy as np


class AudioAnalysisError(Exception):
    pass


SOLFEGE_PITCH_CLASSES = {
    "DO": 0,
    "RE": 2,
    "MI": 4,
    "FA": 5,
    "SOL": 7,
    "SO": 7,
    "LA": 9,
    "TI": 11,
    "SI": 11,
}


def _expected_pitch(note):
    normalized = note.strip().upper()
    if normalized in SOLFEGE_PITCH_CLASSES:
        return SOLFEGE_PITCH_CLASSES[normalized], None
    match = re.fullmatch(r"([A-G])([#B]?)(-?\d+)?", normalized)
    if not match:
        return None
    pitch_class = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[
        match.group(1)
    ]
    if match.group(2) == "#":
        pitch_class += 1
    elif match.group(2) == "B":
        pitch_class -= 1
    pitch_class %= 12
    octave = match.group(3)
    midi_note = (int(octave) + 1) * 12 + pitch_class if octave is not None else None
    return pitch_class, midi_note


def _dominant_note(values):
    if not values:
        return None
    return Counter(values).most_common(1)[0][0]


def _pitch_event_times(frequencies, valid_frames, sample_rate, hop_length):
    frame_notes = np.full(frequencies.shape, -1, dtype=int)
    frame_notes[valid_frames] = np.rint(
        librosa.hz_to_midi(frequencies[valid_frames])
    ).astype(int)
    events = []
    current_note = None
    candidate_note = None
    candidate_start = 0
    candidate_count = 0
    last_voiced_frame = -1

    for frame, note in enumerate(frame_notes):
        if note < 0:
            if last_voiced_frame >= 0 and frame - last_voiced_frame >= 4:
                current_note = None
                candidate_note = None
                candidate_count = 0
            continue
        last_voiced_frame = frame
        if current_note == note:
            candidate_note = None
            candidate_count = 0
            continue
        if candidate_note != note:
            candidate_note = int(note)
            candidate_start = frame
            candidate_count = 1
        else:
            candidate_count += 1
        if candidate_count >= 3:
            events.append(candidate_start * hop_length / sample_rate)
            current_note = candidate_note
            candidate_note = None
            candidate_count = 0
    return events


def analyze_audio(audio_path, expected_notes=(), expected_rhythm=()):
    """Estimate sung pitches with PYIN and compare pitches and timing to an exercise."""
    try:
        samples, sample_rate = librosa.load(audio_path, sr=22050, mono=True)
    except (audioread.exceptions.NoBackendError, OSError, ValueError, RuntimeError) as error:
        raise AudioAnalysisError(
            "The recording could not be decoded. Try WAV, MP3, OGG, WebM, M4A or FLAC."
        ) from error

    if samples.size < 2048:
        raise AudioAnalysisError("The recording is too short to analyse; record at least 0.1 seconds.")

    try:
        frequencies, voiced, _ = librosa.pyin(
            samples,
            fmin=librosa.note_to_hz("C2"),
            fmax=librosa.note_to_hz("C6"),
            sr=sample_rate,
            frame_length=2048,
            hop_length=512,
        )
    except (ValueError, RuntimeError) as error:
        raise AudioAnalysisError("Pitch analysis could not process this recording.") from error

    valid = np.isfinite(frequencies) & voiced
    continuous_midi = librosa.hz_to_midi(frequencies[valid])
    detected_midi = np.rint(continuous_midi).astype(int)
    detected_notes = [librosa.midi_to_note(int(note)) for note in detected_midi]
    duration = round(float(samples.size / sample_rate), 2)

    if not detected_notes:
        return {
            "status": "no_voice",
            "feedback": "No sustained singing pitch was detected. Try a quieter space and hold each note clearly.",
            "duration_seconds": duration,
            "detected_notes": [],
            "pitch_accuracy": None,
            "pitch_stability_cents": None,
            "rhythm_attacks": 0,
            "rhythm_accuracy": None,
            "rhythm_deviation_ms": None,
        }

    feedback = []
    accuracy = None
    note_results = []
    valid_expected = [
        (name, _expected_pitch(name))
        for name in expected_notes
        if _expected_pitch(name) is not None
    ]
    if valid_expected:
        segments = np.array_split(detected_midi, len(valid_expected))
        correct = 0
        for (expected_name, (expected_class, expected_midi)), segment in zip(
            valid_expected, segments
        ):
            detected = _dominant_note([int(note) for note in segment])
            matches = (
                detected is not None
                and detected % 12 == expected_class
                and (expected_midi is None or detected == expected_midi)
            )
            correct += int(matches)
            note_results.append(
                {
                    "expected": expected_name,
                    "detected": librosa.midi_to_note(detected)
                    if detected is not None
                    else "Not detected",
                    "correct": matches,
                }
            )
        accuracy = round(correct / len(valid_expected) * 100, 1)
        feedback.append(
            f"{correct} of {len(valid_expected)} expected notes matched."
            if correct == len(valid_expected)
            else f"{len(valid_expected) - correct} of {len(valid_expected)} expected notes need more practice."
        )

    cents_from_nearest_note = ((continuous_midi - detected_midi + 0.5) % 1 - 0.5) * 100
    stability = round(float(np.std(cents_from_nearest_note)), 1)
    if stability > 45:
        feedback.append("Try holding each note steadily before moving to the next.")
    else:
        feedback.append("Your sustained pitch is steady.")

    onset_times = _pitch_event_times(frequencies, valid, sample_rate, 512)
    attack_count = len(onset_times)
    feedback.append(f"Detected {attack_count} vocal or musical attacks across {duration:.1f} seconds.")
    rhythm_accuracy = None
    rhythm_deviation_ms = None
    if expected_rhythm and attack_count > 1:
        measured_intervals = np.diff(onset_times)
        if len(measured_intervals) == len(expected_rhythm):
            expected_intervals = np.asarray(expected_rhythm, dtype=float)
            scale = float(np.median(measured_intervals / expected_intervals))
            errors = np.abs(measured_intervals - expected_intervals * scale)
            rhythm_deviation_ms = round(float(np.mean(errors) * 1000), 1)
            relative_errors = errors / np.maximum(expected_intervals * scale, 0.001)
            rhythm_accuracy = round(
                float(np.mean(np.maximum(0, 1 - relative_errors / 0.5)) * 100), 1
            )
            feedback.append(
                f"Rhythm timing matched {rhythm_accuracy}% with an average interval variation of {rhythm_deviation_ms} ms."
            )
        else:
            feedback.append(
                "Detected attacks did not line up with the full expected rhythm pattern; try separating each note clearly."
            )

    unique_notes = list(dict.fromkeys(detected_notes))
    recommendation = (
        "Recommended practice: repeat the notes that need work slowly, then try the phrase again."
        if accuracy is not None and accuracy < 80
        else "Recommended practice: repeat the phrase from memory and keep each note comfortably sustained."
    )
    if rhythm_accuracy is not None and rhythm_accuracy < 70:
        recommendation = (
            "Recommended practice: tap the beat first, then sing the phrase slowly with the reference."
        )
    return {
        "status": "analysed",
        "feedback": " ".join(feedback),
        "recommendation": recommendation,
        "duration_seconds": duration,
        "detected_notes": unique_notes[:32],
        "note_results": note_results,
        "pitch_accuracy": accuracy,
        "pitch_stability_cents": stability,
        "rhythm_attacks": attack_count,
        "rhythm_accuracy": rhythm_accuracy,
        "rhythm_deviation_ms": rhythm_deviation_ms,
        "source_file": Path(audio_path).suffix.lower(),
    }
