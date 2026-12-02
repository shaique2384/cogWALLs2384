import glob
# Imports Python's built-in glob module to find file paths matching wildcard patterns like '*.mid'.
import random
# Imports Python's random module for picking random indices, byte offsets, or elements.
import pickle
# Imports Python's pickle module for serializing/deserializing Python objects (though state_dict is often preferred).
import argparse
# Imports Python's argparse module to read command-line flags when running the script.
import torch
# Imports PyTorch, the core tensor and deep learning framework.
import torch.nn as nn
# Imports PyTorch's neural network building blocks (layers, containers, modules).
from torch.nn import functional as F
# Imports functional neural network operations like softmax, relu, and cross_entropy.
import music21 as m21
# Imports music21 under alias m21 for MIDI parsing, key analysis/transposition, and note/stream handling.

# ==============================================================================
# Section header comment: marks the start of hyperparameters and device configuration.
# 1. HYPERPARAMETERS & DEVICE SETUP
# Section subheader comment: labels group 1.
# ==============================================================================
# Visual divider comment for readability.
parser = argparse.ArgumentParser(description='1-Bar 4/4 Key-of-C Melody GPT')
# Creates a command-line argument parser with a description shown in `--help`.
parser.add_argument('-batch_size', type=str, default='32', help='Batch size')
# Registers the `-batch_size` CLI option as a string defaulting to `'32'`.
args = parser.parse_args()
# Parses the command-line arguments passed when launching the script.

device = 'cuda' if torch.cuda.is_available() else 'cpu'
# Chooses GPU (`'cuda'`) if a CUDA-capable GPU is available, otherwise falls back to `'cpu'`.
batch_size = int(args.batch_size)
# Converts the `-batch_size` string argument into an integer (`batch_size`).
block_size = 24
# Sets the maximum token sequence length (`T`) per 1-bar 4/4 measure (including special/note tokens).
max_iters = 3000
# Sets how many training steps (gradient descent updates) the training loop will run.
learning_rate = 3e-4
# Sets the learning rate (`0.0003`) controlling how large each parameter step is in AdamW.
eval_iters = 200
# Sets how many random batches are averaged each time `estimate_loss` evaluates train/val loss.
n_embd = 384
# Sets the embedding dimension and residual stream width (`C = 384`) for every token.
n_layer = 8
# Sets how many `Block` layers (self-attention + feed-forward) are stacked in sequence.
n_head = 8
# Sets how many parallel self-attention heads run inside each `MultiHeadAttention` layer.
dropout = 0.2
# Sets the dropout probability (`20%`) to randomly zero activations during training for regularization.

ALLOWED_DURATIONS = [0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0]
# Defines valid musical `quarterLength` values (from 16th note `0.25` up to a whole 4/4 bar `4.0`).

def snap_duration(ql):
# Defines a helper function that quantizes a raw duration `ql` to the closest allowed duration.
    return min(ALLOWED_DURATIONS, key=lambda d: abs(d - float(ql)))
    # Finds and returns the element `d` in `ALLOWED_DURATIONS` with the smallest absolute distance to `float(ql)`.


# ==============================================================================
# Section header comment: marks section 2 for MIDI extraction and transposition.
# 2. EXTRACT 1-BAR 4/4 MELODIES NORMALIZED TO THE KEY OF C
# Section subheader comment: describes extracting 1-bar 4/4 bars in Key of C.
# ==============================================================================
# Visual divider comment.
def extract_c_4_4_bars(midi_glob='midi_dataset/*.mid'):
# Defines `extract_c_4_4_bars` with a default glob pattern pointing to `.mid` files in `midi_dataset/`.
    bars = []
    # Initializes an empty list to collect tokenized 1-bar 4/4 sequences.
    for path in glob.glob(midi_glob):
    # Loops over every MIDI file path matching `midi_glob`.
        score = m21.converter.parse(path)
        # Parses the MIDI file at `path` into a `music21` score/stream object.

        key = score.analyze('key')
        # Estimates the musical key (tonic and mode: major/minor) of the parsed score.
        target_tonic = m21.pitch.Pitch('C') if key.mode == 'major' else m21.pitch.Pitch('A')
        # Picks `'C'` for major keys or `'A'` for minor keys as the target tonal center.
        interval = m21.interval.Interval(key.tonic, target_tonic)
        # Computes the musical interval from the detected key tonic to `target_tonic`.
        score_c = score.transpose(interval)
        # Transposes the entire score by `interval` so major melodies sit in C major (and minor in A minor).

        part = score_c.parts[0].makeMeasures()
        # Selects the first part/track and organizes its events into explicit `Measure` objects.
        for m in part.getElementsByClass(m21.stream.Measure):
        # Iterates through each `Measure` in that part.
            ts = m.timeSignature or m.getContextByClass(m21.meter.TimeSignature)
            # Gets the measure's time signature directly or from surrounding meter context.
            if ts is not None and (ts.numerator != 4 or ts.denominator != 4):
            # Checks if a time signature is present and is anything other than `4/4`.
                continue
                # Skips non-4/4 measures and moves to the next measure.

            events = [('BOS', 0.0)]
            # Initializes the measure's event list with a Beginning-Of-Sequence token `('BOS', 0.0)`.
            total_ql = 0.0
            # Initializes accumulated `quarterLength` for this measure at `0.0` (target is `4.0` in 4/4).

            for el in m.flatten().notesAndRests:
            # Flattens nested voices/chords in the measure and iterates over all notes, chords, and rests.
                ql = snap_duration(el.quarterLength)
                # Snaps the element's duration (`el.quarterLength`) to the nearest allowed duration.

                if total_ql + ql > 4.0:
                # Checks if adding `ql` would push the measure past `4.0` quarter lengths.
                    ql = snap_duration(4.0 - total_ql)
                    # Clamps and snaps `ql` to the remaining duration available before `4.0`.
                if ql <= 0:
                # Checks if the resulting duration is zero or negative.
                    continue
                    # Skips invalid/zero-length events.

                if isinstance(el, m21.note.Note):
                # Checks if the current element is a single note.
                    events.append((el.pitch.midi, ql))
                    # Appends a `(midi_pitch_number, quarterLength)` tuple to `events`.
                elif isinstance(el, m21.chord.Chord):
                # Checks if the current element is a chord (multiple simultaneous pitches).
                    events.append((max(p.midi for p in el.pitches), ql))
                    # Extracts the highest MIDI pitch in the chord for a monophonic melody line and pairs it with `ql`.
                elif isinstance(el, m21.note.Rest):
                # Checks if the current element is a rest.
                    events.append(('REST', ql))
                    # Appends a `('REST', quarterLength)` tuple to preserve rhythmic silences.

                total_ql += ql
                # Adds the event's quantized duration `ql` to `total_ql`.
                if total_ql >= 4.0:
                # Checks if the bar has reached `4.0` quarter lengths.
                    break
                    # Stops adding more events to this measure once `4.0` quarter lengths is reached.

            if abs(total_ql - 4.0) < 1e-6 and len(events) > 1:
            # Ensures the measure sums to `4.0` quarter lengths (within floating-point tolerance) and has at least one note/rest.
                events.append(('EOS', 0.0))
                # Appends an End-Of-Sequence marker `('EOS', 0.0)` at the end of the bar.
                bars.append(events)
                # Adds the completed bar event list to `bars`.
    return bars
    # Returns the list of all extracted 1-bar 4/4 event sequences.

bars = extract_c_4_4_bars('midi_dataset/*.mid')
# Calls `extract_c_4_4_bars` on `'midi_dataset/*.mid'` and stores the result in `bars`.
print(f"Extracted {len(bars)} 1-bar 4/4 phrases in Key of C")
# Prints how many 1-bar 4/4 phrases were extracted.


# ==============================================================================
# Section header comment: marks section 3 for tokenization and train/val split.
# 3. COMPOUND (PITCH, QUARTER_LENGTH) TOKENIZER & DATASET SPLIT
# Section subheader comment: labels tokenizer and dataset splitting.
# ==============================================================================
# Visual divider comment.
special_tokens = [('PAD', 0.0), ('BOS', 0.0), ('EOS', 0.0)]
# Defines special structural tokens for padding (`PAD`), bar start (`BOS`), and bar end (`EOS`).

unique_events = sorted(
# Sorts the unique `(pitch, quarterLength)` tokens deterministically.
    list({ev for bar in bars for ev in bar if ev not in special_tokens}),
    # Set comprehension collecting all non-special events across all extracted bars, converted to a list.
    key=lambda x: (-1 if x[0] == 'REST' else x[0], x[1])
    # Sorts `'REST'` first (`-1`), then ascending by MIDI pitch (`x[0]`), then ascending by duration (`x[1]`).
)

vocab = special_tokens + unique_events
# Combines special tokens and sorted musical events into the full vocabulary list.
vocab_size = len(vocab)
# Computes the total vocabulary size (`vocab_size`) used by embeddings and the output head.

token_to_id = {tok: i for i, tok in enumerate(vocab)}
# Builds a dictionary mapping each `(pitch, quarterLength)` token to its integer ID `0 .. vocab_size-1`.
id_to_token = {i: tok for i, tok in enumerate(vocab)}
# Builds the reverse dictionary mapping each integer ID back to its `(pitch, quarterLength)` tuple.

PAD_ID = token_to_id[('PAD', 0.0)]
# Stores the integer token ID for padding (`PAD`).
BOS_ID = token_to_id[('BOS', 0.0)]
# Stores the integer token ID for beginning-of-sequence (`BOS`).
EOS_ID = token_to_id[('EOS', 0.0)]
# Stores the integer token ID for end-of-sequence (`EOS`).

def encode_bar(bar):
# Defines a function to encode one bar's event tuples into a padded tensor of IDs.
    ids = [token_to_id[ev] for ev in bar[:block_size + 1]]
    # Converts up to `block_size + 1` events into integer IDs so `x` and `y` each have length `block_size`.
    while len(ids) < block_size + 1:
    # Pads the list until its length reaches `block_size + 1`.
        ids.append(PAD_ID)
        # Appends `PAD_ID` for unused positions after the bar ends.
    return torch.tensor(ids, dtype=torch.long)
    # Converts the list of integer IDs into a 1D PyTorch tensor of 64-bit integers (`torch.long`).

encoded_bars = torch.stack([encode_bar(b) for b in bars])
# Encodes every bar and stacks them into a 2D tensor of shape `(num_bars, block_size + 1)`.
n = int(0.9 * len(encoded_bars))
# Computes the index for a 90%/10% train/validation split.
train_data = encoded_bars[:n]
# Takes the first 90% of bars as the training set.
val_data = encoded_bars[n:]
# Takes the remaining 10% of bars as the validation set.


# ==============================================================================
# Section header comment: marks section 4 for batching and loss evaluation.
# 4. BATCH SAMPLER & LOSS ESTIMATION
# Section subheader comment: labels batch sampling and loss estimation.
# ==============================================================================
# Visual divider comment.
def get_batch(split):
# Defines `get_batch` to sample a random mini-batch of inputs `x` and next-token targets `y`.
    data = train_data if split == 'train' else val_data
    # Selects `train_data` or `val_data` depending on `split`.
    ix = torch.randint(len(data), (batch_size,))
    # Randomly samples `batch_size` measure indices from `0` to `len(data) - 1`.
    batch = data[ix]
    # Indexes `data` to get a batch of shape `(batch_size, block_size + 1)`.
    x = batch[:, :-1].to(device)
    # Input tensor `x` (all tokens except the last), shape `(B, block_size)`, moved to `device`.
    y = batch[:, 1:].to(device)
    # Target tensor `y` (shifted right by 1 token so `y[t]` is the next token after `x[t]`), moved to `device`.
    return x, y
    # Returns the `(x, y)` pair ready for the model.

@torch.no_grad()
# Decorator disabling autograd tracking inside `estimate_loss` to save memory and speed up evaluation.
def estimate_loss(model):
# Defines `estimate_loss` to compute average train and validation cross-entropy loss.
    out = {}
    # Initializes a dictionary to hold `'train'` and `'val'` average losses.
    model.eval()
    # Switches `model` to evaluation mode (disables dropout).
    for split in ['train', 'val']:
    # Evaluates both `'train'` and `'val'` splits.
        losses = torch.zeros(eval_iters)
        # Allocates a 1D tensor of zeros to store `eval_iters` loss values.
        for k in range(eval_iters):
        # Repeats loss measurement `eval_iters` times for a smoother estimate.
            X, Y = get_batch(split)
            # Samples a batch `(X, Y)` from the current split.
            _, loss = model(X, Y)
            # Runs a forward pass and unpacks the computed `loss` (ignoring `logits`).
            losses[k] = loss.item()
            # Extracts the scalar float loss value into `losses[k]`.
        out[split] = losses.mean()
        # Stores the mean loss across `eval_iters` batches under `out[split]`.
    model.train()
    # Switches `model` back to training mode (re-enables dropout).
    return out
    # Returns the dictionary of average train and validation losses.


# ==============================================================================
# Section header comment: marks section 5 for the GPT/Transformer model classes.
# 5. TRANSFORMER / GPT ARCHITECTURE FOR (PITCH, QUARTER_LENGTH) SEQUENCES
# Section subheader comment: labels the Transformer model section.
# ==============================================================================
# Visual divider comment.
class Head(nn.Module):
# Defines a single causal self-attention head inheriting from `nn.Module`.
    """Single causal self-attention head."""
    # Docstring summarizing the `Head` class.
    def __init__(self, head_size):
    # Constructor for `Head` taking `head_size` (`n_embd // n_head`).
        super().__init__()
        # Initializes the parent `nn.Module` class.
        self.key = nn.Linear(n_embd, head_size, bias=False)
        # Creates linear projection `W_k` from `n_embd` to `head_size` without bias.
        self.query = nn.Linear(n_embd, head_size, bias=False)
        # Creates linear projection `W_q` from `n_embd` to `head_size` without bias.
        self.value = nn.Linear(n_embd, head_size, bias=False)
        # Creates linear projection `W_v` from `n_embd` to `head_size` without bias.

        self.register_buffer('tril', torch.tril(torch.ones(block_size, block_size)))
        # Registers a non-parameter lower-triangular matrix `tril` (`1`s on/below diagonal, `0`s above) as a module buffer.
        self.dropout = nn.Dropout(dropout)
        # Creates a dropout layer on attention weights.

    def forward(self, x):
    # Defines the forward pass of one attention head on input `x` of shape `(B, T, C)`.
        B, T, C = x.shape
        # Unpacks batch size `B`, sequence length `T`, and channel dimension `C` (`n_embd`).
        k = self.key(x)
        # Computes key vectors `k` of shape `(B, T, head_size)`.
        q = self.query(x)
        # Computes query vectors `q` of shape `(B, T, head_size)`.

        wei = q @ k.transpose(-2, -1) * (k.shape[-1] ** -0.5)
        # Computes scaled dot-product attention scores `(B, T, T)`, dividing by `sqrt(head_size)` to stabilize gradients.

        wei = wei.masked_fill(self.tril[:T, :T] == 0, float('-inf'))
        # Sets future token positions (`tril == 0`) to `-inf` so they cannot influence earlier steps.
        wei = F.softmax(wei, dim=-1)
        # Applies softmax across the last dimension (`-1`) so attention weights at each step sum to `1.0` (`-inf` becomes `0.0`).
        wei = self.dropout(wei)
        # Randomly drops attention weights during training according to `dropout`.

        v = self.value(x)
        # Computes value vectors `v` of shape `(B, T, head_size)`.
        return wei @ v
        # Multiplies attention weights `wei` `(B, T, T)` by `v` `(B, T, head_size)` to produce `(B, T, head_size)`.


class MultiHeadAttention(nn.Module):
# Defines multi-head self-attention combining multiple `Head` modules in parallel.
    """Runs multiple attention heads in parallel and merges their outputs."""
    # Docstring summarizing `MultiHeadAttention`.
    def __init__(self, num_heads, head_size):
    # Constructor taking `num_heads` (`n_head`) and `head_size` per head.
        super().__init__()
        # Initializes `nn.Module`.
        self.heads = nn.ModuleList([Head(head_size) for _ in range(num_heads)])
        # Creates a `ModuleList` of `num_heads` independent `Head` instances so PyTorch tracks their parameters.
        self.proj = nn.Linear(head_size * num_heads, n_embd)
        # Creates an output linear projection `W_o` mapping concatenated heads back to `n_embd`.
        self.dropout = nn.Dropout(dropout)
        # Creates a dropout layer after the output projection.

    def forward(self, x):
    # Defines the forward pass of `MultiHeadAttention` on input `x` `(B, T, n_embd)`.
        out = torch.cat([h(x) for h in self.heads], dim=-1)
        # Runs each head `h(x)` and concatenates their outputs along the last dimension (`-1`) to shape `(B, T, n_embd)`.
        return self.dropout(self.proj(out))
        # Projects `out` through `self.proj` and applies dropout.


class FeedForward(nn.Module):
# Defines the position-wise feed-forward MLP sub-layer inside each Transformer block.
    """Position-wise MLP applied independently at every step to process attended features."""
    # Docstring summarizing `FeedForward`.
    def __init__(self, n_embd):
    # Constructor taking `n_embd`.
        super().__init__()
        # Initializes `nn.Module`.
        self.net = nn.Sequential(
        # Builds a sequential stack of layers for the MLP.
            nn.Linear(n_embd, 4 * n_embd),
            # Expands feature width from `n_embd` (`384`) to `4 * n_embd` (`1536`).
            nn.ReLU(),
            # Applies rectified linear unit non-linearity: `max(0, z)`.
            nn.Linear(4 * n_embd, n_embd),
            # Projects the expanded `1536`-d representation back down to `n_embd` (`384`).
            nn.Dropout(dropout),
            # Applies dropout regularization to the MLP output.
        )
        # Closes `nn.Sequential(...)`.

    def forward(self, x):
    # Defines the forward pass of `FeedForward`.
        return self.net(x)
        # Passes input `x` through `self.net` and returns the result.


class Block(nn.Module):
# Defines a single Transformer decoder block combining attention and feed-forward layers.
    """One Transformer layer: Self-Attention (communication across steps) + FeedForward (computation per step)."""
    # Docstring summarizing `Block`.
    def __init__(self, n_embd, n_head):
    # Constructor taking `n_embd` and `n_head`.
        super().__init__()
        # Initializes `nn.Module`.
        head_size = n_embd // n_head
        # Computes integer per-head dimension (`384 // 8 = 48`).
        self.sa = MultiHeadAttention(n_head, head_size)
        # Instantiates the multi-head causal self-attention sub-layer.
        self.ffwd = FeedForward(n_embd)
        # Instantiates the position-wise feed-forward sub-layer.
        self.ln1 = nn.LayerNorm(n_embd)
        # Creates first `LayerNorm` normalizing across the `n_embd` feature dimension.
        self.ln2 = nn.LayerNorm(n_embd)
        # Creates second `LayerNorm` normalizing across the `n_embd` feature dimension.

    def forward(self, x):
    # Defines the forward pass through one Transformer block.
        x = self.ln1(x + self.sa(x))
        # Adds self-attention output to residual `x` and applies `ln1` (post-norm residual connection).
        x = self.ln2(x + self.ffwd(x))
        # Adds feed-forward output to `x` and applies `ln2` (post-norm residual connection).
        return x
        # Returns the updated `(B, T, n_embd)` representation.


class MelodyGPT(nn.Module):
# Defines the full autoregressive Transformer model for `(pitch, quarterLength)` sequences.
    def __init__(self, vocab_size):
    # Constructor taking `vocab_size`.
        super().__init__()
        # Initializes `nn.Module`.
        self.token_embedding_table = nn.Embedding(vocab_size, n_embd)
        # Learnable embedding table mapping token IDs (`0 .. vocab_size-1`) to `n_embd`-d vectors.
        self.position_embedding_table = nn.Embedding(block_size, n_embd)
        # Learnable positional embedding table mapping step positions (`0 .. block_size-1`) to `n_embd`-d vectors.
        self.blocks = nn.Sequential(*[Block(n_embd, n_head=n_head) for _ in range(n_layer)])
        # Unpacks `n_layer` `Block` instances into an `nn.Sequential` stack.
        self.ln_f = nn.LayerNorm(n_embd)
        # Final `LayerNorm` applied after all Transformer blocks.
        self.lm_head = nn.Linear(n_embd, vocab_size)
        # Final linear head projecting `n_embd` features to `vocab_size` logits per position.
        self.apply(self._init_weights)
        # Recursively applies `_init_weights` to every submodule in `MelodyGPT`.

    def _init_weights(self, module):
    # Helper method for custom weight initialization.
        if isinstance(module, nn.Linear):
        # Checks if `module` is an `nn.Linear` layer.
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            # Initializes linear weights from a normal distribution with mean `0.0` and std `0.02`.
            if module.bias is not None:
            # Checks if the linear layer has a bias vector.
                nn.init.zeros_(module.bias)
                # Initializes bias entries to `0.0`.
        elif isinstance(module, nn.Embedding):
        # Checks if `module` is an `nn.Embedding` lookup table.
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            # Initializes embedding weights from a normal distribution with mean `0.0` and std `0.02`.

    def forward(self, index, targets=None):
    # Defines the forward pass given token `index` `(B, T)` and optional `targets` `(B, T)`.
        B, T = index.shape
        # Unpacks batch size `B` and current sequence length `T`.
        tok_embd = self.token_embedding_table(index)
        # Looks up token embeddings of shape `(B, T, n_embd)`.
        pos_embd = self.position_embedding_table(torch.arange(T, device=device))
        # Looks up positional embeddings for positions `0 .. T-1` on `device`, shape `(T, n_embd)`.
        x = self.ln_f(self.blocks(tok_embd + pos_embd))
        # Combines token + position embeddings, runs through all `Block`s, and applies final `LayerNorm` `ln_f`.
        logits = self.lm_head(x)
        # Projects `x` `(B, T, n_embd)` to unnormalized vocabulary scores (`logits`) of shape `(B, T, vocab_size)`.

        loss = None
        # Defaults `loss` to `None` when no `targets` are provided (such as during inference).
        if targets is not None:
        # Computes training loss when `targets` are supplied.
            B, T, C = logits.shape
            # Unpacks batch size `B`, sequence length `T`, and vocabulary size `C`.
            loss = F.cross_entropy(
            # Computes cross-entropy loss between predicted logits and target token IDs.
                logits.view(B * T, C),
                # Flattens `logits` from `(B, T, C)` to `(B * T, C)`.
                targets.view(B * T),
                # Flattens `targets` from `(B, T)` to `(B * T,)`.
                ignore_index=PAD_ID
                # Ignores positions whose target is `PAD_ID` so padding does not contribute to loss or gradients.
            )
        return logits, loss
        # Returns `logits` and scalar `loss` (or `None`).

    @torch.no_grad()
    # Disables gradient tracking during generation to reduce memory use and speed up sampling.
    def generate_bar(self, max_new_tokens=block_size):
    # Defines autoregressive generation for one 4/4 measure (`4.0` quarter lengths).
        self.eval()
        # Sets model to evaluation mode (turns off dropout).
        index = torch.tensor([[BOS_ID]], dtype=torch.long, device=device)
        # Initializes input context with a single `BOS_ID` token of shape `(1, 1)` on `device`.
        elapsed_ql = 0.0
        # Tracks total musical duration (`quarterLength`) generated so far in the current 4/4 bar.
        generated_events = []
        # Initializes an empty list to store generated `(pitch_val, ql)` tuples.

        for _ in range(max_new_tokens):
        # Loops up to `max_new_tokens` steps to build the bar.
            index_cond = index[:, -block_size:]
            # Crops the context window to the last `block_size` tokens so `T` never exceeds `position_embedding_table` size.
            logits, _ = self(index_cond)
            # Runs a forward pass on `index_cond` to get `logits` of shape `(1, T, vocab_size)`.
            logits = logits[:, -1, :]
            # Selects logits at the final time step (`-1`), which predicts the next token, shape `(1, vocab_size)`.
            logits[:, PAD_ID] = float('-inf')
            # Sets `PAD_ID`'s logit to `-inf` so padding is never sampled during generation.
            probs = F.softmax(logits, dim=-1)
            # Converts logits into probability scores across the vocabulary dimension (`dim=-1`).
            index_next = torch.multinomial(probs, num_samples=1)
            # Samples 1 next token ID according to the probability distribution `probs`.
            next_id = index_next.item()
            # Extracts the sampled integer token ID from the `(1, 1)` tensor.

            if next_id == EOS_ID:
            # Checks if the model sampled the End-Of-Sequence token.
                break
                # Stops generating early if `EOS_ID` is chosen.

            pitch_val, ql = id_to_token[next_id]
            # Unpacks the `(pitch_or_REST, quarterLength)` pair for `next_id`.
            if elapsed_ql + ql > 4.0:
            # Checks if adding `ql` would push total measure duration past `4.0` quarter lengths.
                ql = snap_duration(4.0 - elapsed_ql)
                # Adjusts and snaps `ql` to fit exactly within the remaining space up to `4.0`.
            if ql > 0:
            # Checks that the resulting duration is positive.
                generated_events.append((pitch_val, ql))
                # Appends the `(pitch_val, ql)` event to `generated_events`.
                elapsed_ql += ql
                # Updates `elapsed_ql` with the added duration.

            index = torch.cat((index, index_next), dim=1)
            # Appends `index_next` onto `index` along the sequence/time axis (`dim=1`).
            if elapsed_ql >= 4.0:
            # Checks if a complete 4.0 quarter-length (`4/4`) bar has been filled.
                break
                # Stops generation once the 4/4 bar is complete.

        return generated_events
        # Returns the list of generated `(pitch_val, ql)` events for the measure.


# ==============================================================================
# Section header comment: marks section 6 for exporting generated events to MIDI.
# 6. EXPORT GENERATED (PITCH, QUARTER_LENGTH) STREAM TO MIDI
# Section subheader comment: labels MIDI export helper.
# ==============================================================================
# Visual divider comment.
def events_to_midi(events, out_path='generated_c_4_4.mid'):
# Defines `events_to_midi` to convert a list of `(pitch_val, ql)` events into a `.mid` file.
    s = m21.stream.Stream()
    # Creates a new `music21` `Stream` container.
    s.append(m21.meter.TimeSignature('4/4'))
    # Adds a `4/4` time signature to the start of the stream.
    s.append(m21.key.Key('C'))
    # Adds a C major key signature (`Key('C')`) to the stream.

    for pitch_val, ql in events:
    # Iterates through each `(pitch_val, ql)` tuple in `events`.
        if pitch_val == 'REST':
        # Checks if the event represents a rest rather than a pitched note.
            el = m21.note.Rest(quarterLength=ql)
            # Creates a `music21` `Rest` object with duration `ql`.
        else:
        # Handles pitched note events (`pitch_val` is a MIDI pitch integer).
            el = m21.note.Note(midi=pitch_val, quarterLength=ql)
            # Creates a `music21` `Note` object with MIDI pitch `pitch_val` and duration `ql`.

        s.append(el)
        # Appends the `Note` or `Rest` object into the `music21` stream `s`.

    s.write('midi', fp=out_path)
    # Writes the stream out as a standard MIDI file at `out_path`.
    print(f"Saved 1-bar 4/4 melody in C to {out_path}: {events}")
    # Prints confirmation and the list of generated `(pitch, quarterLength)` events.