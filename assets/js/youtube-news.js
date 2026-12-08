/* YouTube news channels case study: charts and tables */
(async () => {
  const { c, fmt, compact, load, whenVisible } = Viz;
  const d = await load("../../assets/data/youtube-news.json");
  const CH = ["CNN Indonesia", "METRO TV", "tvOneNews"];
  const NAME = { "CNN Indonesia": "CNN Indonesia", "METRO TV": "Metro TV", "tvOneNews": "tvOneNews" };
  const COL = { "CNN Indonesia": c.rose, "METRO TV": c.blue, "tvOneNews": c.amber };
  const esc = (s) => String(s).replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
  const pct = (x, k = 1) => (100 * x).toFixed(k) + "%";
  const set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
  const lbl = { color: "#b0c0cb" };
  const byCh = Object.fromEntries(d.channels.map((r) => [r.channel, r]));

  set("k-videos", fmt(d.meta.videos_total));
  set("k-conc", Math.round(100 * CH.reduce((a, k) => a + d.concentration[k], 0) / 3));
  set("k-person", Math.round(d.patterns.find((p) => p.term === "has_person").pct));
  set("k-long", (1 + d.format_effects.find((f) => f.format === "10–30 min").pct / 100).toFixed(1));

  /* ---------------------------------------------------------------- coverage + benchmark */
  document.querySelector("#t-cov tbody").innerHTML = CH.map((k) => {
    const cv = d.meta.coverage[k], b = byCh[k];
    return `<tr><td>${NAME[k]}</td><td class="r">${compact(b.subscribers)}</td><td class="r">${fmt(cv.videos)}</td><td>${new Date(cv.first).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })}</td><td class="r">${fmt(b.videos)}</td></tr>`;
  }).join("");
  const rows = [
    ["Uploads per day", (r) => r.uploads_per_day.toFixed(0)],
    ["Views per day (all videos)", (r) => compact(r.views_per_day_all)],
    ["Median views per video", (r) => fmt(Math.round(r.median_views))],
    ["Daily views per 1,000 subscribers", (r) => r.views_per_1k_subs.toFixed(0)],
    ["Median engagement rate", (r) => pct(r.median_er, 2)],
    ["Median duration", (r) => r.median_duration_min.toFixed(1) + " min"],
    ["Videos under 1 minute", (r) => pct(r.share_short, 0)],
    ["Videos over 30 minutes", (r) => pct(r.share_long, 0)],
    ["Views from top 10% of videos", (r) => pct(d.concentration[r.channel], 0)],
    ["Largest topic", (r) => (r.main_topic === "Other" ? "Mixed (no dominant topic)" : `${r.main_topic} (${pct(r.main_topic_share, 0)})`)],
  ];
  document.querySelector("#t-bench tbody").innerHTML = rows.map(([l, f]) => `<tr><td>${l}</td>${CH.map((k) => `<td class="r">${f(byCh[k])}</td>`).join("")}</tr>`).join("");

  whenVisible(document.getElementById("c-strategy"), () => new Chart("c-strategy", {
    type: "bubble",
    data: { datasets: CH.map((k) => { const r = byCh[k]; return { label: NAME[k], data: [{ x: r.uploads_per_day, y: r.median_views, r: 8 + Math.sqrt(r.total_views / 1e6) * 1.6, tv: r.total_views }], backgroundColor: COL[k] + "cc", borderColor: COL[k] }; }) },
    options: {
      scales: { x: { min: 0, max: 330, title: { display: true, text: "Uploads per day" } }, y: { min: 0, max: 10000, title: { display: true, text: "Median views per video" }, ticks: { callback: (v) => compact(v) } } },
      plugins: { legend: { display: true, position: "bottom", labels: { ...lbl, usePointStyle: true, boxWidth: 9, padding: 14 } },
        tooltip: { callbacks: { label: (i) => ` ${i.dataset.label}: ${i.raw.x.toFixed(0)} uploads/day, median ${fmt(i.raw.y)} views, ${compact(i.raw.tv)} views in Oct–Nov` } } },
    },
  }));

  /* ---------------------------------------------------------------- topics */
  let topicChart, topicSel = "All";
  const topicData = (sel) => {
    if (sel === "All") return d.topics.map((t) => ({ topic: t.topic, vpi: t.median_vpi, share: t.share, vshare: t.total_views_share, n: t.videos }));
    const m = d.topics_by_channel[sel];
    return Object.entries(m).map(([t, r]) => ({ topic: t, vpi: r.median_vpi, share: r.share, n: r.videos })).filter((r) => r.n >= 30);
  };
  const tbox = document.getElementById("topic-ch");
  tbox.innerHTML = ["All", ...CH].map((k) => `<button class="chip${k === "All" ? " on" : ""}" data-k="${k}" type="button">${k === "All" ? "All channels" : NAME[k]}</button>`).join("");
  const drawTopic = () => {
    const rows = topicData(topicSel).sort((a, b) => b.vpi - a.vpi);
    const ds = { data: rows.map((r) => r.vpi), backgroundColor: rows.map((r) => (r.topic === "Other" ? "#56697a" : r.vpi >= 1 ? c.teal : c.amber)), barThickness: 14 };
    if (topicChart) { topicChart.data.labels = rows.map((r) => r.topic); topicChart.data.datasets[0] = ds; topicChart.$rows = rows; topicChart.update(); return; }
    topicChart = new Chart("c-topic", {
      type: "bar", data: { labels: rows.map((r) => r.topic), datasets: [ds] },
      options: { indexAxis: "y", scales: { x: { min: 0, title: { display: true, text: "Median VPI (1.0 = typical)" } }, y: { grid: { display: false }, ticks: lbl } },
        plugins: { tooltip: { callbacks: { label: (i) => ` median VPI ${i.raw.toFixed(2)}`, afterLabel: (i) => { const r = topicChart.$rows[i.dataIndex]; return [` ${fmt(r.n)} videos · ${pct(r.share)} of uploads`, ...(r.vshare !== undefined ? [` ${pct(r.vshare)} of views`] : [])]; } } } } },
    });
    topicChart.$rows = rows;
  };
  tbox.addEventListener("click", (e) => { const b = e.target.closest(".chip"); if (!b) return; topicSel = b.dataset.k; tbox.querySelectorAll(".chip").forEach((x) => x.classList.toggle("on", x === b)); drawTopic(); });
  whenVisible(document.getElementById("c-topic"), drawTopic);

  /* ---------------------------------------------------------------- formats */
  const F = d.formats;
  whenVisible(document.getElementById("c-format"), () => new Chart("c-format", {
    data: { labels: F.map((r) => r.format), datasets: [
      { type: "line", label: "Share of uploads", data: F.map((r) => 100 * r.share), borderColor: "#e8eef2", pointBackgroundColor: "#e8eef2", yAxisID: "y2", tension: 0 },
      { type: "bar", label: "Median VPI", data: F.map((r) => r.median_vpi), backgroundColor: F.map((r) => (r.median_vpi >= 1 ? c.teal : c.amber)), maxBarThickness: 46, yAxisID: "y" }] },
    options: { interaction: { mode: "index", intersect: false },
      scales: { x: { grid: { display: false } }, y: { min: 0, title: { display: true, text: "Median VPI" } }, y2: { position: "right", min: 0, grid: { display: false }, ticks: { callback: (v) => v + "%" } } },
      plugins: { legend: { display: true, position: "bottom", labels: { ...lbl, usePointStyle: true, boxWidth: 9, padding: 14 } },
        tooltip: { callbacks: { label: (i) => (i.dataset.yAxisID === "y2" ? ` ${i.raw.toFixed(1)}% of uploads` : ` median VPI ${i.raw.toFixed(2)}`), afterBody: (i) => { const r = F[i[0].dataIndex]; return [` median engagement ${pct(r.median_er, 2)}`, ` ${pct(r.top10_rate, 0)} in top 10%`]; } } } } },
  }));
  const FM = d.formats.map((r) => r.format);
  const fcol = ["#a8c4d6", c.amber, c.blue, c.teal, "#4fd1bc"];
  whenVisible(document.getElementById("c-formatmix"), () => new Chart("c-formatmix", {
    type: "bar",
    data: { labels: CH.map((k) => NAME[k]), datasets: FM.map((f, j) => ({ label: f, data: CH.map((k) => 100 * d.formats_by_channel[k][f].share), backgroundColor: fcol[j], barThickness: 16 })) },
    options: { indexAxis: "y", interaction: { mode: "index", intersect: false },
      scales: { x: { stacked: true, max: 100, ticks: { callback: (v) => v + "%" } }, y: { stacked: true, grid: { display: false }, ticks: lbl } },
      plugins: { legend: { display: true, position: "bottom", labels: { ...lbl, boxWidth: 10, boxHeight: 10, padding: 10 } }, tooltip: { callbacks: { label: (i) => ` ${i.dataset.label}: ${i.raw.toFixed(1)}%` } } } },
  }));

  /* ---------------------------------------------------------------- heatmap */
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], blocks = [0, 3, 6, 9, 12, 15, 18, 21];
  const hm = {}; d.heat_bin.forEach((r) => (hm[r.wd + "-" + r.h] = r));
  const col = (v) => { const t = Math.max(-1, Math.min(1, Math.log2(v) / 0.8)); return t >= 0 ? `rgba(20,160,141,${0.15 + 0.75 * t})` : `rgba(196,130,20,${0.15 + 0.7 * -t})`; };
  let html = `<div class="hm-row hm-head"><span></span>${blocks.map((b) => `<span>${String(b).padStart(2, "0")}–${String(b + 3).padStart(2, "0")}</span>`).join("")}</div>`;
  days.forEach((dn, wd) => {
    html += `<div class="hm-row"><span class="hm-day">${dn}</span>${blocks.map((b) => { const r = hm[wd + "-" + b]; return r ? `<span class="hm-cell" style="background:${col(r.vpi)}" title="${dn} ${String(b).padStart(2, "0")}:00–${String(b + 3).padStart(2, "0")}:00 · median VPI ${r.vpi.toFixed(2)} · ${fmt(r.n)} uploads">${r.vpi.toFixed(2)}</span>` : "<span></span>"; }).join("")}</div>`;
  });
  document.getElementById("heat").innerHTML = html;

  /* ---------------------------------------------------------------- headline patterns */
  const P = [...d.patterns].sort((a, b) => b.pct - a.pct);
  whenVisible(document.getElementById("c-pattern"), () => new Chart("c-pattern", {
    data: { labels: P.map((p) => p.label), datasets: [
      { type: "bar", data: P.map((p) => p.pct), backgroundColor: P.map((p) => (!p.sig ? "#56697a" : p.pct > 0 ? c.teal : c.amber)), barThickness: 13, order: 1 },
      { type: "bar", data: P.map((p) => [p.lo, p.hi]), backgroundColor: "rgba(232,238,242,0.55)", barThickness: 2, grouped: false, order: 0 }] },
    options: { indexAxis: "y",
      scales: { x: { ticks: { callback: (v) => (v > 0 ? "+" : "") + v + "%" }, grid: { color: (x) => (x.tick && x.tick.value === 0 ? "rgba(232,238,242,0.45)" : c.grid) } }, y: { grid: { display: false }, ticks: lbl } },
      plugins: { tooltip: { filter: (i) => i.datasetIndex === 0, callbacks: { label: (i) => { const p = P[i.dataIndex]; return ` ${p.pct > 0 ? "+" : ""}${p.pct.toFixed(0)}% views (95% CI ${p.lo.toFixed(0)}% to ${p.hi.toFixed(0)}%)`; },
        afterLabel: (i) => { const p = P[i.dataIndex]; return [p.share !== null ? ` used in ${pct(p.share, 0)} of headlines` : "", p.sig ? "" : " not statistically significant"].filter(Boolean); } } } } },
  }));

  /* ---------------------------------------------------------------- keywords + people */
  const kwList = (id, rows, good) => {
    const max = Math.max(...rows.map((r) => r.lift), 1);
    const ul = document.getElementById(id);
    ul.innerHTML = rows.map((r) => `<li title="${fmt(r.videos)} videos · median VPI ${r.vpi.toFixed(2)}"><span>${esc(r.word)}</span><span class="track"><span class="fill" data-w="${good ? (100 * r.lift) / max : Math.max(3, 100 * r.vpi)}" style="background:${good ? c.teal : c.amber}"></span></span><span class="val">${good ? r.lift.toFixed(1) + "×" : "VPI " + r.vpi.toFixed(2)}</span></li>`).join("");
    whenVisible(ul, () => ul.querySelectorAll(".fill").forEach((f) => (f.style.width = f.dataset.w + "%")));
  };
  kwList("kw-top", d.keywords_top.slice(0, 14), true);
  kwList("kw-bottom", d.keywords_bottom.slice(0, 8), false);
  document.querySelector("#t-people tbody").innerHTML = d.people.filter((p) => p.videos >= 60).slice(0, 8).map((p) =>
    `<tr><td>${esc(p.person)}</td><td class="r">${fmt(p.videos)}</td><td class="r">${p.median_vpi.toFixed(2)}</td><td class="r">${pct(p.top10_rate, 0)}</td></tr>`).join("");

  /* ---------------------------------------------------------------- CNN trend */
  const T = d.cnn_trend, mlab = T.months.map((m) => new Date(m + "-01").toLocaleDateString("en-GB", { month: "short" }));
  const topicsShown = ["Politics & government", "Crime & law", "Economy & business", "Disaster & environment", "International", "Accidents & transport", "Sports", "Health & education"];
  const tcol = [c.teal, c.rose, c.blue, c.amber, "#a8c4d6", "#4fd1bc", "#e8eef2", "#7f93a1"];
  whenVisible(document.getElementById("c-trend"), () => new Chart("c-trend", {
    type: "line",
    data: { labels: mlab, datasets: topicsShown.map((t, j) => ({ label: t, data: T.mix[t].map((x) => 100 * x), borderColor: tcol[j], backgroundColor: tcol[j], tension: 0.3, pointRadius: 3, borderWidth: t === "Disaster & environment" || t === "Politics & government" ? 3 : 1.5 })) },
    options: { interaction: { mode: "index", intersect: false },
      scales: { x: { grid: { display: false } }, y: { min: 0, ticks: { callback: (v) => v + "%" } } },
      plugins: { legend: { display: true, position: "bottom", labels: { ...lbl, usePointStyle: true, boxWidth: 8, padding: 10 } }, tooltip: { callbacks: { label: (i) => ` ${i.dataset.label}: ${i.raw.toFixed(1)}%` } } } },
  }));
  document.querySelector("#t-monthkw tbody").innerHTML = T.months.map((m, j) => `<tr><td>${mlab[j]}</td><td>${T.keywords[m].map((k) => esc(k.word)).join(", ")}</td></tr>`).join("");

  /* ---------------------------------------------------------------- top videos */
  const topBox = document.getElementById("top-ch");
  topBox.innerHTML = CH.map((k, j) => `<button class="chip${j ? "" : " on"}" data-k="${k}" type="button">${NAME[k]}</button>`).join("");
  const showTop = (k) => {
    document.querySelector("#t-top tbody").innerHTML = d.top_videos[k].map((r) =>
      `<tr><td><a href="https://www.youtube.com/watch?v=${encodeURIComponent(r.id)}" rel="noopener" target="_blank">${esc(r.title)}</a><small class="muted">${r.date}</small></td><td>${esc(r.topic)}</td><td>${esc(r.format)}</td><td class="r">${fmt(r.views)}</td><td class="r">${pct(r.er, 2)}</td></tr>`).join("");
    topBox.querySelectorAll(".chip").forEach((b) => b.classList.toggle("on", b.dataset.k === k));
  };
  topBox.addEventListener("click", (e) => { const b = e.target.closest(".chip"); if (b) showTop(b.dataset.k); });
  showTop(CH[0]);
})();
