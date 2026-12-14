#!/usr/bin/env python3
"""Upload a finished video to the Minecraft YouTube channel (official YouTube Data API, resumable upload).

    python upload_youtube.py output/video.mp4 scripts/video.txt

Repository secrets (for the NEW Minecraft channel): YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
Env: PRIVACY (private|unlisted|public, default private), RESULT_JSON (where to write {"id","url"}), THUMBNAIL (optional jpg/png)
A Google project that is not verified can only upload PRIVATE videos: the channel owner then flips them to public in YouTube Studio.
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

mp4, script = sys.argv[1], sys.argv[2]
PRIVACY = os.environ.get("PRIVACY", "private").strip().lower()
if PRIVACY not in ("private", "unlisted", "public"):
    PRIVACY = "private"
missing = [k for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN") if not os.environ.get(k)]
if missing:
    print("::warning::YouTube upload skipped: repository secret(s) missing: " + ", ".join(missing) +
          ". The finished video is in this run's artifacts. See README, 'Connect the YouTube channel'.")
    sys.exit(0)


def post_form(url, data):
    for attempt in range(7):
        r = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), method="POST")
        try:
            return json.load(urllib.request.urlopen(r, timeout=60))
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")[:300]
            if e.code >= 500 or e.code == 429:
                time.sleep(15 * (attempt + 1)); continue
            sys.exit(f"Google refused the login ({e.code}): {body}\nIf it says invalid_grant, the refresh token expired or was revoked: make a new one (see README).")
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(15 * (attempt + 1))
    sys.exit("Google did not answer after several tries. Run the upload again in a few minutes.")


tok = post_form("https://oauth2.googleapis.com/token", {"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                                                        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
AUTH = {"Authorization": "Bearer " + tok["access_token"]}

# ---------------------------------------------------------------- metadata from the script
text = open(script, encoding="utf-8").read()
title = ""
body_lines = []
for ln in text.splitlines():
    s = ln.strip()
    if not s:
        continue
    if s.startswith("# ") and not title:
        title = s[2:].strip(); continue
    if s.startswith("#") or s.startswith("[") or s == "---":
        continue
    body_lines.append(re.sub(r"[*_`]", "", s))
first = re.split(r"(?<=[.!?])\s", " ".join(body_lines))[0] if body_lines else ""
title = (title or first or os.path.splitext(os.path.basename(script))[0].replace("-", " ").title()).strip().rstrip(".")
title = (title[:97].rstrip() + "...") if len(title) > 100 else title
sidecar = os.path.splitext(script)[0] + ".desc"
if os.path.exists(sidecar) and open(sidecar, encoding="utf-8").read().strip():
    desc = open(sidecar, encoding="utf-8").read().strip()
else:
    desc = (first[:220] + "\n\n" if first else "") + "#minecraft #minecraftgameplay #minecraftvideo"
meta = {"snippet": {"title": title, "description": desc[:4900], "categoryId": "20",
                    "tags": ["minecraft", "minecraft gameplay", "minecraft video", "gaming", "minecraft story", "minecraft commentary"]},
        "status": {"privacyStatus": PRIVACY, "selfDeclaredMadeForKids": False}}
size = os.path.getsize(mp4)
print(f"Title: {title}\nPrivacy: {PRIVACY}\nFile: {mp4} ({size / 1e6:.1f} MB)", flush=True)

# ---------------------------------------------------------------- resumable upload
r = urllib.request.Request("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                           data=json.dumps(meta).encode(), method="POST",
                           headers={**AUTH, "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
try:
    loc = urllib.request.urlopen(r, timeout=60).headers["Location"]
except urllib.error.HTTPError as e:
    sys.exit(f"YouTube refused to start the upload ({e.code}): {e.read().decode(errors='replace')[:400]}")
vid, body = None, {}
for attempt in range(4):
    try:
        put = urllib.request.Request(loc, method="PUT", data=open(mp4, "rb"), headers={"Content-Type": "video/mp4", "Content-Length": str(size)})
        body = json.load(urllib.request.urlopen(put, timeout=3600))
        vid = body.get("id")
        break
    except urllib.error.HTTPError as e:
        print("YouTube said:", e.code, e.read().decode(errors="replace")[:300], flush=True)
        if e.code < 500:
            break
    except Exception as e:
        print("upload attempt failed:", e, flush=True)
    time.sleep(10 * (attempt + 1))
if not vid:
    sys.exit("The upload did not go through. The video is still in this run's artifacts.")
st = body.get("status", {})
if (st.get("uploadStatus") or "") in ("failed", "rejected", "deleted"):
    sys.exit(f"YouTube rejected the video ({st.get('uploadStatus')}: {st.get('rejectionReason') or st.get('failureReason')}).")
url = f"https://youtu.be/{vid}"
print("PUBLISHED:", url, f"({st.get('uploadStatus', 'uploaded')}, {st.get('privacyStatus', PRIVACY)})", flush=True)

thumb = os.environ.get("THUMBNAIL")
thumb_state = "none"
if thumb and os.path.exists(thumb):
    try:
        tr = urllib.request.Request(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}&uploadType=media",
                                    data=open(thumb, "rb").read(), method="POST",
                                    headers={**AUTH, "Content-Type": "image/png" if thumb.lower().endswith(".png") else "image/jpeg"})
        urllib.request.urlopen(tr, timeout=120).read(); thumb_state = "set"
    except Exception as e:
        thumb_state = f"failed {e}"
out = os.environ.get("RESULT_JSON")
if out:
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    json.dump({"id": vid, "url": url, "title": title, "privacy": st.get("privacyStatus", PRIVACY), "thumbnail": thumb_state}, open(out, "w"))
