import glob 
# Python's built in glob module to match the file paths using wildcards like '*.wav'
import os
# Directory creation, path joining and filename manipulation
import json
# Ro serailize extracted data into nested JSON format
import numpy as np
# For array maths, FFTs, autocorrelation and clipping operations.
import soundfile as sf
# To read audio samples from .wav | .flac files

# `GLOBAL PARAMETERS`
# 1. CONFIGURATION FOR 120 PM GRID-ALIGNED MELODY EXTRACTION
BPM=120
SECONDS_PER_BEAT=60.0/BPM
HOP_SECONDS=0.01 
FRAME_SECONDS=0.04
MIN_FREQ_HZ=65
MAX_FREQ_HZ=2100 
DB_FLOOR=-60.0
DB_CEIL=0.0

# 2. PITCH & FREQUENCY-BIN AMPLITUDE HELPER
def freq_to_midi(freq_hz):
    '''Convert frequency in Hz to continuous midi pitch number(A4=440 Hz -> MIDI 69).'''
    if freq_hz<=0:
        # Checks for non-positive frequencies where log2 would be invalid
        return None
    return 69.0+12.0*np.log2(freq_hz/440.0)
    # Computes the standard MIDI note formula. 69 is A4 and as we get octaves with doubling and musical notes are based on multiplications we get equal multiplicative steps in log2 space. So we take log2 of the ratio of the frequency to 440 Hz and multiply by 12 to get the number of semitones away from A4.
    # Proper fraction gives - and improper fraction gives +. So we get a continuous MIDI pitch number which can be rounded to the nearest integer to get the closest MIDI note.

def db_to_128(db_val,db_floor=DB_FLOOR,db_ceil=DB_CEIL):
    '''Map decibel value linearly into integer range(0,127) for amplitude representation.'''
    norm=(db_val-db_floor)/(db_ceil-db_floor)
    # Normalizes into 0.0..1.0 ratio.
    clamped=np.clip(norm,0.0,1.0)
    #Given an interval, values outside the interval are clipped to the interval edges
    return int(round(clamped*127.0)) # 0.0 included as 0 and 1.0 included as 127. So we get a linear mapping of decibel values into the integer range of 0 to 127, total 128 values for amplitude representation.