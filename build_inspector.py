import argparse
import html
import json
import re
from pathlib import Path


def normalize_title(title: str) -> str:
    m = re.match(r"^(.*),\s*(The|A|An)$", title.strip(), flags=re.IGNORECASE)
    return f"{m.group(2)} {m.group(1).strip()}" if m else title.strip()


def build_html(data: dict) -> str:
    meta = data.get("metadata", {})
    stats = data.get("stats", {})
    timeline = data.get("timeline", [])
    raw_title = str(meta.get("title", "Untitled"))
    title = html.escape(normalize_title(raw_title))
    year = meta.get("year") or meta.get("release_year")
    year_label = f" ({html.escape(str(year))})" if year else ""
    embedded = json.dumps(timeline, ensure_ascii=False).replace("</", "<\\/")

    matched = sum(1 for item in timeline if item.get("status") == "MATCH")
    cut = sum(1 for item in timeline if item.get("status") == "CUT")
    improv = sum(1 for item in timeline if item.get("status") == "IMPROVISED")

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title}{year_label} — Script Diff</title>
  <style>
    :root {{
      --bg: #0f1115;
      --surface: #151922;
      --border: #242b38;
      --text: #eef1f7;
      --muted: #98a2b6;
      --accent: #7aa2f7;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      font-family: system-ui, -apple-system, sans-serif;
      margin: 0;
      padding: 24px;
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
    }}
    .wrap {{ max-width: 1080px; margin: 0 auto; }}
    .back {{
      display: inline-block;
      color: var(--muted);
      text-decoration: none;
      font-size: 13px;
      margin-bottom: 10px;
    }}
    .back:hover {{ color: var(--accent); }}
    h1 {{ margin: 0 0 12px; font-size: 26px; letter-spacing: -0.02em; }}
    .kpis {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 10px;
      margin-bottom: 18px;
    }}
    .kpi {{
      position: relative;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px 14px;
    }}
    .kpi[data-tip] {{ cursor: help; }}
    .kpi[data-tip] .kpi-label {{
      text-decoration: underline dotted var(--border);
      text-underline-offset: 3px;
    }}
    .kpi[data-tip]::after {{
      content: attr(data-tip);
      position: absolute;
      left: 12px;
      top: calc(100% + 6px);
      width: 220px;
      padding: 8px 10px;
      border-radius: 8px;
      background: #0b0d12;
      border: 1px solid var(--border);
      color: var(--text);
      font-size: 12px;
      line-height: 1.4;
      box-shadow: 0 8px 20px rgba(0, 0, 0, 0.45);
      opacity: 0;
      pointer-events: none;
      transform: translateY(-2px);
      transition: opacity 0.15s ease, transform 0.15s ease;
      z-index: 20;
    }}
    .kpi:last-child[data-tip]::after {{
      left: auto;
      right: 12px;
    }}
    .kpi[data-tip]:hover::after,
    .kpi[data-tip]:focus-visible::after {{
      opacity: 1;
      transform: translateY(0);
    }}
    .kpi-label {{ font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
    .kpi-value {{ font-size: 20px; font-weight: 700; margin-top: 2px; }}
    .bar {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 16px; }}
    input[type="search"], button {{
      background: var(--surface);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 7px 12px;
      font-size: 13px;
    }}
    input[type="search"] {{ min-width: 240px; flex: 1; max-width: 340px; }}
    button {{ cursor: pointer; }}
    button.active {{ border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }}
    label {{ font-size: 13px; color: var(--muted); display: flex; align-items: center; gap: 6px; }}
    #shown-count {{ font-size: 13px; color: var(--muted); margin-left: auto; }}
    .row {{
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px 14px;
      margin-bottom: 8px;
      background: var(--surface);
    }}
    .meta {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; font-size: 12px; color: var(--muted); margin-bottom: 8px; }}
    .badge {{ padding: 2px 8px; border-radius: 99px; font-weight: 600; font-size: 11px; }}
    .MATCH {{ background: #1e3a2f; color: #7ce0b3; }}
    .CUT {{ background: #3b2328; color: #ff9aa2; }}
    .IMPROVISED {{ background: #38311d; color: #ffd166; }}
    .score {{ font-variant-numeric: tabular-nums; background: #0f1115; border: 1px solid var(--border); padding: 1px 6px; border-radius: 4px; }}
    .cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
    @media (max-width: 720px) {{ .cols {{ grid-template-columns: 1fr; }} }}
    .pane {{ font-size: 14px; white-space: pre-wrap; }}
    .pane-label {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); margin-bottom: 4px; }}
    .muted {{ color: #6c758d; font-style: italic; }}
  </style>
</head>
<body>
  <div class="wrap">
    <a class="back" href="../index.html">← Back to all scripts</a>
    <h1>{title}{year_label}</h1>

    <section class="kpis">
      <div class="kpi" tabindex="0" data-tip="Percentage of screenplay lines that made it into the final film (Kept / (Kept + Cut)).">
        <div class="kpi-label">Kept from draft</div>
        <div class="kpi-value">{stats.get("script_fidelity_pct", "?")}%</div>
      </div>
      <div class="kpi" tabindex="0" data-tip="Percentage of final on-screen lines that were already in the draft. Can be lower on films with heavy improv or split subtitle cues.">
        <div class="kpi-label">Written in advance</div>
        <div class="kpi-value">{stats.get("screen_fidelity_pct", "?")}%</div>
      </div>
      <div class="kpi" tabindex="0" data-tip="Dialogue lines matched between the draft and final subtitles, including close paraphrases.">
        <div class="kpi-label">Kept lines</div>
        <div class="kpi-value" style="color:#7ce0b3">{matched}</div>
      </div>
      <div class="kpi" tabindex="0" data-tip="Lines present in the screenplay draft that didn't appear in the final cut.">
        <div class="kpi-label">Cut lines</div>
        <div class="kpi-value" style="color:#ff9aa2">{cut}</div>
      </div>
      <div class="kpi" tabindex="0" data-tip="On-screen subtitle lines not found in the draft—includes improv, rewrites, and extra subtitle cues.">
        <div class="kpi-label">Added on screen</div>
        <div class="kpi-value" style="color:#ffd166">{improv}</div>
      </div>
    </section>

    <div class="bar">
      <button class="filter active" data-status="MATCH" type="button">Kept</button>
      <button class="filter active" data-status="CUT" type="button">Cut</button>
      <button class="filter active" data-status="IMPROVISED" type="button">Added on screen</button>
      <input id="q" type="search" placeholder="Filter character, scene, or line..." />
      <label><input id="low-conf" type="checkbox" /> Paraphrases (< 0.75)</label>
      <button id="next-div" type="button">Next change</button>
      <span id="shown-count"></span>
    </div>

    <div id="list"></div>
  </div>

  <script>
    const TIMELINE = {embedded};
    const STATUS_LABELS = {{
      MATCH: "Kept",
      CUT: "Cut",
      IMPROVISED: "Added on screen",
    }};
    const active = new Set(["MATCH", "CUT", "IMPROVISED"]);
    const listEl = document.getElementById("list");
    const qEl = document.getElementById("q");
    const lowEl = document.getElementById("low-conf");
    const countEl = document.getElementById("shown-count");
    let divCursor = 0;

    const ESC_MAP = {{ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }};
    function esc(str) {{
      return String(str ?? "").replace(/[&<>"']/g, (ch) => ESC_MAP[ch]);
    }}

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
        if (lowOnly && !(item.status === "MATCH" && Number(item.score || 0) < 0.75)) return false;
        if (!q) return true;
        const hay = [
          item.script?.character,
          item.script?.scene,
          item.script?.text,
          item.screen?.text,
        ].filter(Boolean).join(" ").toLowerCase();
        return hay.includes(q);
      }});

      countEl.textContent = `Showing ${{rows.length}} / ${{TIMELINE.length}}`;
      listEl.innerHTML = rows.map((item, idx) => {{
        const sc = item.script;
        const sr = item.screen;
        const ts = sr ? `${{fmtTs(sr.start_sec)}}–${{fmtTs(sr.end_sec)}}` : "--:--";
        const rowNum = sc?.index ?? sr?.index ?? idx;
        const label = STATUS_LABELS[item.status] || item.status;
        const scoreHtml = item.status === "MATCH"
          ? `<span class="score">${{Math.round(Number(item.score || 0) * 100)}}% match</span>`
          : "";

        const left = sc
          ? `<div class="pane-label">Screenplay · ${{esc(sc.character || "SCRIPT")}}${{sc.scene ? " (" + esc(sc.scene) + ")" : ""}}</div>${{esc(sc.text)}}`
          : `<div class="pane-label">Screenplay</div><span class="muted">Not in draft</span>`;
        const right = sr
          ? `<div class="pane-label">On screen</div>${{esc(sr.text)}}`
          : `<div class="pane-label">On screen</div><span class="muted">Cut from final film</span>`;

       return `<div class="row" data-div="${{item.status !== "MATCH" ? "1" : "0"}}">
          <div class="meta">
            <span class="badge ${{esc(item.status)}}">${{esc(label)}}</span>
            ${{scoreHtml}}
            <span>${{ts}}</span>
            <span>#${{rowNum}}</span>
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