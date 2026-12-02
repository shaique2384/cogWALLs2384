import torch
import argparse
import time
import os
import torch.nn.functional as F
'''
parser=argparse.ArgumentParser(description='This is Heaven!')
# Here we add an argument to the parser, specifying the expected type, a help message, etc.
parser.add_argument('-batch_size',type=str,required=True,help='Please provide a batch_size')
args=parser.parse_args()
# Now we can use the argument value in our program.
print(f'batch size: {int(args.batch_size)+5}')
'''
if False:
    device='cuda' if torch.cuda.is_available() else 'cpu'
    batch_size=128
    block_size=64 #32
    max_iters=3000 #200
    learning_rate=3e-4 # 3^(-4)
    eval_iters=500 #100
    n_embd=384
    vocab_size=50257 # 65k for char-level, 50k for word-level
    n_layer=8 #1
    n_head=8 #1 
    # More Layers Mean More Complexity and More Accuracy but also More Computation and Memory Usage
    dropout=0.2 # It's gonna dropout random neurons but it is disabled in the eval mode
    # Add autotunes in the future
    print(device)


    import os
    # For Compressed Files
    import lzma
    from tqdm import tqdm

    def xz_files_in_dir(directory):
        """
        This function takes a directory path as input and returns a list of all .xz files in that directory.
        """
        files=[]
        for filename in os.listdir(directory):
            if filename.endswith('.midi') and os.path.isfile(os.path.join(directory,filename)):
                files.append(filename)
        return files
        # Just returns a list of the string reperesematiom of all the filenames in the directory having .xz at the end, so we can again definitely loop over them.

    # But how do we fetch .mid? is .midi better or .xml? .mid is better
    folder_path="/mnt/music/PHD_Prep/github/cogWALLs2384/Python_Testing/soloing_Shaique/maestro-v3.0.0/maestro-v3.0.0-midi_data"
    files=xz_files_in_dir(folder_path)
    print(len(files))

    '''
    x_ids = torch.randint(0, vocab_size, (batch_size, block_size), dtype=torch.float32, device=device)
    y_ids = torch.randint(0, vocab_size, (batch_size, block_size), dtype=torch.float32, device=device)

    # Inside model: embedding outputs float32 (or autocast float16/bfloat16), matmuls run in float
    #logits = model(x_ids)  # shape: (batch_size, block_size, vocab_size), floating point
    #loss = F.cross_entropy(logits.view(-1, vocab_size), y_ids.view(-1))  # y_ids must be int64
    t0 = time.time()
    print(x_ids,y_ids)
    t1 = time.time()
    print(x_ids * y_ids)
    t2 = time.time()
    print(x_ids @ torch.transpose(y_ids,0,1))
    t3 = time.time()
    print(t1-t0,t2-t1,t3-t2)
    '''

    import mido 
    path = "/mnt/music/PHD_Prep/github/cogWALLs2384/Python_Testing/soloing_Shaique/maestro-v3.0.0/maestro-v3.0.0-midi_data/MIDI-UNPROCESSED_01-03_R1_2014_MID--AUDIO_01_R1_2014_wav--1.midi"
    mid=mido.MidiFile(path)

    print(f'Type: {mid.type}, Ticks per beat: {mid.ticks_per_beat}, Length: {mid.length} seconds, Number of tracks: {len(mid.tracks)}')

    for i, track in enumerate(mid.tracks):
        print(f'Track {i}: {track.name}, Number of messages: {len(track)}')
        for msg in track[:25]: # Print first 25 messages of each track
            if not msg.is_meta: 
                print(msg)

    events = []

    for track in mid.tracks:
        for msg in track:
            if msg.type == "note_on" and msg.velocity > 0:
                events.append({
                    "time_delta": msg.time,
                    "action": "note_on",
                    "pitch": msg.note,       # 0..127
                    "velocity": msg.velocity # 1..127
                })
            elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
                events.append({
                    "time_delta": msg.time,
                    "action": "note_off",
                    "pitch": msg.note,       # 0..127
                    "velocity": 0
                })

    print("Total note events:", len(events))
    print("Sample events:", events[:10])

import mido
midi_path="/mnt/music/PHD_Prep/github/cogWALLs2384/Python_Testing/soloing_Shaique/violin_dataset/"
def extract_violin_events(midi_path):
    mid = mido.MidiFile(midi_path)
    events = []
    delta_acc = 0

    for track in mid.tracks:
        for msg in track:
            delta_acc += msg.time

            # Skip sustain pedal (CC 64), other CCs, program changes, and meta messages
            if msg.is_meta or msg.type != "note_on" and msg.type != "note_off":
                continue

            if msg.type == "note_on" and msg.velocity > 0:
                events.append({
                    "time_delta": delta_acc,
                    "action": "note_on",
                    "pitch": msg.note,
                    "velocity": msg.velocity,
                })
                delta_acc = 0
            else:  # note_off or note_on with velocity == 0
                events.append({
                    "time_delta": delta_acc,
                    "action": "note_off",
                    "pitch": msg.note,
                    "velocity": 0,
                })
                delta_acc = 0

    return events