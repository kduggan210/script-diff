import html
import os
import re
import sys
import argparse
from pathlib import Path
from urllib.parse import unquote

import httpx
from dotenv import load_dotenv

load_dotenv()

OS_API_BASE = "https://api.opensubtitles.com/api/v1"
USER_AGENT = "scriptdiff v0.1"


def check_draft_header(text: str) -> None:
    """Scan the first 80 lines for draft/transcript indicators."""
    header = "\n".join(text.splitlines()[:80]).upper()

    good_patterns = [
        r"SHOOTING\s+SCRIPT",
        r"FINAL\s+DRAFT",
        r"PRODUCTION\s+DRAFT",
        r"REVISED\s+(DRAFT|PAGES)",
        r"CONTINUITY\s+SCRIPT",
    ]
    warn_patterns = [
        r"TRANSCRIPT",
        r"FIRST\s+DRAFT",
        r"EARLY\s+DRAFT",
        r"ROUGH\s+DRAFT",
    ]

    found_good = [p for p in good_patterns if re.search(p, header)]
    found_warn = [p for p in warn_patterns if re.search(p, header)]

    if found_warn:
        print(f"[!] Draft warning: header mentions '{found_warn[0].replace(r'\s+', ' ')}'.")
        print("    Transcripts or early drafts may skew diff results.")
    elif found_good:
        print(f"[OK] Draft check: header mentions '{found_good[0].replace(r'\s+', ' ')}'.")
    else:
        print("[?] Draft check: no draft label found in first 80 lines (verify on IMSDb).")


def guess_title_from_url(url: str) -> str:
    """Convert 'https://imsdb.com/scripts/Godfather,-The.html' -> 'The Godfather'."""
    slug = unquote(url.rstrip("/").split("/")[-1])
    slug = re.sub(r"\.html?$", "", slug, flags=re.IGNORECASE)
    title = slug.replace("-", " ").strip()

    # Handle IMSDb's ', The' / ', A' suffix convention
    m = re.match(r"^(.*),\s*(The|A|An)$", title, flags=re.IGNORECASE)
    if m:
        title = f"{m.group(2)} {m.group(1)}"
    return title


def fetch_imsdb_script(url: str, output_path: str = "data/script.txt") -> str:
    resp = httpx.get(url.strip(), headers={"User-Agent": "Mozilla/5.0"}, follow_redirects=True)
    resp.raise_for_status()

    match = re.search(r"<pre>(.*?)</pre>", resp.text, re.DOTALL | re.IGNORECASE)
    if not match:
        raise ValueError(
            "No <pre> script block found. Use the actual 'Read Script' URL "
            "(e.g., https://imsdb.com/scripts/Aliens.html)."
        )

    text = html.unescape(re.sub(r"<[^>]+>", "", match.group(1)))

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")

    print(f"Saved script: {len(text):,} chars ({len(text.splitlines()):,} lines) -> {out}")
    check_draft_header(text)
    return text


def subtitle_sort_key(item: dict) -> tuple[int, int]:
    """Prioritize official WEB-DL, then BluRay/WEBRip, then download count."""
    attrs = item.get("attributes", {})
    file_name = attrs["files"][0].get("file_name", "").upper()
    downloads = attrs.get("download_count", 0)

    if re.search(r"WEB[-.]?DL|AMZN|NF|DSNP|ATVP", file_name):
        tier = 2
    elif re.search(r"BLURAY|BDRIP|WEB[-.]?RIP", file_name):
        tier = 1
    else:
        tier = 0

    return (tier, downloads)


def lookup_tmdb_id(title: str, year: int | None = None) -> int | None:
    """Resolve a movie title (+ optional year) to a TMDB ID."""
    api_key = os.getenv("TMDB_API_KEY", "").strip()
    if not api_key:
        return None

    params: dict[str, object] = {
        "api_key": api_key,
        "query": title,
        "include_adult": "false",
    }
    if year:
        params["year"] = year

    try:
        resp = httpx.get(
            "https://api.themoviedb.org/3/search/movie",
            params=params,
            timeout=10.0,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        if not results:
            return None

        top = results[0]
        tmdb_id = top.get("id")
        rel_year = (top.get("release_date") or "")[:4] or "????"
        print(f"[TMDB] Matched '{top.get('title')}' ({rel_year}) -> tmdb_id={tmdb_id}")
        return tmdb_id
    except httpx.HTTPError as exc:
        print(f"[!] TMDB lookup failed ({exc}); falling back to title search.")
        return None


def fetch_opensubtitles_srt(
    title: str,
    year: int | None = None,
    tmdb_id: int | None = None,
    output_path: str = "data/movie.srt",
) -> None:
    api_key = os.getenv("OPENSUBTITLES_API_KEY", "").strip()
    if not api_key:
        print("\n[!] OPENSUBTITLES_API_KEY not found in .env — skipping subtitle fetch.")
        return

    headers = {
        "Api-Key": api_key,
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    resolved_tmdb_id = tmdb_id or lookup_tmdb_id(title, year=year)

    params: dict[str, object] = {
        "languages": "en",
        "hearing_impaired": "exclude",
        "order_by": "download_count",
        "order_direction": "desc",
    }
    if resolved_tmdb_id:
        params["tmdb_id"] = resolved_tmdb_id
        print(f"\nSearching OpenSubtitles for tmdb_id={resolved_tmdb_id}...")
    else:
        params["query"] = title
        if year:
            params["year"] = year
        print(f"\nSearching OpenSubtitles for: '{title}'" + (f" ({year})" if year else "") + "...")

    with httpx.Client(headers=headers, timeout=20.0, follow_redirects=True) as client:
        search_resp = client.get(f"{OS_API_BASE}/subtitles", params=params)
        search_resp.raise_for_status()
        results = search_resp.json().get("data", [])

        candidates = [r for r in results if r.get("attributes", {}).get("files")]
        if not candidates:
            print("[!] No subtitle matches found.")
            return

        candidates.sort(key=subtitle_sort_key, reverse=True)
        candidates = candidates[:5]

        print("\nTop subtitle matches:")
        for idx, item in enumerate(candidates, start=1):
            attrs = item["attributes"]
            feat = attrs.get("feature_details", {})
            movie_name = feat.get("movie_name") or feat.get("title") or "Unknown"
            feat_year = feat.get("year") or "????"
            downloads = attrs.get("download_count", 0)
            file_name = attrs["files"][0].get("file_name", "")
            print(f"  [{idx}] {movie_name} ({feat_year}) — {downloads:,} downloads | {file_name}")

        choice = input("\nSelect subtitle [1-5] (Enter for 1, 'q' to skip): ").strip().lower()
        if choice == "q":
            print("Skipped subtitle download.")
            sys.exit(2)

        idx = int(choice) - 1 if choice.isdigit() and 1 <= int(choice) <= len(candidates) else 0
        file_id = candidates[idx]["attributes"]["files"][0]["file_id"]

        dl_resp = client.post(f"{OS_API_BASE}/download", json={"file_id": file_id})
        dl_resp.raise_for_status()
        dl_data = dl_resp.json()

        srt_resp = client.get(dl_data["link"])
        srt_resp.raise_for_status()

        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(srt_resp.content)

        remaining = dl_data.get("remaining", "?")
        print(f"Saved subtitles -> {out} (OpenSubtitles quota remaining today: {remaining})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch IMSDb script and OpenSubtitles SRT.")
    parser.add_argument("url", nargs="?", help="IMSDb script URL")
    parser.add_argument("--year", type=int, default=None, help="Release year to filter TMDB/OpenSubtitles")
    parser.add_argument("--tmdb-id", type=int, default=None, help="Optional TMDB movie ID override")
    args = parser.parse_args()

    url = args.url or input("Paste IMSDb script URL: ").strip()
    if not url:
        print("No URL provided.")
        return

    fetch_imsdb_script(url)
    title = guess_title_from_url(url)
    fetch_opensubtitles_srt(title, year=args.year, tmdb_id=args.tmdb_id)


if __name__ == "__main__":
    main()