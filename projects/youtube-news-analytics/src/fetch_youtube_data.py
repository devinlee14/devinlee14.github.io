"""
Fetch public video data from Indonesian TV news channels with the YouTube Data API v3.

Uses only the Python standard library (no pip install needed).

How to run:
  1. Get a free API key: Google Cloud Console -> create a project -> enable "YouTube Data API v3"
     -> Credentials -> Create credentials -> API key.
  2. In a terminal (Command Prompt / PowerShell), from this folder:
        python fetch_youtube_data.py
     The script asks for your API key (it is not saved anywhere).
  3. Output (same folder):
        youtube_videos_<date>.csv     one row per video
        youtube_channels_<date>.csv   one row per channel

Quota: about 1 unit per 50 videos. Six months of three busy news channels is roughly
1,000-2,000 units, well inside the free 10,000 units per day.
"""
import csv
import getpass
import glob
import re
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

# ---------------------------------------------------------------- settings
CHANNEL_HANDLES = ["@cnnidofficial", "@metrotvnews", "@tvOneNews"]   # edit if a handle is wrong
MONTHS_BACK = 6
API = "https://www.googleapis.com/youtube/v3/"


def get(endpoint, key, **params):
    params["key"] = key
    url = API + endpoint + "?" + urllib.parse.urlencode(params)
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "ignore")
            if e.code in (403, 400):
                sys.exit(f"\nAPI error {e.code}: {body[:400]}\nCheck that the key is correct and YouTube Data API v3 is enabled.")
            time.sleep(2 ** attempt)
        except Exception:
            time.sleep(2 ** attempt)
    sys.exit("Network error: could not reach the YouTube API after several tries.")


def iso_duration_to_seconds(d):
    # e.g. PT1H2M10S, P0D
    if not d or not d.startswith("P"):
        return ""
    total, num = 0, ""
    for ch in d.replace("P", "").replace("T", ""):
        if ch.isdigit():
            num += ch
        else:
            total += int(num or 0) * {"D": 86400, "H": 3600, "M": 60, "S": 1}.get(ch, 0)
            num = ""
    return total


def key_from_file():
    """Read the key from a .txt file in the sibling 'API youtube' folder, if there is one."""
    here = os.path.dirname(os.path.abspath(__file__))
    for f in glob.glob(os.path.join(here, "..", "API youtube", "*.txt")):
        m = re.search(r"AIza[0-9A-Za-z_\-]{35}", open(f, encoding="utf-8", errors="ignore").read())
        if m:
            return m.group(0)
    return None


def main():
    key = os.environ.get("YT_API_KEY") or key_from_file() or getpass.getpass("Paste your YouTube Data API key (hidden): ").strip()
    cutoff = datetime.now(timezone.utc) - timedelta(days=30 * MONTHS_BACK)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    channels, videos = [], []

    for handle in CHANNEL_HANDLES:
        ch = get("channels", key, part="snippet,statistics,contentDetails", forHandle=handle)
        if not ch.get("items"):
            print(f"! Channel not found for handle {handle} - check the handle on youtube.com and edit CHANNEL_HANDLES")
            continue
        c = ch["items"][0]
        title = c["snippet"]["title"]
        uploads = c["contentDetails"]["relatedPlaylists"]["uploads"]
        channels.append(dict(channel_id=c["id"], handle=handle, channel_title=title,
                             subscribers=c["statistics"].get("subscriberCount", ""),
                             total_views=c["statistics"].get("viewCount", ""),
                             total_videos=c["statistics"].get("videoCount", ""), fetched_at=fetched_at))
        print(f"\n{title} ({handle}): reading uploads since {cutoff.date()} ...")

        ids, token, done = [], None, False
        while not done:
            p = dict(part="contentDetails", playlistId=uploads, maxResults=50)
            if token:
                p["pageToken"] = token
            page = get("playlistItems", key, **p)
            for it in page.get("items", []):
                pub = it["contentDetails"].get("videoPublishedAt")
                if pub and datetime.fromisoformat(pub.replace("Z", "+00:00")) < cutoff:
                    done = True
                    break
                ids.append(it["contentDetails"]["videoId"])
            token = page.get("nextPageToken")
            if not token:
                done = True
            print(f"  {len(ids)} videos found", end="\r")
        print(f"  {len(ids)} videos found")

        for i in range(0, len(ids), 50):
            batch = get("videos", key, part="snippet,statistics,contentDetails,liveStreamingDetails",
                        id=",".join(ids[i:i + 50]))
            for v in batch.get("items", []):
                s, st, cd = v["snippet"], v.get("statistics", {}), v["contentDetails"]
                videos.append(dict(
                    channel_title=title, video_id=v["id"], title=s.get("title", ""),
                    published_at=s.get("publishedAt", ""), duration_sec=iso_duration_to_seconds(cd.get("duration")),
                    views=st.get("viewCount", ""), likes=st.get("likeCount", ""), comments=st.get("commentCount", ""),
                    tags="|".join(s.get("tags", [])), category_id=s.get("categoryId", ""),
                    live_broadcast=s.get("liveBroadcastContent", ""),
                    was_live="1" if "liveStreamingDetails" in v else "0",
                    definition=cd.get("definition", ""), description=s.get("description", "")[:500].replace("\n", " "),
                    fetched_at=fetched_at))
            print(f"  details {min(i + 50, len(ids))}/{len(ids)}", end="\r")
        print()

    for name, rows in [(f"youtube_videos_{stamp}.csv", videos), (f"youtube_channels_{stamp}.csv", channels)]:
        if rows:
            with open(name, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
            print(f"Saved {name} ({len(rows):,} rows)")


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    log = open("fetch_log.txt", "w", encoding="utf-8")

    class Tee:
        def __init__(self, *s): self.s = s
        def write(self, x):
            for t in self.s: t.write(x); t.flush()
        def flush(self):
            for t in self.s: t.flush()

    sys.stdout = Tee(sys.__stdout__, log)
    try:
        main()
        print("DONE")
    except SystemExit as e:
        print(f"STOPPED: {e}")
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}")
    finally:
        log.close()
