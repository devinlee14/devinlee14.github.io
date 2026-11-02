/* SAP data migration case study: charts, record viewer, issue register, cutover plan */
(async () => {
  const { c, fmt, compact, load, whenVisible } = Viz;
  const d = await load("../../assets/data/sap-migration.json");
  const K = d.kpi;
  const set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
  const esc = (s) => String(s).replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
  const lbl = { color: "#b0c0cb" };
  const bn = (v) => (v < 0 ? "−" : "") + (Math.abs(v) / 1e9).toFixed(1);

  set("k-rec", fmt(K.records)); set("k-m1", K.mig1); set("k-m2", K.mig2);
  set("k-iss", K.issues); set("k-closed", K.closed); set("k-gap", (K.gap_idr / 1e9).toFixed(1));

  /* ---------------------------------------------------------------- profiling */
  const pr = [...d.profile].sort((a, b) => a.conforms_to_target_pct - b.conforms_to_target_pct);
  whenVisible(document.getElementById("c-profile"), () => new Chart("c-profile", {
    type: "bar",
    data: { labels: pr.map((r) => r.field), datasets: [
      { label: "Filled in", data: pr.map((r) => r.complete_pct), backgroundColor: c.blue, barThickness: 9 },
      { label: "In S/4HANA format", data: pr.map((r) => r.conforms_to_target_pct), backgroundColor: c.teal, barThickness: 9 }] },
    options: { indexAxis: "y", interaction: { mode: "index", intersect: false },
      scales: { x: { min: 0, max: 100, ticks: { callback: (v) => v + "%" } }, y: { grid: { display: false }, ticks: lbl } },
      plugins: { tooltip: { callbacks: { label: (i) => ` ${i.dataset.label}: ${i.raw}%` } } } },
  }));

  const va = [...d.variants].sort((a, b) => b.spellings - a.spellings);
  whenVisible(document.getElementById("c-variants"), () => new Chart("c-variants", {
    type: "bar",
    data: { labels: va.map((r) => r.field), datasets: [
      { label: "Legacy spellings", data: va.map((r) => r.spellings), backgroundColor: c.amber, maxBarThickness: 26 },
      { label: "Valid values", data: va.map((r) => r.target_values), backgroundColor: c.teal, maxBarThickness: 26 }] },
    options: { interaction: { mode: "index", intersect: false },
      scales: { x: { grid: { display: false }, ticks: { ...lbl, maxRotation: 0, autoSkip: false, callback(v) { const l = this.getLabelForValue(v); return l.length > 12 ? l.split(" ").reduce((a, w) => { const last = a[a.length - 1]; if (last && (last + " " + w).length <= 12) a[a.length - 1] = last + " " + w; else a.push(w); return a; }, []) : l; } } }, y: { beginAtZero: true } },
      plugins: { tooltip: { callbacks: { afterBody: (i) => (va[i[0].dataIndex].field === "Bank name" ? ["", ...d.bank_examples.slice(0, 8).map((b) => "  " + b), "  …"] : "") } } } },
  }));

  const fmtList = (id, field, col) => {
    const rows = d.formats.filter((r) => r.field === field && r.pattern !== "other");
    const tot = rows.reduce((a, r) => a + r.records, 0);
    const ul = document.getElementById(id);
    ul.innerHTML = rows.map((r, k) => `<li><span>${esc(r.pattern)}</span><span class="track"><span class="fill" data-w="${(100 * r.records) / tot}" style="background:${col(k, r)}"></span></span><span class="val">${(100 * r.records / tot).toFixed(1)}%</span></li>`).join("");
    whenVisible(ul, () => ul.querySelectorAll(".fill").forEach((f) => (f.style.width = f.dataset.w + "%")));
  };
  fmtList("c-amt-fmt", "Amount", (k, r) => (/Indonesian|Rp/.test(r.pattern) ? c.amber : c.teal));
  fmtList("c-date-fmt", "Document date", (k, r) => (r.pattern === "yyyy.mm.dd" ? c.amber : c.teal));

  /* ---------------------------------------------------------------- before / after */
  const exBox = document.getElementById("ex-chips");
  const short = { "Supplier": "Supplier", "AP open item": "AP item", "Employee": "Employee" };
  exBox.innerHTML = d.examples.map((e, k) => `<button class="chip${k ? "" : " on"}" type="button" data-k="${k}">${short[e.object]} ${esc(e.key)}</button>`).join("");
  const showEx = (k) => {
    const e = d.examples[k];
    document.querySelector("#t-ex tbody").innerHTML = e.fields.map((f) =>
      `<tr class="${f.changed ? "chg" : ""}"><td><code>${f.target}</code></td><td>${esc(f.desc)}</td><td class="lv">${f.legacy === "" ? '<span class="blank">(blank)</span>' : esc(f.legacy)}</td><td class="nv">${f.value === "" ? '<span class="blank">(blank)</span>' : esc(f.value)}</td><td><span class="rule">${esc(f.rule)}</span></td></tr>`).join("");
    exBox.querySelectorAll(".chip").forEach((b) => b.classList.toggle("on", +b.dataset.k === k));
  };
  exBox.addEventListener("click", (ev) => { const b = ev.target.closest(".chip"); if (b) showEx(+b.dataset.k); });
  showEx(0);

  /* ---------------------------------------------------------------- duplicates */
  const dupRows = (cl) => cl.rows.map((r) => `<tr><td>${r.code}${r.code === cl.survivor ? '<br><span class="tag">survivor</span>' : ""}</td><td>${esc(r.name)}<br><small class="muted">${esc(r.city)}</small></td><td>${r.npwp ? esc(r.npwp) : '<span class="blank">(blank)</span>'}</td><td>${r.created}</td></tr>`).join("");
  const q = d.quality, du = document.getElementById("c-dup");
  du.innerHTML = [["Mock 1: exact name", q.mock1], ["Mock 2: NPWP + name similarity", q.mock2]].map(([l, x], k) =>
    `<li><span>${l}</span><span class="track"><span class="fill" data-w="${(100 * x.duplicates_found) / x.duplicates_planted}" style="background:${k ? c.teal : "#56697a"}"></span></span><span class="val">${x.duplicates_found} of ${x.duplicates_planted}</span></li>`).join("");
  whenVisible(du, () => du.querySelectorAll(".fill").forEach((f) => (f.style.width = f.dataset.w + "%")));
  set("d-wrong", q.mock1.false_merges + q.mock2.false_merges);
  set("d-repoint", fmt(K.repointed));
  document.querySelector("#t-dup1 tbody").innerHTML = dupRows(d.duplicates[0]);
  document.querySelector("#t-dup2 tbody").innerHTML = dupRows(d.duplicates[1]);

  /* ---------------------------------------------------------------- mock 1 errors by issue */
  const er = d.issues.filter((r) => r.records_mock1 > 0 && r.issue_id !== "MIG-013").sort((a, b) => b.records_mock1 - a.records_mock1).slice(0, 14);
  const sevCol = { Critical: c.rose, High: c.amber, Medium: c.blue, Low: "#56697a" };
  whenVisible(document.getElementById("c-err"), () => new Chart("c-err", {
    type: "bar",
    data: { labels: er.map((r) => r.issue_id), datasets: [{ data: er.map((r) => r.records_mock1), backgroundColor: er.map((r) => sevCol[r.severity]), barThickness: 14 }] },
    options: { indexAxis: "y", scales: { x: { beginAtZero: true }, y: { grid: { display: false }, ticks: lbl } },
      plugins: { tooltip: { callbacks: { title: (i) => er[i[0].dataIndex].issue_id + " · " + er[i[0].dataIndex].severity,
        label: (i) => ` ${fmt(i.raw)} records`, afterLabel: (i) => wrap(er[i.dataIndex].title, 46) } } } },
  }));
  function wrap(s, n) { return s.split(" ").reduce((a, w) => { const last = a[a.length - 1]; if (last !== undefined && (last + " " + w).length <= n) a[a.length - 1] = last + " " + w; else a.push(w); return a; }, []); }

  /* ---------------------------------------------------------------- reconciliation */
  const rows = [];
  ["mock1", "mock2"].forEach((m) => d.amounts[m].filter((r) => r.currency === "IDR").forEach((r) =>
    rows.push(`<tr><td>${m === "mock1" ? "Mock 1" : "Mock 2"} · ${r.company_code}</td><td class="r">${bn(r.legacy_control_total)}</td><td class="r">${bn(r.loaded_in_s4)}</td><td class="r">${bn(r.explained_not_loaded)}</td><td class="r"><strong style="color:${Math.abs(r.unexplained_difference) > 1 ? "var(--amber)" : "var(--teal)"}">${Math.abs(r.unexplained_difference) > 1 ? bn(r.unexplained_difference) : "0.0"}</strong></td></tr>`)));
  document.querySelector("#t-amt tbody").innerHTML = rows.join("");

  const order = ["Supplier", "AP open item", "Employee"];
  const fun = order.flatMap((o) => ["Mock 1", "Mock 2"].map((m) => d.funnel.find((r) => r.object === o && r.mock === m)));
  const segs = [["loaded", "Loaded", c.teal], ["rejected_by_target", "Rejected by S/4HANA", c.rose], ["stopped_before_load", "Stopped by our validation", c.amber],
                ["duplicates", "Merged / removed duplicate", c.blue], ["out_of_scope", "Out of scope", "#56697a"]];
  whenVisible(document.getElementById("c-funnel"), () => new Chart("c-funnel", {
    type: "bar",
    data: { labels: fun.map((r) => [r.object, r.mock]), datasets: segs.map(([k, l, col]) => ({ label: l, data: fun.map((r) => (100 * r[k]) / r.extracted), raw: fun.map((r) => r[k]), backgroundColor: col, barThickness: 16 })) },
    options: { indexAxis: "y", interaction: { mode: "index", intersect: false },
      scales: { x: { stacked: true, max: 100, ticks: { callback: (v) => v + "%" } }, y: { stacked: true, grid: { display: false }, ticks: lbl } },
      plugins: { tooltip: { callbacks: { title: (i) => fun[i[0].dataIndex].object + " · " + fun[i[0].dataIndex].mock + ` (${fmt(fun[i[0].dataIndex].extracted)} extracted)`,
        label: (i) => ` ${i.dataset.label}: ${fmt(i.dataset.raw[i.dataIndex])} (${i.raw.toFixed(1)}%)` } } } },
  }));

  /* ---------------------------------------------------------------- mock comparison */
  whenVisible(document.getElementById("c-compare"), () => new Chart("c-compare", {
    type: "bar",
    data: { labels: order, datasets: ["Mock 1", "Mock 2"].map((m, k) => ({ label: m, data: order.map((o) => d.funnel.find((r) => r.object === o && r.mock === m).migrated_pct_of_in_scope), backgroundColor: k ? c.teal : "#56697a", maxBarThickness: 46 })) },
    options: { interaction: { mode: "index", intersect: false },
      scales: { x: { grid: { display: false } }, y: { min: 0, max: 100, ticks: { callback: (v) => v + "%" } } },
      plugins: { tooltip: { callbacks: { label: (i) => ` ${i.dataset.label}: ${i.raw}%` } } } },
  }));

  /* ---------------------------------------------------------------- issue register */
  const tb = document.querySelector("#t-iss tbody");
  const sevCls = { Critical: "crit", High: "high", Medium: "med", Low: "low" };
  const showIss = (f) => {
    const list = d.issues.filter((r) => f === "all" || (f === "open" && r.status !== "Closed") || (f === "closed" && r.status === "Closed") ||
      (["Supplier", "AP", "Employee"].includes(f) && r.object.includes(f)));
    tb.innerHTML = list.map((r) => `<tr><td>${r.issue_id}</td><td><strong>${esc(r.title)}</strong><small>Found by: ${esc(r.detected_by)} · Root cause: ${esc(r.root_cause)}</small><small class="res">Resolution: ${esc(r.resolution)}</small></td><td class="r">${fmt(r.records_mock1)}</td><td class="r">${fmt(r.records_mock2)}</td><td>${esc(r.owner)}</td><td><span class="sev ${sevCls[r.severity]}">${r.severity}</span></td><td><span class="st ${r.status === "Closed" ? "ok" : "open"}">${esc(r.status)}</span></td></tr>`).join("");
  };
  const fbox = document.getElementById("iss-filter");
  fbox.addEventListener("click", (ev) => { const b = ev.target.closest(".chip"); if (!b) return; fbox.querySelectorAll(".chip").forEach((x) => x.classList.toggle("on", x === b)); showIss(b.dataset.f); });
  showIss("all");

  /* ---------------------------------------------------------------- go / no-go */
  document.querySelector("#t-go tbody").innerHTML = d.gonogo.map((g) =>
    `<tr><td>${esc(g.criterion)}</td><td class="r">${esc(g.target)}</td><td class="r"><strong>${esc(g.actual)}</strong></td><td><span class="st ${g.ok ? "ok" : "open"}">${g.ok ? "Met" : "Not met"}</span></td></tr>`).join("");

  /* ---------------------------------------------------------------- runbook */
  const rb = d.runbook;
  const owners = [...new Set(rb.map((r) => r.owner))];
  const oc = { "Finance": c.amber, "Legacy IT": "#56697a", "Migration team": c.teal, "HR & Payroll": c.rose, "Procurement": c.blue, "Steering committee": "#e8eef2" };
  document.getElementById("gantt-legend").innerHTML = owners.map((o) => `<span><i style="background:${oc[o]}"></i>${o}</span>`).join("");
  whenVisible(document.getElementById("c-gantt"), () => new Chart("c-gantt", {
    type: "bar",
    data: { labels: rb.map((r) => r.task), datasets: [{ data: rb.map((r) => [r.start, r.end]), backgroundColor: rb.map((r) => oc[r.owner]), barThickness: 14, borderSkipped: false, borderRadius: 4 }] },
    options: { indexAxis: "y",
      scales: { x: { min: 0, max: 17, ticks: { stepSize: 1, callback: (v) => { const h = (18 + v) % 24; return (h < 10 ? "0" : "") + h + ":00"; } } },
                y: { grid: { display: false }, ticks: { ...lbl, callback(v) { const l = this.getLabelForValue(v); return l.length > 34 ? wrap(l, 34) : l; } } } },
      plugins: { tooltip: { callbacks: { label: (i) => { const r = rb[i.dataIndex]; return ` ${r.owner}: ${r.end - r.start} h (T+${r.start} to T+${r.end})`; } } } } },
  }));
})();
