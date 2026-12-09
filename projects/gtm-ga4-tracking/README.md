# Event tracking with Google Tag Manager & GA4

Live case study: https://devinlee14.github.io/projects/gtm-ga4-tracking/

Event tracking for this portfolio site: a tracking plan, dataLayer events pushed by the site, a Google Tag Manager container that sends them to Google Analytics 4, and a documented test process.

## What is tracked

| Event | Fires when a visitor | Parameters |
|---|---|---|
| `select_project` | opens a case study from a project card, title or "next project" link | `project_id`, `link_location`, `page_project` |
| `view_code` | opens a project's code folder on GitHub | `project_id`, `link_location`, `page_project` |
| `social_click` | clicks LinkedIn, the GitHub profile or the email link | `link_type`, `link_url` (never for email), `link_location`, `page_project` |
| `language_change` | switches between English and Bahasa Indonesia | `language`, `page_project` |
| `scroll_depth` | scrolls past 25%, 50% or 75% of a page (GTM Scroll Depth trigger) | `percent_scrolled` |

GA4 enhanced measurement adds `page_view`, `scroll` (90%), outbound `click` and others automatically.

## Files

| File | What it is |
|---|---|
| [`assets/js/tracking.js`](../../assets/js/tracking.js) | Pushes the four click events into the dataLayer |
| [`gtm/gtm_container_portfolio.json`](gtm/gtm_container_portfolio.json) | The GTM configuration (3 tags, 2 triggers, 6 Data Layer Variables), importable with *Admin → Import Container* |
| [`img/`](img) | Test evidence: Tag Assistant, a GA4 hit, DebugView and the published GTM version |

## GTM set-up (container GTM-WL9J43KT, version 2)

- **GA4 - Google tag**: Google tag `G-10JWDPE8YG`, trigger *Initialization - All Pages*
- **GA4 - portfolio clicks**: GA4 Event, event name `{{Event}}`, six parameters from Data Layer Variables, trigger *CE - portfolio clicks* (Custom Event, regex `^(select_project|view_code|social_click|language_change)$`)
- **GA4 - scroll depth**: GA4 Event `scroll_depth`, `percent_scrolled = {{Scroll Depth Threshold}}`, trigger *Scroll - 25/50/75*

The six parameters are registered in GA4 as event-scoped custom dimensions.

## How to test

1. In GTM, click **Preview**, enter the site URL and connect Tag Assistant.
2. In the debug window: scroll a page to the bottom, switch the language, open a project, click a code link and a profile link.
3. In Tag Assistant, select each message and check *Tags Fired* / *Not Fired*, then open the GA4 hit under the `G-` tag to check the parameters.
4. In GA4, open **Admin → DebugView** and confirm the events arrive with their parameters.
5. Publish, click **Finish** in Tag Assistant (a browser left in debug mode holds back live hits), then check **Reports → Realtime**.

## Results (8 Dec 2026)

10 of 10 test cases passed: every tag fired only on its own trigger, all hits reached GA4 DebugView with the expected parameters (49 events in the test session), and the live site sent hits after publishing.
