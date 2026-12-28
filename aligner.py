from dataclasses import dataclass
from typing import Literal
import numpy as np
from fastembed import TextEmbedding
from rapidfuzz import fuzz, process, utils
from parsers import ScriptLine, SubLine


@dataclass
class AlignedPair:
    status: Literal["MATCH", "CUT", "IMPROVISED"]
    script_line: ScriptLine | None
    sub_line: SubLine | None
    score: float


def build_similarity_matrix(
    script_lines: list[ScriptLine],
    sub_lines: list[SubLine],
    semantic_weight: float = 0.6,
) -> np.ndarray:
    """Compute an (M x N) blended cosine + fuzzy similarity matrix in [0, 1]."""
    script_texts = [s.text for s in script_lines]
    sub_texts = [s.text for s in sub_lines]

    # 1. Semantic cosine similarity via FastEmbed (ONNX CPU)
    model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
    s_emb = np.array(list(model.embed(script_texts)), dtype=np.float32)
    u_emb = np.array(list(model.embed(sub_texts)), dtype=np.float32)

    # Normalize and compute dot product
    s_emb /= np.linalg.norm(s_emb, axis=1, keepdims=True) + 1e-9
    u_emb /= np.linalg.norm(u_emb, axis=1, keepdims=True) + 1e-9
    cos_sim = np.clip(s_emb @ u_emb.T, 0.0, 1.0)

    # 2. Lexical fuzzy similarity via RapidFuzz cdist (scaled to 0..1)
    fuzzy_sim = (
        process.cdist(
            script_texts,
            sub_texts,
            scorer=fuzz.token_set_ratio,
            processor=utils.default_process,
            workers=-1,
        ).astype(np.float32)
        / 100.0
    )

    return semantic_weight * cos_sim + (1.0 - semantic_weight) * fuzzy_sim


def align_sequences(
    script_lines: list[ScriptLine],
    sub_lines: list[SubLine],
    sim_matrix: np.ndarray,
    gap_penalty: float = -0.35,
    match_threshold: float = 0.45,
) -> list[AlignedPair]:
    """Global sequence alignment using Needleman-Wunsch dynamic programming."""
    m, n = sim_matrix.shape
    dp = np.zeros((m + 1, n + 1), dtype=np.float32)
    ptr = np.zeros((m + 1, n + 1), dtype=np.int8)  # 0=diag, 1=up(cut), 2=left(improv)

    for i in range(1, m + 1):
        dp[i, 0] = i * gap_penalty
        ptr[i, 0] = 1
    for j in range(1, n + 1):
        dp[0, j] = j * gap_penalty
        ptr[0, j] = 2

    # Fill DP table
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            # Shift similarity so low-similarity pairs are penalized vs. gaps
            diag = dp[i - 1, j - 1] + (sim_matrix[i - 1, j - 1] - match_threshold)
            up = dp[i - 1, j] + gap_penalty
            left = dp[i, j - 1] + gap_penalty

            if diag >= up and diag >= left:
                dp[i, j] = diag
                ptr[i, j] = 0
            elif up >= left:
                dp[i, j] = up
                ptr[i, j] = 1
            else:
                dp[i, j] = left
                ptr[i, j] = 2

    # Backtrack
    aligned: list[AlignedPair] = []
    i, j = m, n
    while i > 0 or j > 0:
        move = ptr[i, j]
        if move == 0:
            score = float(sim_matrix[i - 1, j - 1])
            aligned.append(AlignedPair("MATCH", script_lines[i - 1], sub_lines[j - 1], score))
            i -= 1
            j -= 1
        elif move == 1:
            aligned.append(AlignedPair("CUT", script_lines[i - 1], None, 0.0))
            i -= 1
        else:
            aligned.append(AlignedPair("IMPROVISED", None, sub_lines[j - 1], 0.0))
            j -= 1

    aligned.reverse()
    return aligned