# YouTube Content Performance Analysis: Indonesian TV News Channels

What drives performance for news videos on YouTube? This project analyses public data for **52,253 videos** from three national TV news channels: CNN Indonesia, Metro TV and tvOneNews. It looks at:

- topics
- format and duration
- upload timing
- keywords
- headline patterns
- competitor strategies

The findings end in recommendations for an editorial team.

**Case study:** https://devinlee14.github.io/projects/youtube-news-analytics/

## Data

- **Source:** YouTube Data API v3, public data only, collected on 8 December 2026.
- **Fields:** title, upload time, duration, views, likes, comments, tags, live-stream flag, plus subscriber counts per channel.
- **Coverage:** the API returns at most the 20,000 most recent uploads per channel.

  | Channel | Coverage |
  |---|---|
  | CNN Indonesia | 6 months, from 11 Jun 2026 |
  | tvOneNews | from 31 Jul 2026 |
  | Metro TV | from 29 Sep 2026 |

- **Analysis window:** cross-channel comparisons use the same window, 1 Oct–30 Nov 2026 (30,880 videos). CNN Indonesia's six months are used for the trend analysis.
- **Raw data:** not redistributed, in line with the YouTube API terms. Run the collection script with your own API key to reproduce it.

## Method

- **Video Performance Index (VPI):** a video's views divided by the median views of the same channel in the same week. It makes channels of different size, and videos of different age, comparable.
- **Engagement rate:** (likes + comments) / views.
- **Views per day:** views per day since upload.
- **Topics:** a keyword taxonomy in Indonesian, applied to headlines (10 topics + Other).
- **Keyword lift:** share of top-10% videos containing a word, divided by the overall top-10% rate.
- **Headline patterns:** an OLS regression of log2(views) on headline features. It includes:
  - channel × week fixed effects
  - controls for topic, duration, upload hour block and weekday
  - cluster-robust standard errors

## Key findings (Oct–Nov 2026)

- **Views are concentrated:** the top 10% of videos earn about two-thirds of each channel's views.
- **Duration:** 1–3 minute clips are 44% of uploads and the weakest format (median VPI 0.80). Compared with them, all else equal:
  - 10–30 minute videos earn 2.3× the views
  - videos under 1 minute earn 1.4× the views
- **Topics:**
  - Crime & law (VPI 1.55) and politics (1.43) over-perform.
  - Disaster and economy stories under-perform (about 0.70) while making up 19% of uploads.
- **Headline patterns:**

  | Pattern | Effect on views |
  |---|---|
  | Named public figure | +74% |
  | Exclamation mark | +43% |
  | Question | +33% |
  | Emotional / curiosity word | +32% |
  | "Breaking News" label | +18% |
  | ALL-CAPS word | −11% |

- **Upload timing:**
  - Compared with 18:00–21:00 WIB, daytime uploads (06:00–18:00) earn 22–26% fewer views.
  - Weekend uploads earn 11–18% more than Monday uploads.
- **Channels:**
  - **tvOneNews:** reach leader, with 4.6M views per day and longer videos.
  - **Metro TV:** volume strategy, with 288 uploads per day and the lowest median views.
  - **CNN Indonesia:** most selective, and the lowest daily views per subscriber.

## Limitations

- **No private metrics:** watch time, retention, click-through rate, traffic sources and demographics are only available to channel owners.
- **Single snapshot:** views per day is an average, not a growth curve. A second collection is needed to measure real growth.
- **Topic accuracy:** topics are rule-based, and 21% of videos remain "Other".
- **No causal claims:** the results are associations. They should be confirmed with A/B tests of titles and thumbnails.

## Structure

```
src/fetch_youtube_data.py   collect data from the YouTube Data API (standard library only)
src/analysis.py             cleaning, features, metrics, analyses, export
outputs/                    aggregated results (topic, format, timing, keywords, title effects, channels)
```

## Run

```bash
pip install pandas numpy
python src/fetch_youtube_data.py      # asks for your API key; saves CSVs
# move the CSVs to data/raw/
python src/analysis.py
```
