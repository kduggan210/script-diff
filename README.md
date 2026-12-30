# script-diff

A Python CLI pipeline that aligns film screenplays (IMSDb) against subtitle tracks (OpenSubtitles `.srt`) using semantic embeddings and Needleman-Wunsch sequence alignment. It classifies dialogue into **verbatim/paraphrased matches** (`MATCH`), **cut lines** (`CUT`), and **improvised/on-screen additions** (`IMPROVISED`), exporting a structured JSON timeline for downstream inspection or UI work.

## Architecture & Modules

* **Fetcher (`fetch_script.py`)**: Scrapes IMSDb `<pre>` screenplay blocks, checks headers for draft/transcript warnings, and queries OpenSubtitles with optional `--year` filtering and release-tier sorting (`WEB-DL` / streaming > `BluRay` / `WEBRip` > downloads).
* **Parsers (`parsers.py`)**: Adaptive screenplay parser supporting varied IMSDb indentation layouts (including shared action/dialogue margins with indented character cues) plus `.srt` timestamp/utterance parsing.
* **Aligner (`aligner.py`)**: Computes cosine similarity matrices (`bge-small-en-v1.5` embeddings + `numpy`) and runs chronological Needleman-Wunsch dynamic programming (`gap_penalty=0.0`, `match_threshold=0.65`).
* **Runner & Exporter (`run.py`)**: Orchestrates parsing, alignment, console reporting (including both script and screen fidelity percentages), and JSON export to `output/<slug>.json`.

## Prerequisites & Setup

* Python with [`uv`](https://docs.astral.sh/uv/)
* OpenSubtitles API key in a local `.env` file (kept out of Git):

```env
OPENSUBTITLES_API_KEY=your_api_key_here
```

Install dependencies with `uv`:

```powershell
uv sync
```

## Usage

### 1. Fetch Script & Subtitles

Pass the IMSDb "Read Script" URL and `--year` when disambiguating remakes or title collisions:

```powershell
uv run fetch_script.py "[https://imsdb.com/scripts/Social-Network,-The.html](https://imsdb.com/scripts/Social-Network,-The.html)" --year 2010
```

Select a matching subtitle release from the interactive prompt (saves to `data/movie.srt` and `data/script.txt`).

### 2. Align & Export JSON Diff

```powershell
uv run run.py --title "The Social Network"
```

CLI options for `run.py`:

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--title` | `Untitled` | Movie title used for metadata and output slug |
| `--script` | `data/script.txt` | Input screenplay text file |
| `--srt` | `data/movie.srt` | Input subtitle SRT file |
| `--out-dir` | `output` | Output directory for exported JSON diffs |

### 3. Inspect Output

Spot-check summary stats and sample timeline entries:

```powershell
uv run python -c "import json; d=json.load(open('output/get-out.json', encoding='utf-8')); print(d['metadata'], d['stats']); print(len(d['timeline']))"
```

## Validation & Fidelity Benchmarks

Fidelity reflects both alignment accuracy and script-to-cut divergence (draft revisions, reordered beats, or asymmetric utterance counts):

| Movie | Script Lines | Sub Lines | Matched | Script Fidelity | Runtime |
| :--- | :---: | :---: | :---: | :---: | :---: |
| *The Social Network* (2010) | 2,045 | 2,620 | 1,488 | 72.8% | 11.90s |
| *A Real Pain* (2024) | 1,436 | 2,436 | 1,039 | 72.4% | 11.23s |
| *Get Out* (2017) | 1,494 | 1,669 | 604 | 40.4% | 6.50s–7.60s |
| *Whiplash* (2014) | 1,354 | 918 | 539 | 39.8% | 5.26s |

Lower scores on *Get Out* and *Whiplash* align with real draft/edit differences rather than parser failure—for example, the *Get Out* run surfaces early-draft scenes and dialogue absent from the theatrical cut.

## Running Tests

Run the smoke test suite (parser fixtures, alignment invariants, and JSON export) with `uv`:

```powershell
uv run pytest -q
```

## JSON Output Schema

`run.py` writes `output/<slug>.json` with three top-level keys:

```json
{
  "metadata": {
    "title": "Get Out",
    "slug": "get-out",
    "generated_at": "2026-12-29T02:36:01.906195+00:00",
    "runtime_sec": 7.6
  },
  "stats": {
    "script_lines": 1494,
    "subtitle_lines": 1669,
    "matched": 604,
    "cut": 890,
    "improvised": 1065,
    "script_fidelity_pct": 40.4,
    "screen_fidelity_pct": 36.2
  },
  "timeline": [
    {
      "status": "IMPROVISED",
      "score": 0.0,
      "script": null,
      "screen": {
        "index": 0,
        "start_sec": 57.825,
        "end_sec": 68.1,
        "text": "..."
      }
    }
  ]
}
```

## Repository Hygiene

Keep generated artifacts and secrets out of version control:

* Ignored by `.gitignore`: `.env`, `data/`, `output/*.json`, and untracked `examples/*.json`.
* Included showcase: `examples/get-out-sample.json` (trimmed sample for browsing the schema on GitHub).

## Limitations & Future Work

* **Chronological alignment only**: Needleman-Wunsch does not map reordered or non-linear flashbacks across distant timestamps.
* **Draft provenance**: IMSDb drafts do not always match the shooting script or final cut.
* **Next milestones**: Batch runner across multiple titles and a lightweight CLI/HTML scene inspector over exported JSON timelines.