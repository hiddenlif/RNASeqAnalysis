/* Results reader for the matched audit. Reads window.AUDIT from data.js. */
(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  const STUDIES = ["GSE107011", "GSE60424", "synthetic"];
  const DONORS = [4, 3];
  const FEATURES = [10, 100, 1000];
  const COHORT = {
    GSE107011: { name: "GSE107011", contrast: "NK and naive B cells" },
    GSE60424: { name: "GSE60424", contrast: "NK and bulk B cells" },
    synthetic: { name: "Simulation", contrast: "Independent normal noise" }
  };
  const CONTROL = { permuted: "Paired flips", observed: "Original labels", noise: "Noise draws" };
  const COLUMNS = ["study", "donors", "k", "control", "runs", "folds", "clean", "leaky", "delta", "low", "high"];
  const MEASURES = ["clean", "leaky", "delta", "low", "high"];
  const DELTA_TOLERANCE = 0.002;

  /* ---------- DOM helpers: text always enters through text nodes ---------- */

  const byId = (id) => document.getElementById(id);

  function fill(node, attrs, children) {
    for (const [name, value] of Object.entries(attrs || {})) {
      if (value !== null && value !== undefined && value !== false) node.setAttribute(name, String(value));
    }
    for (const child of children) {
      if (child === null || child === undefined) continue;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
  }
  const h = (tag, attrs, ...children) => fill(document.createElement(tag), attrs, children);
  const s = (tag, attrs, ...children) => fill(document.createElementNS(SVG_NS, tag), attrs, children);
  const line = (x1, y1, x2, y2, cls) => s("line", { x1, y1, x2, y2, class: cls });
  const label = (x, y, text, cls, anchor) => s("text", { x, y, class: cls, "text-anchor": anchor || "start" }, text);

  /* ---------- Numbers ---------- */

  function fixed(value, digits = 3) {
    const v = Math.abs(value) < 0.5 * 10 ** -digits ? 0 : value;
    return v.toFixed(digits).replace("-", "\u2212");
  }
  function signed(value, digits = 3) {
    const text = fixed(value, digits);
    return value > 0 && Number(text) !== 0 ? "+" + text : text;
  }
  function tickText(value, withSign) {
    const text = String(Math.round(Math.abs(value) * 100) / 100);
    if (value < 0) return "\u2212" + text;
    return withSign && value > 0 ? "+" + text : text;
  }
  const plural = (n, one, many) => n + " " + (n === 1 ? one : many);
  const listing = (items) => items.length < 2 ? items.join("") : items.slice(0, -1).join(", ") + " and " + items[items.length - 1];

  /* ---------- Validation ---------- */

  const keyOf = (study, donors, k, control) => [study, donors, k, control].join("|");
  const controlsFor = (study) => study === "synthetic" ? ["noise"] : ["permuted", "observed"];

  const PLANNED = STUDIES.flatMap((study) => controlsFor(study).flatMap((control) =>
    DONORS.flatMap((donors) => FEATURES.map((k) => ({ study, donors, k, control, key: keyOf(study, donors, k, control) })))));

  function settingName(row) {
    return COHORT[row.study].name + ", " + row.donors + " donors, k " + row.k + ", " + CONTROL[row.control].toLowerCase();
  }

  function problemsWith(raw) {
    if (raw === null || typeof raw !== "object" || Array.isArray(raw)) return ["is not an object"];
    const out = [];
    const isNumber = (key) => typeof raw[key] === "number" && Number.isFinite(raw[key]);
    if (!STUDIES.includes(raw.study)) out.push("study is not a recognised ID");
    if (!DONORS.includes(raw.donors)) out.push("donors must be the number 3 or 4");
    if (!FEATURES.includes(raw.k)) out.push("k must be the number 10, 100 or 1000");
    if (typeof raw.control !== "string" || !Object.hasOwn(CONTROL, raw.control)) out.push("control is not recognised");
    else if (STUDIES.includes(raw.study) && !controlsFor(raw.study).includes(raw.control)) out.push("control does not belong to this study");
    for (const key of ["runs", "folds"]) {
      if (!Number.isSafeInteger(raw[key]) || raw[key] < 1) out.push(key + " must be a positive whole number");
    }
    for (const key of MEASURES) {
      if (!isNumber(key)) out.push(key + " must be a finite number");
    }
    if (out.length) return out;
    for (const key of ["clean", "leaky"]) {
      if (raw[key] < 0 || raw[key] > 1) out.push(key + " must lie between 0 and 1");
    }
    for (const key of ["delta", "low", "high"]) {
      if (raw[key] < -1 || raw[key] > 1) out.push(key + " must lie between \u22121 and 1");
    }
    if (raw.low > raw.high) out.push("low is greater than high");
    if (Math.abs(raw.delta - (raw.leaky - raw.clean)) > DELTA_TOLERANCE) out.push("delta does not equal leaky minus clean");
    return out;
  }

  function readAudit(source) {
    const result = { state: "ready", rows: [], rejected: [], notes: [], missing: [] };
    if (source === undefined) return { ...result, state: "missing" };
    if (!Array.isArray(source)) return { ...result, state: "shape" };
    if (source.length === 0) return { ...result, state: "empty" };

    const seen = new Set();
    Array.from(source).forEach((raw, index) => {
      const problems = problemsWith(raw);
      if (!problems.length) {
        const key = keyOf(raw.study, raw.donors, raw.k, raw.control);
        if (seen.has(key)) problems.push("repeats an earlier setting");
        else {
          seen.add(key);
          const row = { key };
          for (const column of COLUMNS) row[column] = raw[column];
          result.rows.push(row);
        }
      }
      if (problems.length) result.rejected.push("Row " + (index + 1) + ": " + problems.join("; ") + ".");
    });
    if (!result.rows.length) return { ...result, state: "invalid" };

    const order = new Map(PLANNED.map((p, i) => [p.key, i]));
    result.rows.sort((a, b) => order.get(a.key) - order.get(b.key));
    result.missing = PLANNED.filter((p) => !seen.has(p.key));
    for (const row of result.rows) {
      const planned = row.control === "noise" ? 256 : row.donors === 4 ? (row.control === "permuted" ? 16 : 1) : null;
      if (planned !== null && row.runs !== planned) {
        result.notes.push(settingName(row) + ": " + row.runs + " runs supplied, " + planned + " in the design.");
      }
      if (scoreCount(row) === null) {
        result.notes.push(settingName(row) + ": folds does not match donors or runs \u00d7 donors, so no score denominator is shown.");
      }
    }
    return result;
  }

  /* folds may be supplied per run or summed over runs; both give one denominator. */
  function scoreCount(row) {
    if (row.folds === row.runs * row.donors) return row.folds;
    if (row.folds === row.donors) return row.folds * row.runs;
    return null;
  }
  /* Fold scores move in half points, so accuracy times the count recovers the numerator. */
  function fraction(row, measure) {
    const total = scoreCount(row);
    if (total === null) return plural(row.folds, "fold", "folds") + " supplied";
    const points = row[measure] * total;
    const half = Math.round(points * 2) / 2;
    return Math.abs(points - half) <= 0.01 ? half + " / " + total : "of " + total;
  }

  function runsText(row) {
    if (row.control === "noise") return plural(row.runs, "simulation replicate", "simulation replicates");
    if (row.donors === 3) {
      return plural(row.runs, "run", "runs") + (row.control === "permuted" ? " of paired flips" : " with original labels") + " across three-donor subsets";
    }
    return row.control === "permuted"
      ? plural(row.runs, "paired flip assignment", "paired flip assignments")
      : plural(row.runs, "run", "runs") + " with original labels";
  }
  const flatRange = (row) => signed(row.low) === signed(row.high);
  const rangeText = (row) => row.runs === 1 ? "single run"
    : flatRange(row) ? signed(row.low) + " at both ends"
      : signed(row.low) + " to " + signed(row.high);
  function comparison(row) {
    const size = fixed(Math.abs(row.delta));
    if (Number(size) === 0) return "The two rules have the same mean accuracy to three decimals.";
    return "Screening before the split scored " + size + (row.delta > 0 ? " higher" : " lower") + " on average.";
  }
  function rangeSentence(row) {
    if (row.runs === 1) return "This setting has one run, so there is no spread to show.";
    if (flatRange(row)) return "Both ends of the central 95% range across " + row.runs + " paired runs are " + signed(row.low) + ".";
    return "The central 95% of " + row.runs + " paired run differences spans " + signed(row.low) + " to " + signed(row.high) + ".";
  }
  function describe(row) {
    return settingName(row) + ". Training folds only " + fixed(row.clean) + ", before the split " + fixed(row.leaky) +
      ", difference " + signed(row.delta) + ", " + (row.runs === 1 ? "single run" : "central 95% range " + rangeText(row)) + ".";
  }

  /* ---------- Responsive painting ---------- */

  const painters = new Map();
  const observer = typeof ResizeObserver === "function"
    ? new ResizeObserver((entries) => requestAnimationFrame(() => {
      for (const { target } of entries) {
        const entry = painters.get(target);
        if (entry && Math.abs(target.clientWidth - entry.width) > 1) repaint(target);
      }
    }))
    : null;

  function repaint(host) {
    const entry = painters.get(host);
    if (!entry) return;
    entry.width = host.clientWidth;
    entry.paint(Math.max(240, entry.width || 640));
  }
  function mount(host, paint) {
    painters.set(host, { paint, width: 0 });
    repaint(host);
    if (observer) observer.observe(host);
  }

  function ticksFor(lo, hi, pixels) {
    const step = [0.25, 0.5, 1].find((size) => pixels * size / (hi - lo) >= 42) || 1;
    const out = [];
    for (let i = Math.ceil(lo / step - 1e-9); i * step <= hi + 1e-9; i++) out.push(i * step);
    return out;
  }
  function differenceDomain(rows) {
    const values = rows.flatMap((row) => [row.delta, row.low, row.high]);
    const lo = Math.floor(Math.min(0, ...values) * 4 + 1e-9) / 4;
    const hi = Math.ceil(Math.max(0, ...values) * 4 - 1e-9) / 4;
    return hi - lo < 0.25 ? [-0.25, 0.25] : [lo, hi];
  }

  /* ---------- Figure 1: schematic ---------- */

  /* Illustrative paired differences on a three-step shading scale. */
  const SCHEMATIC = [
    { id: "A", d: [-2, 2, -2, -1] },
    { id: "B", d: [3, 3, 3, 2] },
    { id: "C", d: [-1, 1, 0, -1] },
    { id: "D", d: [0, 0, -3, -3] },
    { id: "E", d: [-2, -1, -2, 2] },
    { id: "F", d: [-2, 2, 1, 2] },
    { id: "G", d: [3, 3, 0, 0] },
    { id: "H", d: [1, 2, -2, 2] }
  ];
  const KEEP = 3;

  function screen(donors) {
    const strength = (feature) => Math.abs(donors.reduce((sum, j) => sum + feature.d[j], 0)) / donors.length;
    return SCHEMATIC.map((feature, order) => ({ id: feature.id, order, size: strength(feature) }))
      .sort((a, b) => b.size - a.size || a.order - b.order)
      .slice(0, KEEP).map((f) => f.id).sort();
  }
  function shades(difference, feature, donor) {
    const base = (feature * 2 + donor) % (4 - Math.abs(difference));
    return difference >= 0 ? [base + difference, base] : [base, base - difference];
  }

  function drawMatrix(host, width, held, leaky) {
    const training = [0, 1, 2, 3].filter((j) => j !== held);
    const kept = screen(leaky ? [0, 1, 2, 3] : training);
    const other = screen(leaky ? training : [0, 1, 2, 3]);
    const left = 24, right = 32, gap = 9, apart = 26;
    const cw = (width - left - right - 2 * gap - apart) / 8;
    const ch = Math.max(23, Math.min(34, cw * 0.62));
    const top = 46;
    const bottom = top + SCHEMATIC.length * ch;
    const height = bottom + 64;
    const columns = [...training, held].map((donor, i) => ({ donor, x: left + i * 2 * cw + Math.min(i, 2) * gap + (i === 3 ? apart : 0) }));
    const last = columns[leaky ? 3 : 2].x + 2 * cw;

    const svg = s("svg", {
      viewBox: "0 0 " + width + " " + height, role: "img",
      "aria-label": "Schematic matrix of eight features and four donors. Donor " + (held + 1) + " is held out. The ranking uses " +
        (leaky ? "all four donors" : "donors " + listing(training.map((j) => j + 1))) + ". Features kept: " + listing(kept) + "."
    });
    svg.append(s("rect", { class: "scope", x: left - 5, y: top - 6, width: last - left + 10, height: bottom - top + 12 }));
    if (!leaky) svg.append(s("rect", { class: "held", x: columns[3].x - 5, y: top - 6, width: 2 * cw + 10, height: bottom - top + 12 }));

    for (const { donor, x } of columns) {
      const isHeld = donor === held;
      const mid = x + cw;
      if (isHeld) svg.append(label(mid, 9, "held out", "accent", "middle"));
      svg.append(label(mid, 24, "D" + (donor + 1), "mono strong", "middle"));
      svg.append(s("path", { class: "bracket" + (isHeld ? " is-held" : ""), d: "M" + (x + 1) + " 36V30H" + (x + 2 * cw - 1) + "V36" }));
      svg.append(label(x + cw / 2, bottom + 22, "NK", "", "middle"), label(x + cw * 1.5, bottom + 22, "B", "", "middle"));
    }
    SCHEMATIC.forEach((feature, i) => {
      const y = top + i * ch;
      const isKept = kept.includes(feature.id);
      const group = s("g", { class: isKept ? null : "dropped" });
      for (const { donor, x } of columns) {
        shades(feature.d[donor], i, donor).forEach((level, c) => {
          group.append(s("rect", { class: "cell l" + level, x: x + c * cw + 1.5, y: y + 1.5, width: cw - 3, height: ch - 3 }));
        });
      }
      svg.append(group, label(4, y + ch / 2 + 4, feature.id, isKept ? "mono strong" : "mono"));
      if (isKept) {
        const mx = width - 12, my = y + ch / 2;
        svg.append(other.includes(feature.id)
          ? s("rect", { class: "mk", x: mx - 5, y: my - 5, width: 10, height: 10 })
          : s("path", { class: "mk-open", d: "M" + mx + " " + (my - 7) + "l7 7-7 7-7-7Z" }));
      }
    });
    const by = bottom + 32;
    svg.append(s("path", { class: "bracket is-held", d: "M" + left + " " + by + "v7H" + last + "v-7" }));
    svg.append(label((left + last) / 2, by + 26, leaky ? "ranking uses all four donors" : "ranking uses three donors", "accent", "middle"));
    host.replaceChildren(svg);
  }

  function setUpSchematic() {
    const choice = byId("fold-choice");
    const clean = byId("matrix-clean"), leaky = byId("matrix-leaky");
    const heldDonor = () => Number(choice.querySelector("input:checked").value);
    const describeSwap = () => {
      const held = heldDonor();
      const all = screen([0, 1, 2, 3]);
      const inside = screen([0, 1, 2, 3].filter((j) => j !== held));
      const gained = all.filter((id) => !inside.includes(id));
      const lost = inside.filter((id) => !all.includes(id));
      byId("matrix-caption").textContent = "With donor " + (held + 1) + " held out, training-only screening keeps rows " + listing(inside) +
        ". Screening before the split keeps rows " + listing(all) + " in every fold. " +
        (gained.length
          ? "Counting donor " + (held + 1) + " in the ranking swaps " + listing(lost) + " for " + listing(gained) + "."
          : "The two lists agree in this fold.");
    };
    mount(clean, (width) => drawMatrix(clean, width, heldDonor(), false));
    mount(leaky, (width) => drawMatrix(leaky, width, heldDonor(), true));
    describeSwap();
    choice.addEventListener("change", () => {
      repaint(clean);
      repaint(leaky);
      describeSwap();
    });
  }

  /* ---------- Figure 2: primary setting ---------- */

  function drawPrimary(host, width, row, domain) {
    const pad = 10;
    const [lo, hi] = domain;
    const span = width - 2 * pad;
    const ax = (v) => pad + v * span;
    const dx = (v) => pad + (v - lo) / (hi - lo) * span;
    const anchorAt = (x) => x > width * 0.68 ? "end" : x < width * 0.32 ? "start" : "middle";
    const svg = s("svg", { viewBox: "0 0 " + width + " 222", role: "img", "aria-label": describe(row) });

    svg.append(label(0, 12, "Pair-order accuracy", ""));
    for (const t of ticksFor(0, 1, span)) {
      svg.append(line(ax(t), 42, ax(t), 82, t === 0.5 ? "ref" : "grid"), label(ax(t), 114, tickText(t), "mono", "middle"));
    }
    svg.append(line(ax(row.clean), 62, ax(row.leaky), 62, "link"));
    svg.append(s("circle", { class: "dot-clean", cx: ax(row.clean), cy: 62, r: 8 }));
    svg.append(s("circle", { class: "dot-leaky", cx: ax(row.leaky), cy: 62, r: 5.5 }));
    svg.append(label(ax(row.leaky), 36, "Before the split " + fixed(row.leaky), "accent", anchorAt(ax(row.leaky))));
    svg.append(label(ax(row.clean), 96, "Training folds only " + fixed(row.clean), "strong", anchorAt(ax(row.clean))));

    svg.append(label(0, 146, "Paired difference, central 95% of runs", ""));
    for (const t of ticksFor(lo, hi, span)) {
      svg.append(line(dx(t), 158, dx(t), 198, t === 0 ? "zero" : "grid"), label(dx(t), 215, tickText(t, true), "mono", "middle"));
    }
    drawDifference(svg, row, dx, 178, 1.25);
    host.replaceChildren(svg);
  }

  function drawDifference(parent, row, scale, y, size) {
    const x = scale(row.delta);
    if (row.runs === 1) {
      const r = 6 * size;
      parent.append(s("path", { class: "single", d: "M" + x + " " + (y - r) + "l" + r + " " + r + "-" + r + " " + r + "-" + r + "-" + r + "Z" }));
      return;
    }
    const a = scale(row.low), b = scale(row.high), cap = 5 * size;
    parent.append(s("path", { class: "range", d: "M" + a + " " + y + "H" + b + "M" + a + " " + (y - cap) + "v" + 2 * cap + "M" + b + " " + (y - cap) + "v" + 2 * cap }));
    parent.append(s("circle", { class: "dot-leaky", cx: x, cy: y, r: 4.5 * size }));
  }

  function valueList(row) {
    const item = (term, value, sub) => h("div", null, h("dt", null, term), h("dd", { class: "big" }, value), h("dd", { class: "sub" }, sub));
    return h("dl", { class: "values" },
      item("Training folds only", fixed(row.clean), "Fold score " + fraction(row, "clean")),
      item("Before the split", fixed(row.leaky), "Fold score " + fraction(row, "leaky")),
      item("Difference", signed(row.delta), row.runs === 1
        ? "Single run, no range"
        : "Central 95% of runs: " + rangeText(row)));
  }

  function denominatorText(row) {
    const total = scoreCount(row);
    if (total === null) return runsText(row) + ". The supplied fold count is " + row.folds + ".";
    return runsText(row) + " \u00d7 " + row.donors + " folds = " + total + " fold scores.";
  }

  function setUpPrimary(rows, domain) {
    const find = (study, control) => rows.find((row) => row.key === keyOf(study, 4, 100, control));
    const studies = byId("primary-studies");
    const simulation = byId("primary-simulation");
    studies.replaceChildren();
    simulation.replaceChildren();

    for (const study of STUDIES) {
      const isNoise = study === "synthetic";
      const row = find(study, isNoise ? "noise" : "permuted");
      const article = h("article", { class: "result", "data-study": study },
        h("h3", null, isNoise ? "Separate simulation" : COHORT[study].name),
        h("p", { class: "contrast" }, COHORT[study].contrast));
      (isNoise ? simulation : studies).append(article);
      if (!row) {
        article.append(h("div", { class: "empty" }, h("p", null, "No valid row was supplied for this cohort at 4 donors and k = 100.")));
        continue;
      }
      const plot = h("div", { class: "plot" });
      const details = h("div", null, valueList(row), h("p", { class: "foot" }, denominatorText(row)), traceLink(row));
      const original = isNoise ? null : find(study, "observed");
      if (original) {
        details.append(h("p", { class: "foot" }, "Original labels at this setting: " + fixed(original.clean) + " with training folds only (" +
          fraction(original, "clean") + "), " + fixed(original.leaky) + " before the split (" + fraction(original, "leaky") + ")."));
      }
      if (isNoise) article.append(h("div", { class: "split" }, plot, details));
      else article.append(plot, details);
      mount(plot, (width) => drawPrimary(plot, width, row, domain));
    }
  }

  /* ---------- Figure 3: sensitivity ---------- */

  const view = { cohort: "all", labels: "permuted", group: "study", selected: null };

  function visibleGroups(rows) {
    const shown = rows.filter((row) => (view.cohort === "all" || row.study === view.cohort) &&
      (row.study === "synthetic" || row.control === view.labels));
    const spec = {
      study: { values: STUDIES, title: (v) => COHORT[v].name + ", " + COHORT[v].contrast, label: (r) => r.donors + " donors, k " + r.k },
      k: { values: FEATURES, title: (v) => "k = " + v + " features", label: (r) => COHORT[r.study].name + ", " + r.donors + " donors" },
      donors: { values: DONORS, title: (v) => v + " donors", label: (r) => COHORT[r.study].name + ", k " + r.k }
    }[view.group];
    return spec.values
      .map((value) => ({ title: spec.title(value), items: shown.filter((row) => row[view.group] === value).map((row) => ({ row, label: spec.label(row) })) }))
      .filter((group) => group.items.length);
  }
  const isPrimary = (row) => row.donors === 4 && row.k === 100 && row.control !== "observed";

  function drawChart(host, width, groups, domain) {
    const focused = host.contains(document.activeElement) ? document.activeElement.getAttribute("data-key") : null;
    const wide = width >= 600;
    const labelW = wide ? 178 : 0, valueW = wide ? 62 : 0, gap = wide ? 34 : 20, pad = 9;
    const pw = (width - labelW - valueW - gap) / 2;
    const span = pw - 2 * pad;
    const [lo, hi] = domain;
    const ax = (v) => labelW + pad + v * span;
    const start = labelW + pw + gap;
    const dx = (v) => start + pad + (v - lo) / (hi - lo) * span;
    const rowH = wide ? 34 : 50, headH = 38, top = 42;
    const count = groups.reduce((n, g) => n + g.items.length, 0);
    const bodyBottom = top + groups.length * headH + count * rowH;
    const height = bodyBottom + 26;

    const svg = s("svg", { viewBox: "0 0 " + width + " " + height, role: "group", "aria-label": "Accuracy and paired difference for " + plural(count, "setting", "settings") });
    svg.append(label(labelW, 12, pw > 170 ? "Pair-order accuracy" : "Accuracy", "strong"));
    svg.append(label(start, 12, pw > 170 ? "Difference, leaky \u2212 clean" : "Difference", "strong"));
    const axis = (ticks, scale, base, withSign) => {
      for (const t of ticks) {
        svg.append(line(scale(t), top, scale(t), bodyBottom, t === base ? (withSign ? "zero" : "ref") : "grid"));
        svg.append(label(scale(t), top - 9, tickText(t, withSign), "mono", "middle"));
        svg.append(label(scale(t), bodyBottom + 18, tickText(t, withSign), "mono", "middle"));
      }
    };
    axis(ticksFor(0, 1, span), ax, 0.5, false);
    axis(ticksFor(lo, hi, span), dx, 0, true);

    let y = top;
    for (const group of groups) {
      svg.append(s("rect", { x: 0, y: y + 1, width, height: headH - 2, class: "mask" }));
      svg.append(label(0, y + 25, group.title, "title"), line(0, y + headH - 1, width, y + headH - 1, "rule"));
      y += headH;
      for (const { row, label: name } of group.items) {
        const cy = wide ? y + rowH / 2 : y + 35;
        const textY = wide ? cy + 4 : y + 17;
        const g = s("g", { class: "row", role: "button", tabindex: "-1", "data-key": row.key, "aria-pressed": "false", "aria-label": describe(row) });
        g.append(s("rect", { class: "hit", x: 0, y: y + 1, width, height: rowH - 2 }), s("rect", { class: "edge", x: 0, y: y + 1, width: 3, height: rowH - 2 }));
        if (isPrimary(row)) g.append(s("rect", { class: "mk", x: 7, y: textY - 7, width: 6, height: 6 }));
        g.append(label(19, textY, name, "strong"), label(width - 4, textY, signed(row.delta), "mono strong", "end"));
        g.append(line(ax(row.clean), cy, ax(row.leaky), cy, "link"));
        g.append(s("circle", { class: "dot-clean", cx: ax(row.clean), cy, r: 6.5 }), s("circle", { class: "dot-leaky", cx: ax(row.leaky), cy, r: 4.5 }));
        drawDifference(g, row, dx, cy, 1);
        svg.append(g);
        y += rowH;
      }
    }
    host.replaceChildren(svg);
    markSelection();
    if (focused) {
      const target = rowNodes().find((node) => node.getAttribute("data-key") === focused);
      if (target) target.focus({ preventScroll: true });
    }
  }

  const rowNodes = () => Array.from(byId("chart").querySelectorAll(".row"));

  function markSelection() {
    for (const node of rowNodes()) {
      const on = node.getAttribute("data-key") === view.selected;
      node.setAttribute("aria-pressed", String(on));
      node.setAttribute("tabindex", on ? "0" : "-1");
    }
    for (const node of byId("table-body").children) node.classList.toggle("is-selected", node.getAttribute("data-key") === view.selected);
  }

  function traceLink(row) {
    const link = h("a", { href: "#trace", class: "trace-link", "aria-label": "Folds for " + settingName(row) }, "Folds");
    link.addEventListener("click", () => displayTrace(row));
    return link;
  }

  function traceTable(labels, records) {
    const heading = h("tr", null, ...labels.map(text => h("th", { scope: "col" }, text)));
    const body = records.map(values => h("tr", null,
      ...values.map((value, i) => h("td", { "data-title": labels[i] }, String(value)))));
    return h("table", null, h("thead", null, heading), h("tbody", null, ...body));
  }

  function displayTrace(row) {
    const trace = byId("trace");
    trace.hidden = false;
    const target = byId("trace-title");
    target.textContent = settingName(row);
    const status = byId("trace-status");
    const source = window.MATCHED_TRACE;
    const folds = source?.groups?.[row.key];
    const mapping = source?.studies?.[row.study];
    const panel = byId("trace-view");
    const donors = byId("trace-donors");
    donors.hidden = true;
    donors.open = false;
    panel.replaceChildren();
    byId("trace-rule").textContent = "";
    target.focus({ preventScroll: true });
    if (!folds || folds.length !== scoreCount(row)) {
      status.textContent = "Fold records are incomplete. Check folds.js against the saved tables.";
      return;
    }
    const credit = value => value > 0 ? 1 : value < 0 ? 0 : 0.5;
    let clean = 0;
    let leaky = 0;
    const evidence = folds.map(([subset, run, held, a, b]) => {
      clean += credit(a);
      leaky += credit(b);
      return [subset, run, subset[held], a, b];
    });
    if (Math.abs(clean / folds.length - row.clean) > 1e-9 || Math.abs(leaky / folds.length - row.leaky) > 1e-9) {
      status.textContent = "The supplied summary disagrees with the saved fold credits.";
      return;
    }
    status.textContent = "Training only " + clean + "/" + folds.length + " · Full data " + leaky + "/" +
      folds.length + " · " + row.runs + " runs";
    byId("trace-rule").textContent = {
      observed: "Run 0 preserves both original labels for each pair.",
      permuted: "Run numbers encode sign flips in binary. Read one bit per donor in subset order, last donor changes fastest. A one means swapped labels.",
      noise: "Simulation only. Each run indexes a seeded noise matrix. These folds contain no deposited samples."
    }[row.control];
    panel.append(traceTable(["Subset", "Run", "Held", "Training margin", "Full-data margin"], evidence));
    panel.scrollTop = 0;
    if (mapping) {
      const used = new Set(folds.flatMap(([subset]) => subset.split("")));
      const pairs = mapping.filter(r => used.has(r.group));
      byId("trace-map").replaceChildren(traceTable(["Group", "Accession", "Label", "Matrix key", "Metadata column", "Matrix column"],
        pairs.map(r => [r.group, r.accession, r.label.split(": ")[1], r.key, r.metadata_column, r.matrix_column])));
      donors.hidden = false;
    }
  }

  function renderInspector(rows) {
    const row = rows.find((r) => r.key === view.selected);
    const host = byId("inspector");
    if (!row) {
      host.replaceChildren(h("h3", { id: "inspector-h", tabindex: "-1" }, "No row selected"),
        h("p", { class: "say" }, "Choose a cohort that has supplied rows."));
      return;
    }
    host.replaceChildren(
      h("h3", { id: "inspector-h", tabindex: "-1" }, COHORT[row.study].name),
      h("p", { class: "contrast" }, COHORT[row.study].contrast),
      h("p", { class: "setting" }, row.donors + " donors, k = " + row.k, h("br"), CONTROL[row.control] + (isPrimary(row) ? ", primary setting" : "")),
      valueList(row),
      h("p", { class: "say" }, comparison(row) + " " + rangeSentence(row)),
      h("p", { class: "say hint" }, denominatorText(row)), traceLink(row));
  }

  function setUpExplorer(rows, domain) {
    const chart = byId("chart");
    const form = byId("controls");

    const select = (key) => {
      view.selected = key;
      markSelection();
      renderInspector(rows);
    };
    const update = () => {
      const groups = visibleGroups(rows);
      const shown = groups.flatMap((g) => g.items.map((item) => item.row));
      byId("labels-choice").disabled = view.cohort === "synthetic";
      if (!shown.some((row) => row.key === view.selected)) {
        const next = shown.find(isPrimary) || shown.find((row) => row.donors === 4 && row.k === 100) || shown[0];
        view.selected = next ? next.key : null;
      }
      if (shown.length) mount(chart, (width) => drawChart(chart, width, groups, domain));
      else {
        painters.delete(chart);
        const reset = h("button", { type: "button" }, "Show all cohorts");
        reset.addEventListener("click", () => {
          show({ cohort: "all", labels: "permuted" });
          form.elements.cohort[0].focus();
        });
        chart.replaceChildren(h("div", { class: "empty" }, h("p", null, "The data file has no valid rows for this choice."), reset));
      }
      renderInspector(rows);
      markSelection();
    };
    const show = (changes) => {
      Object.assign(view, changes);
      for (const name of ["cohort", "labels", "group"]) form.elements[name].value = view[name];
      update();
    };

    form.addEventListener("submit", (event) => event.preventDefault());
    form.addEventListener("change", () => {
      const values = {};
      for (const name of ["cohort", "labels", "group"]) values[name] = form.elements[name].value;
      Object.assign(view, values);
      update();
    });
    chart.addEventListener("click", (event) => {
      const node = event.target.closest(".row");
      if (!node) return;
      select(node.getAttribute("data-key"));
      node.focus({ preventScroll: true });
    });
    chart.addEventListener("keydown", (event) => {
      if (event.altKey || event.ctrlKey || event.metaKey) return;
      const nodes = rowNodes();
      const at = nodes.indexOf(event.target.closest(".row"));
      if (at < 0) return;
      const next = { ArrowDown: at + 1, ArrowRight: at + 1, ArrowUp: at - 1, ArrowLeft: at - 1, Home: 0, End: nodes.length - 1, Enter: at, " ": at }[event.key];
      if (next === undefined) return;
      event.preventDefault();
      const node = nodes[Math.max(0, Math.min(nodes.length - 1, next))];
      select(node.getAttribute("data-key"));
      node.focus();
    });

    show({});
    return (row) => {
      show({ cohort: view.cohort === "all" ? "all" : row.study, labels: row.control === "noise" ? view.labels : row.control, selected: row.key });
      const heading = byId("inspector-h");
      heading.focus({ preventScroll: true });
      heading.scrollIntoView({ block: "center" });
    };
  }

  /* ---------- Table 1 ---------- */

  function setUpTable(rows, open) {
    const form = byId("filters");
    const sort = { column: null, down: false };
    const isText = (column) => column === "study" || column === "control";
    const shownText = (row, column) => column === "study" ? COHORT[row.study].name : column === "control" ? CONTROL[row.control] : row[column];

    const heads = COLUMNS.map((column) => {
      const arrow = h("span", { class: "arrow", "aria-hidden": "true" });
      const button = h("button", { type: "button" }, column, arrow);
      const th = h("th", { scope: "col", class: isText(column) ? "text" : null }, button);
      button.addEventListener("click", () => {
        sort.down = sort.column === column ? !sort.down : false;
        sort.column = column;
        render();
      });
      return { column, th, arrow };
    });
    byId("table-head").replaceChildren(...heads.map((head) => head.th), h("th", { scope: "col" }, "Evidence"));

    function cellText(row, column, full) {
      if (!MEASURES.includes(column)) return shownText(row, column);
      return full ? String(row[column]).replace("-", "\u2212") : fixed(row[column], 4);
    }
    function render() {
      const wanted = ["study", "donors", "k", "control"].map((name) => [name, form.elements[name].value]);
      const full = form.elements.full.checked;
      const shown = rows.filter((row) => wanted.every(([name, value]) => value === "" || String(row[name]) === value));
      if (sort.column) {
        shown.sort((a, b) => {
          const x = shownText(a, sort.column), y = shownText(b, sort.column);
          const order = typeof x === "number" ? x - y : x.localeCompare(y, "en");
          return sort.down ? -order : order;
        });
      }
      for (const { column, th, arrow } of heads) {
        const active = column === sort.column;
        if (active) th.setAttribute("aria-sort", sort.down ? "descending" : "ascending");
        else th.removeAttribute("aria-sort");
        arrow.textContent = active ? (sort.down ? "\u2193" : "\u2191") : "";
      }
      byId("table-body").replaceChildren(...shown.map((row) => {
        const button = h("button", { type: "button", "aria-label": settingName(row) + ". Open in Figure 3" }, COHORT[row.study].name);
        button.addEventListener("click", () => open(row));
        return h("tr", { "data-key": row.key, class: isPrimary(row) ? "is-primary" : null },
          h("th", { scope: "row", class: "text" }, button),
          ...COLUMNS.slice(1).map((column) => h("td", { class: isText(column) ? "text" : null }, cellText(row, column, full))),
          h("td", { class: "text" }, traceLink(row)));
      }));
      byId("row-count").textContent = "Showing " + shown.length + " of " + plural(rows.length, "row", "rows") + ". Bold cohort names mark the primary setting.";
      byId("table-empty").hidden = shown.length > 0;
      markSelection();
    }
    form.addEventListener("submit", (event) => event.preventDefault());
    form.addEventListener("change", render);
    form.addEventListener("reset", () => {
      sort.column = null;
      sort.down = false;
      setTimeout(render, 0);
    });
    render();
  }

  /* ---------- Page states ---------- */

  function renderNotices(audit) {
    const host = byId("notices");
    const list = (items) => h("ul", null, ...items.map((item) => h("li", null, item)));
    const code = (text) => h("code", null, text);
    const panel = (title, ...body) => h("div", { class: "notice" }, h("h2", null, title), ...body);

    if (audit.state === "missing") {
      host.replaceChildren(panel("Results are not loaded",
        h("p", null, "Place ", code("data.js"), " beside ", code("index.html"), " and reload. The file should assign an array to ", code("window.AUDIT"), "."),
        h("p", null, "Figure 1 and the notes work without it.")));
    } else if (audit.state === "shape") {
      host.replaceChildren(panel("The results file has an unexpected format",
        h("p", null, code("window.AUDIT"), " should be an array of summary rows.")));
    } else if (audit.state === "empty") {
      host.replaceChildren(panel("The results file has no rows",
        h("p", null, code("window.AUDIT"), " is an empty array. Add summary rows and reload.")));
    } else if (audit.state === "invalid") {
      host.replaceChildren(panel("No valid summary rows",
        h("p", null, "Every supplied row failed a check."), list(audit.rejected)));
    } else {
      const parts = [];
      if (audit.rejected.length) parts.push(h("p", null, plural(audit.rejected.length, "row was", "rows were") + " left out after a failed check."), list(audit.rejected));
      if (audit.missing.length) parts.push(h("p", null, plural(audit.missing.length, "planned setting has", "planned settings have") + " no valid row."), list(audit.missing.map((p) => settingName(p) + ".")));
      if (audit.notes.length) parts.push(h("p", null, "These rows are shown with counts that differ from the design."), list(audit.notes));
      host.replaceChildren(...(parts.length ? [panel("Check the supplied rows", ...parts)] : []));
    }
  }

  function setUpTheme() {
    const control = byId("theme");
    const key = "rnaseq-audit-theme";
    const apply = (value) => {
      if (value === "light" || value === "dark") document.documentElement.setAttribute("data-theme", value);
      else document.documentElement.removeAttribute("data-theme");
    };
    let saved = null;
    try { saved = localStorage.getItem(key); } catch (error) { /* Storage can be blocked for local files. */ }
    control.value = saved === "light" || saved === "dark" ? saved : "system";
    apply(control.value);
    control.addEventListener("change", () => {
      apply(control.value);
      try { localStorage.setItem(key, control.value); } catch (error) { /* The choice still applies to this visit. */ }
    });
    byId("print").addEventListener("click", () => window.print());
  }

  function start() {
    setUpTheme();
    setUpSchematic();
    const audit = readAudit(window.AUDIT);
    renderNotices(audit);
    byId("coverage").textContent = audit.state === "ready" ? audit.rows.length + " of " + PLANNED.length : "Unavailable";
    const ready = audit.state === "ready";
    for (const node of document.querySelectorAll("[data-needs-rows]")) node.hidden = !ready;
    if (ready) {
      const domain = differenceDomain(audit.rows);
      setUpPrimary(audit.rows, domain);
      const open = setUpExplorer(audit.rows, domain);
      setUpTable(audit.rows, open);
    }
    document.documentElement.setAttribute("data-state", audit.state);
  }

  start();
})();
