import argparse
import json
import mmap
import os
import random
import torch
import torch.nn as nn
from torch.nn import functional as F


# ==============================================================================
# 1. HYPERPARAMETERS & CLI ARGUMENTS
# ==============================================================================
parser = argparse.ArgumentParser(description="Melody Transformer (Trading-4s / C Phrasing)")
parser.add_argument("-batch_size", type=int, default=128, help="Batch size (e.g., 128)")
parser.add_argument("-train_tokens", type=str, default="train_tokens.txt", help="Training token stream file")
parser.add_argument("-val_tokens", type=str, default="val_tokens.txt", help="Validation token stream file")
parser.add_argument("-ckpt", type=str, default="solo_bot_phrase.pt", help="Model weights checkpoint path")
args = parser.parse_args()

device = "cuda" if torch.cuda.is_available() else "cpu"
batch_size = args.batch_size
block_size = 64
max_iters = 3000
learning_rate = 3e-4
eval_iters = 500
n_embd = 384
n_layer = 8
n_head = 8
dropout = 0.2

print(f"Device: {device} | batch_size: {batch_size} | block_size: {block_size}")


# ==============================================================================
# 2. STRUCTURED MELODY TOKEN VOCABULARY
# ==============================================================================
# Space-separated tokens in train_tokens.txt / val_tokens.txt, e.g.:
#   BAR_START PITCH_60 DUR_4 VEL_80 REST_2 BAR_END
# Adjust DUR_* / VEL_* buckets to match your quantization resolution.
PITCH_TOKENS = [f"PITCH_{m}" for m in range(128)]
REST_TOKENS = [f"REST_{d}" for d in range(1, 33)]     # grid steps up to 1 full bar of 32nds
DUR_TOKENS = [f"DUR_{d}" for d in range(1, 33)]       # note durations in grid steps
VEL_TOKENS = [f"VEL_{v}" for v in range(0, 128, 4)]   # 32 velocity buckets (0..124)
STRUCT_TOKENS = ["<PAD>", "<UNK>", "BAR_START", "BAR_END", "PHRASE_4_START", "PHRASE_4_END"]

vocab = STRUCT_TOKENS + PITCH_TOKENS + REST_TOKENS + DUR_TOKENS + VEL_TOKENS
vocab_size = len(vocab)
token_to_id = {tok: i for i, tok in enumerate(vocab)}
id_to_token = {i: tok for i, tok in enumerate(vocab)}

encode_tokens = lambda tok_list: [token_to_id.get(t, token_to_id["<UNK>"]) for t in tok_list]
decode_tokens = lambda id_list: [id_to_token[int(i)] for i in id_list]


# ==============================================================================
# 3. MEMORY-MAPPED BATCH SAMPLER
# ==============================================================================
def get_random_chunk(split):
    """Reads a random contiguous token slice from train or val using mmap."""
    filename = args.train_tokens if split == "train" else args.val_tokens
    if not os.path.exists(filename):
        raise FileNotFoundError(
            f"Token file '{filename}' not found. Export your quantized melody stream into space-separated tokens first."
        )

    chunk_bytes = max(block_size * batch_size * 12, 65536)
    with open(filename, "rb") as f:
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            file_size = len(mm)
            if file_size <= chunk_bytes + 1:
                mm.seek(0)
                raw = mm.read()
            else:
                start_pos = random.randint(0, file_size - chunk_bytes - 1)
                mm.seek(start_pos)
                raw = mm.read(chunk_bytes)

    text = raw.decode("utf-8", errors="ignore").replace("\r", " ").replace("\n", " ")
    tok_list = text.split()
    if len(tok_list) <= block_size + 1:
        raise ValueError(f"Chunk from '{filename}' had too few tokens ({len(tok_list)}) for block_size={block_size}.")

    return torch.tensor(encode_tokens(tok_list), dtype=torch.long)


def get_batch(split):
    """Samples (B, T) input token sequences and shifted (B, T) next-token targets."""
    data = get_random_chunk(split)
    max_start = len(data) - block_size - 1
    ix = torch.randint(0, max_start, (batch_size,))
    inputs = torch.stack([data[i : i + block_size] for i in ix])
    targets = torch.stack([data[i + 1 : i + block_size + 1] for i in ix])
    return inputs.to(device), targets.to(device)


# ==============================================================================
# 4. LOSS ESTIMATION
# ==============================================================================
@torch.no_grad()
def estimate_loss():
    out = {}
    model.eval()
    for split in ["train", "val"]:
        losses = torch.zeros(eval_iters)
        for k in range(eval_iters):
            X, Y = get_batch(split)
            _, loss = model(X, Y)
            losses[k] = loss.item()
        out[split] = losses.mean().item()
    model.train()
    return out


# ==============================================================================
# 5. GPT ARCHITECTURE (PRE-NORM DECODER FOR MULTI-HEAD MELODY MODELING)
# ==============================================================================
class Head(nn.Module):
    """Single causal self-attention head."""

    def __init__(self, head_size):
        super().__init__()
        self.key = nn.Linear(n_embd, head_size, bias=False)
        self.query = nn.Linear(n_embd, head_size, bias=False)
        self.value = nn.Linear(n_embd, head_size, bias=False)
        self.register_buffer("tril", torch.tril(torch.ones(block_size, block_size)))
        self.dropout = nn.Dropout(dropout)

    def forward(self, x):
        B, T, C = x.shape
        k = self.key(x)     # (B, T, hs)
        q = self.query(x)    # (B, T, hs)
        wei = q @ k.transpose(-2, -1) * (k.shape[-1] ** -0.5)  # (B, T, T)
        wei = wei.masked_fill(self.tril[:T, :T] == 0, float("-inf"))
        wei = F.softmax(wei, dim=-1)
        wei = self.dropout(wei)
        v = self.value(x)    # (B, T, hs)
        return wei @ v      # (B, T, hs)


class MultiHeadAttention(nn.Module):
    """Multiple causal self-attention heads in parallel."""

    def __init__(self, num_heads, head_size):
        super().__init__()
        self.heads = nn.ModuleList([Head(head_size) for _ in range(num_heads)])
        self.proj = nn.Linear(head_size * num_heads, n_embd)
        self.dropout = nn.Dropout(dropout)

    def forward(self, x):
        out = torch.cat([h(x) for h in self.heads], dim=-1)
        return self.dropout(self.proj(out))


class FeedForward(nn.Module):
    """Position-wise MLP block."""

    def __init__(self, emb_dim):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(emb_dim, 4 * emb_dim),
            nn.ReLU(),
            nn.Linear(4 * emb_dim, emb_dim),
            nn.Dropout(dropout),
        )

    def forward(self, x):
        return self.net(x)


class Block(nn.Module):
    """Pre-Norm Transformer decoder block: LayerNorm -> Attention -> Residual -> LayerNorm -> MLP -> Residual."""

    def __init__(self, emb_dim, num_heads):
        super().__init__()
        head_size = emb_dim // num_heads
        self.ln1 = nn.LayerNorm(emb_dim)
        self.sa = MultiHeadAttention(num_heads, head_size)
        self.ln2 = nn.LayerNorm(emb_dim)
        self.ffwd = FeedForward(emb_dim)

    def forward(self, x):
        x = x + self.sa(self.ln1(x))
        x = x + self.ffwd(self.ln2(x))
        return x


class GPTLanguageModel(nn.Module):
    def __init__(self, vocab_sz):
        super().__init__()
        self.token_embedding_table = nn.Embedding(vocab_sz, n_embd)
        self.position_embedding_table = nn.Embedding(block_size, n_embd)
        self.blocks = nn.Sequential(*[Block(n_embd, num_heads=n_head) for _ in range(n_layer)])
        self.ln_f = nn.LayerNorm(n_embd)
        self.lm_head = nn.Linear(n_embd, vocab_sz)
        self.apply(self._init_weights)

    def _init_weights(self, module):
        if isinstance(module, (nn.Linear, nn.Embedding)):
            torch.nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if getattr(module, "bias", None) is not None:
                torch.nn.init.zeros_(module.bias)

    def forward(self, index, targets=None):
        B, T = index.shape
        if T > block_size:
            raise ValueError(f"Sequence length T={T} exceeds block_size={block_size}.")

        tok_embd = self.token_embedding_table(index)  # (B, T, C)
        pos_embd = self.position_embedding_table(torch.arange(T, device=index.device))  # (T, C)
        x = tok_embd + pos_embd
        x = self.blocks(x)
        x = self.ln_f(x)
        logits = self.lm_head(x)  # (B, T, vocab_size)

        if targets is None:
            loss = None
        else:
            B, T, C = logits.shape
            loss = F.cross_entropy(logits.view(B * T, C), targets.view(B * T))

        return logits, loss

    @torch.no_grad()
    def generate(self, index, max_new_tokens, temperature=1.0):
        """Autoregressively samples next tokens while cropping context to block_size."""
        self.eval()
        for _ in range(max_new_tokens):
            idx_cond = index[:, -block_size:]          # (B, <=block_size)
            logits, _ = self(idx_cond)                # (B, T, vocab_size)
            next_logits = logits[:, -1, :] / max(temperature, 1e-6)  # last time step: (B, vocab_size)
            probs = F.softmax(next_logits, dim=-1)    # softmax across vocabulary dim (-1)
            index_next = torch.multinomial(probs, num_samples=1)      # (B, 1)
            index = torch.cat((index, index_next), dim=1)             # append along time dim (1)
        return index


# ==============================================================================
# 6. INITIALIZE MODEL & OPTIONAL CHECKPOINT RESUME
# ==============================================================================
model = GPTLanguageModel(vocab_size).to(device)

if os.path.exists(args.ckpt):
    print(f"Loading model weights from '{args.ckpt}'...")
    state_dict = torch.load(args.ckpt, map_location=device)
    model.load_state_dict(state_dict)
    print("Loaded weights successfully!")
else:
    print("No existing checkpoint found; starting fresh training.")


# ==============================================================================
# 7. TRAINING LOOP & CHECKPOINT SAVE
# ==============================================================================
optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate)

for step in range(max_iters):
    if step % eval_iters == 0:
        losses = estimate_loss()
        print(f"step: {step} | train loss: {losses['train']:.3f} | val loss: {losses['val']:.3f}")

    xb, yb = get_batch("train")
    _, loss = model(xb, yb)
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()

torch.save(model.state_dict(), args.ckpt)
print(f"Saved model weights -> {args.ckpt}")


# ==============================================================================
# 8. SAMPLE MELODY TOKENS
# ==============================================================================
start_id = token_to_id["BAR_START"]
context = torch.tensor([[start_id]], dtype=torch.long, device=device)  # shape (1, 1)
generated_ids = model.generate(context, max_new_tokens=128, temperature=0.9)[0].tolist()
generated_tokens = decode_tokens(generated_ids)
print("Generated tokens:", " ".join(generated_tokens))