import argparse
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

def lookup_tmdb_year(title: str) -> int | None:
    api_key = os.environ.get("TMDB_API_KEY")
    if not api_key:
        return None
    url = (
        "https://api.themoviedb.org/3/search/movie?"
        + urllib.parse.urlencode({"api_key": api_key, "query": title})
    )
    try:
        with urllib.request.urlopen(url, timeout=8) as resp:
            results = json.loads(resp.read().decode("utf-8")).get("results", [])
        for item in results:
            release_date = item.get("release_date") or ""
            if len(release_date) >= 4 and release_date[:4].isdigit():
                return int(release_date[:4])
    except Exception:
        return None
    return None

def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "diff"


def normalize_title(title: str) -> str:
    m = re.match(r"^(.*),\s*(The|A|An)$", title.strip(), flags=re.IGNORECASE)
    return f"{m.group(2)} {m.group(1).strip()}" if m else title.strip()


def guess_title_from_url(url: str) -> str:
    name = url.rstrip("/").split("/")[-1]
    name = re.sub(r"\.html?$", "", name, flags=re.IGNORECASE)
    name = name.replace("-", " ").replace("_", " ").strip()
    return normalize_title(name) or "Untitled"


def run_step(cmd: list[str], env: dict[str, str] | None = None) -> None:
    subprocess.run(cmd, check=True, env=env)


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch, diff, inspect, and index a movie in one command.")
    parser.add_argument("url", help="IMSDb Read Script URL")
    parser.add_argument("--title", help="Movie title (defaults to URL slug)")
    parser.add_argument("--year", type=int, help="Release year for subtitle lookup and metadata")
    parser.add_argument("--out-dir", type=Path, default=Path("output"), help="Output directory for JSON/HTML diffs")
    parser.add_argument("--skip-index", action="store_true", help="Skip rebuilding index.html afterward")
    args = parser.parse_args()

    title = normalize_title(args.title) if args.title else guess_title_from_url(args.url)
    slug = slugify(title)
    out_json = args.out_dir / f"{slug}.json"
    out_html = args.out_dir / f"{slug}.html"

    fetch_cmd = [sys.executable, "fetch_script.py", args.url]
    if args.year is not None:
        fetch_cmd.extend(["--year", str(args.year)])
    run_step(fetch_cmd)

    run_step(
        [
            sys.executable,
            "run.py",
            "--title",
            title,
            "--out-dir",
            str(args.out_dir),
        ]
    )

    if out_json.exists():
        data = json.loads(out_json.read_text(encoding="utf-8"))
        meta = data.setdefault("metadata", {})
        meta["title"] = normalize_title(str(meta.get("title") or title))
        meta["slug"] = slug
        year = args.year or meta.get("year") or lookup_tmdb_year(meta["title"])
        if year is not None:
            meta["year"] = int(year)
        out_json.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    if Path("build_inspector.py").exists() and out_json.exists():
        run_step(
            [
                sys.executable,
                "build_inspector.py",
                str(out_json),
                "-o",
                str(out_html),
            ]
        )

    if not args.skip_index and Path("build_index.py").exists():
        run_step([sys.executable, "build_index.py"], env=os.environ.copy())


if __name__ == "__main__":
    main()