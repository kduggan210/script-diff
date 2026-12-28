# Script Diff

A lightweight applied AI pipeline that aligns a film's shooting script against its final `.srt` subtitle track to generate a structured diff of cut lines, improvisations, and paraphrased dialogue.

## How It Works

Instead of dumping a full screenplay and subtitle file into a long-context LLM, `script-diff` separates sequence alignment from semantic analysis:

1. **Parsing & Normalization (`parsers.py`):** Extracts scene-tagged dialogue blocks from plain-text screenplays and merges fragmented `.srt` captions into complete spoken utterances.
2. **Hybrid Similarity Matrix (`aligner.py`):** Combines local ONNX semantic embeddings (`BAAI/bge-small-en-v1.5` via `fastembed`) with lexical fuzzy matching (`rapidfuzz`).
3. **Global Sequence Alignment (`aligner.py`):** Runs Needleman-Wunsch dynamic programming over the similarity matrix to align both sequences globally without losing sync across cut scenes or ad-libs.

## Setup

Requires [uv](https://docs.astral.sh/uv/) and Python 3.13–3.14.

```bash
git clone https://github.com/kduggan210/script-diff.git
cd script-diff
uv sync
