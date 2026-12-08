/* Event tracking for Google Tag Manager.
   The site pushes clean, named events into the dataLayer; GTM decides what to send to GA4.
   Events: select_project, view_code, social_click, language_change.
   Scroll depth is handled by GTM's built-in Scroll Depth trigger (no code needed). */
(function () {
  "use strict";
  window.dataLayer = window.dataLayer || [];
  const push = (obj) => window.dataLayer.push(obj);

  const REPO = "github.com/devinlee14/devinlee14.github.io";
  const slugFrom = (url) => {
    const m = url.match(/\/projects\/([a-z0-9-]+)/);
    return m ? m[1] : undefined;
  };
  const here = slugFrom(location.pathname) || "home";

  // Where on the page was the link? Useful to compare the hero buttons with the cards.
  function locationOf(a) {
    if (a.closest(".next-case")) return "next_case";
    if (a.closest("header, .nav")) return "nav";
    if (a.closest("footer")) return "footer";
    if (a.closest(".hero")) return "hero";
    const sec = a.closest("section[id]");
    return sec ? sec.id : "body";
  }

  document.addEventListener("click", (e) => {
    const a = e.target.closest("a[href]");
    if (!a) return;
    const url = a.href;
    const base = { page_project: here, link_location: locationOf(a) };

    if (url.startsWith("mailto:")) {
      push({ event: "social_click", link_type: "email", ...base });          // the address itself is never sent
    } else if (url.includes(REPO + "/tree/main/projects/")) {
      push({ event: "view_code", project_id: slugFrom(url), ...base });
    } else if (url.includes("linkedin.com")) {
      push({ event: "social_click", link_type: "linkedin", link_url: url, ...base });
    } else if (url.includes("github.com")) {
      push({ event: "social_click", link_type: "github", link_url: url, ...base });
    } else if (a.host === location.host && slugFrom(a.pathname) && slugFrom(a.pathname) !== here) {
      push({ event: "select_project", project_id: slugFrom(a.pathname), ...base });
    }
  }, true);

  // main.js switches the language first; read the new value afterwards.
  document.querySelectorAll(".lang-toggle").forEach((b) => b.addEventListener("click", () => {
    push({ event: "language_change", language: window.currentLang ? window.currentLang() : document.documentElement.lang, page_project: here });
  }));
})();
