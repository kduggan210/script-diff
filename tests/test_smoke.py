import json
from pathlib import Path

import numpy as np

import parsers
import run as run_mod


def test_slugify():
    assert run_mod.slugify("The Social Network") == "the-social-network"
    assert run_mod.slugify("Get Out!") == "get-out"
    assert run_mod.slugify("!!!") == "diff"


def test_parse_srt_fixture(tmp_path: Path):
    srt = tmp_path / "sample.srt"
    srt.write_text(
        "1\n00:00:01,500 --> 00:00:03,000\nHello there.\n\n"
        "2\n00:00:04,000 --> 00:00:06,250\nLine one.\nLine two.\n",
        encoding="utf-8",
    )
    utterances = parsers.parse_srt(str(srt))
    assert len(utterances) == 3
    assert utterances[0].start_sec < utterances[0].end_sec
    assert utterances[1].start_sec == utterances[2].start_sec == 4.0
    assert utterances[1].text == "Line one."
    assert utterances[2].text == "Line two."


def test_alignment_and_json_export(tmp_path: Path, monkeypatch):
    script_path = tmp_path / "script.txt"
    srt_path = tmp_path / "movie.srt"
    out_dir = tmp_path / "output"

    # Pad to 80+ lines or match standard IMSDb indentation so the parser detects dialogue
    header = "\n".join(f"Line {i}" for i in range(85))
    script_path.write_text(
        f"{header}\n\n"
        "                         ALICE\n"
        "               We need to leave now.\n\n"
        "                         BOB\n"
        "               Cut line.\n",
        encoding="utf-8",
    )
    srt_path.write_text(
        "1\n00:00:10,000 --> 00:00:12,000\nWe should leave now.\n\n"
        "2\n00:00:15,000 --> 00:00:17,000\nAd-libbed line.\n",
        encoding="utf-8",
    )

    def fake_matrix(script_lines, sub_lines):
        matrix = np.full((len(script_lines), len(sub_lines)), 0.1, dtype=np.float32)
        if len(script_lines) and len(sub_lines):
            matrix[0, 0] = 0.92
        return matrix

    monkeypatch.setattr(run_mod, "build_similarity_matrix", fake_matrix)
    monkeypatch.setattr(
        "sys.argv",
        [
            "run.py",
            "--title",
            "Smoke Test",
            "--script",
            str(script_path),
            "--srt",
            str(srt_path),
            "--out-dir",
            str(out_dir),
        ],
    )

    run_mod.main()

    exported = json.loads((out_dir / "smoke-test.json").read_text(encoding="utf-8"))
    assert {"metadata", "stats", "timeline"} <= set(exported.keys())
    assert {"script_fidelity_pct", "screen_fidelity_pct"} <= set(exported["stats"].keys())

    statuses = {item["status"] for item in exported["timeline"]}
    assert statuses <= {"MATCH", "CUT", "IMPROVISED"}
    for item in exported["timeline"]:
        if item["status"] == "CUT":
            assert item["script"] is not None and item["screen"] is None
        elif item["status"] == "IMPROVISED":
            assert item["script"] is None and item["screen"] is not None