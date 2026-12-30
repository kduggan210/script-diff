import argparse
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path


def normalize_title(title: str) -> str:
    m = re.match(r"^(.*),\s*(The|A|An)$", title.strip(), flags=re.IGNORECASE)
    return f"{m.group(2)} {m.group(1).strip()}" if m else title.strip()


def load_cache(cache_path: Path) -> dict[str, str]:
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))
    return {}


def save_cache(cache_path: Path, cache: dict[str, str]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")


def fetch_tmdb_poster(title: str, year: int | None, api_key: str) -> str:
    params = {"api_key": api_key, "query": title}
    if year:
        params["year"] = str(year)
    url = "https://api.themoviedb.org/3/search/movie?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    results = data.get("results") or []
    if not results:
        return ""
    poster_path = results[0].get("poster_path") or ""
    return f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else ""


def infer_year(meta: dict) -> int | None:
    for key in ("year", "release_year"):
        val = meta.get(key)
        if isinstance(val, int):
            return val
        if isinstance(val, str) and val.isdigit():
            return int(val)
    return None


def make_verdict(stats: dict) -> str:
    kept = float(stats.get("script_fidelity_pct", 0.0))
    screen = float(stats.get("screen_fidelity_pct", 0.0))
    if kept >= 65 and screen >= 50:
        return "Mostly faithful to the draft"
    if kept >= 65:
        return "Stays close to the page, lots of extra banter"
    if screen >= 55:
        return "Trimmed down hard from draft to screen"
    return "Heavy draft divergence and ad-libbed beats"


def build_manifest(
    in_dir: Path,
    tmdb_key: str | None,
    cache_path: Path,
    posters_json: Path | None,
) -> list[dict]:
    overrides = (
        json.loads(posters_json.read_text(encoding="utf-8"))
        if posters_json and posters_json.exists()
        else {}
    )
    cache = load_cache(cache_path)
    films: list[dict] = []

    for path in sorted(in_dir.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        meta = raw.get("metadata", {})
        stats = raw.get("stats", {})

        raw_title = meta.get("title") or path.stem.replace("-", " ").title()
        title = normalize_title(str(raw_title))
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or path.stem
        year = infer_year(meta)
        cache_key = f"{slug}:{year or ''}"

        poster = overrides.get(slug) or cache.get(cache_key, "")
        if not poster and tmdb_key:
            try:
                poster = fetch_tmdb_poster(title, year, tmdb_key)
                cache[cache_key] = poster
            except Exception as exc:
                print(f"Warning: poster lookup failed for {title}: {exc}")

        films.append(
            {
                "title": title,
                "year": year,
                "slug": slug,
                "poster": poster,
                "kept_pct": round(float(stats.get("script_fidelity_pct", 0.0)), 1),
                "scripted_pct": round(float(stats.get("screen_fidelity_pct", 0.0)), 1),
                "verdict": make_verdict(stats),
            }
        )

    if tmdb_key:
        save_cache(cache_path, cache)
    return films


def inject_manifest(template_path: Path, out_path: Path, films: list[dict]) -> None:
    html_text = template_path.read_text(encoding="utf-8")
    payload = json.dumps(films, indent=2, ensure_ascii=False)
    updated, count = re.subn(
        r"const FILMS = \[[\s\S]*?\];",
        f"const FILMS = {payload};",
        html_text,
        count=1,
    )
    if count == 0:
        raise RuntimeError(f"Could not find `const FILMS = [...];` in {template_path}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(updated, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Script Diff index with poster lookups.")
    parser.add_argument("--in-dir", type=Path, default=Path("output"), help="Directory containing exported diff JSONs")
    parser.add_argument("--template", type=Path, default=Path("index.html"), help="HTML template containing FILMS")
    parser.add_argument("--out", type=Path, default=Path("index.html"), help="Output HTML path")
    parser.add_argument("--cache", type=Path, default=Path(".cache/posters.json"), help="Poster URL cache path")
    parser.add_argument("--posters", type=Path, help="Optional JSON map of {slug: poster_url}")
    args = parser.parse_args()

    tmdb_key = os.getenv("TMDB_API_KEY")
    films = build_manifest(args.in_dir, tmdb_key, args.cache, args.posters)
    inject_manifest(args.template, args.out, films)
    print(f"Indexed {len(films)} films -> {args.out}")


if __name__ == "__main__":
    main()