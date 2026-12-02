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
    # Converts `HOP_SECONDS` (`0.01` s) into an integer sample hop count (`hop_len`).
    win_len = max(hop_len, int(round(FRAME_SECONDS * sr)))
    # Converts `FRAME_SECONDS` (`0.04` s) into a window length in samples (`win_len`).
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

        acf_fft = np.fft.irfft(np.abs(np.fft.rfft(frame, n=2 * n_fft)) ** 2, n=2 * n_fft)[:win_len]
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
                # Stores the full list of extracted frame records.
            }, f, indent=2)
            # Formats JSON with 2-space indentation for readability.

        print(f"Saved {len(features)} unquantized frames -> {out_path}")
        # Prints progress confirming how many frames were saved for each file.


if __name__ == "__main__":
# Checks if the script is being run directly rather than imported as a module.
    process_folder()
    # Runs `process_folder()` using the default input glob and output folder.

