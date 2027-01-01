"""Paycheck Math posting calendar (US Pacific). Edit freely; no workflow change needed.
live=False means PREVIEW (built + checked, not published)."""
from dataclasses import dataclass

WINDOW_HOURS = 12
MON, TUE, WED, THU, FRI, SAT, SUN = range(7)


@dataclass(frozen=True)
class Job:
    name: str
    builder: str
    days: tuple
    time: str
    live: bool = False
    note: str = ""
    trial: bool = False


JOBS = [
    # Moments, not the calendar: BLS posts CPI and the jobs report at 8:30am ET (5:30 PT). This checks every
    # morning and posts "just released" the day new numbers land (idles otherwise). Listed first so it beats
    # the monthly rotation to a brand-new month.
    # RETIRED Jan 1, 2027 (owner, on a clearer theme: "Yes, build it"): this page is "your state vs. every other state". National posts reached
    # a median of 88 people (the Dec 10 release-day Reel: 30 views); every-state scatters 7,086 and boards 1,421. Builders kept in pm/reels.py.
    # Job("release",     "reel_release",  (MON, TUE, WED, THU, FRI, SAT, SUN), "06:00", live=True,
    #     note="Reel: just-released inflation / jobs-report numbers"),
    # Weekly: Freddie Mac publishes Thursdays at noon ET (9am PT)
    # Nov 20 (owner: "maps of the US... color coded"): the Thursday mortgage-rate Reel (~120 views) is replaced by a
    # US map Reel at the evening slot that works (5pm PT / 8pm ET). Housing measures, pm/reels.py MAP_EDITIONS.
    # Nov 20 PILOT (owner: "videos with animations and voiceovers... fully automated"): a 30-second narrated
    # explainer (pm/voiced.py). PREVIEW ONLY until the owner approves; skips until a voice key is added.
    # Owner, Nov 20: "be very selective... one here, one there". Off-board evenings; builds a preview of the next
    # hand-picked story for approval, posts only stories the owner approved (pm/voiced.py APPROVED), max one a week.
    # SHELVED Nov 29 (rule the owner approved Nov 24: "under ~1,000 views at 7 days -> shelve voiced Reels"): the rent
    # story had 148 views and 4.4 s average watch of 29 s after a week. Code kept in pm/voiced.py; re-enable to test again.
    # Job("voice_story", "reel_voice",    (TUE, FRI, SUN), "17:00", live=True, note="Reel: voiced short story (owner-approved only)"),
    # Dec 7 (owner: "I do like the idea of scatter plot... as long as we can just see everyone's state"): Thursday maps
    # peaked at 2.3K views (Dec 3's: 161), so Thursdays are now the every-state scatter. Map code kept in pm/reels.py.
    # Job("map_thu",     "reel_map",      (THU,), "17:00", live=True, note="Reel: US map, every state colored by a housing measure"),
    Job("scatter_thu", "reel_scatter",  (THU,), "17:00", live=True,
        note="Reel: every state on one scatter (income vs home price first)"),
    # Nov 14 (owner + Claude, 14-day numbers): Find Your State boards reach 13-16K people each (~28K views, 10-16 saves);
    # every other Reel ~17-88 people, pictures ~7. So: Find Your State three times a week, the monthly BLS rotation
    # trimmed from 6 slots to 2 (still never repeats a format per data month), pictures retired.
    # RETIRED Dec 29 (Jarvis weekly review): the Tuesday BLS Reel reached 69-88 people (groceries 69, gas 81, 2-4 s watch) while
    # every-state charts reach 1.4K-134K. Friday keeps the monthly rotation.
    # Job("monthly_tue", "reel_monthly",  (TUE,), "12:00", live=True, note="Reel: monthly rotation"),
    # RETIRED Jan 1, 2027: same reason as the release-day Reel above.
    # Job("monthly_fri", "reel_monthly",  (FRI,), "16:00", live=True, note="Reel: monthly rotation (7pm ET)"),
    # Find Your State: new BLS state pay month first, otherwise the next Census edition (pm/reels.py EDITIONS).
    Job("find_state_mon", "reel_find_state", (MON,), "17:00", live=True, note="Reel: Find Your State (BLS pay month, else next Census edition)"),
    Job("find_state_wed", "reel_find_state", (WED,), "17:00", live=True, note="Reel: Find Your State (BLS pay month, else next Census edition)"),
    # Dec 14: Saturday board -> Sunday. Dec 21 (Jarvis weekly review): the weekend board is retired (Sat Dec 5 204, Sat Dec 12
    # 2.6K, Sun Dec 20 158 views) and Sunday becomes a second every-state scatter (2 posts: 2.8K and 27.4K). Judge after 3.
    # Job("find_state",  "reel_find_state", (SUN,), "17:00", live=True, note="Reel: Find Your State"),
    Job("scatter_sun", "reel_scatter",  (SUN,), "17:00", live=True, note="Reel: every state on one scatter (second weekly slot)"),
]
# Retired Nov 14: pics_tue / pics_thu / pics_sun (pictures reached ~7 people each) and monthly_mon / wed / sat / sun.
# Builders still exist (pm/pictures.py, reel_monthly) if we want them back.
