"""
YouTube content performance analysis: Indonesian TV news channels.

Input : data/raw/youtube_videos_*.csv  (from src/fetch_youtube_data.py, YouTube Data API v3)
Output: outputs/*.csv  and  site JSON (assets/data/youtube-news.json)

Steps
  1. Load, clean, convert to Jakarta time (WIB), define the analysis windows
  2. Features: format (duration), topic (keyword taxonomy), title patterns, people named
  3. Metrics: views, engagement rate, views/day since upload, Video Performance Index (VPI)
  4. Content performance by topic and format
  5. Upload timing (day x hour)
  6. Keywords: which words over-index in top-performing videos
  7. Title patterns: effect on views, controlling for channel, week, topic, format and timing
  8. Competitor comparison
  9. CNN Indonesia 6-month topic trend
 10. Export

Run:  python src/analysis.py
"""
from pathlib import Path
import glob
import json
import re
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "outputs"
OUT.mkdir(exist_ok=True)
SITE_JSON = ROOT.parents[1] / "assets" / "data" / "youtube-news.json"
rng = np.random.default_rng(7)

WINDOW = ("2026-10-01", "2026-12-01")        # common window for cross-channel comparison (WIB, end exclusive)
CH_ORDER = ["CNN Indonesia", "METRO TV", "tvOneNews"]

# ============================================================ 1. load and clean
files = sorted(glob.glob(str(RAW / "youtube_videos_*.csv")))
v = pd.concat([pd.read_csv(f) for f in files], ignore_index=True).drop_duplicates("video_id")
v["channel"] = v.channel_title.str.strip()
v["pub"] = pd.to_datetime(v.published_at, utc=True).dt.tz_convert("Asia/Jakarta")
v["fetched"] = pd.to_datetime(v.fetched_at, utc=True).dt.tz_convert("Asia/Jakarta")
v["age_days"] = (v.fetched - v.pub).dt.total_seconds() / 86400
for c in ["views", "likes", "comments", "duration_sec"]:
    v[c] = pd.to_numeric(v[c], errors="coerce")
v["comments"] = v.comments.fillna(0)                               # comments switched off -> 0
v = v[v.views.notna() & (v.duration_sec > 0) & (v.live_broadcast == "none")]   # drop upcoming/ongoing live
v["date"] = v.pub.dt.tz_localize(None).dt.normalize()
v["week"] = v.pub.dt.tz_localize(None).dt.to_period("W-SUN").dt.start_time
v["hour"] = v.pub.dt.hour
v["weekday"] = v.pub.dt.dayofweek                                   # 0 = Monday
coverage = v.groupby("channel").agg(videos=("video_id", "count"), first=("pub", "min"), last=("pub", "max"))

# ============================================================ 2. features
def fmt(d):
    if d <= 60:
        return "≤1 min"
    if d <= 180:
        return "1–3 min"
    if d <= 600:
        return "3–10 min"
    if d <= 1800:
        return "10–30 min"
    return "30+ min"


FORMATS = ["≤1 min", "1–3 min", "3–10 min", "10–30 min", "30+ min"]
v["format"] = v.duration_sec.map(fmt)
v["is_short_tag"] = v.title.str.contains("#shorts", case=False)

# headline only: drop program suffix after '|' and hashtags
v["headline"] = v.title.str.split("|").str[0].str.replace(r"#\w+", "", regex=True).str.strip()

TOPICS = [  # (topic, keywords) - checked in this priority order on ties
    ("Disaster & environment", r"gempa|banjir|longsor|erupsi|gunung|karhutla|kebakaran hutan|kebakaran lahan|asap|kabut|cuaca|bmkg|tsunami|puting beliung|kekeringan|bencana|siklon|hujan deras|rob\b"),
    ("Accidents & transport", r"kecelakaan|tabrakan|tertabrak|pesawat|kereta|krl|kapal|tenggelam|terbalik|bus\b|truk|tol\b|mudik|lalu lintas|macet|ojol"),
    ("Sports", r"timnas|pssi|sepak ?bola|liga\b|motogp|bulu ?tangkis|badminton|piala|olahraga|persib|persija|kluivert|sea games|atlet|medali"),
    ("International", r"\bas\b|amerika|trump|iran|israel|gaza|palestina|rusia|putin|ukraina|china|tiongkok|houthi|saudi|korea|jepang|eropa|pbb|venezuela|netanyahu|xi jinping|malaysia|thailand|myanmar|filipina|australia|india|pakistan|inggris|prancis|jerman|turki|suriah|yaman|lebanon|hamas|nato"),
    ("Crime & law", r"polisi|polri|polda|polres|kapolri|bareskrim|tersangka|ditangkap|tangkap|pelaku|pembunuhan|dibunuh|bunuh|narkoba|sabu|sidang|jaksa|hakim|vonis|tuntut|kpk|korupsi|koruptor|penipuan|begal|curi|maling|perampok|makar|penyadapan|kriminal|penganiayaan|pencabulan|pemerkosaan|aniaya|ditahan|penjara|lapas|kejagung|kejaksaan|gugatan|praperadilan|ijazah"),
    ("Economy & business", r"ekonomi|harga|rupiah|dolar|bbm|pertalite|pajak|saham|ihsg|inflasi|bisnis|investasi|investor|utang|apbn|gaji|umr|ump|umkm|bank|kredit|ekspor|impor|perdagangan|industri|emas|beras|pangan|subsidi|danantara|bursa"),
    ("Health & education", r"kesehatan|rumah sakit|\brs\b|dokter|virus|penyakit|pasien|sekolah|guru|siswa|murid|mahasiswa|kampus|universitas|pendidikan|\bmbg\b|makan bergizi|keracunan|bpjs|stunting|vaksin|obat"),
    ("Religion", r"ustaz|ustadz|\bkh\b|kemuliaan|haji|umrah|ramadan|natal|masjid|doa|santri|pesantren|ponpes|ulama|kiai|gereja|ibadah"),
    ("Politics & government", r"presiden|prabowo|gibran|wapres|dpr|mpr|dpd|menteri|kementerian|pemerintah|jokowi|partai|pilkada|pemilu|kabinet|istana|cawapres|capres|\bruu\b|undang-undang|gubernur|bupati|wali ?kota|reshuffle|parlemen|demo|unjuk rasa|aksi massa|tni|panglima|purbaya|bahlil|dasco|puan|megawati|anies|ahok|kdm|dedi mulyadi"),
    ("Human interest & viral", r"viral|heboh|warga|bocah|kisah|haru|unik|lucu|nenek|kakek|momen|tak terduga|geger|netizen|curhat"),
]
TOPIC_RX = [(t, re.compile(p, re.I)) for t, p in TOPICS]


def topic_of(h):
    best, score = "Other", 0
    for t, rx in TOPIC_RX:
        n = len(rx.findall(h))
        if n > score:
            best, score = t, n
    return best


v["topic"] = v.headline.map(topic_of)

PEOPLE = {
    "Prabowo": r"prabowo", "Gibran": r"gibran", "Jokowi": r"jokowi", "Trump": r"trump", "Purbaya": r"purbaya",
    "Bahlil": r"bahlil", "Dedi Mulyadi": r"dedi mulyadi|\bkdm\b", "Sri Mulyani": r"sri mulyani", "Kapolri": r"kapolri|listyo",
    "Dasco": r"dasco", "Puan": r"\bpuan\b", "Megawati": r"megawati", "Anies": r"anies", "Roy Suryo": r"roy suryo",
    "Netanyahu": r"netanyahu", "Putin": r"putin", "Xi Jinping": r"xi jinping", "Ahok": r"ahok", "Mahfud": r"mahfud",
    "Hasto": r"hasto", "Tom Lembong": r"lembong", "Riza Chalid": r"riza chalid", "Nadiem": r"nadiem", "Rocky Gerung": r"rocky gerung",
}
for p, rx in PEOPLE.items():
    v["p_" + p] = v.headline.str.contains(rx, case=False, regex=True)
pcols = ["p_" + p for p in PEOPLE]
v["has_person"] = v[pcols].any(axis=1)

CLICK = r"\bheboh|viral|geger|terungkap|detik-detik|mengejutkan|ngeri|murka|panas|sindir|blak-blakan|skakmat|bongkar|terbongkar|ternyata|akhirnya|bikin|terkuak|merinding|menangis|tegas"
v["f_number"] = v.headline.str.contains(r"\d")
v["f_question"] = v.headline.str.contains(r"\?")
v["f_exclaim"] = v.headline.str.contains(r"!")
v["f_quote"] = v.headline.str.contains(r"[\"“”']|:\s")            # quote marks or 'Speaker: "..."' style
v["f_caps"] = v.headline.str.contains(r"\b[A-Z]{4,}\b") & ~v.headline.str.contains(r"\b(?:BREAKING|LIVE|FULL|NEWS|HOT|TOP)\b")
v["f_clickbait"] = v.headline.str.contains(CLICK, case=False, regex=True)
v["f_breaking"] = v.title.str.contains(r"breaking news", case=False)
v["f_live"] = v.title.str.contains(r"\blive\b", case=False) | (v.was_live == 1)
v["f_full"] = v.title.str.contains(r"\[?full\]?", case=False)
v["title_len"] = v.headline.str.len()

# ============================================================ 3. metrics
v["engagement"] = (v.likes + v.comments) / v.views.replace(0, np.nan)
v["views_per_day"] = v.views / v.age_days.clip(lower=1)
# Video Performance Index: views relative to the median video of the same channel in the same week.
# Removes channel size and the age difference between weeks, so channels and weeks are comparable.
v["vpi"] = v.views / v.groupby(["channel", "week"]).views.transform("median").replace(0, np.nan)
v["log_vpi"] = np.log2(v.vpi.clip(lower=1 / 64))

w = v[(v.pub >= pd.Timestamp(WINDOW[0], tz="Asia/Jakarta")) & (v.pub < pd.Timestamp(WINDOW[1], tz="Asia/Jakarta"))].copy()
w["top10"] = w.vpi >= w.groupby("channel").vpi.transform(lambda s: s.quantile(0.9))
w.to_csv(OUT / "videos_window_clean.csv.gz", index=False, compression="gzip",
         columns=["channel", "video_id", "title", "pub", "duration_sec", "format", "topic", "views", "likes", "comments",
                  "engagement", "views_per_day", "vpi", "top10", "hour", "weekday", "has_person"])


def med(s):
    return float(np.nanmedian(s)) if len(s) else None


def bootstrap_ci(x, f=np.median, n=400):
    x = np.asarray(x)
    if len(x) < 20:
        return [None, None]
    b = [f(rng.choice(x, len(x))) for _ in range(n)]
    return [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]


# ============================================================ 4. topic and format performance
def group_perf(df, key):
    g = df.groupby(key)
    t = pd.DataFrame({
        "videos": g.size(), "share": g.size() / len(df), "median_views": g.views.median(),
        "median_vpi": g.vpi.median(), "median_er": g.engagement.median(), "top10_rate": g.top10.mean(),
        "total_views_share": g.views.sum() / df.views.sum()})
    return t


topic_all = group_perf(w, "topic").sort_values("median_vpi", ascending=False)
topic_ch = {ch: group_perf(w[w.channel == ch], "topic") for ch in CH_ORDER}
format_all = group_perf(w, "format").reindex(FORMATS)
format_ch = {ch: group_perf(w[w.channel == ch], "format").reindex(FORMATS) for ch in CH_ORDER}
topic_all.to_csv(OUT / "01_topic_performance.csv")
format_all.to_csv(OUT / "02_format_performance.csv")

# ============================================================ 5. upload timing
w["hour_bin"] = (w.hour // 3) * 3
heat = w.groupby(["weekday", "hour"]).agg(videos=("video_id", "count"), median_vpi=("vpi", "median"))
heat_bin = w.groupby(["weekday", "hour_bin"]).agg(videos=("video_id", "count"), median_vpi=("vpi", "median"))
hour_curve = {ch: w[w.channel == ch].groupby("hour").agg(videos=("video_id", "count"), median_vpi=("vpi", "median"))
              for ch in CH_ORDER}
weekday_perf = w.groupby("weekday").agg(videos=("video_id", "count"), median_vpi=("vpi", "median"), top10=("top10", "mean"))
heat.to_csv(OUT / "03_upload_timing.csv")

# ============================================================ 6. keywords
STOP = set("""di dan ke dari yang ini itu untuk dengan pada akan jadi soal usai saat hingga dalam tak tidak ada baru masih bisa
juga sudah kembali terkait sebut minta buka siap mulai jelang lagi oleh atas bagi para kini ia mereka kita kami apa
the of in to for on news breaking live full metro tvone kabar pagi siang petang malam sore primetime selamat top update
onenews akip akim akis xinwen zona headline hot dialog topic hari indonesia utama berita merah putih prime flash shorts
review fact check newspiration go healthy event kilas wib edisi episode part video tvonenews cnn ri sejumlah rp km dua tiga
lima satu orang tahun ribu ratusan ribuan gelar bahas dorong perkuat besar tengah akibat resmi momen naik tim kerja jalan
api air kota raya nasional dunia negara sebagai lebih usut ungkap respons tanggapi beri jangan harus hadir hadiri tinjau
pastikan cek dapat makin setelah sebelum antara bukan agar karena tegaskan diduga dugaan""".split())
tok = w.headline.str.lower().str.replace(r"[^a-z0-9\s-]", " ", regex=True).str.split()
w["tokens"] = tok.map(lambda ts: sorted({t for t in ts if len(t) > 2 and t not in STOP and not t.isdigit()}))
ex = w[["channel", "vpi", "top10", "views", "engagement", "tokens"]].explode("tokens").dropna(subset=["tokens"])
kw = ex.groupby("tokens").agg(videos=("vpi", "size"), channels=("channel", "nunique"), median_vpi=("vpi", "median"),
                              top10_rate=("top10", "mean"), median_er=("engagement", "median"))
base_top = w.top10.mean()
kw["lift"] = kw.top10_rate / base_top
NAME_PARTS = {"listyo", "sigit", "silva", "roy", "suryo", "sri", "mulyani", "dedi", "mulyadi", "jinping"}   # covered by the people table
kw = kw[(kw.videos >= 60) & (kw.channels >= 2) & ~kw.index.isin(NAME_PARTS)].sort_values("lift", ascending=False)
kw.to_csv(OUT / "04_keyword_lift.csv")

# ============================================================ 7. title patterns: controlled comparison
# log2(views) regressed on title features, with channel x week fixed effects (demeaned) and controls for
# topic, format, upload hour block and weekday. Coefficients -> % difference in views, all else equal.
feat = ["f_number", "f_question", "f_exclaim", "f_quote", "f_caps", "f_clickbait", "has_person", "f_breaking", "f_live"]
X = pd.concat([w[feat].astype(float),
               pd.get_dummies(w.topic, prefix="t", dtype=float).drop(columns="t_Other"),
               pd.get_dummies(w.format, prefix="d", dtype=float).drop(columns="d_1–3 min"),
               pd.get_dummies(w.hour_bin, prefix="h", dtype=float).drop(columns="h_18"),
               pd.get_dummies(w.weekday, prefix="wd", dtype=float).drop(columns="wd_0"),
               (w.title_len / 10).rename("title_len_10")], axis=1)
y = np.log2(w.views.clip(lower=1))
grp = w.channel + "|" + w.week.astype(str)
Xd = X - X.groupby(grp).transform("mean")
yd = y - y.groupby(grp).transform("mean")
beta, *_ = np.linalg.lstsq(Xd.values, yd.values, rcond=None)
resid = yd.values - Xd.values @ beta
# cluster-robust (by channel-week) standard errors
XtX_inv = np.linalg.pinv(Xd.values.T @ Xd.values)
meat = np.zeros_like(XtX_inv)
for _, idx in pd.Series(np.arange(len(w)), index=grp.values).groupby(level=0):
    xi = Xd.values[idx.values]
    ui = resid[idx.values]
    s = xi.T @ ui
    meat += np.outer(s, s)
se = np.sqrt(np.diag(XtX_inv @ meat @ XtX_inv))
coef = pd.DataFrame({"term": X.columns, "beta_log2": beta, "se": se})
coef["pct_effect"] = (2 ** coef.beta_log2 - 1) * 100
coef["ci_low"] = (2 ** (coef.beta_log2 - 1.96 * coef.se) - 1) * 100
coef["ci_high"] = (2 ** (coef.beta_log2 + 1.96 * coef.se) - 1) * 100
coef["significant"] = (coef.beta_log2.abs() > 1.96 * coef.se)
coef.to_csv(OUT / "05_title_pattern_effects.csv", index=False)
r2 = 1 - (resid ** 2).sum() / (yd.values ** 2).sum()

people = []
for p in PEOPLE:
    s = w[w["p_" + p]]
    if len(s) >= 40:
        people.append(dict(person=p, videos=len(s), median_vpi=med(s.vpi), top10_rate=float(s.top10.mean()),
                           median_er=med(s.engagement)))
people = sorted(people, key=lambda r: -r["median_vpi"])

# ============================================================ 8. competitor comparison
days = (pd.Timestamp(WINDOW[1]) - pd.Timestamp(WINDOW[0])).days
ch = pd.read_csv(sorted(glob.glob(str(RAW / "youtube_channels_*.csv")))[0])
for f in sorted(glob.glob(str(RAW / "youtube_channels_*.csv")))[1:]:
    ch = pd.concat([ch, pd.read_csv(f)])
ch["channel"] = ch.channel_title.str.strip()
comp = []
for c in CH_ORDER:
    s = w[w.channel == c]
    sub = float(ch.loc[ch.channel == c, "subscribers"].iloc[0])
    top_topic = s.topic.value_counts(normalize=True)
    comp.append(dict(
        channel=c, subscribers=sub, videos=len(s), uploads_per_day=len(s) / days, total_views=float(s.views.sum()),
        views_per_day_all=float(s.views.sum()) / days, median_views=med(s.views), mean_views=float(s.views.mean()),
        median_er=med(s.engagement), median_duration_min=med(s.duration_sec) / 60,
        share_short=float((s.duration_sec <= 60).mean()), share_long=float((s.duration_sec > 1800).mean()),
        share_shorts_tag=float(s.is_short_tag.mean()), views_per_1k_subs=float(s.views.sum()) / sub * 1000 / days,
        top1pct_view_share=float(s.views.nlargest(max(1, len(s) // 100)).sum() / s.views.sum()),
        main_topic=top_topic.index[0], main_topic_share=float(top_topic.iloc[0])))
comp = pd.DataFrame(comp)
comp.to_csv(OUT / "06_competitor_comparison.csv", index=False)

# views concentration: share of views from top 10% of videos
conc = {c: float(w[w.channel == c].views.sort_values(ascending=False).head(int(len(w[w.channel == c]) * 0.1)).sum()
                 / w[w.channel == c].views.sum()) for c in CH_ORDER}

# views accumulation by video age (cross-sectional approximation of growth)
age_bins = [7, 10, 14, 21, 28, 35, 42, 49, 56, 63, 70]
w["age_bin"] = pd.cut(w.age_days, age_bins)
age_curve = {c: [med(w[(w.channel == c) & (w.age_bin == b)].views) for b in w.age_bin.cat.categories] for c in CH_ORDER}

# ============================================================ 9. CNN Indonesia 6-month trend
cnn = v[(v.channel == "CNN Indonesia") & (v.pub < pd.Timestamp(WINDOW[1], tz="Asia/Jakarta"))].copy()
cnn["month"] = cnn.pub.dt.tz_localize(None).dt.to_period("M").astype(str)
cnn_mix = (cnn.groupby(["month", "topic"]).size() / cnn.groupby("month").size()).unstack(fill_value=0)
cnn_views = (cnn.groupby(["month", "topic"]).views.sum() / cnn.groupby("month").views.sum()).unstack(fill_value=0)
cnn_monthly = cnn.groupby("month").agg(videos=("video_id", "count"), median_views=("views", "median"),
                                       median_er=("engagement", "median"))
# top rising keywords: monthly top headline keywords by views
ctok = cnn.headline.str.lower().str.replace(r"[^a-z0-9\s-]", " ", regex=True).str.split()
cnn["tokens"] = ctok.map(lambda ts: sorted({t for t in ts if len(t) > 3 and t not in STOP and not t.isdigit()}))
cex = cnn[["month", "views", "tokens"]].explode("tokens").dropna()
month_kw = {}
for m, g in cex.groupby("month"):
    agg = g.groupby("tokens").agg(n=("views", "size"), views=("views", "sum"))
    agg = agg[agg.n >= 8].sort_values("views", ascending=False).head(6)
    month_kw[m] = [dict(word=k, videos=int(r.n), views=float(r.views)) for k, r in agg.iterrows()]

# ============================================================ 10. export
def recs(df, cols):
    return [{k: (None if (isinstance(x, float) and np.isnan(x)) else x) for k, x in zip(cols, row)} for row in df[cols].itertuples(index=False)]


top_videos = {}
for c in CH_ORDER:
    s = w[w.channel == c].sort_values("views", ascending=False).head(8)
    top_videos[c] = [dict(title=r.title, id=r.video_id, views=int(r.views), er=float(r.engagement), topic=r.topic,
                          format=r.format, date=r.pub.strftime("%d %b")) for r in s.itertuples()]

feat_labels = {"f_number": "Number in headline", "f_question": "Question", "f_exclaim": "Exclamation mark",
               "f_quote": "Quote / speaker colon", "f_caps": "ALL-CAPS word", "f_clickbait": "Emotional / curiosity word",
               "has_person": "Named public figure", "f_breaking": "“Breaking News” label", "f_live": "LIVE / live stream",
               "title_len_10": "+10 characters in headline"}
pattern = []
for term, label in feat_labels.items():
    r = coef[coef.term == term].iloc[0]
    flag = w[term].astype(bool) if term in w and term != "title_len_10" else None
    pattern.append(dict(term=term, label=label, pct=float(r.pct_effect), lo=float(r.ci_low), hi=float(r.ci_high),
                        sig=bool(r.significant), share=float(flag.mean()) if flag is not None else None))
topic_effects = [dict(topic=t.replace("t_", ""), pct=float(r.pct_effect), lo=float(r.ci_low), hi=float(r.ci_high))
                 for t, r in coef.set_index("term").iterrows() if t.startswith("t_")]
format_effects = [dict(format=t.replace("d_", ""), pct=float(r.pct_effect)) for t, r in coef.set_index("term").iterrows() if t.startswith("d_")]

data = dict(
    meta=dict(fetched=str(v.fetched.max())[:16], window=WINDOW, window_days=days, videos_total=int(len(v)),
              videos_window=int(len(w)), r2_within=float(r2),
              coverage={c: dict(videos=int(r.videos), first=str(r.first)[:10], last=str(r.last)[:10]) for c, r in coverage.iterrows()}),
    channels=recs(comp, list(comp.columns)), concentration=conc,
    topics=[dict(topic=t, **{k: float(x) for k, x in r.items()}) for t, r in topic_all.iterrows()],
    topics_by_channel={c: {t: dict(share=float(r.share), median_vpi=float(r.median_vpi), median_views=float(r.median_views),
                                   videos=int(r.videos), median_er=float(r.median_er))
                           for t, r in d.iterrows()} for c, d in topic_ch.items()},
    formats=[dict(format=f, **{k: (None if pd.isna(x) else float(x)) for k, x in r.items()}) for f, r in format_all.iterrows()],
    formats_by_channel={c: {f: dict(share=float(r.share) if pd.notna(r.share) else 0, median_vpi=None if pd.isna(r.median_vpi) else float(r.median_vpi),
                                    median_er=None if pd.isna(r.median_er) else float(r.median_er), videos=0 if pd.isna(r.videos) else int(r.videos))
                            for f, r in d.iterrows()} for c, d in format_ch.items()},
    heat=[dict(wd=int(a), h=int(b), n=int(r.videos), vpi=float(r.median_vpi)) for (a, b), r in heat.iterrows()],
    heat_bin=[dict(wd=int(a), h=int(b), n=int(r.videos), vpi=float(r.median_vpi)) for (a, b), r in heat_bin.iterrows()],
    hour_curve={c: [dict(h=int(h), n=int(r.videos), vpi=float(r.median_vpi)) for h, r in d.iterrows()] for c, d in hour_curve.items()},
    weekday=[dict(wd=int(k), n=int(r.videos), vpi=float(r.median_vpi), top10=float(r.top10)) for k, r in weekday_perf.iterrows()],
    keywords_top=[dict(word=k, videos=int(r.videos), lift=float(r.lift), vpi=float(r.median_vpi)) for k, r in kw.head(20).iterrows()],
    keywords_bottom=[dict(word=k, videos=int(r.videos), lift=float(r.lift), vpi=float(r.median_vpi)) for k, r in kw.tail(12).iloc[::-1].iterrows()],
    patterns=pattern, topic_effects=topic_effects, format_effects=format_effects, people=people,
    age_curve=dict(bins=[f"{a}–{b}" for a, b in zip(age_bins[:-1], age_bins[1:])], **age_curve),
    cnn_trend=dict(months=list(cnn_mix.index), mix={t: [float(x) for x in cnn_mix[t]] for t in cnn_mix.columns},
                   views={t: [float(x) for x in cnn_views[t]] for t in cnn_views.columns},
                   monthly=recs(cnn_monthly.reset_index(), ["month", "videos", "median_views", "median_er"]), keywords=month_kw),
    top_videos=top_videos, base_top10=float(base_top),
)
SITE_JSON.write_text(json.dumps(data, default=str))

pd.set_option("display.width", 220)
print(coverage)
print(comp.round(3).to_string(index=False))
print(topic_all.round(3).to_string())
print(format_all.round(3).to_string())
print(coef.round(3).to_string(index=False))
print("R2 within:", round(r2, 3))
print(weekday_perf.round(3))
print(kw.head(25).round(3).to_string())
print(kw.tail(12).round(3).to_string())
print(pd.DataFrame(people).round(3).to_string())
print("concentration", conc)
print("topic Other share", (w.topic == "Other").mean())
