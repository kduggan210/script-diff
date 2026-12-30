import argparse
import html
import json
from pathlib import Path


def format_ts(sec: float | None) -> str:
    if sec is None:
        return "--:--"
    total = int(sec)
    mins, secs = divmod(total, 60)
    return f"{mins:02d}:{secs:02d}"


def build_html(data: dict) -> str:
    meta = data.get("metadata", {})
    stats = data.get("stats", {})
    timeline = data.get("timeline", [])
    title = html.escape(str(meta.get("title", "Untitled")))
    embedded = json.dumps(timeline, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{title} — script-diff inspector</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 24px; background: #0f1115; color: #e6e8ef; }}
    .bar {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 16px; }}
    input, button {{ background: #1a1f29; color: #e6e8ef; border: 1px solid #2e3646; border-radius: 6px; padding: 6px 10px; }}
    button.active {{ outline: 2px solid #7aa2f7; }}
    .stats {{ display: flex; gap: 16px; margin-bottom: 16px; color: #a9b1c6; font-size: 14px; }}
    .row {{ border: 1px solid #242b38; border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; background: #151922; }}
    .meta {{ display: flex; gap: 10px; font-size: 12px; color: #9aa4bc; margin-bottom: 6px; }}
    .badge {{ padding: 2px 6px; border-radius: 4px; font-weight: 600; }}
    .MATCH {{ background: #1e3a2f; color: #7ce0b3; }}
    .CUT {{ background: #3b2328; color: #ff9aa2; }}
    .IMPROVISED {{ background: #38311d; color: #ffd166; }}
    .cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
    .pane {{ font-size: 14px; line-height: 1.4; white-space: pre-wrap; }}
    .muted {{ color: #6c758d; font-style: italic; }}
  </style>
</head>
<body>
  <h1>{title} — Timeline Inspector</h1>
  <div class="stats">
    <span>Script fidelity: <strong>{stats.get("script_fidelity_pct", "?")}%</strong></span>
    <span>Screen fidelity: <strong>{stats.get("screen_fidelity_pct", "?")}%</strong></span>
    <span id="shown-count"></span>
  </div>
  <div class="bar">
    <button class="filter active" data-status="MATCH">MATCH</button>
    <button class="filter active" data-status="CUT">CUT</button>
    <button class="filter active" data-status="IMPROVISED">IMPROVISED</button>
    <input id="q" type="search" placeholder="Filter character, scene, or line..." />
    <label><input id="low-conf" type="checkbox" /> Paraphrases (< 0.75)</label>
    <button id="next-div" type="button">Next divergence</button>
  </div>
  <div id="list"></div>
  <script>
    const TIMELINE = {embedded};
    const active = new Set(["MATCH", "CUT", "IMPROVISED"]);
    const listEl = document.getElementById("list");
    const qEl = document.getElementById("q");
    const lowEl = document.getElementById("low-conf");
    const countEl = document.getElementById("shown-count");
    let divCursor = 0;

    function fmtTs(sec) {{
      if (sec == null) return "--:--";
      const s = Math.floor(sec);
      return `${{String(Math.floor(s / 60)).padStart(2, "0")}}:${{String(s % 60).padStart(2, "0")}}`;
    }}

    function render() {{
      const q = qEl.value.trim().toLowerCase();
      const lowOnly = lowEl.checked;
      const rows = TIMELINE.filter((item) => {{
        if (!active.has(item.status)) return false;
        if (lowOnly && !(item.status === "MATCH" && item.score < 0.75)) return false;
        if (!q) return true;
        const hay = [
          item.script?.character,
          item.script?.scene,
          item.script?.text,
          item.screen?.text,
        ].filter(Boolean).join(" ").toLowerCase();
        return hay.includes(q);
      }});

      countEl.textContent = `Showing ${{rows.length}} / ${{TIMELINE.length}} entries`;
      listEl.innerHTML = rows.map((item, idx) => {{
        const sc = item.script;
        const sr = item.screen;
        const ts = sr ? `${{fmtTs(sr.start_sec)}}–${{fmtTs(sr.end_sec)}}` : "--:--";
        const left = sc
          ? `<strong>${{sc.character || "SCRIPT"}}</strong> <span class="muted">(${{sc.scene || ""}})</span>\\n${{sc.text}}`
          : `<span class="muted">No script line</span>`;
        const right = sr
          ? `<strong>SCREEN</strong>\\n${{sr.text}}`
          : `<span class="muted">No subtitle line</span>`;
        return `<div class="row" data-div="${{item.status !== "MATCH" ? "1" : "0"}}">
          <div class="meta">
            <span class="badge ${{item.status}}">${{item.status}}</span>
            <span>score: ${{Number(item.score || 0).toFixed(2)}}</span>
            <span>${{ts}}</span>
            <span>#${{idx}}</span>
          </div>
          <div class="cols"><div class="pane">${{left}}</div><div class="pane">${{right}}</div></div>
        </div>`;
      }}).join("");
    }}

    document.querySelectorAll("button.filter").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        const st = btn.dataset.status;
        if (active.has(st)) {{ active.delete(st); btn.classList.remove("active"); }}
        else {{ active.add(st); btn.classList.add("active"); }}
        render();
      }});
    }});
    qEl.addEventListener("input", render);
    lowEl.addEventListener("change", render);
    document.getElementById("next-div").addEventListener("click", () => {{
      const divs = [...document.querySelectorAll('.row[data-div="1"]')];
      if (!divs.length) return;
      const target = divs[divCursor % divs.length];
      divCursor += 1;
      target.scrollIntoView({{ behavior: "smooth", block: "center" }});
    }});
    render();
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a standalone HTML timeline inspector.")
    parser.add_argument("json_path", type=Path, help="Path to exported script-diff JSON")
    parser.add_argument("-o", "--out", type=Path, help="Output HTML path (defaults to same stem)")
    args = parser.parse_args()

    data = json.loads(args.json_path.read_text(encoding="utf-8"))
    out_path = args.out or args.json_path.with_suffix(".html")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(build_html(data), encoding="utf-8")
    print(f"Wrote inspector -> {out_path}")


if __name__ == "__main__":
    main()