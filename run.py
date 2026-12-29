import argparse
import json
import re
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from aligner import align_sequences, build_similarity_matrix
from parsers import parse_screenplay, parse_srt


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "diff"


def main() -> None:
    parser = argparse.ArgumentParser(description="Align screenplay and subtitles and export JSON diff.")
    parser.add_argument("--title", default="Untitled", help="Movie title for metadata and output filename")
    parser.add_argument("--script", default="data/script.txt", help="Path to screenplay text file")
    parser.add_argument("--srt", default="data/movie.srt", help="Path to subtitle SRT file")
    parser.add_argument("--out-dir", default="output", help="Directory for exported JSON files")
    args = parser.parse_args()

    t0 = time.perf_counter()
    script_lines = parse_screenplay(args.script)
    sub_lines = parse_srt(args.srt)
    print(f"Parsed {len(script_lines)} script lines and {len(sub_lines)} subtitle utterances.")

    sim = build_similarity_matrix(script_lines, sub_lines)
    aligned = align_sequences(script_lines, sub_lines, sim)
    runtime_sec = round(time.perf_counter() - t0, 2)

    matches = [a for a in aligned if a.status == "MATCH"]
    cuts = [a for a in aligned if a.status == "CUT"]
    improvs = [a for a in aligned if a.status == "IMPROVISED"]

    script_fidelity = round(len(matches) / len(script_lines) * 100, 1) if script_lines else 0.0
    screen_fidelity = round(len(matches) / len(sub_lines) * 100, 1) if sub_lines else 0.0

    print(
        f"Done in {runtime_sec:.2f}s | "
        f"Matched: {len(matches)} (script: {script_fidelity}%, screen: {screen_fidelity}%) | "
        f"Cut: {len(cuts)} | Improvised: {len(improvs)}"
    )

    slug = slugify(args.title)
    payload = {
        "metadata": {
            "title": args.title,
            "slug": slug,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "runtime_sec": runtime_sec,
        },
        "stats": {
            "script_lines": len(script_lines),
            "subtitle_lines": len(sub_lines),
            "matched": len(matches),
            "cut": len(cuts),
            "improvised": len(improvs),
            "script_fidelity_pct": script_fidelity,
            "screen_fidelity_pct": screen_fidelity,
        },
        "timeline": [
            {
                "status": pair.status,
                "score": round(float(pair.score), 4),
                "script": asdict(pair.script_line) if pair.script_line else None,
                "screen": asdict(pair.sub_line) if pair.sub_line else None,
            }
            for pair in aligned
        ],
    }

    out_path = Path(args.out_dir) / f"{slug}.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Exported diff -> {out_path}")

    print("\n--- Sample Low-Confidence Matches / Paraphrases ---")
    for pair in [m for m in matches if 0.45 <= m.score < 0.75][:5]:
        print(f"[{pair.score:.2f}] SCRIPT: {pair.script_line.text}")
        print(f"       SCREEN: {pair.sub_line.text}\n")


if __name__ == "__main__":
    main()