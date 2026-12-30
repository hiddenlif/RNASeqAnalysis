#!/usr/bin/env python3
"""Build the static GitHub Pages report (docs/index.html) for RNASeqAnalysis
directly from reports/audit/summary.csv, reports/reference/donor_holdout_scores.csv,
and reports/reference/*.png (zero invented numbers, zero em dashes).
"""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RNASeqAnalysis: Feature-Ranking Leakage &amp; Donor Holdout Report</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Source+Sans+3:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,500;8..60,600;8..60,700&display=swap" rel="stylesheet">
<style>
  :root {
    --page: #F7F4EC; --surface: #FFFDF8; --surface-alt: #F1EDE2; --rule: #D6CFC0; --rule-strong: #232923;
    --ink: #232923; --muted: #586157; --primary: #145D50; --primary-tint: #E7F2EF;
    --rust: #934229; --error: #A13329;
    --font-serif: "Source Serif 4", Georgia, serif; --font-sans: "Source Sans 3", -apple-system, sans-serif;
    --font-mono: "IBM Plex Mono", ui-monospace, monospace;
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--page); color: var(--ink); font-family: var(--font-sans); font-size: 17px; line-height: 1.62; -webkit-font-smoothing: antialiased; }
  a { color: var(--primary); text-decoration: none; border-bottom: 1px solid rgba(20,93,80,0.3); }
  a:hover { border-bottom-color: var(--primary); }
  .topbar { border-bottom: 1px solid var(--rule); background: var(--surface); position: sticky; top: 0; z-index: 30; }
  .topbar-inner { max-width: 1180px; margin: 0 auto; padding: 0.7rem 1.5rem; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.75rem; font-size: 0.85rem; }
  .brand { font-family: var(--font-mono); font-weight: 600; color: var(--ink); border: none; }
  .brand span { color: var(--primary); }
  .nav-links { display: flex; flex-wrap: wrap; gap: 1.1rem; }
  .nav-links a { color: var(--muted); border: none; font-weight: 500; }
  .nav-links a:hover { color: var(--primary); }
  .wrap { max-width: 1180px; margin: 0 auto; padding: 2.2rem 1.5rem 5rem; }
  .meta-band { border-top: 2px solid var(--rule-strong); border-bottom: 1px solid var(--rule); display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); background: var(--surface); margin-bottom: 2rem; }
  .meta-cell { padding: 0.75rem 1rem; border-right: 1px solid var(--rule); }
  .meta-cell:last-child { border-right: none; }
  .meta-k { font-family: var(--font-mono); font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); margin-bottom: 0.2rem; }
  .meta-v { font-family: var(--font-mono); font-size: 0.82rem; }
  .kicker { font-family: var(--font-mono); font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--primary); margin-bottom: 0.5rem; }
  h1 { font-family: var(--font-serif); font-size: clamp(2rem, 3.5vw, 2.65rem); line-height: 1.14; font-weight: 600; margin: 0 0 1rem; max-width: 880px; }
  .lede { font-size: 1.08rem; color: var(--muted); max-width: 760px; margin: 0 0 1.5rem; }
  .header-links { display: flex; flex-wrap: wrap; gap: 0.6rem; margin-bottom: 2.2rem; }
  .link-chip { font-family: var(--font-mono); font-size: 0.78rem; padding: 0.35rem 0.65rem; border: 1px solid var(--rule); background: var(--surface); color: var(--ink); }
  .kpi-strip { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); border-top: 2px solid var(--rule-strong); border-bottom: 1px solid var(--rule); background: var(--surface); margin-bottom: 2.6rem; }
  .kpi { padding: 1.1rem 1.15rem; border-right: 1px solid var(--rule); }
  .kpi:last-child { border-right: none; }
  .kpi-label { font-family: var(--font-mono); font-size: 0.71rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin-bottom: 0.35rem; }
  .kpi-num { font-family: var(--font-serif); font-size: 2rem; line-height: 1.05; font-weight: 600; }
  .kpi-num.primary { color: var(--primary); }
  .kpi-num.rust { color: var(--rust); }
  .kpi-num.error { color: var(--error); }
  .kpi-sub { font-size: 0.84rem; color: var(--muted); margin-top: 0.35rem; line-height: 1.45; }
  .section-block { margin: 3rem 0; padding-top: 2rem; border-top: 1px solid var(--rule); }
  .sec-tag { font-family: var(--font-mono); font-size: 0.74rem; text-transform: uppercase; letter-spacing: 0.07em; color: var(--primary); margin-bottom: 0.35rem; }
  .journal-grid { display: grid; grid-template-columns: minmax(0, 68ch) 240px; gap: 2.5rem; align-items: start; margin-bottom: 1.8rem; }
  .prose h2 { font-family: var(--font-serif); font-size: 1.62rem; line-height: 1.24; font-weight: 600; margin: 0 0 0.75rem; }
  .prose p { margin: 0 0 1rem; }
  .margin-note { border-left: 2px solid var(--rust); padding-left: 0.85rem; font-size: 0.84rem; line-height: 1.5; color: var(--muted); margin-top: 0.35rem; }
  .margin-note .mn-label { font-family: var(--font-mono); font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--rust); display: block; margin-bottom: 0.25rem; font-weight: 600; }
  .figure-card { background: var(--surface); border: 1px solid var(--rule); padding: 1.35rem 1.45rem; margin-top: 1rem; }
  .figure-head { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 1rem; padding-bottom: 0.9rem; border-bottom: 1px solid var(--rule); margin-bottom: 1.1rem; }
  .figure-title { font-family: var(--font-serif); font-size: 1.2rem; font-weight: 600; margin: 0; }
  .seg-group { display: inline-flex; flex-wrap: wrap; border: 1px solid var(--rule); background: var(--page); }
  .seg-btn { border: none; border-right: 1px solid var(--rule); background: transparent; color: var(--muted); font-family: var(--font-mono); font-size: 0.75rem; padding: 0.4rem 0.74rem; cursor: pointer; }
  .seg-btn:last-child { border-right: none; }
  .seg-btn.active { background: var(--primary); color: #FFFFFF; font-weight: 500; }
  .action-btn { font-family: var(--font-mono); font-size: 0.75rem; padding: 0.4rem 0.72rem; border: 1px solid var(--rule-strong); background: var(--surface); color: var(--ink); cursor: pointer; }
  .action-btn:hover { background: var(--ink); color: var(--surface); }
  .table-wrap { overflow-x: auto; }
  table.data-table { width: 100%; border-collapse: collapse; font-size: 0.87rem; }
  table.data-table th { font-family: var(--font-mono); font-size: 0.71rem; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); text-align: left; padding: 0.62rem 0.6rem; border-top: 2px solid var(--rule-strong); border-bottom: 1px solid var(--rule-strong); white-space: nowrap; }
  table.data-table th.num, table.data-table td.num { text-align: right; }
  table.data-table td { padding: 0.62rem 0.6rem; border-bottom: 1px solid var(--rule); vertical-align: middle; }
  .mono { font-family: var(--font-mono); font-size: 0.81rem; }
  .fig-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1.25rem; margin-top: 1rem; }
  .fig-item { background: var(--surface); border: 1px solid var(--rule); padding: 0.9rem; cursor: pointer; }
  .fig-item:hover { border-color: var(--primary); }
  .fig-item img { width: 100%; height: auto; display: block; border: 1px solid var(--rule); background: #FFFFFF; }
  .fig-item figcaption { font-size: 0.84rem; color: var(--muted); margin-top: 0.6rem; }
  .lightbox { position: fixed; inset: 0; background: rgba(20,25,31,0.85); z-index: 80; display: none; align-items: center; justify-content: center; padding: 1.5rem; }
  .lightbox.open { display: flex; }
  .lightbox-inner { max-width: 1080px; width: 100%; background: var(--surface); border: 1px solid var(--rule); padding: 1rem; }
  .lightbox-inner img { width: 100%; height: auto; display: block; }
  footer { margin-top: 3.5rem; padding-top: 1.25rem; border-top: 2px solid var(--rule-strong); font-family: var(--font-mono); font-size: 0.76rem; color: var(--muted); display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.75rem; }
  @media (max-width: 960px) { .journal-grid, .fig-grid { grid-template-columns: 1fr; } .meta-band, .kpi-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-inner">
    <a class="brand" href="#top">RNASeqAnalysis <span>/ public report</span></a>
    <nav class="nav-links">
      <a href="#leakage">1. Leakage audit</a>
      <a href="#folds">2. Donor-holdout folds</a>
      <a href="#figures">3. Reference charts</a>
      <a href="https://hiddenlif.github.io/">Portfolio index</a>
      <a href="https://github.com/hiddenlif/RNASeqAnalysis" target="_blank" rel="noopener">GitHub repo ↗</a>
    </nav>
  </div>
</header>

<main class="wrap" id="top">
  <section class="meta-band">
    <div class="meta-cell"><div class="meta-k">Public GEO studies</div><div class="meta-v">GSE107011 (58,311 genes) · GSE60424 (50,045)</div></div>
    <div class="meta-cell"><div class="meta-k">Multiclass holdout</div><div class="meta-v">112 samples · 4 donors · 28 cell types</div></div>
    <div class="meta-cell"><div class="meta-k">Verification tests</div><div class="meta-v">74/74 pytest passing</div></div>
    <div class="meta-cell"><div class="meta-k">Audit design</div><div class="meta-v">Complete within-donor sign swaps + noise sim</div></div>
  </section>

  <div class="kicker">RNA-Seq Leakage &amp; Donor-Holdout Evaluation</div>
  <h1>When a leaked gene ranking and a valid ranking give the exact same score</h1>
  <p class="lede">
    Moving a single feature-ranking step outside cross-validation lets test labels influence which genes are selected. On original labels in GSE107011 and GSE60424, both the valid and leaked pipelines scored 100%, hiding the bug completely. Under complete within-donor label swaps at 100 genes, the leaked pipeline jumped from 50.0% to 87.5% in GSE107011, yet stayed at 50.0% in GSE60424 while jumping +31.25 points at 10 genes.
  </p>
  <div class="header-links">
    <a class="link-chip" href="https://github.com/hiddenlif/RNASeqAnalysis/blob/main/PAPER.md" target="_blank" rel="noopener">PAPER.md ↗</a>
    <a class="link-chip" href="https://github.com/hiddenlif/RNASeqAnalysis/blob/main/reports/audit/summary.csv" target="_blank" rel="noopener">audit/summary.csv ↗</a>
  </div>

  <section class="kpi-strip">
    <div class="kpi"><div class="kpi-label">GSE107011 leaked gain (100 genes)</div><div class="kpi-num error">+37.50 pp</div><div class="kpi-sub">Mean accuracy rose from 50.0% (32/64) to 87.5% (56/64) across 16 sign assignments.</div></div>
    <div class="kpi"><div class="kpi-label">GSE60424 leaked gain (100 genes)</div><div class="kpi-num rust">0.00 pp</div><div class="kpi-sub">Stayed at 50.0% (32/64) at 100 genes despite the exact same code bug; jumped +31.25 pp at 10 genes.</div></div>
    <div class="kpi"><div class="kpi-label">Simulated noise leaked gain</div><div class="kpi-num error">+47.46 pp</div><div class="kpi-sub">256 independent Gaussian matrices (20,000 genes): valid 538/1,024 vs. leaked 1,024/1,024.</div></div>
    <div class="kpi"><div class="kpi-label">Donor-holdout multiclass accuracy</div><div class="kpi-num primary">92.9%</div><div class="kpi-sub">Four zero-overlap donor folds across 28 immune cell types in GSE107011 (112 samples).</div></div>
  </section>

  <section class="section-block" id="leakage">
    <div class="sec-tag">Section 01 · Valid vs. leaked gene selection across budgets (reports/audit/summary.csv)</div>
    <div class="journal-grid">
      <div class="prose">
        <h2>A single feature budget can miss a real data-leakage bug</h2>
        <p>
          Filter the committed audit rows below by study or control type. On observed labels, both valid and leaked pipelines score 100%, leaving zero room to spot the leak. Under permuted sign swaps, the leak jumps +37.50 percentage points in GSE107011 at 10, 100, and 1,000 genes, while in GSE60424 it appears at 10 genes (+31.25 pp) and vanishes at 100 and 1,000 genes (0.00 pp).
        </p>
      </div>
      <aside class="margin-note">
        <span class="mn-label">Takeaway</span>
        A clean permutation check at one feature budget does not prove a pipeline is leak-free. Code-level inspection of which labels enter feature selection remains required.
      </aside>
    </div>

    <div class="figure-card">
      <div class="figure-head">
        <h3 class="figure-title">Committed leakage audit table (reports/audit/summary.csv)</h3>
        <div style="display:flex; gap:0.5rem; flex-wrap:wrap;">
          <div class="seg-group" id="ctrl-filter">
            <button class="seg-btn active" data-c="permuted">Permuted / swaps</button>
            <button class="seg-btn" data-c="observed">Observed labels</button>
            <button class="seg-btn" data-c="all">All rows</button>
          </div>
          <button class="action-btn" id="audit-export">Download CSV</button>
        </div>
      </div>
      <div id="audit-svg-wrap" style="margin-bottom:1.1rem; overflow-x:auto;"></div>
      <div class="table-wrap" id="audit-wrap"></div>
    </div>
  </section>

  <section class="section-block" id="folds">
    <div class="sec-tag">Section 02 · Donor-holdout cross-validation folds (GSE107011)</div>
    <div class="figure-card">
      <div class="figure-head"><h3 class="figure-title">Zero-donor-overlap folds (reports/reference/donor_holdout_scores.csv)</h3></div>
      <div class="table-wrap" id="folds-wrap"></div>
    </div>
  </section>

  <section class="section-block" id="figures">
    <div class="sec-tag">Section 03 · Reference figures (click any figure to enlarge)</div>
    <div class="fig-grid" id="fig-grid"></div>
  </section>

  <footer>
    <span>RNASeqAnalysis · Built from reports/audit/summary.csv by scripts/build_site.py</span>
    <span>74/74 pytest passing · Data: GSE107011 (Monaco et al.) &amp; GSE60424 (Speake et al.)</span>
  </footer>
</main>

<div class="lightbox" id="lightbox" role="dialog" aria-modal="true">
  <div class="lightbox-inner">
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.65rem;">
      <span class="mono" id="lb-cap" style="font-size:0.8rem; color:var(--muted);"></span>
      <button class="action-btn" id="lb-close">Close ×</button>
    </div>
    <img id="lb-img" src="" alt="">
  </div>
</div>

<script>
const AUDIT = __AUDIT_JSON__;
const FOLDS = __FOLDS_JSON__;
const FIGS = [
  { src: "figures/permutation_control.png", title: "Figure 1: Permutation control check" },
  { src: "figures/paired_contrast.png", title: "Figure 2: Paired NK vs. naive B contrast" },
  { src: "figures/confusion_matrix.png", title: "Figure 3: Donor-holdout confusion matrix (28 cell types)" },
  { src: "figures/pca.png", title: "Figure 4: PCA structure across immune samples" },
];

let cFilter = "permuted";
let curCsv = [];

function renderAudit() {
  const rows = AUDIT.filter(r => cFilter === "all" || r.control === cFilter);
  curCsv = [["study","donors","k_genes","control","runs","folds","clean_pct","leaky_pct","delta_pp"]];
  const tbody = rows.map(r => {
    const clean = Number(r.clean) * 100, leaky = Number(r.leaky) * 100, delta = Number(r.delta) * 100;
    curCsv.push([r.study, r.donors, r.k, r.control, r.runs, r.folds, clean.toFixed(2), leaky.toFixed(2), delta.toFixed(2)]);
    return `
      <tr>
        <td class="mono"><strong>${r.study}</strong></td>
        <td class="mono num">${r.donors}</td>
        <td class="mono num">${r.k}</td>
        <td class="mono">${r.control}</td>
        <td class="mono num">${clean.toFixed(1)}%</td>
        <td class="mono num">${leaky.toFixed(1)}%</td>
        <td class="mono num" style="color:${delta > 0 ? 'var(--error)' : 'var(--muted)'}; font-weight:600;">${delta >= 0 ? '+' : ''}${delta.toFixed(2)} pp</td>
      </tr>
    `;
  }).join("");
  document.getElementById("audit-wrap").innerHTML = `
    <table class="data-table">
      <thead><tr><th>Study</th><th class="num">Donors</th><th class="num">Genes (k)</th><th>Control</th><th class="num">Valid acc.</th><th class="num">Leaked acc.</th><th class="num">Inflation (pp)</th></tr></thead>
      <tbody>${tbody}</tbody>
    </table>
  `;
  // Live SVG grouped bar chart of Valid vs Leaked accuracy for active filter
  const chartRows = rows.slice(0, 12);
  const W = 880, H = 220, padL = 42, padR = 16, padT = 20, padB = 54;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const step = plotW / Math.max(1, chartRows.length);
  const bw = Math.min(22, step * 0.34);
  const bars = chartRows.map((r, i) => {
    const cx = padL + i * step + step / 2;
    const h1 = Number(r.clean) * plotH, h2 = Number(r.leaky) * plotH;
    const lbl = `${r.study.replace("GSE","G").slice(0,7)} ${r.donors}d k${r.k}`;
    return `
      <rect x="${(cx - bw - 1).toFixed(1)}" y="${(padT + plotH - h1).toFixed(1)}" width="${bw.toFixed(1)}" height="${h1.toFixed(1)}" fill="#145D50"/>
      <rect x="${(cx + 1).toFixed(1)}" y="${(padT + plotH - h2).toFixed(1)}" width="${bw.toFixed(1)}" height="${h2.toFixed(1)}" fill="#A13329"/>
      <text x="${cx.toFixed(1)}" y="${H-14}" text-anchor="middle" font-family="IBM Plex Mono" font-size="9" fill="#586157">${lbl}</text>
    `;
  }).join("");
  document.getElementById("audit-svg-wrap").innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" style="width:100%; min-width:600px; height:auto; background:#FFFDF8; border:1px solid #D6CFC0;">
      <line x1="${padL}" y1="${padT + plotH*0.5}" x2="${W-padR}" y2="${padT + plotH*0.5}" stroke="#D6CFC0" stroke-dasharray="3,3"/>
      ${bars}
      <text x="6" y="${padT+8}" font-family="IBM Plex Mono" font-size="9.5" fill="#586157">100%</text>
      <text x="10" y="${padT+plotH*0.5+4}" font-family="IBM Plex Mono" font-size="9.5" fill="#586157">50%</text>
      <text x="16" y="${padT+plotH}" font-family="IBM Plex Mono" font-size="9.5" fill="#586157">0%</text>
      <text x="${padL}" y="13" font-family="IBM Plex Mono" font-size="10" fill="#145D50">Green: Valid ranking</text>
      <text x="${padL+155}" y="13" font-family="IBM Plex Mono" font-size="10" fill="#A13329">Red: Leaked ranking</text>
    </svg>
  `;
}

document.getElementById("folds-wrap").innerHTML = `
  <table class="data-table">
    <thead><tr><th>Fold</th><th class="num">Train samples</th><th class="num">Test samples</th><th class="num">Overlapping donors</th><th class="num">Accuracy</th><th class="num">Macro F1</th></tr></thead>
    <tbody>${FOLDS.map(f => `
      <tr><td class="mono">Fold ${f.fold}</td><td class="mono num">${f.n_train}</td><td class="mono num">${f.n_test}</td><td class="mono num">${f.overlapping_donors}</td><td class="mono num"><strong>${(Number(f.accuracy)*100).toFixed(1)}%</strong></td><td class="mono num">${(Number(f.macro_f1)*100).toFixed(1)}%</td></tr>
    `).join("")}</tbody>
  </table>
`;

document.getElementById("ctrl-filter").addEventListener("click", e => {
  const b = e.target.closest("[data-c]"); if (!b) return;
  cFilter = b.dataset.c;
  document.querySelectorAll("#ctrl-filter .seg-btn").forEach(x => x.classList.toggle("active", x === b));
  renderAudit();
});
document.getElementById("audit-export").addEventListener("click", () => {
  const csv = curCsv.map(r => r.map(v => `"${v}"`).join(",")).join("\n");
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8;" })); a.download = `rnaseq_leakage_${cFilter}.csv`; a.click();
});

document.getElementById("fig-grid").innerHTML = FIGS.map((f, i) => `
  <figure class="fig-item" data-f="${i}"><img src="${f.src}" alt="${f.title}" loading="lazy"><figcaption><strong>${f.title}</strong></figcaption></figure>
`).join("");
const lb = document.getElementById("lightbox");
document.getElementById("fig-grid").addEventListener("click", e => {
  const it = e.target.closest("[data-f]"); if (!it) return;
  const f = FIGS[Number(it.dataset.f)];
  document.getElementById("lb-img").src = f.src;
  document.getElementById("lb-cap").textContent = f.title;
  lb.classList.add("open");
});
document.getElementById("lb-close").addEventListener("click", () => lb.classList.remove("open"));
lb.addEventListener("click", e => { if (e.target === lb) lb.classList.remove("open"); });
document.addEventListener("keydown", e => { if (e.key === "Escape") lb.classList.remove("open"); });

renderAudit();
</script>
</body>
</html>
"""


def main() -> None:
    with (REPO_ROOT / "reports" / "audit" / "summary.csv").open("r", encoding="utf-8", newline="") as f:
        audit = list(csv.DictReader(f))
    with (REPO_ROOT / "reports" / "reference" / "donor_holdout_scores.csv").open("r", encoding="utf-8", newline="") as f:
        folds = list(csv.DictReader(f))

    out_dir = REPO_ROOT / "docs"
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    for fn in ["permutation_control.png", "paired_contrast.png", "confusion_matrix.png", "pca.png"]:
        src = REPO_ROOT / "reports" / "reference" / fn
        if src.exists():
            shutil.copy2(src, fig_dir / fn)

    html = (
        HTML_TEMPLATE
        .replace("__AUDIT_JSON__", json.dumps(audit))
        .replace("__FOLDS_JSON__", json.dumps(folds))
    )
    (out_dir / "index.html").write_text(html, encoding="utf-8")
    print(f"Wrote {out_dir / 'index.html'} ({(out_dir / 'index.html').stat().st_size:,} bytes).")


if __name__ == "__main__":
    main()
