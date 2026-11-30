from logging import StringTemplateStyle
import random
import copy
from music21 import *
C_MAJ7_PCS = {0, 4, 7, 11}
C_TRIAD_PCS = {0, 4, 7}

us=environment.UserSettings()
us["musescoreDirectPNGPathc"]="/user/bin/mscore"

# Chord tones but colorful unique intervals
quartalIndexes={1,3,4,7}
# For ^1 replace 7 with 6, 4 with 2th
# For ^2,^6 replace 3 with 2
# For ^3 replace 4 with 2
# For ^4 replace 3 with 2
# For ^5 replace 3 with 2
# For ^7 replace 4 with 5; b5 for diatonic
# If note difference is b2 P.mid+=12

def clamp_or_reflect_index(idx:int,max_len:int)->int:
  '''
  Reflects out-of-range scale indices back inside [0.max_len-1] like a billiard bounce.
  '''
  if max_len<=1:
    return 0
  while idx<0 or idx>=max_len:
    if idx<0:
      idx=-idx
    if idx>=max_len:
      idx=(2*max_len-1)-idx
  return idx

def generateConstrainedSteps(nOfSteps:int=32,maxRepeat:int=6,step_weights:lost[float] | None=None,bias_toward_center:bool=True):
    '''
    Generates constrained directional steps with run-length limits and weighted interval leaps.
    Returns a list of signed scale-degreesteps (length=nOfSteps-1).
    '''
    if step_weights is None:
      # Favor stepwise motion(1), occasional tertian leaps(2), rare 4rd/6th leaps(4,6) for enclosures
      step_weights=[8.,4.,1,.1,]
    steps=[]
    current_dir=None
    repeat_count=0
    for i in range(max(0,nOfSteps-1)):
      # Gaussian draw for initial direction; optionally nudge slightly toward 0 near phrase endings
      mean_bias=0.0
      if bias_toward_center and nOfSteps>4:
        progress=i/max(1,nOfSteps-2)
        if progress>0.75:
          mean_bias=-0.25 if random.random()<0.5 else 0.25
      direction=-1 if random.gauss(mean_bias,1.0)<0 else 1
    # Enforce maximum consecutive moves in the same direction
      if direction==current_dir:
        if repeat_count>=maxRepeat:
          direction=-direction
          current_dir=direction
          repeat_count=1
        else:
          repeat_count+=1
      else:
        current_dir=direction
        repeat_count=1
      # Pick leap multiplier: 1=scale step,2=tertianleap,3=quartal leap and 5=leap in 6th
      leap_mult=random.choices([1,2,3,5],weights=step_weights,k=1)[0]
      steps.append(direction*leap_mult)
    return steps
    # also find a way to return current_step for chord creation
    # If beat is 1 melody should be the 5th chord tone else 3rd

def generateConstrainedChords(currKey:str='C',currScale:scale.Scale=scale.MajorScale('C'),num_bars:int=4,voicing_mode:str='quartal')->stream.Part:
  '''
  Generates a diatonic or quartal harmonic part in the given key. One chord per 4/4 measure. Keep the currKey and currScale consistent.
  '''
  chord_part=stream.Part(id='Harmony')
  chord_part.append(meter.TimeSignature('4/4'))
  chord_part.append(key.key(currKey))
  # Diatonic scale degrees (0..6 within the key) root selection
  currScale_pitches=currScale.getPitches('C3','G5')
  # Pull a wider pool so stacked 4th/thirds always have pitches available
  pool=currScale.getPitches('C3','G5')
  # Common harmonic degree indices (i,iv,v,vi,ii,iii)
  root_degrees=[0,3,4,5,1,2]
  '''For generateChordTonesFromConstrainedSteps(currkey:str='C',currScale:scale.Scale=scale.MajorScale('C'),num_bars:int=4$0)'''
  current_deg=0

  for bar_idx in range(num_bars):
    # Resolve to tonic(I) on the final bar for a clean cadence
    if bar_idx==num_bars-1:
      current_deg=0
    else:
      current_deg=random.choice(root_degrees)
    root_pitch=copy.deepcopy(currScale_pitches[current_deg%len(currScale_pitches)])
    # For melody deppendent chord this doesn't matter
    root_idx_in_pool=min(range(len(pool)),key=lambda i: abs(pool[i].midi-root_pitch.midi))
    # Calculates lowest score from all abs(pool[i].midi-root_pitch.midi) and returns the pool[i] for lowest score of i.
    if voicing_mode=='quartal':
      # Stack diatonic 4ths (+3 scale steps each) for an open, modern jazz-fusion/score color
      idxs=[clamp_or_reflect_index(root_idx_in_pool+k*3,len(pool)) for k in range(3)]
    else:
      idxs=[clamp_or_reflect_index(root_idx_in_pool+k*2,len(pool)) for k in range(3)]
    # For For generateChordTonesFromConstrainedSteps() return only pitches and keep the section below in the def main()
    pitches_in_chord=[copy.deepcopy(pool[j]) for j in idxs]
    constrainedChord=chord.Chord(pitches_in_chord,quarterLength=4)
  return chord_part

def generateChordTonesFromConstrainedSteps(currBarWalkPitch:pitch.Pitch,currKey:str='C',currScale:scale.Scale=scale.MajorScale('C'),currKeyPitchLimits:list=['C4','B6'],num_bars:int=4,voicing_mode:str=None,)->list:
  '''
    Iteration is outside.
    For quartal voicing add kwargs voicing_mode="quartal"
    for currKeyPitchLimits we can limit root
    '''
  floorPitch=currKeyPitchLimits[0]
  ceilingPitch=currKeyPitchLimits[1]
  # Diatonic scale degrees (0..6 within the key) root selection
  currScale_pitches=currScale.getPitches(floorPitch,ceilingPitch)
  for i,csp in currScale_pitches:
    csp.octave-=2
    currScale_pitches[i]=csp
  # Pull a wider pool so stacked 4th/thirds always have pitches available
  pool=currScale.getPitches(floorPitch,ceilingPitch)
  scale_degrees={pool[i].pitchClass for i in pool}
  scale_degrees=list(*scale_degrees)
  # Common harmonic degree indices (i,iv,v,vi,ii,iii)
  root_degree=currBarWalkPitch.pitchClass
  root_pitch=copy.deepcopy(currScale_pitches[root_degree%len(currScale_pitches)])
  if voicing_mode == "quartal":
    # Stack diatonic 4ths (+3 scale steps each) for an open, modern jazz-fusion/score color
    idxs = [clamp_or_reflect_index(root_pitch + k * 3, len(pool)) for k in range(3)]
  else:
    chordTones_idxs=[clamp_or_reflect_index(root_degree+k*2,len(pool)) for k in range(4)]
    # All 11 chords except 1 and additionally;
    # For ^1 replace 7 with 6, 4 with 2th
    # For ^2,^6 replace 3 with 2
    # For ^3 replace 4 with 2
    # For ^4 replace 3 with 2
    # For ^5 replace 3 with 2
    # For ^7 replace 4 with 5; b5 for diatonic
    # If note difference is b2 P.mid+=12
    if root_degree==0:
      # chordTones_idx[2] is 5th
      chordTones_idxs[2]=scale_degrees.index(1)
      chordTones_idxs[3]=scale_degrees.index(5)
    elif root_degree==1 or root_degree==5:
      chordTones_idxs[1]=scale_degrees.index(1)
      chordTones_idxs[2]=scale_degrees.index(3)
    elif root_degree==2:
      chordTones_idxs[2]=scale_degrees.index(1)
    elif root_degree==3 or root_degree==4:
      chordTones_idxs[1]=scale_degrees.index(1)
      chordTones_idxs[2]=scale_degrees.index(3)
    else:
      chordTones_idxs=chordTones_idxs
    chordTones_pitches=[copy.deepcopy(pool[j]) for j in chordTones_idxs]
    for i in range(len(chordTones_pitches)-1):
      while abs(chordTones_pitches[i+1].midi-chordTones_pitches[i].midi)<=2:
        chordTones_pitches[i+1].midi+=12
        sorted_idxs=[*{chordTones_pitches[l].pitchclass for l in range(4)}]
        chordTones_pitches=[copy.deepcopy(pool[j]) for j in chordTones_idxs]
  return chordTones_pitches


def main(num_bars: int = 32, include_chords: bool = True):
  transpose=False
  key = scale.MajorScale("C")
  key_str=key.tonic
  melody = stream.Part(id="Melody")
  melody.append(clef.TrebleClef())
  melody.append(meter.TimeSignature("4/4"))
  melody.append(key.Key(f"{key_str}"))
  # Rhythmic durations in quarter lengths with weights matching your 8 : 4 : 1 : 1 feel
  dur_choices = [0.25, 0.5, 1.0, 2.0]
  dur_weights = [8, 4, 1, 1]
  num_bars_per_key=4
  index = 7
  # Start on C5 (index 7 in C4..B6) fr a centered melodic register

  for i in range(num_bars/4)

      key_str=key.tonic
      dPs = key.getPitches(f"{key_str}4", f"{key_str}6")
      melody.append(key.Key(f"{key_str}"))



    steps_per_bar = 8
    constrainedRandomWalk = generateConstrainedSteps(nOfSteps=num_bars *steps_per_bar + 1,maxRepeat=5,step_weights=[8, 4, 1, 1],)
    print("Steps:", constrainedRandomWalk)

    step_cursor = 0
    for bar_idx in range(num_bars):
      '''We will create key changes here'''
      remaining_ql = 4.0  # One 4/4 measure = 4.0 quarter lengths
      while remaining_ql > 1e-6 and step_cursor < len(constrainedRandomWalk):
            step = constrainedRandomWalk[step_cursor]
            step_cursor += 1

            index = clamp_or_reflect_index(index + step, len(dPs))
            chosen_pitch = copy.deepcopy(dPs[index])

            # Pick a duration that fits inside the remaining beats of the current 4/4 bar
            valid_pairs = [
                (d, w) for d, w in zip(dur_choices, dur_weights) if d <= remaining_ql + 1e-6
            ]
            if not valid_pairs:
                ql = round(remaining_ql, 4)
            else:
                v_durs, v_weights = zip(*valid_pairs)
                ql = random.choices(v_durs, weights=v_weights, k=1)[0]

            # On the final beat of the last bar, gently snap toward a C-major chord tone if leaping
            if bar_idx == num_bars - 1 and remaining_ql - ql <= 1e-6:
                while index > 0 and (dPs[index].pitchClass not in C_TRIAD_PCS):
                    index -= 1
                chosen_pitch = copy.deepcopy(dPs[index])

            n = note.Note(chosen_pitch, duration=duration.Duration(ql))
            melody.append(n)
            remaining_ql -= ql
      key=key.transpose('m3')
      transpose=True

  if include_chords:
    score = stream.Score()
    harmony = generateConstrainedChords(cDiatonic, num_bars=num_bars, voicing_mode="quartal")
    score.insert(0, melody)
    score.insert(0, harmony)
    score.show()
    score.show("midi")
  else:
    melody.show()
    melody.show("midi")





