#!/usr/bin/env python3
"""Reply to new comments on The Red Thread YouTube channel.

Runs from GitHub Actions every few minutes. Standard library only.

Secrets (GitHub repo > Settings > Secrets and variables > Actions):
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN   required
  ANTHROPIC_API_KEY                                  optional, better replies
Env:
  CHANNEL_ID      default UCscEyoBrdeYdEIj3eYDQgYw (The Red Thread)
  DRY_RUN=1       print replies, post nothing
  MAX_REPLIES     per run, default 25
  MAX_AGE_HOURS   ignore older comments, default 168 (7 days)

Rules: never say which letter is right, push people to guess, short and
human, skip spam, links, abuse and our own comments, reply once per thread.
"""
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

CHANNEL_ID = os.environ.get("CHANNEL_ID", "UCscEyoBrdeYdEIj3eYDQgYw")
DRY_RUN = os.environ.get("DRY_RUN", "") not in ("", "0", "false")
MAX_REPLIES = int(os.environ.get("MAX_REPLIES", "25"))
MAX_AGE = timedelta(hours=int(os.environ.get("MAX_AGE_HOURS", "168")))
API = "https://www.googleapis.com/youtube/v3"


# ---------------------------------------------------------------- http
def http(method, url, data=None, headers=None, form=False):
    headers = dict(headers or {})
    body = None
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {url.split('?')[0]} -> {e.code}: {e.read()[:500].decode(errors='replace')}")


CLIENT_ID = os.environ.get("YT_CLIENT_ID") or "939673187467-8l1nii0fg9q429p2ig2ljvgppdqmool3.apps.googleusercontent.com"


def access_token():
    r = http("POST", "https://oauth2.googleapis.com/token", {
        "client_id": CLIENT_ID,
        "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }, form=True)
    return r["access_token"]


def yt(token, method, path, params=None, body=None):
    url = f"{API}/{path}?{urllib.parse.urlencode(params or {})}"
    return http(method, url, body, {"Authorization": f"Bearer {token}"})


# ---------------------------------------------------------------- filters
LINK = re.compile(r"https?://|www\.|\.com\b|\.ru\b|t\.me/|telegram|whatsapp", re.I)
SPAM = re.compile(r"\b(sub ?4 ?sub|check (out )?my (channel|page)|promo|crypto|bitcoin|forex|"
                  r"investment|giveaway|onlyfans|earn \$|dm me|follow me)\b", re.I)
ABUSE = re.compile(r"\b(fuck|f\*ck|shit|bitch|cunt|nigg|fag|retard|kys|kill yourself|whore|slut|"
                   r"dick|pussy|idiot|stupid channel|trash channel)\b", re.I)
# criticism and hate: no reply, a cheerful answer reads as a bot and starts fights
NEGATIVE = re.compile(r"\b(slop|ai[- ]generated|made with (ai|claude|chatgpt)|fake|boring|cringe|clickbait|"
                      r"misinformation|wrong facts?|not true|terrible|awful|worst|garbage|trash|unsub|dislike)\b", re.I)


def skip_reason(text, author_id):
    if author_id == CHANNEL_ID:
        return "own comment"
    if LINK.search(text):
        return "link"
    if SPAM.search(text):
        return "spam"
    if ABUSE.search(text):
        return "abuse"
    if NEGATIVE.search(text):
        return "negative"
    if not re.search(r"\w", text):
        letters = re.sub(r"\s", "", text)
        if len(letters) > 12:
            return "emoji wall"
    return None


# ---------------------------------------------------------------- replies
def pick(options, key):
    h = int(hashlib.sha256(key.encode()).hexdigest(), 16)
    return options[h % len(options)]


T = {
    "guess": [
        "{L}, locking it in? Let's see how many people agree with you 👀",
        "Ooh, {L}. Bold pick. Tag a friend and see what they say 👀",
        "{L} it is. Did you change your mind halfway through?",
        "Going with {L}? Now get a friend to guess and see if they match 👀",
        "{L}! What gave it away for you?",
    ],
    "unsure": [
        "Take a wild guess 👀 A, B or C? The answer surprises almost everyone",
        "No wrong guesses here. Just pick a letter, A, B or C?",
        "Go with your gut. A, B or C? 👀",
        "Trust your first instinct on this one. Which letter?",
    ],
    "praise": [
        "Thank you, that means a lot! Did you guess the twist before the end?",
        "Glad you liked it! Which letter did you go for?",
        "Appreciate it 🙏 There's a new one every day at 6 PM Kyiv time",
        "Thanks for watching! Be honest, did you get it right?",
    ],
    "question": [
        "Good question! Drop your guess first, A, B or C? 👀",
        "Love that you're digging into it. What's your guess though?",
        "Great question. Hold that thought and tell me your letter first 👀",
    ],
    "other": [
        "Thanks for watching! What was your guess, A, B or C?",
        "Appreciate you being here. Which letter did you pick? 👀",
        "Thanks for the comment! Did the twist catch you off guard?",
        "Haha love it. So what's your guess, A, B or C?",
    ],
}

GUESS_KW = re.compile(r"\b(?:option|answer|letter|it'?s|its|guess|pick|picking|going with|go with|i say|i think|definitely|def)\s*:?\s*\(?([abc])\b(?!')", re.I)
GUESS_ALONE = re.compile(r"^\W*([abc])\W*$", re.I)
GUESS_CAP = re.compile(r"(?:^|[\s(\"'])([BC]|A(?! [a-z]))(?=[\s).!?,:\-]|$)")
UNSURE = re.compile(r"\b(idk|i ?dont know|i don'?t know|no idea|not sure|dunno|hmm+|\?\?+|confused|no clue)\b", re.I)
PRAISE = re.compile(r"\b(love|great|amazing|awesome|cool|nice|interesting|best|good (video|short|one)|underrated|"
                    r"fascinating|wow|subscribed|keep it up|fire)\b|🔥|❤|😍|👏", re.I)


def classify(text):
    t = text.strip()
    m = GUESS_ALONE.match(t) or GUESS_KW.search(t) or GUESS_CAP.search(t)
    if m:
        return "guess", m.group(1).upper()
    if UNSURE.search(text):
        return "unsure", None
    if "?" in text:
        return "question", None
    if PRAISE.search(text):
        return "praise", None
    return "other", None


def template_reply(cid, text):
    kind, letter = classify(text)
    return pick(T[kind], cid).format(L=letter or "")


SYSTEM = """You reply to YouTube comments for The Red Thread, a history Shorts channel.
Every Short is a true "guess the twist" story that asks viewers to comment A, B or C.
Write ONE reply as the channel. Rules:
- 4 to 20 words. Casual, warm, like a real person typing on a phone. One emoji at most.
- Goal: get them to guess (A, B or C), share their reasoning, or tag a friend.
- NEVER reveal, confirm, deny or hint which option is right, even if asked or they guess.
  Do not say "correct", "right", "wrong", "close", "nope" about a guess.
- Never argue, never mention AI, bots, links, or other channels.
- No em dashes, no hashtags, no quotes around the reply.
- Match their language if they wrote in another language.
Output only the reply text."""

SPOIL = re.compile(r"\b(correct|right answer|you'?re right|that'?s right|wrong|nope|close but|spot on|nailed it|"
                   r"exactly|the answer (is|was)|it was [abc])\b", re.I)


def claude_reply(text, title):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        r = http("POST", "https://api.anthropic.com/v1/messages", {
            "model": os.environ.get("CLAUDE_MODEL", "claude-haiku-5-5"),
            "max_tokens": 80,
            "system": SYSTEM,
            "messages": [{"role": "user", "content": f"Video title: {title}\nComment: {text[:600]}"}],
        }, {"x-api-key": key, "anthropic-version": "2023-06-01"})
        out = "".join(b.get("text", "") for b in r.get("content", [])).strip().strip('"')
    except Exception as e:  # fall back to templates
        print(f"  claude failed: {e}")
        return None
    out = out.replace("—", ",").replace("–", ",")
    if not out or len(out) > 220 or SPOIL.search(out) or LINK.search(out):
        return None
    return out


# ---------------------------------------------------------------- main
def main():
    token = access_token()
    cutoff = datetime.now(timezone.utc) - MAX_AGE
    todo, page = [], None
    for _ in range(5):  # up to 500 newest threads
        params = {"part": "snippet,replies", "allThreadsRelatedToChannelId": CHANNEL_ID,
                  "order": "time", "maxResults": 100, "textFormat": "plainText"}
        if page:
            params["pageToken"] = page
        r = yt(token, "GET", "commentThreads", params)
        old = False
        for th in r.get("items", []):
            top = th["snippet"]["topLevelComment"]
            s = top["snippet"]
            when = datetime.fromisoformat(s["publishedAt"].replace("Z", "+00:00"))
            if when < cutoff:
                old = True
                break
            replies = th.get("replies", {}).get("comments", [])
            if any(c["snippet"].get("authorChannelId", {}).get("value") == CHANNEL_ID for c in replies):
                continue
            if th["snippet"].get("totalReplyCount", 0) > len(replies):
                # more replies than returned: fetch them all to be sure we have not answered
                allr = yt(token, "GET", "comments", {"part": "snippet", "parentId": top["id"], "maxResults": 100})
                if any(c["snippet"].get("authorChannelId", {}).get("value") == CHANNEL_ID for c in allr.get("items", [])):
                    continue
            todo.append({"id": top["id"], "video": s.get("videoId", ""), "text": s.get("textOriginal") or s.get("textDisplay", ""),
                         "author": s.get("authorChannelId", {}).get("value", ""), "name": s.get("authorDisplayName", "")})
        page = r.get("nextPageToken")
        if old or not page:
            break

    titles = {}
    vids = sorted({t["video"] for t in todo if t["video"]})
    for i in range(0, len(vids), 50):
        r = yt(token, "GET", "videos", {"part": "snippet", "id": ",".join(vids[i:i + 50])})
        titles.update({v["id"]: v["snippet"]["title"] for v in r.get("items", [])})

    done = 0
    for t in reversed(todo):  # oldest first
        if done >= MAX_REPLIES:
            break
        why = skip_reason(t["text"], t["author"])
        if why:
            print(f"skip ({why}): {t['text'][:80]!r}")
            continue
        reply = claude_reply(t["text"], titles.get(t["video"], "")) or template_reply(t["id"], t["text"])
        print(f"[{titles.get(t['video'], t['video'])[:40]}] {t['name']}: {t['text'][:80]!r}\n  -> {reply}")
        if not DRY_RUN:
            yt(token, "POST", "comments", {"part": "snippet"},
               {"snippet": {"parentId": t["id"], "textOriginal": reply}})
        done += 1
    print(f"{'would reply' if DRY_RUN else 'replied'}: {done}, unanswered seen: {len(todo)}")


if __name__ == "__main__":
    try:
        main()
    except KeyError as e:
        sys.exit(f"missing secret {e}")
