if False:
    import glob
    # Imports Python's built-in glob module to match file paths using wildcards like '*.wav'.
    import os
    # Imports Python's os module for directory creation, path joining, and filename manipulation.
    import json
    # Imports Python's json module to serialize extracted frame data into structured `.json` files.
    import numpy as np
    # Imports NumPy for array math, FFTs, autocorrelation, and clipping operations.
    import soundfile as sf
    # Imports soundfile to read audio samples and sample rates from `.wav`/`.flac` files.

    # ==============================================================================
    # Section banner comment marking the start of configuration settings.
    # 1. CONFIGURATION FOR 120 BPM GRID-ALIGNED MELODY EXTRACTION
    # Subheader label for the 120 BPM extraction configuration section.
    # ==============================================================================
    # Visual separator comment.
    BPM = 120.0
    # Sets the fixed tempo to 120.0 beats per minute.
    SECONDS_PER_BEAT = 60.0 / BPM
    # Calculates the duration of one beat (quarter note) in seconds (`0.5` seconds at 120 BPM).
    BEAT_MS = SECONDS_PER_BEAT * 1000.0
    # Converts one beat duration from seconds into milliseconds (`500.0` ms at 120 BPM).
    HOP_SECONDS = 0.01
    # Sets the step size between consecutive analysis frames to `0.01` seconds (10 ms).
    FRAME_SECONDS = 0.04
    # Sets the length of each FFT/autocorrelation analysis window to `0.04` seconds (40 ms).
    MIN_FREQ_HZ = 65.0
    # Sets the lower pitch search bound in Hz (~C2) to filter out sub-bass rumble.
    MAX_FREQ_HZ = 1200.0
    # Sets the upper pitch search bound in Hz (~D6) to constrain melody pitch detection.
    DB_FLOOR = -60.0
    # Sets the decibel value that maps to `0` on the 0..127 amplitude scale.
    DB_CEIL = 0.0
    # Sets the decibel value that maps to `127` on the 0..127 amplitude scale.
    SILENCE_DB_THRESHOLD = -50.0
    # Sets the minimum dB level required for a frame to be treated as pitched/voiced rather than silence.


    # ==============================================================================
    # Section banner comment marking helper functions for pitch and dB conversion.
    # 2. PITCH & FREQUENCY-BIN AMPLITUDE HELPERS
    # Subheader label for pitch and amplitude conversion helpers.
    # ==============================================================================
    # Visual separator comment.
    def freq_to_midi(freq_hz):
    # Defines `freq_to_midi` to convert a frequency in Hz to a MIDI note number.
        """Convert frequency in Hz to continuous MIDI note number (A4 = 440 Hz -> MIDI 69)."""
        # Docstring explaining the MIDI frequency-to-note formula (`A4 = 440 Hz -> 69`).
        if freq_hz <= 0:
        # Checks for non-positive frequencies where `log2` would be invalid.
            return None
            # Returns `None` if `freq_hz` is zero or negative.
        return 69.0 + 12.0 * np.log2(freq_hz / 440.0)
        # Computes the standard MIDI note formula: `69 + 12 * log2(f / 440)`.


    def db_to_128(db_val, db_floor=DB_FLOOR, db_ceil=DB_CEIL):
    # Defines `db_to_128` to map a decibel measurement onto an integer `0..127` range.
        """Map decibel value linearly into integer range [0, 127]."""
        # Docstring describing linear dB-to-`[0, 127]` mapping.
        norm = (db_val - db_floor) / (db_ceil - db_floor)
        # Normalizes `db_val` from `[db_floor, db_ceil]` into a `0.0..1.0` ratio.
        clamped = np.clip(norm, 0.0, 1.0)
        # Clamps the normalized value so values outside `[db_floor, db_ceil]` stay within `[0.0, 1.0]`.
        return int(round(clamped * 127.0))
        # Scales `0.0..1.0` to `0.0..127.0`, rounds to nearest integer, and casts to `int`.


    def extract_frame_pitch_and_amp_128(samples, sr):
    # Defines `extract_frame_pitch_and_amp_128` to analyze audio frame-by-frame without quantizing time.
        """
        # Opens multi-line docstring explaining frame-level pitch, FFT dB, and unquantized timing.
        1. Estimate fundamental/dominant frequency via autocorrelation (YIN/ACF style).
        # Step 1 description: pitch estimation via autocorrelation.
        2. Convert frequency to MIDI note (both continuous float and nearest int).
        # Step 2 description: converting pitch frequency to MIDI note numbers.
        3. Compute magnitude spectrum via FFT and take the peak dB near the detected
        # Step 3 part A: computing FFT magnitude spectrum and locating peak dB around pitch.
            frequency (or peak spectral dB if unvoiced), then map dB -> [0, 127].
            # Step 3 part B: fallback dB extraction and mapping to the 0..127 range.
        4. Record raw time (seconds and beat position at 120 BPM) without quantizing yet.
        # Step 4 description: saving unquantized timestamps and beat positions for later quantization.
        """
        # Closes multi-line docstring.
        hop_len = max(1, int(round(HOP_SECONDS * sr)))
        # Converts `HOP_SECONDS` (`0.01` s) into an integer sample hop count (`hop_len`); 4800 samples
        win_len = max(hop_len, int(round(FRAME_SECONDS * sr)))
        # Converts `FRAME_SECONDS` (`0.04` s) into a window length in samples (`win_len`); 19200 samples
        n_fft = 1
        # Initializes FFT size `n_fft` to `1`.
        while n_fft < win_len:
        # Loops until `n_fft` is at least as large as `win_len`.
            n_fft *= 2
            # Doubles `n_fft` to find the next power of two for efficient FFT computation.

        window = np.hanning(win_len)
        # Creates a Hann window of length `win_len` to reduce spectral leakage at frame edges.
        freqs_fft = np.fft.rfftfreq(n_fft, d=1.0 / sr)
        # Generates the array of frequencies (in Hz) corresponding to each real-FFT bin.
        min_lag = max(1, int(sr / MAX_FREQ_HZ))
        # Computes the minimum autocorrelation lag (in samples) corresponding to `MAX_FREQ_HZ`.
        max_lag = min(win_len - 1, int(sr / MIN_FREQ_HZ))
        # Computes the maximum autocorrelation lag (in samples) corresponding to `MIN_FREQ_HZ`.

        frames = []
        # Initializes an empty list to store feature dictionaries for each analyzed frame.
        for start in range(0, len(samples) - win_len + 1, hop_len):
        # Slides a window of size `win_len` across `samples` in steps of `hop_len`.
            frame = samples[start:start + win_len] * window
            # Slices the current audio window and multiplies it element-wise by the Hann window.
            time_sec = start / sr
            # Computes the unquantized start time of this frame in seconds.
            beat_pos = time_sec / SECONDS_PER_BEAT
            # Computes the unquantized beat position at `BPM = 120.0` (`0.5` s per beat).

            mag = np.abs(np.fft.rfft(frame, n=n_fft))
            # Computes the magnitude spectrum of the windowed frame using an `n_fft`-point real FFT.
            win_sum = np.sum(window)
            # Sums the window coefficients to compute coherent window gain.
            if win_sum > 0:
            # Guards against division by zero if `win_sum` is non-positive.
                mag = mag / (win_sum / 2.0)
                # Scales FFT magnitudes to compensate for Hann window amplitude attenuation.
            db_spectrum = 20.0 * np.log10(np.maximum(mag, 1e-12))
            # Converts linear spectral magnitudes to decibels (`20 * log10`), flooring at `1e-12` to avoid `-inf`.

            acf_fft = np.fft.irfft(np.abs(np.fft.rfft(frame, n=2 * n_fft)) ** 2, n=2 * n_fft)[:win_len] # win_len=19200
            # Computes autocorrelation via Wiener–Khinchin theorem (`IFFT(|FFT(frame)|^2)`) up to `win_len` lags.
            if acf_fft[0] <= 1e-12:
            # Checks if total frame energy is near zero.
                acf = np.zeros(max_lag - min_lag + 1)
                # Fills normalized autocorrelation with zeros for silent/near-zero frames.
            else:
            # Handles non-silent frames with positive zero-lag energy.
                acf = acf_fft[min_lag:max_lag + 1] / acf_fft[0]
                # Slices candidate pitch lags `[min_lag..max_lag]` and normalizes by zero-lag energy `acf_fft[0]`.

            best_idx = int(np.argmax(acf))
            # Finds the index inside the sliced `acf` array with the highest correlation peak.
            peak_corr = float(acf[best_idx])
            # Extracts the peak normalized autocorrelation value (`0.0..1.0`) as a periodicity confidence score.
            best_lag = min_lag + best_idx
            # Converts the peak index back into a sample lag value.

            if 0 < best_idx < len(acf) - 1:
            # Checks that `best_idx` is an interior point so neighbors exist on both sides for interpolation.
                denom = (acf[best_idx - 1] - 2.0 * acf[best_idx] + acf[best_idx + 1])
                # Computes second-difference denominator for parabolic peak interpolation.
                if abs(denom) > 1e-12:
                # Ensures denominator is non-zero before dividing.
                    delta = 0.5 * (acf[best_idx - 1] - acf[best_idx + 1]) / denom
                    # Estimates fractional sample offset `delta` around the discrete lag peak.
                    best_lag = best_lag + float(np.clip(delta, -0.5, 0.5))
                    # Refines `best_lag` by the clamped sub-sample offset `delta`.

            est_freq = sr / best_lag if best_lag > 0 else 0.0
            # Converts lag in samples (`best_lag`) into estimated fundamental frequency in Hz (`sr / lag`).

            if est_freq > 0 and peak_corr > 0.35:
            # Checks if a clear periodic pitch (`peak_corr > 0.35`) was found.
                band_mask = (freqs_fft >= est_freq * 0.95) & (freqs_fft <= est_freq * 1.05)
                # Creates a boolean mask selecting FFT frequency bins within `±5%` of `est_freq`.
                pitch_db = float(np.max(db_spectrum[band_mask])) if np.any(band_mask) else float(np.min(db_spectrum))
                # Takes the maximum dB level inside that `±5%` frequency band around the detected pitch.
            else:
            # Fallback branch when periodicity is weak or no valid pitch peak is found.
                valid_band = (freqs_fft >= MIN_FREQ_HZ) & (freqs_fft <= MAX_FREQ_HZ)
                # Creates a boolean mask over the configured `[MIN_FREQ_HZ, MAX_FREQ_HZ]` frequency range.
                pitch_db = float(np.max(db_spectrum[valid_band])) if np.any(valid_band) else float(np.min(db_spectrum))
                # Takes the peak dB inside the valid pitch frequency band as the frame's reference dB level.

            is_voiced = (est_freq > 0.0) and (peak_corr > 0.35) and (pitch_db >= SILENCE_DB_THRESHOLD)
            # Marks the frame as voiced/pitched only when periodicity and dB exceed thresholds.
            midi_float = freq_to_midi(est_freq) if is_voiced else None
            # Converts `est_freq` to a continuous MIDI note float if voiced, or `None` if unvoiced/rest.
            midi_int = int(round(midi_float)) if midi_float is not None else None
            # Rounds `midi_float` to the nearest integer MIDI note number (`0..127`) or keeps `None`.
            amp_128 = db_to_128(pitch_db)
            # Maps `pitch_db` from decibels into the `0..127` (`128`-step) integer range.

            frames.append({
            # Appends a structured dictionary of extracted features for this frame to `frames`.
                "time_sec": round(time_sec, 6),
                # Stores unquantized frame time in seconds rounded to 6 decimal places.
                "beat_120bpm": round(beat_pos, 6),
                # Stores unquantized beat position at 120 BPM for later quantization.
                "freq_hz": round(est_freq, 2) if is_voiced else 0.0,
                # Stores estimated pitch frequency in Hz if voiced, otherwise `0.0`.
                "midi_float": round(midi_float, 3) if midi_float is not None else None,
                # Stores continuous MIDI pitch value or `None` for rests/unvoiced frames.
                "midi_note": midi_int,
                # Stores nearest integer MIDI note value or `None` for rests/unvoiced frames.
                "pitch_db": round(pitch_db, 2),
                # Stores the dB amplitude measured at/near the pitch frequency.
                "amp_128": amp_128
                # Stores the `0..127` amplitude value derived from `pitch_db`.
            })
            # Closes the frame dictionary append call.

        return frames
        # Returns the list of per-frame feature dictionaries.


    # ==============================================================================
    # Section banner comment marking batch audio file processing and JSON output.
    # 3. BATCH PROCESS REAPER MELODY FILES
    # Subheader label for batch processing REAPER melody stems.
    # ==============================================================================
    # Visual separator comment.
    def process_folder(input_glob="reaper_melody_stems/*.wav", out_dir="extracted_features"):
    # Defines `process_folder` to run feature extraction across all matching audio files and write JSON outputs.
        os.makedirs(out_dir, exist_ok=True)
        # Creates `out_dir` if it does not already exist without raising an error if it does.
        files = sorted(glob.glob(input_glob))
        # Finds all files matching `input_glob` and sorts them alphabetically.
        print(f"Found {len(files)} audio files matching '{input_glob}'")
        # Logs how many matching audio files were found.

        for path in files:
        # Iterates over each audio file path.
            audio, sr = sf.read(path, always_2d=False)
            # Loads audio samples (`audio`) and sample rate (`sr`) from disk.
            if audio.ndim > 1:
            # Checks if the loaded audio has more than one channel (e.g., stereo).
                audio = np.mean(audio, axis=1)
                # Averages channels across axis `1` to convert multi-channel audio to mono.
            audio = audio.astype(np.float64)
            # Casts sample array to 64-bit floating point for numerical precision in FFT and autocorrelation.

            features = extract_frame_pitch_and_amp_128(audio, sr)
            # Extracts frame-level MIDI pitch, dB-mapped `0..127` amplitude, and unquantized timing.
            base = os.path.splitext(os.path.basename(path))[0]
            # Strips the directory and file extension to get the base filename.
            out_path = os.path.join(out_dir, f"{base}_features.json")
            # Builds the output JSON path inside `out_dir`.
            with open(out_path, "w", encoding="utf-8") as f:
            # Opens `out_path` for writing with UTF-8 encoding.
                json.dump({
                # Serializes metadata and frame features into JSON format.
                    "source_file": os.path.basename(path),
                    # Records the original source audio filename.
                    "sample_rate": sr,
                    # Records the audio sample rate in Hz.
                    "bpm": BPM,
                    # Records the fixed tempo (`120.0` BPM).
                    "hop_seconds": HOP_SECONDS,
                    # Records the frame step size in seconds.
                    "unquantized_timing": True,
                    # Explicitly flags that timestamps/beat positions have not yet been quantized.
                    "frames": features
                    # Stores the full list of extracted frame records, this is our extracted dictionary containing all the dictionaries hop_len apart
                }, f, indent=2)
                # Formats JSON with 2-space indentation for readability.

            print(f"Saved {len(features)} unquantized frames -> {out_path}")
            # Prints progress confirming how many frames were saved for each file.


    if __name__ == "__main__":
    # Checks if the script is being run directly rather than imported as a module.
        process_folder()
        # Runs `process_folder()` using the default input glob and output folder.

import glob
import os
import json
import numpy as np
import soundfile as sf

# ==============================================================================
# 1. CONFIGURATION FOR 120 BPM GRID-ALIGNED MELODY EXTRACTION
# ==============================================================================
BPM = 120.0
SECONDS_PER_BEAT = 60.0 / BPM
BEAT_MS = SECONDS_PER_BEAT * 1000.0
HOP_SECONDS = 0.01
FRAME_SECONDS = 0.04
MIN_FREQ_HZ = 65.0
MAX_FREQ_HZ = 1200.0
DB_FLOOR = -60.0
DB_CEIL = 0.0
SILENCE_DB_THRESHOLD = -50.0
PEAK_CORR_THRESHOLD = 0.35

# Supported beat subdivision presets at 120 BPM:
#   4 -> 16th notes (0.25 beats = 0.125s)
#   8 -> 32nd notes (0.125 beats = 0.0625s)
GRID_SUBDIVISIONS_16TH = 4
GRID_SUBDIVISIONS_32ND = 8
SUPPORTED_SUBDIVISIONS = (GRID_SUBDIVISIONS_16TH, GRID_SUBDIVISIONS_32ND)
DEFAULT_QUANTIZE_SUBDIVISIONS = GRID_SUBDIVISIONS_32ND


# ==============================================================================
# 2. PITCH & FREQUENCY-BIN AMPLITUDE HELPERS
# ==============================================================================
def freq_to_midi(freq_hz):
    """Convert frequency in Hz to continuous MIDI note number (A4 = 440 Hz -> MIDI 69)."""
    if freq_hz is None or freq_hz <= 0:
        return None
    return float(69.0 + 12.0 * np.log2(freq_hz / 440.0))


def db_to_128(db_val, db_floor=DB_FLOOR, db_ceil=DB_CEIL):
    """Map decibel value linearly into integer range [0, 127]."""
    norm = (db_val - db_floor) / (db_ceil - db_floor)
    clamped = np.clip(norm, 0.0, 1.0)
    return int(round(float(clamped) * 127.0))


def _peak_db_in_band(db_spectrum, freqs_fft, f_low, f_high):
    """Return max dB within [f_low, f_high], or spectrum min if no bin falls in range."""
    mask = (freqs_fft >= f_low) & (freqs_fft <= f_high)
    if np.any(mask):
        return float(np.max(db_spectrum[mask]))
    return float(np.min(db_spectrum))


def quantize_beat_120bpm(beat_pos, subdivisions=DEFAULT_QUANTIZE_SUBDIVISIONS):
    """Snap a continuous beat position at 120 BPM to the nearest grid subdivision (e.g., 4=16th, 8=32nd)."""
    subdiv = max(1, int(subdivisions))
    grid_step_beats = 1.0 / subdiv
    q_beat = round(beat_pos / grid_step_beats) * grid_step_beats
    q_sec = q_beat * SECONDS_PER_BEAT
    return float(q_sec), float(q_beat)


def extract_frame_pitch_and_amp_128(
    samples,
    sr,
    quantize=True,
    quantize_subdivisions=DEFAULT_QUANTIZE_SUBDIVISIONS,
):
    """
    1. Estimate fundamental frequency via autocorrelation (Wiener-Khinchin + parabolic peak refinement).
    2. Convert frequency to MIDI note (continuous float and nearest int).
    3. Compute magnitude spectrum via RFFT and take peak dB near pitch (or in [MIN_FREQ_HZ, MAX_FREQ_HZ]).
    4. Optionally quantize time/beat positions onto a 120 BPM subdivision grid (16th=4, 32nd=8, or unquantized).
    """
    hop_len = max(1, int(round(HOP_SECONDS * sr)))
    win_len = max(hop_len, int(round(FRAME_SECONDS * sr)))

    n_fft = 1
    while n_fft < win_len:
        n_fft *= 2
    acf_fft_len = 2 * n_fft

    window = np.hanning(win_len)
    win_sum = float(np.sum(window))
    mag_scale = (win_sum / 2.0) if win_sum > 0 else 1.0

    freqs_fft = np.fft.rfftfreq(n_fft, d=1.0 / sr)
    valid_band = (freqs_fft >= MIN_FREQ_HZ) & (freqs_fft <= MAX_FREQ_HZ)

    min_lag = max(1, int(sr / MAX_FREQ_HZ))
    max_lag = min(win_len - 1, int(sr / MIN_FREQ_HZ))

    frames = []
    last_start = len(samples) - win_len
    for start in range(0, last_start + 1, hop_len):
        frame = samples[start : start + win_len] * window
        raw_time_sec = start / sr
        raw_beat_pos = raw_time_sec / SECONDS_PER_BEAT

        if quantize:
            out_time_sec, out_beat_pos = quantize_beat_120bpm(
                raw_beat_pos, subdivisions=quantize_subdivisions
            )
        else:
            out_time_sec, out_beat_pos = raw_time_sec, raw_beat_pos

        # Real FFT magnitude -> dB spectrum
        mag = np.abs(np.fft.rfft(frame, n=n_fft)) / mag_scale
        db_spectrum = 20.0 * np.log10(np.maximum(mag, 1e-12))

        # Autocorrelation via Wiener-Khinchin theorem
        acf_fft = np.fft.irfft(
            np.abs(np.fft.rfft(frame, n=acf_fft_len)) ** 2, n=acf_fft_len
        )[:win_len]
        if acf_fft[0] <= 1e-12 or max_lag < min_lag:
            acf = np.zeros(max(1, max_lag - min_lag + 1), dtype=np.float64)
            best_idx = 0
            peak_corr = 0.0
        else:
            acf = acf_fft[min_lag : max_lag + 1] / acf_fft[0]
            best_idx = int(np.argmax(acf))
            peak_corr = float(acf[best_idx])

        best_lag = float(min_lag + best_idx)
        if 0 < best_idx < len(acf) - 1:
            denom = acf[best_idx - 1] - 2.0 * acf[best_idx] + acf[best_idx + 1]
            if abs(denom) > 1e-12:
                delta = 0.5 * (acf[best_idx - 1] - acf[best_idx + 1]) / denom
                best_lag += float(np.clip(delta, -0.5, 0.5))

        est_freq = (sr / best_lag) if best_lag > 0 else 0.0

        if est_freq > 0.0 and peak_corr > PEAK_CORR_THRESHOLD:
            pitch_db = _peak_db_in_band(
                db_spectrum, freqs_fft, est_freq * 0.95, est_freq * 1.05
            )
        else:
            if np.any(valid_band):
                pitch_db = float(np.max(db_spectrum[valid_band]))
            else:
                pitch_db = float(np.min(db_spectrum))

        in_pitch_range = MIN_FREQ_HZ <= est_freq <= MAX_FREQ_HZ
        is_voiced = (
            in_pitch_range
            and (peak_corr > PEAK_CORR_THRESHOLD)
            and (pitch_db >= SILENCE_DB_THRESHOLD)
        )

        midi_float = freq_to_midi(est_freq) if is_voiced else None
        midi_int = int(round(midi_float)) if midi_float is not None else None
        amp_128 = db_to_128(pitch_db)

        frames.append({
            "time_sec": round(out_time_sec, 6),
            "beat_120bpm": round(out_beat_pos, 6),
            "raw_time_sec": round(raw_time_sec, 6),
            "raw_beat_120bpm": round(raw_beat_pos, 6),
            "quantized": bool(quantize),
            "quantize_subdivisions": int(quantize_subdivisions) if quantize else None,
            "freq_hz": round(est_freq, 2) if is_voiced else 0.0,
            "midi_float": round(midi_float, 3) if midi_float is not None else None,
            "midi_note": midi_int,
            "pitch_db": round(pitch_db, 2),
            "amp_128": amp_128,
        })

    return frames


# ==============================================================================
# 3. AUDIO FILE & DATASET CONVERSION
# ==============================================================================
def extract_wav_to_json(
    wav_path: str,
    out_json_path: str,
    quantize: bool = True,
    quantize_subdivisions: int = DEFAULT_QUANTIZE_SUBDIVISIONS,
):
    """Loads a single audio file, converts to float64 mono, extracts frames, and writes JSON."""
    audio, sr = sf.read(wav_path, always_2d=False)
    if audio.ndim > 1:
        audio = np.mean(audio, axis=1)
    audio = audio.astype(np.float64)

    features = extract_frame_pitch_and_amp_128(
        audio,
        sr,
        quantize=quantize,
        quantize_subdivisions=quantize_subdivisions,
    )
    out_dir = os.path.dirname(out_json_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    payload = {
        "source_file": os.path.basename(wav_path),
        "sample_rate": int(sr),
        "bpm": BPM,
        "hop_seconds": HOP_SECONDS,
        "quantized": bool(quantize),
        "unquantized_timing": not bool(quantize),
        "quantize_subdivisions": int(quantize_subdivisions) if quantize else None,
        "frames": features,
    }
    with open(out_json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    if quantize:
        mode_label = f"quantized (subdivisions={quantize_subdivisions}, 1/{quantize_subdivisions} beat)"
    else:
        mode_label = "unquantized"
    print(f"Saved {len(features)} {mode_label} frames -> {out_json_path}")
    return out_json_path


def process_dataset_pair(
    train_wav="train.wav",
    val_wav="val.wav",
    train_json="train.json",
    val_json="val.json",
    quantize=True,
    quantize_subdivisions=DEFAULT_QUANTIZE_SUBDIVISIONS,
):
    """Processes explicit train and validation WAV streams into JSON feature files."""
    for wav_p, json_p in [(train_wav, train_json), (val_wav, val_json)]:
        if os.path.exists(wav_p):
            extract_wav_to_json(
                wav_p,
                json_p,
                quantize=quantize,
                quantize_subdivisions=quantize_subdivisions,
            )
        else:
            print(f"Skipping missing file: '{wav_p}'")


def process_folder(
    input_dir=".",
    output_dir="extracted_json",
    quantize=True,
    quantize_subdivisions=DEFAULT_QUANTIZE_SUBDIVISIONS,
):
    """Processes all .wav files in a folder into JSON feature files."""
    wav_files = sorted(glob.glob(os.path.join(input_dir, "*.wav")))
    if not wav_files:
        print(f"No .wav files found in '{input_dir}'")
        return
    for wav_p in wav_files:
        stem = os.path.splitext(os.path.basename(wav_p))[0]
        suffix = f"q{quantize_subdivisions}" if quantize else "unq"
        out_p = os.path.join(output_dir, f"{stem}_120bpm_{suffix}.json")
        extract_wav_to_json(
            wav_p,
            out_p,
            quantize=quantize,
            quantize_subdivisions=quantize_subdivisions,
        )


if __name__ == "__main__":
    if os.path.exists("train.wav") or os.path.exists("val.wav"):
        # 1. 16th-note grid (subdivisions=4)
        process_dataset_pair(
            train_json="train_q16_120.json",
            val_json="val_q16_120.json",
            quantize=True,
            quantize_subdivisions=GRID_SUBDIVISIONS_16TH,
        )
        # 2. 32nd-note grid (subdivisions=8)
        process_dataset_pair(
            train_json="train_q32_120.json",
            val_json="val_q32_120.json",
            quantize=True,
            quantize_subdivisions=GRID_SUBDIVISIONS_32ND,
        )
        # 3. Unquantized timing
        process_dataset_pair(
            train_json="train_unq_120.json",
            val_json="val_unq_120.json",
            quantize=False,
        )
    else:
        process_folder(quantize=True, quantize_subdivisions=GRID_SUBDIVISIONS_16TH)