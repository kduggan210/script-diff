import time
from parsers import parse_screenplay_txt, parse_srt
from aligner import build_similarity_matrix, align_sequences


def main():
    t0 = time.perf_counter()
    script_lines = parse_screenplay_txt("data/script.txt")
    sub_lines = parse_srt("data/movie.srt")
    print(f"Parsed {len(script_lines)} script lines and {len(sub_lines)} subtitle utterances.")

    sim = build_similarity_matrix(script_lines, sub_lines)
    aligned = align_sequences(script_lines, sub_lines, sim)

    matches = [a for a in aligned if a.status == "MATCH"]
    cuts = [a for a in aligned if a.status == "CUT"]
    improvs = [a for a in aligned if a.status == "IMPROVISED"]

    print(
        f"Done in {time.perf_counter() - t0:.2f}s | "
        f"Matched: {len(matches)} | Cut: {len(cuts)} | Improvised: {len(improvs)}"
    )

    print("\n--- Sample Low-Confidence Matches / Paraphrases ---")
    for pair in [m for m in matches if 0.45 <= m.score < 0.75][:5]:
        print(f"[{pair.score:.2f}] SCRIPT: {pair.script_line.text}")
        print(f"       SCREEN: {pair.sub_line.text}\n")


if __name__ == "__main__":
    main()