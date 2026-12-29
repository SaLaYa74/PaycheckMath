"""Comment-your-state replies (owner, Nov 8: "we need to convert those views into likes and follows").

Find Your State Reels ask people to comment their state. Anyone who does gets a reply with that state's rank and
value, read from ranks.json: the exact verified numbers the Reel showed, saved next to its video when it was built.

Rules: replies only on Find Your State Reels from the last 14 days, only to simple comments that name a state ("Texas",
"What about Ohio?"; see is_simple), one reply per comment (tracked in state/replies.json and double-checked against the comment's existing replies), never to our own
comments, at most MAX_PER_RUN per run. Any API error is logged and skipped: this never fails a run.
"""
import hashlib
import json
import os
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .data import STATES

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPLIED = os.path.join(ROOT, "state", "replies.json")
PT = ZoneInfo("America/Los_Angeles")
MAX_PER_RUN = 25
WINDOW_DAYS = 14

NAMES = {name.lower(): fips for fips, (name, _) in STATES.items()}
NAMES.update({"d.c.": "11", "dc": "11", "washington dc": "11", "washington d.c.": "11", "district of columbia": "11"})
# two-letter codes that are also everyday words or other places ("ok", "me", "LA" for Los Angeles) never count alone
AMBIGUOUS = {"ok", "me", "hi", "in", "or", "oh", "id", "la"}
ABBR = {abbr.lower(): fips for fips, (_, abbr) in STATES.items() if abbr.lower() not in AMBIGUOUS}
_NAME_RE = re.compile(r"(?<![a-z])(" + "|".join(re.escape(n) for n in sorted(NAMES, key=len, reverse=True)) + r")(?![a-z])")

TEMPLATES = [
    "{state}: #{rank} of 51 for {what}, at {value}.{us}",
    "#{rank} of 51! {state} comes in at {value} for {what}.{us}",
    "{state} lands at #{rank} of 51: {value} ({what}).{us}",
]
TAIL = ["", " New state chart every Mon, Wed, Thu & Sun 📊", " Which state should we rank next?"]
# Dec 4 (owner: "never touching politics, no insults or anything heated. If people are acting inappropriately, there's
# no need to respond"): skip these comments entirely, and stay out of fan-to-fan threads (comments starting with @).
SKIP = re.compile(r"\b(fuck\w*|shit\w*|bitch\w*|asshole\w*|dick|cunt\w*|retard\w*|fag\w*|nigg\w*|whore\w*|slut\w*|kys|"
                  r"trump\w*|biden\w*|harris|democrat\w*|republican\w*|liberal\w*|conservative\w*|maga|woke|"
                  r"leftist\w*|libtard\w*|politic\w*|blue states?|red states?|dumb\w*|stupid\w*|idiot\w*|moron\w*)\b", re.I)


# Dec 29 (owner: "often times people will comment on things outside of the scope of the state name and they dont get a response. I
# want us to remain flexible and respond to those comments also"): "I lived in Illinois and had to move because I couldn't afford
# the taxes" got a line of numbers back. Only a plain shout-out of a state gets the automatic numbers; anything with a thought in
# it is left for the comment desk (comment_desk.py), which answers what the person actually said.
FILLER = set("""a an and the of in on at to from for or vs versus is are am i im we my our you me us it its this that here there
    what whats about where wheres hows show do please pls plz can see rank ranking number numbers state states home love go hey hi hello
    yo live lives living lived born raised represent checking resident native""".split())
TALK = set("""wrong inaccurate accurate incorrect false fake lie lies lying not no never isnt aint doesnt dont cant wont missing misleading
    why because but doubt cap bs trash worst terrible sucks""".split())
MAX_EXTRA = 1          # words left once the state and the filler are taken out: "Texas baby!" is simple, "Idaho got expensive fast" isn't


def is_simple(text):
    """True if a comment only names its state(s), so the state's numbers are a full answer."""
    low = re.sub(r"@\S+", " ", text.lower().replace("\u2019", "'"))
    rest = _NAME_RE.sub(" ", low).replace("'", "")
    words = re.findall(r"[a-z0-9$%]+", rest)
    if len(words) == 1 and words[0] in ABBR:
        return True
    return not any(w in TALK for w in words) and sum(w not in FILLER for w in words) <= MAX_EXTRA


def states_in(text):
    """FIPS codes named in a comment, in order, at most 3. Two-letter codes count only when they're the whole comment
    ("CA", "tx 🙃"), so words like 'in', 'or', 'me', 'ok' never match."""
    low = text.lower()
    found = [NAMES[m.group(1)] for m in _NAME_RE.finditer(low)]
    if not found:
        bare = re.sub(r"[^a-z]", "", low)
        if len(bare) == 2 and bare in ABBR:
            found = [ABBR[bare]]
    out = []
    for f in found:
        if f not in out:
            out.append(f)
    return out[:3]


def reply_text(ranks, fips_list, comment_id):
    h = int(hashlib.sha256(comment_id.encode()).hexdigest(), 16)
    rows = {r["fips"]: r for r in ranks["rows"]}
    parts = []
    for i, f in enumerate(fips_list):
        r = rows.get(f)
        if not r:
            continue
        us = f" U.S.: {ranks['us']}." if ranks.get("us") and i == len(fips_list) - 1 else ""
        if ranks.get("norank"):   # Dec 7: scatter charts have corners, not ranks: "Florida: $81K pay, $397K home, the squeeze."
            parts.append(f"{r['state']}: {r['value']}.{us}")
            continue
        if parts:      # second and third states: short form, the measure was already named
            parts.append(f"{r['state']}: #{r['rank']}, {r['value']}.{us}")
            continue
        t = TEMPLATES[h % len(TEMPLATES)]
        parts.append(t.format(state=r["state"], rank=r["rank"], value=r["value"], what=ranks["what"], us=us))
    if not parts:
        return ""
    return " ".join(parts) + TAIL[(h >> 12) % len(TAIL)]


def save_ranks(out_dir, what, us, rows, norank=False):
    """Written by every Find Your State builder: rows = [(fips, value_text)] in rank order (#1 first).
    norank=True (scatters): replies give the state's own line, no "#k of 51"."""
    os.makedirs(out_dir, exist_ok=True)
    data = {"what": what, "us": us, "norank": norank,
            "rows": [{"fips": f, "state": STATES[f][0], "rank": k + 1, "value": v} for k, (f, v) in enumerate(rows)]}
    with open(os.path.join(out_dir, "ranks.json"), "w") as fh:
        json.dump(data, fh, indent=1)


def _load(path, default):
    try:
        return json.load(open(path))
    except (OSError, ValueError):
        return default


def find_targets(posted, since):
    """[(key, media_id, ranks)] for Find Your State Reels posted after `since` that have a ranks.json. No network."""
    targets = []
    for key, p in posted.items():
        # Dec 10: "-scatter_" added. The Thursday scatter (from Dec 10) promises "we'll reply with its numbers" and saves
        # a ranks.json, but its key (acs2025-reel-scatter_home) matched neither pattern, so it would never get replies.
        if not ("find_" in key or "-map_" in key or "-scatter_" in key) or not p.get("media_id") or datetime.fromisoformat(p["posted_at"]) < since:
            continue
        # the Reel's media folder: media/<Pacific date of the run>_<job>, where ranks.json was saved at build time
        day = datetime.fromisoformat(p["posted_at"]).astimezone(PT).strftime("%Y-%m-%d")
        ranks = _load(os.path.join(ROOT, "media", f"{day}_{p.get('job', '')}", "ranks.json"), None)
        if ranks:
            targets.append((key, p["media_id"], ranks))
    return targets


def run(posted, log=print):
    """Reply to new state comments on recent Find Your State Reels. Returns the number of replies sent."""
    from .instagram import Instagram, InstagramError
    replied = _load(REPLIED, {})
    since = datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS)
    targets = find_targets(posted, since)
    if not targets:
        return 0
    ig = Instagram()
    me = ig.me().get("username", "").lower()
    sent = 0
    for key, media_id, ranks in targets:
        try:
            comments = ig._call("GET", f"{media_id}/comments",
                                {"fields": "id,text,username,timestamp,replies{username}", "limit": "100"}).get("data", [])
        except InstagramError as e:
            log(f"  ! comments for {key}: {e}")
            continue
        for c in comments:
            cid = c["id"]
            if sent >= MAX_PER_RUN or cid in replied or c.get("username", "").lower() == me:
                continue
            if any(r.get("username", "").lower() == me for r in (c.get("replies") or {}).get("data", [])):
                replied[cid] = {"key": key, "at": "already replied"}
                continue
            if SKIP.search(c.get("text", "")) or c.get("text", "").strip().startswith("@"):
                continue
            if not is_simple(c.get("text", "")):      # a real comment: the desk answers it by hand
                continue
            fips = states_in(c.get("text", ""))
            text = reply_text(ranks, fips, cid) if fips else ""
            if not text:
                continue
            try:
                ig._call("POST", f"{cid}/replies", {"message": text})
                replied[cid] = {"key": key, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                "states": [STATES[f][1] for f in fips]}
                sent += 1
            except InstagramError as e:
                log(f"  ! reply to a comment on {key}: {e}")
                replied[cid] = {"key": key, "at": "error", "error": str(e)[:200]}   # don't retry the same one forever
    os.makedirs(os.path.dirname(REPLIED), exist_ok=True)
    with open(REPLIED, "w") as fh:
        json.dump(replied, fh, indent=1, sort_keys=True)
    return sent
