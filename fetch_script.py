import html
import re
import sys
import urllib.request
from pathlib import Path


def fetch_imsdb_script(url: str, output_path: str = "data/script.txt") -> None:
    req = urllib.request.Request(
        url.strip(),
        headers={"User-Agent": "Mozilla/5.0"},
    )
    with urllib.request.urlopen(req) as resp:
        page = resp.read().decode("utf-8", errors="ignore")

    match = re.search(r"<pre>(.*?)</pre>", page, re.DOTALL | re.IGNORECASE)
    if not match:
        raise ValueError(
            "No <pre> script block found. Make sure you're using the actual "
            "'Read Script' URL (e.g., https://imsdb.com/scripts/Aliens.html)."
        )

    text = html.unescape(re.sub(r"<[^>]+>", "", match.group(1)))

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")

    print(f"Saved {len(text):,} characters ({len(text.splitlines()):,} lines) to {out}")


def main() -> None:
    url = sys.argv[1] if len(sys.argv) > 1 else input("Paste IMSDb script URL: ").strip()
    if not url:
        print("No URL provided.")
        return

    out = sys.argv[2] if len(sys.argv) > 2 else "data/script.txt"
    fetch_imsdb_script(url, out)


if __name__ == "__main__":
    main()