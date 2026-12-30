# Script Diff

A Python CLI pipeline and static web inspector that aligns film screenplays (IMSDb) against subtitle tracks (OpenSubtitles `.srt`) using semantic embeddings and Needleman-Wunsch sequence alignment. It classifies dialogue into **kept/paraphrased matches** (`MATCH`), **cut lines** (`CUT`), and **on-screen additions/improv** (`IMPROVISED`), generating both structured JSON timelines and an interactive HTML diff viewer.

## Preview

### Script Catalog (`index.html`)
![Script Diff Catalog](assets/catalog.png)

### Interactive Diff Inspector (`output/<slug>.html`)
![No Country for Old Men Diff Inspector](assets/inspector.png)

## Architecture & Modules

- **One-Command Runner (`add_movie.py`)**: Orchestrates the full pipeline—fetching, alignment, TMDB release-year fallback, HTML inspector generation, and homepage index rebuilding—in a single command.
- **Fetcher (`fetch_script.py`)**: Scrapes IMSDb `<pre>` screenplay blocks, checks headers for draft/transcript warnings, and queries OpenSubtitles with optional `--year` filtering and release-tier sorting (`WEB-DL` / streaming > `BluRay` / `WEBRip` > downloads).
- **Parsers (`parsers.py`)**: Adaptive screenplay parser that handles double-spaced IMSDb files, guards against flush-left action lines and centered shot headers bleeding into dialogue, and filters stray punctuation, alongside `.srt` sentence-level utterance parsing.
- **Aligner (`aligner.py`)**: Computes cosine similarity matrices (`bge-small-en-v1.5` embeddings + `numpy`) and runs chronological Needleman-Wunsch dynamic programming (`gap_penalty=0.0`, `match_threshold=0.65`).
- **Runner & Exporter (`run.py`)**: Runs parsing and alignment, logs console fidelity metrics, and exports `output/<slug>.json`.
- **Web Inspector & Index (`build_inspector.py`, `build_index.py`)**: Builds standalone interactive HTML diff pages (`output/<slug>.html`) with KPI hover tooltips, status/paraphrase filters, and change navigation, plus a searchable `index.html` catalog with TMDB posters and fidelity bars.

## Prerequisites & Setup

- Python with [`uv`](https://docs.astral.sh/uv/)
- API keys in a local `.env` file (kept out of Git):

```env
OPENSUBTITLES_API_KEY=your_opensubtitles_key_here
TMDB_API_KEY=your_tmdb_key_here
```

*(Note: `TMDB_API_KEY` is optional and used for automatic release-year fallback and poster art on `index.html`.)*

Install dependencies with `uv`:

```powershell
uv sync
```

## Usage

### 1. Add a Movie (Recommended)

Pass an IMSDb "Read Script" URL to fetch, align, build the HTML inspector, and update `index.html` in one step:

```powershell
uv run python add_movie.py "[https://imsdb.com/scripts/No-Country-for-Old-Men.html](https://imsdb.com/scripts/No-Country-for-Old-Men.html)"
```

CLI options for `add_movie.py`:

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--title` | URL slug | Override movie title for metadata and output filenames |
| `--year` | TMDB lookup | Release year for subtitle disambiguation and metadata |
| `--out-dir` | `output` | Output directory for JSON and HTML diffs |
| `--skip-index` | `False` | Skip rebuilding `index.html` (useful during batch runs) |

### 2. Batch-Add Multiple Movies

Loop through a list of IMSDb URLs with `--skip-index` and rebuild the homepage once at the end:

```powershell
@(
  "[https://imsdb.com/scripts/A-Real-Pain.html](https://imsdb.com/scripts/A-Real-Pain.html)",
  "[https://imsdb.com/scripts/Adaptation.html](https://imsdb.com/scripts/Adaptation.html)",
  "[https://imsdb.com/scripts/No-Country-for-Old-Men.html](https://imsdb.com/scripts/No-Country-for-Old-Men.html)"
) | ForEach-Object { uv run python add_movie.py $_ --skip-index }; uv run python build_index.py
```

### 3. Run Individual Steps Manually

If you already have local `data/script.txt` and `data/movie.srt` files:

```powershell
uv run python run.py --title "The Social Network"
uv run python build_inspector.py output/the-social-network.json
uv run python build_index.py
```

## Current Catalog & Fidelity Benchmarks

Fidelity reflects both alignment accuracy and genuine script-to-cut divergence (early drafts, on-set improv, or reordered scenes):

| Movie | Year | Kept from Draft | Notes |
| :--- | :---: | :---: | :--- |
| *No Country for Old Men* | 2007 | 86% | Tight Coen Brothers shooting script (88.9% written in advance) |
| *Star Wars: A New Hope* | 1977 | 84% | Mostly faithful to the draft |
| *The Social Network* | 2010 | 78% | Dense dialogue, closely follows Sorkin's draft |
| *A Real Pain* | 2024 | 72% | Stays close to the page with extra on-screen banter |
| *Anora* | 2024 | 50% | Heavy improvisation and ad-libbed beats |
| *Get Out* | 2017 | 40% | Early-draft scenes and dialogue absent from theatrical cut |
| *Adaptation* | 2002 | 29% | Significant draft-to-screen divergence |

## Running Tests

Run the smoke test suite (parser fixtures, alignment invariants, and JSON export) with `uv`:

```powershell
uv run pytest -q
```

## JSON Output Schema

`run.py` writes `output/<slug>.json` with three top-level keys (`metadata`, `stats`, and `timeline`):

```json
{
  "metadata": {
    "title": "No Country for Old Men",
    "slug": "no-country-for-old-men",
    "year": 2007,
    "generated_at": "2026-12-30T00:00:00+00:00",
    "runtime_sec": 8.4
  },
  "stats": {
    "script_lines": 1267,
    "subtitle_lines": 1221,
    "matched": 1086,
    "cut": 181,
    "improvised": 135,
    "script_fidelity_pct": 85.7,
    "screen_fidelity_pct": 88.9
  },
  "timeline": [
    {
      "status": "MATCH",
      "score": 0.9026,
      "script": {
        "index": 0,
        "scene": "EXT. MOUNTAINS - NIGHT",
        "character": "VOICE OVER",
        "text": "I was sheriff of this county when I was twenty-five."
      },
      "screen": {
        "index": 0,
        "start_sec": 37.788,
        "end_sec": 41.834,
        "text": "I was sheriff of this county when I was 25 years old."
      }
    }
  ]
}
```