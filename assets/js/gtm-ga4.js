/* GTM / GA4 case study: events received in GA4 DebugView during the test session (8 Dec 2026) */
(() => {
  const { c, whenVisible } = Viz;
  const ev = [
    ["scroll_depth", 12, true], ["click", 7, false], ["page_view", 7, false], ["language_change", 5, true],
    ["social_click", 5, true], ["scroll", 4, false], ["user_engagement", 4, false], ["select_project", 2, true],
    ["first_visit", 1, false], ["session_start", 1, false],
  ];
  const el = document.getElementById("c-debug");
  whenVisible(el, () => new Chart(el, {
    type: "bar",
    data: { labels: ev.map((e) => e[0]), datasets: [{ data: ev.map((e) => e[1]), backgroundColor: ev.map((e) => (e[2] ? c.teal : "#56697a")), barThickness: 14 }] },
    options: {
      indexAxis: "y",
      scales: { x: { min: 0, grid: { color: c.grid }, ticks: { precision: 0 } }, y: { grid: { display: false }, ticks: { color: "#b0c0cb", font: { family: "ui-monospace, monospace", size: 11 } } } },
      plugins: { tooltip: { callbacks: { label: (i) => ` ${i.raw} events`, afterLabel: (i) => (ev[i.dataIndex][2] ? " sent by my GTM tags" : " sent automatically by GA4") } } },
    },
  }));
})();
