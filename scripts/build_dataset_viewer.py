"""Build a self-contained HTML viewer for the Adaption export JSONL.

Open the generated HTML file directly in a browser. No server needed.

Usage:
    python scripts/build_dataset_viewer.py \
        --input adaption_brats_export.jsonl \
        --output adaption_dataset_viewer.html
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Neuro dataset viewer</title>
<style>
  :root {
    --verdant: #7fb69a;
    --verdant-soft: #a8d5ba;
    --verdant-deep: #5d8a72;
    --ink: #162921;
    --ink-muted: #4a5c54;
    --paper: #f2f7f4;
    --paper-deep: #d9e8df;
    --card: #ffffff;
    --warn: #c4a35a;
    --danger: #b34040;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: "Geist", system-ui, -apple-system, sans-serif;
    color: var(--ink);
    background: var(--paper);
    line-height: 1.5;
  }
  header {
    padding: 2rem clamp(1rem, 4vw, 3rem) 1rem;
  }
  h1 {
    margin: 0;
    font-family: "Fraunces", Georgia, serif;
    font-size: 2.2rem;
    font-weight: 700;
    letter-spacing: -0.02em;
  }
  h1 span { color: var(--verdant-deep); }
  .subtitle { color: var(--ink-muted); margin: 0.35rem 0 0; }
  main { padding: 0 clamp(1rem, 4vw, 3rem) 3rem; display: grid; gap: 1.25rem; }
  .stats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 0.75rem;
  }
  .stat {
    background: var(--card);
    border: 1px solid var(--paper-deep);
    border-radius: 14px;
    padding: 1rem 1.1rem;
    box-shadow: 0 1px 3px rgba(0,0,0,0.06);
  }
  .stat strong { display: block; font-size: 1.6rem; font-family: "Fraunces", Georgia, serif; }
  .stat span { color: var(--ink-muted); font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.06em; }
  .controls {
    display: flex;
    flex-wrap: wrap;
    gap: 0.6rem;
    align-items: center;
    background: var(--card);
    border: 1px solid var(--paper-deep);
    border-radius: 14px;
    padding: 0.85rem 1rem;
  }
  .controls input[type="search"] {
    flex: 1 1 240px;
    padding: 0.6rem 0.8rem;
    border-radius: 10px;
    border: 1px solid var(--paper-deep);
    background: var(--paper);
  }
  .chip {
    border: 1px solid var(--paper-deep);
    background: var(--card);
    padding: 0.45rem 0.85rem;
    border-radius: 999px;
    cursor: pointer;
    font-size: 0.85rem;
    color: var(--ink-muted);
  }
  .chip.active {
    background: var(--verdant-soft);
    border-color: var(--verdant);
    color: var(--ink);
    font-weight: 600;
  }
  .count { margin-left: auto; color: var(--ink-muted); font-size: 0.9rem; }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 0.9rem;
  }
  .card {
    background: var(--card);
    border: 1px solid var(--paper-deep);
    border-radius: 14px;
    padding: 1rem 1.1rem;
    box-shadow: 0 1px 3px rgba(0,0,0,0.06);
    display: grid;
    gap: 0.5rem;
    border-left: 4px solid var(--verdant);
  }
  .card.small { border-left-color: var(--warn); }
  .card.moderate, .card.large { border-left-color: var(--danger); }
  .card.trace { border-left-color: var(--verdant-soft); }
  .badge {
    justify-self: start;
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    padding: 0.2rem 0.55rem;
    border-radius: 999px;
    background: var(--paper);
    color: var(--ink-muted);
  }
  .card h3 {
    margin: 0;
    font-size: 1rem;
    font-weight: 600;
  }
  .meta { font-family: ui-monospace, "Geist Mono", monospace; font-size: 0.78rem; color: var(--ink-muted); }
  .summary { margin: 0; font-size: 0.92rem; color: var(--ink-muted); }
  .bar {
    height: 6px;
    border-radius: 999px;
    background: var(--paper);
    overflow: hidden;
  }
  .bar > div { height: 100%; background: var(--verdant); }
  .pager {
    display: flex;
    gap: 0.6rem;
    justify-content: center;
    align-items: center;
    color: var(--ink-muted);
  }
  button.pg {
    border: 1px solid var(--paper-deep);
    background: var(--card);
    padding: 0.5rem 0.9rem;
    border-radius: 10px;
    cursor: pointer;
  }
  button.pg:disabled { opacity: 0.4; cursor: not-allowed; }
  .empty { color: var(--ink-muted); text-align: center; padding: 2rem; }
</style>
</head>
<body>
<header>
  <h1>Neuro <span>dataset</span></h1>
  <p class="subtitle">Browse the BraTS slice export that feeds Adaption Labs. Demo only, not medical advice.</p>
</header>
<main>
  <section class="stats" id="stats"></section>
  <section class="controls">
    <input type="search" id="q" placeholder="Search volume, slice, or summary text..." aria-label="Search dataset" />
    <div id="chips"></div>
    <span class="count" id="count"></span>
  </section>
  <section class="grid" id="grid"></section>
  <nav class="pager">
    <button class="pg" id="prev">Previous</button>
    <span id="page"></span>
    <button class="pg" id="next">Next</button>
  </nav>
</main>

<script>
const ROWS = __DATA__;
const PAGE_SIZE = 48;
const PRESENCE = ["all", "clear", "trace", "small", "moderate", "large"];
const state = { presence: "all", query: "", page: 0 };

const $ = (id) => document.getElementById(id);

function filtered() {
  const q = state.query.trim().toLowerCase();
  return ROWS.filter((r) => {
    if (state.presence !== "all" && r.tumor_presence !== state.presence) return false;
    if (!q) return true;
    return (
      r.summary.toLowerCase().includes(q) ||
      String(r.volume).includes(q) ||
      String(r.slice).includes(q) ||
      r.slice_path.toLowerCase().includes(q)
    );
  });
}

function renderStats() {
  const counts = {};
  for (const r of ROWS) counts[r.tumor_presence] = (counts[r.tumor_presence] || 0) + 1;
  const tumorRows = ROWS.filter((r) => r.target === 1).length;
  const volumes = new Set(ROWS.map((r) => r.volume)).size;
  const items = [
    [ROWS.length.toLocaleString(), "Records"],
    [volumes.toLocaleString(), "Volumes"],
    [tumorRows.toLocaleString(), "Tumor slices"],
    [(counts.clear || 0).toLocaleString(), "Clear slices"],
  ];
  $("stats").innerHTML = items
    .map(([n, l]) => `<div class="stat"><strong>${n}</strong><span>${l}</span></div>`)
    .join("");
}

function renderChips() {
  $("chips").innerHTML = PRESENCE.map(
    (p) => `<button class="chip${state.presence === p ? " active" : ""}" data-p="${p}">${p}</button>`
  ).join("");
  $("chips").querySelectorAll(".chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.presence = btn.dataset.p;
      state.page = 0;
      render();
    });
  });
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function render() {
  renderChips();
  const rows = filtered();
  const pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  state.page = Math.min(state.page, pages - 1);
  const slice = rows.slice(state.page * PAGE_SIZE, (state.page + 1) * PAGE_SIZE);

  $("count").textContent = `${rows.length.toLocaleString()} matching`;
  $("page").textContent = `Page ${state.page + 1} of ${pages}`;
  $("prev").disabled = state.page === 0;
  $("next").disabled = state.page >= pages - 1;

  if (!slice.length) {
    $("grid").innerHTML = '<p class="empty">No records match these filters.</p>';
    return;
  }

  $("grid").innerHTML = slice
    .map((r) => {
      const pct = Math.min(100, r.tumor_pct * 5);
      return `
        <article class="card ${r.tumor_presence}">
          <span class="badge">${escapeHtml(r.tumor_presence)}</span>
          <h3>Volume ${r.volume}, slice ${r.slice}</h3>
          <div class="meta">${escapeHtml(r.slice_path)}</div>
          <div class="bar" title="${r.tumor_pct}% tumor pixels"><div style="width:${pct}%"></div></div>
          <div class="meta">${r.tumor_pxl_total.toLocaleString()} tumor px · ${r.tumor_pct}%</div>
          <p class="summary">${escapeHtml(r.summary)}</p>
        </article>`;
    })
    .join("");
}

$("q").addEventListener("input", (e) => {
  state.query = e.target.value;
  state.page = 0;
  render();
});
$("prev").addEventListener("click", () => { state.page -= 1; render(); window.scrollTo(0, 0); });
$("next").addEventListener("click", () => { state.page += 1; render(); window.scrollTo(0, 0); });

renderStats();
render();
</script>
</body>
</html>
"""


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=ROOT / "adaption_brats_export.jsonl")
    p.add_argument("--output", type=Path, default=ROOT / "adaption_dataset_viewer.html")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    if not args.input.exists():
        raise SystemExit(f"Input not found: {args.input}")

    rows = [json.loads(line) for line in args.input.read_text(encoding="utf-8").splitlines() if line.strip()]
    # Escape "</" so embedded JSON cannot close the <script> tag.
    payload = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    args.output.write_text(TEMPLATE.replace("__DATA__", payload), encoding="utf-8")
    print(f"Wrote {len(rows)} records to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
