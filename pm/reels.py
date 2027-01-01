"""Paycheck Math Reels. Every number comes from pm.data and passes its checks first."""
import os
import urllib.error
from datetime import date

from . import checks as C
from . import data as D
from . import light as L
from . import templates as T
from .core import DISCLAIMER, DataError, NoContent, Post, with_question
from .comments import save_ranks
from .video import make_reel, video_checks
from .render import outside_grid

GREEN, RED, GOLD = "#3DDC84", "#FF5A5F", "#E8B84A"
UP_RED, DOWN_GREEN, BLUE = "#EF4444", "#16A34A", "#3B82F6"
ICON = {"Eggs": "egg", "Milk": "milk", "Ground beef": "beef", "Bread": "bread", "Coffee": "coffee", "Gas": "gas",
        "Electricity": "bulb", "Your pay": "pay", "Overall prices": "prices", "Rent": "rent", "Groceries": "cart"}
TAGS = "#personalfinance #costofliving #money #inflation"


HOT = ("#B91C1C", "#DC2626", "#EA580C", "#F97316", "#F59E0B")     # price rises: biggest = deepest red
COOLS = ("#166534", "#15803D", "#16A34A", "#22C55E", "#4ADE80")    # price drops: biggest = deepest green


def heat(values):
    """One color per value: rises run deep red → amber by size, drops deep green → light green.
    Red/green keep their meaning (up = red, down = green); the shades add color and show size."""
    out = [None] * len(values)
    for sign, stops in ((1, HOT), (-1, COOLS)):
        idx = sorted((i for i, v in enumerate(values) if (v > 0 if sign > 0 else v <= 0)), key=lambda i: -abs(values[i]))
        for k, i in enumerate(idx):
            out[i] = L.ramp(k, max(len(idx), 3), stops)
    return out


def _post(key, mp4, cover, caption, rep):
    video_checks(rep, mp4)
    C.image(rep, cover, "reel")
    rep.expect(not outside_grid(cover), "cover: headline fits the profile grid", "text or logos in the strips the grid cuts off")
    return Post(key=key, caption=caption, images=[{"reel": mp4, "cover": cover}], media="reel", checks=rep)


def _pct(new, old):
    return (new - old) / old * 100


def _chip(text, color=GOLD):
    return {"abbr": text, "color": color}


# ---------------------------------------------------------------- weekly: mortgage rate

def reel_mortgage(out_dir):
    rep = C.Report("mortgage")
    D.check_series(rep, ["MORTGAGE30"])
    pts = D.series("MORTGAGE30")
    (d0, prev), (d1, now) = pts[-2], pts[-1]
    yago = D.year_ago_checked(rep, "MORTGAGE30")
    wk = now - prev
    up = wk > 0
    hook = ("Mortgage rates", "just went up" if up else ("just dropped" if wk < 0 else "held steady"),
            "red" if up else "green")
    # what the change means on a typical loan (clearly labeled example, standard 30-yr amortization)
    loan = 400_000
    pay = lambda r: loan * (r / 1200) / (1 - (1 + r / 1200) ** -360)
    diff_yr = pay(now) - pay(yago[1])
    label = f"30-yr fixed · {wk:+.2f} this week · {now - yago[1]:+.2f} vs a year ago"
    who = {"abbr": "30Y", "color": GOLD, "name": f"Week of {d1:%b %-d}"}
    tag = "Mortgage rates"
    items = [{"label": "A year ago", "sub": f"{yago[0]:%b %-d, %Y}", "value": yago[1], "icon": "house",
              "value_label": f"{yago[1]:.2f}%", "color": BLUE},
             {"label": "This week", "sub": f"{d1:%b %-d, %Y}", "value": now, "icon": "house",
              "value_label": f"{now:.2f}%", "color": UP_RED if now > yago[1] else DOWN_GREEN}]
    yr_up = now > yago[1]
    # headline describes the comparison the bars show (a year ago vs this week); weekly move goes in the subtitle
    word = "Up From Last Year" if yr_up else ("Down From Last Year" if now < yago[1] else "Same as Last Year")
    sub = (f"30-yr fixed · {wk:+.2f} this week · $400k loan: ${pay(now):,.0f}/mo "
           f"({'+' if diff_yr >= 0 else '-'}${abs(diff_yr):,.0f} vs a year ago)")
    mp4, cover = make_reel(out_dir, "reel_mortgage", hook, lambda p: L.bars(
        f"A $400K Loan Costs {{hl}} {'More' if diff_yr >= 0 else 'Less'}", f"${abs(diff_yr):,.0f}/mo",
        sub, items, "Freddie Mac PMMS", p=p, hl_color=UP_RED if yr_up else DOWN_GREEN),
        tag, f"pmms-{d1}")
    key = f"{d1.isoformat()}-reel-mortgage"
    caption = with_question(
        f"30-year mortgage rate: {now:.2f}% ({wk:+.2f} this week, {now - yago[1]:+.2f} vs a year ago) 🏠\n\n"
        f"On a $400,000 loan, that's about ${pay(now):,.0f}/month in principal + interest, "
        f"{'up' if diff_yr >= 0 else 'down'} ${abs(diff_yr):,.0f}/month from a year ago.",
        "mortgage", key, rate=f"{now:.1f}")
    caption += f"\n\nSource: Freddie Mac Primary Mortgage Market Survey. Example payment excludes taxes/insurance.\n{DISCLAIMER}\n👉 Follow @paycheck_math\n#mortgagerates #realestate #homebuying {TAGS}"
    return _post(key, mp4, cover, caption, rep)


# ---------------------------------------------------------------- monthly data, rotating formats

ITEMS = [("APU0000708111", "Eggs", "🥚"), ("APU0000709112", "Milk", "🥛"), ("APU0000703112", "Ground beef", "🥩"),
         ("APU0000702111", "Bread", "🍞"), ("APU0000717311", "Coffee", "☕"), ("APU000074714", "Gas", "⛽"),
         ("APU000072610", "Electricity", "💡")]


def _price_rows(rep):
    D.check_series(rep, [sid for sid, _, _ in ITEMS])
    rows = []
    for sid, name, _ in ITEMS:
        d, v = D.latest(sid)
        ya = D.year_ago_checked(rep, sid)
        ch = _pct(v, ya[1])
        f = (lambda x: f"{x * 100:.1f}¢") if sid == "APU000072610" else (lambda x: f"${x:.2f}")
        rows.append({"name": name, "ch": ch, "sub": f"{f(ya[1])} → {f(v)}"})
    return rows


def _groceries(out_dir, month, rep):
    """Biggest price JUMPS vs a year ago (only items that went up)."""
    rows = sorted([r for r in _price_rows(rep) if r["ch"] > 0.5], key=lambda r: -r["ch"])[:5]
    if len(rows) < 3:
        raise NoContent("Fewer than 3 items rose in price; skipping the price-jumps chart.")
    items = [{"label": r["name"], "sub": r["sub"], "value": r["ch"], "icon": ICON[r["name"]],
              "value_label": f"+{r['ch']:.0f}%", "color": c} for r, c in zip(rows, heat([r["ch"] for r in rows]))]
    top = rows[0]
    hook = (f"{top['name']} up {top['ch']:.0f}%", "in one year", "red")
    mp4, cover = make_reel(out_dir, "reel_groceries", hook, lambda p: L.bars(
        f"{top['name']} {{hl}} in a Year", f"Up {top['ch']:.0f}%", f"Biggest price jumps vs. a year ago · U.S. average, {month:%b %Y}", items,
        f"BLS, {month:%b %Y}", p=p, hl_color="#F97316"), "Prices", f"groceries-{month}")
    lines = "\n".join(f"🔴 {r['name']}: +{r['ch']:.0f}% ({r['sub']})" for r in rows)
    caption = with_question(f"{top['name']}: up {top['ch']:.0f}% from a year ago ({top['sub']}). "
                            f"The biggest jumps:\n\n{lines}", "prices", f"{month}-groceries",
                            item=top["name"].lower())
    caption += f"\n\nSource: U.S. Bureau of Labor Statistics average prices, {month:%B %Y}.\n{DISCLAIMER}\n👉 Follow @paycheck_math\n#groceryprices {TAGS}"
    return "groceries", hook, mp4, cover, caption


def _price_drops(out_dir, month, rep):
    """Prices that DROPPED vs a year ago (good-news post)."""
    rows = sorted([r for r in _price_rows(rep) if r["ch"] < -0.5], key=lambda r: r["ch"])[:5]
    if len(rows) < 2:
        raise NoContent("Fewer than 2 items fell in price; skipping the price-drops chart.")
    items = [{"label": r["name"], "sub": r["sub"], "value": -r["ch"], "icon": ICON[r["name"]],
              "value_label": f"-{-r['ch']:.0f}%", "color": c} for r, c in zip(rows, heat([r["ch"] for r in rows]))]
    top = rows[0]
    hook = (f"{top['name']} down {-top['ch']:.0f}%", "in one year")
    mp4, cover = make_reel(out_dir, "reel_drops", hook, lambda p: L.bars(
        f"{top['name']} {{hl}} in a Year", f"Down {-top['ch']:.0f}%", f"Prices that dropped vs. a year ago · U.S. average, {month:%b %Y}", items,
        f"BLS, {month:%b %Y}", p=p, hl_color=DOWN_GREEN), "Prices", f"drops-{month}")
    lines = "\n".join(f"🟢 {r['name']}: {r['ch']:.0f}% ({r['sub']})" for r in rows)
    caption = with_question(f"{top['name']}: down {-top['ch']:.0f}% from a year ago ({top['sub']}). "
                            f"Everything that got cheaper:\n\n{lines}", "prices", f"{month}-drops",
                            item=top["name"].lower())
    caption += f"\n\nSource: U.S. Bureau of Labor Statistics average prices, {month:%B %Y}.\n{DISCLAIMER}\n👉 Follow @paycheck_math\n#groceryprices {TAGS}"
    return "price_drops", hook, mp4, cover, caption


def _minutes(out_dir, month, rep):
    D.check_series(rep, ["CES0500000003"] + [s for s, _, _ in ITEMS])
    wage = D.latest("CES0500000003")[1]
    wage_ya = D.year_ago_checked(rep, "CES0500000003")[1]
    rows = []
    for sid, name, _ in ITEMS[:6]:
        qty = 15 if name == "Gas" else 1
        what = "a 15-gal tank" if name == "Gas" else D.SERIES[sid][0].split("(")[-1].rstrip(")")
        now_min = D.latest(sid)[1] * qty / wage * 60
        ya_min = D.year_ago_checked(rep, sid)[1] * qty / wage_ya * 60
        rows.append({"abbr": name[:3].upper(), "color": "#2B4A3A", "name": f"{name} ({what})", "value": now_min - ya_min,
                     "value_label": f"{now_min:.0f} min", "record": f"was {ya_min:.0f} min a year ago",
                     "good": now_min <= ya_min})
    rows.sort(key=lambda r: -abs(r["value"]))
    gas = next(r for r in rows if r["name"].startswith("Gas"))
    hook = ("Minutes of work", "to buy everyday stuff")
    items = [{"label": r["name"].split(" (")[0], "sub": r["record"].replace(" a year ago", " last yr"),
              "value": float(r["value_label"].split()[0]), "icon": ICON[r["name"].split(" (")[0]],
              "value_label": r["value_label"].replace(" min", "m")} for r in sorted(rows, key=lambda r: -float(r["value_label"].split()[0]))]
    mp4, cover = make_reel(out_dir, "reel_minutes", hook, lambda p: L.bars(
        "A Tank of Gas = {hl} of Work", f"{gas['value_label'].split()[0]} Minutes",
        f"Minutes of work to buy it, at the average wage of ${wage:.2f}/hr · {month:%b %Y}",
        items, "BLS prices & wages", p=p, hl_color=BLUE), "Paycheck math", f"minutes-{month}")
    lines = "\n".join(f"{'🔴' if not r['good'] else '🟢'} {r['name']}: {r['value_label']} ({r['record']})" for r in rows)
    caption = with_question(f"At the U.S. average wage of ${wage:.2f}/hr, a 15-gallon tank of gas takes {gas['value_label']} of work "
                            f"({gas['record']}).\n\nEveryday stuff, in minutes of work:\n{lines}",
                            "minutes", f"{month}-minutes")
    caption += f"\n\nSource: BLS average prices and average hourly earnings (all private employees). Pre-tax.\n{DISCLAIMER}\n👉 Follow @paycheck_math\n{TAGS}"
    return "minutes", hook, mp4, cover, caption


def _pay_vs_prices(out_dir, month, rep):
    ids = ["CES0500000003", "CUUR0000SA0", "CUUR0000SEHA", "CUUR0000SAF11", "APU000074714"]
    D.check_series(rep, ids)
    base = date(2020, 1, 1)
    names = {"CES0500000003": "Your pay", "CUUR0000SA0": "Overall prices", "CUUR0000SEHA": "Rent",
             "CUUR0000SAF11": "Groceries", "APU000074714": "Gas"}
    rows = []
    for sid in ids:
        b = D.value_on_or_before(sid, base)
        rep.require(b is not None and b[0] == base, f"{names[sid]}: Jan 2020 baseline", "missing baseline")
        ch = _pct(D.latest(sid)[1], b[1])
        rows.append({"abbr": "PAY" if sid == "CES0500000003" else names[sid][:3].upper(),
                     "color": GREEN if sid == "CES0500000003" else "#2B4A3A", "name": names[sid], "value": ch,
                     "value_label": f"{ch:+.0f}%", "record": "since Jan 2020",
                     "good": sid == "CES0500000003"})
    pay = rows[0]["value"]
    for r in rows[1:]:
        r["good"] = r["value"] <= pay           # green if it rose less than pay
    worst = max(rows[1:], key=lambda r: r["value"])
    hook = (f"{worst['name']} +{worst['value']:.0f}%", f"your pay +{pay:.0f}%", "red" if worst["value"] > pay else "")
    palette = ["#22C55E", "#A855F7", "#3B82F6", "#F97316", "#EF4444"]
    items = [{"label": r["name"], "sub": "since 2020", "value": max(r["value"], 0.1), "icon": ICON[r["name"]],
              "value_label": r["value_label"], "color": palette[i]} for i, r in enumerate(rows)]
    mp4, cover = make_reel(out_dir, "reel_payvs", hook, lambda p: L.bars(
        f"{worst['name']} {{hl}} Since 2020", f"Up {worst['value']:.0f}%",
        f"Your pay: up {pay:.0f}% · change from January 2020 to {month:%b %Y}", items,
        f"BLS, {month:%b %Y}", p=p, hl_color="#EF4444"), "Pay vs prices", f"payvs-{month}")
    lines = "\n".join(f"{'🟢' if r['good'] else '🔴'} {r['name']}: {r['value_label']}" for r in rows)
    caption = with_question(f"Since January 2020, average pay is up {pay:.0f}%. {worst['name']}: up {worst['value']:.0f}%.\n\n"
                            f"{lines}\n\n(Green = rose less than average pay. Red = rose more.)",
                            "paycheck", f"{month}-payvs")
    caption += f"\n\nSource: BLS average hourly earnings and Consumer Price Index (not seasonally adjusted).\n{DISCLAIMER}\n👉 Follow @paycheck_math\n{TAGS}"
    return "payvs", hook, mp4, cover, caption


def _gas(out_dir, month, rep):
    D.check_series(rep, ["APU000074714"])
    d, v = D.latest("APU000074714")
    ya = D.year_ago_checked(rep, "APU000074714")[1]
    ch = _pct(v, ya)
    up = ch > 0
    hook = (f"Gas is {'up' if up else 'down'} {abs(ch):.0f}%", "from a year ago", "red" if up else "")
    who = {"abbr": "GAS", "color": GOLD, "name": f"U.S. average, {d:%B}"}
    yd = date(d.year - 1, d.month, 1)
    items = [{"label": "A year ago", "sub": f"{yd:%B %Y}", "value": ya, "icon": "gas", "value_label": f"${ya:.2f}", "color": BLUE},
             {"label": "Now", "sub": f"{d:%B %Y}", "value": v, "icon": "gas", "value_label": f"${v:.2f}",
              "color": UP_RED if up else DOWN_GREEN}]
    mp4, cover = make_reel(out_dir, "reel_gas", hook, lambda p: L.bars(
        "A Fill-Up Now Costs {hl}", f"${v * 15:.0f}",
        f"15-gallon tank of regular, U.S. average · was ${ya * 15:.0f} a year ago", items,
        f"BLS, {d:%b %Y}", p=p, hl_color=UP_RED if up else DOWN_GREEN), "Gas prices", f"gas-{month}")
    caption = with_question(f"Regular gas averaged ${v:.2f}/gallon in {d:%B}, {'up' if up else 'down'} {abs(ch):.0f}% from ${ya:.2f} a year ago ⛽\n\nA 15-gallon fill-up: ${v * 15:.0f} vs ${ya * 15:.0f}.",
                            "prices", f"{month}-gas", item="gas")
    caption += f"\n\nSource: BLS average price data, unleaded regular.\n{DISCLAIMER}\n👉 Follow @paycheck_math\n#gasprices {TAGS}"
    return "gas", hook, mp4, cover, caption


# Single-item trend lines: (series, name, unit text, value format, up_is_good)
TRENDS = [
    ("APU0000708111", "Eggs", "Dozen eggs", lambda v: f"${v:.2f}", False),
    ("APU0000703112", "Ground beef", "Ground beef, per lb", lambda v: f"${v:.2f}", False),
    ("APU0000717311", "Coffee", "Coffee, per lb", lambda v: f"${v:.2f}", False),
    ("APU0000709112", "Milk", "Milk, per gallon", lambda v: f"${v:.2f}", False),
    ("APU0000702111", "Bread", "White bread, per lb", lambda v: f"${v:.2f}", False),
    ("APU000072610", "Electricity", "Electricity, per kWh", lambda v: f"{v * 100:.1f}¢", False),
    ("CES0500000003", "Hourly pay", "Average hourly pay (private sector)", lambda v: f"${v:.2f}", True),
    ("APU0000704111", "Bacon", "Bacon, sliced, per lb", lambda v: f"${v:.2f}", False),
    ("APU0000712311", "Tomatoes", "Tomatoes, per lb", lambda v: f"${v:.2f}", False),
    ("APU0000701111", "Flour", "Flour, per lb", lambda v: f"${v:.2f}", False),
    ("APU000072620", "Natural gas", "Utility (piped) gas, per therm", lambda v: f"${v:.2f}", False),
]


TREND_ICON = {"Eggs": "egg", "Ground beef": "beef", "Coffee": "coffee", "Milk": "milk", "Bread": "bread",
              "Electricity": "bulb", "Hourly pay": "pay", "Bacon": "bacon", "Tomatoes": "cart", "Flour": "bread",
              "Natural gas": "house"}
PAST = ("#BFDBFE", "#93C5FD", "#60A5FA", "#3B82F6", "#2563EB")      # earlier years: light → deeper blue


def yearly(sid, end, years=5):
    """The same month (weekly mortgage data: the same week, within 7 days) in each of the last `years` years,
    oldest first. Skips the post (NoContent) if BLS has a gap in any of those months."""
    pts = []
    for k in range(years - 1, -1, -1):
        target = date(end.year - k, end.month, min(end.day, 28))
        got = D.value_on_or_before(sid, target)
        ok = got is not None and (abs((target - got[0]).days) <= 7 if sid == "MORTGAGE30"
                                  else (got[0].year, got[0].month) == (target.year, target.month))
        if not ok:
            raise NoContent(f"{D.SERIES[sid][0]}: no value for {target:%b %Y}, so no clean year-by-year bars")
        pts.append(got)
    return pts


def yearly_items(pts, fmt, icon, up_good):
    """Bars for yearly(): earlier years in blues, this year red/green by its move vs. a year ago."""
    (_, last), (_, prev) = pts[-1], pts[-2]
    good = (last > prev) == up_good if last != prev else True
    pal = PAST[len(PAST) - len(pts) + 1:] if len(pts) <= len(PAST) else PAST
    return [{"label": f"{d:%Y}", "sub": f"{d:%b}" if k < len(pts) - 1 else f"{d:%b} · now", "value": v,
             "icon": icon, "value_label": fmt(v), "color": (DOWN_GREEN if good else UP_RED) if k == len(pts) - 1 else pal[k]}
            for k, (d, v) in enumerate(pts)]


def _trend_format(sid, name, unit, fmt, up_good):
    def build(out_dir, month, rep):
        D.check_series(rep, [sid])
        d, v = D.latest(sid)
        ya = D.year_ago_checked(rep, sid)
        ch = _pct(v, ya[1])
        if round(abs(ch)) < 1:
            raise NoContent(f"{name} barely moved ({ch:+.1f}%); an 'up 0%' headline isn't worth a post.")
        good = (ch > 0) == up_good
        pts = yearly(sid, d)                      # owner, Oct 31: bar charts only, no line charts
        rep.require(pts[-2] == ya, f"{name}: last-year bar is the checked year-ago value", f"{pts[-2]} vs {ya}")
        items = yearly_items(pts, fmt, TREND_ICON.get(name, "prices"), up_good)
        hook = (f"{name} {'up' if ch > 0 else 'down'} {abs(ch):.0f}%", "in one year", "" if good else "red")
        word = f"{'Up' if ch > 0 else 'Down'} {abs(ch):.0f}%"
        mp4, cover = make_reel(out_dir, f"reel_trend_{name.lower().replace(' ', '_')}", hook, lambda p: L.bars(
            f"{name} {{hl}}", word, f"{unit} · U.S. average, every {d:%B}", items, f"BLS, {d:%b %Y}",
            p=p, hl_color=DOWN_GREEN if good else UP_RED), "Trend", f"trend-{sid}-{month}")
        first = pts[0]
        caption = with_question(
            f"{unit}: {fmt(v)} in {d:%B %Y}, {'up' if ch > 0 else 'down'} {abs(ch):.0f}% from {fmt(ya[1])} a year ago "
            f"{'📈' if ch > 0 else '📉'}\n\nEvery {d:%B}:\n" + "\n".join(f"{dd:%Y}: {fmt(x)}" for dd, x in pts)
            + f"\n\nThat's {'up' if v >= first[1] else 'down'} {abs(_pct(v, first[1])):.0f}% since {first[0]:%B %Y}.",
            "paycheck" if up_good else "prices", f"{month}-trend-{sid}", item=name.lower())
        caption += f"\n\nSource: U.S. Bureau of Labor Statistics.\n{DISCLAIMER}\n👉 Follow @paycheck_math\n{TAGS}"
        return f"trend_{name.lower().replace(' ', '_')}", hook, mp4, cover, caption, abs(ch)
    build.__name__ = f"_trend_{name.lower().replace(' ', '_')}"
    return build


# Jarvis Nov 9: single-item trend Reels retired from the rotation (9 posts, ~78 reach, 2.1 s avg watch vs ~110-118 for
# minutes-of-work/groceries and 1,000-13,000 for Find Your State). TRENDS/_trend_format kept so they can come back.
FORMATS = [_pay_vs_prices, _groceries, _price_drops, _minutes, _gas]


def _yoy_size(fmt):
    """Most dramatic trend first (bigger moves get more attention)."""
    name = fmt.__name__
    for sid, n, *_ in TRENDS:
        if name.endswith(n.lower().replace(" ", "_")):
            try:
                return abs(_pct(D.latest(sid)[1], D.year_ago(sid)[1]))
            except Exception:
                return 0
    return 999   # the core chart formats always go first


def reel_monthly(out_dir, posted=None):
    """Posts the next not-yet-posted format for the latest BLS month; skips once all are used."""
    month = D.latest("CUUR0000SA0")[0]
    posted = posted or {}
    fresh = _cpi_is_new(month, posted)
    for fmt in ([_release] if fresh else []) + sorted(FORMATS, key=_yoy_size, reverse=True):
        name = fmt.__name__.strip("_")
        key = f"{month:%Y-%m}-reel-{name}"
        if key in posted:
            continue
        rep = C.Report(name)
        try:
            _, hook, mp4, cover, caption, *_ = fmt(os.path.join(out_dir), month, rep)
        except NoContent:
            continue          # this format doesn't apply this month (e.g. nothing got cheaper)
        return _post(key, mp4, cover, caption, rep)
    raise NoContent(f"All monthly formats for {month:%B %Y} already posted; waiting for new BLS data.")


# ---------------------------------------------------------------- release day: react the morning BLS publishes

RELEASE_ROWS = [("CUUR0000SA0", "Overall prices"), ("CUUR0000SEHA", "Rent"), ("CUUR0000SAF11", "Groceries"),
                ("APU000074714", "Gas"), ("APU000072610", "Electricity")]


def _yoy(rep, sid):
    return _pct(D.latest(sid)[1], D.year_ago_checked(rep, sid)[1])


def _release(out_dir, month, rep):
    """'Just released' inflation post for a brand-new CPI month (first post of the month, see reel_monthly)."""
    D.check_series(rep, [sid for sid, _ in RELEASE_ROWS])
    for sid, name in RELEASE_ROWS:
        rep.require(D.latest(sid)[0] == month, f"{name}: same month as the CPI release", f"latest {D.latest(sid)[0]}")
    rows = [(name, _yoy(rep, sid)) for sid, name in RELEASE_ROWS]
    cpi = rows[0][1]

    def sub(sid):            # real prices where BLS publishes them, so the % has something concrete behind it
        if not sid.startswith("APU"):
            return "vs. a year ago"
        f = (lambda x: f"{x * 100:.1f}¢") if sid == "APU000072610" else (lambda x: f"${x:.2f}")
        return f"{f(D.year_ago(sid)[1])} → {f(D.latest(sid)[1])}"
    shades = heat([v for _, v in rows])
    items = [{"label": n, "sub": sub(sid), "value": max(abs(v), 0.1), "icon": ICON[n],
              "value_label": f"{v:+.0f}%" if abs(v) >= 10 else f"{v:+.1f}%", "color": c}
             for (sid, _), (n, v), c in zip(RELEASE_ROWS, rows, shades)]
    up = cpi >= 0
    hook = (f"Prices {'up' if up else 'down'} {abs(cpi):.1f}%", "new numbers just out", "red" if up else "")
    mp4, cover = make_reel(out_dir, "reel_release", hook, lambda p: L.bars(
        f"Prices Are {{hl}} in a Year", f"{'Up' if up else 'Down'} {abs(cpi):.1f}%",
        f"Just released · {month:%B %Y} vs. a year ago", items,
        f"BLS CPI & average prices, {month:%b %Y}", p=p, hl_color=UP_RED if up else DOWN_GREEN), "Just released",
        f"release-{month}")
    lines = "\n".join(f"{'🔴' if v > 0 else '🟢'} {n}: {v:+.1f}%" for n, v in rows)
    biggest = max(rows[1:], key=lambda r: abs(r[1]))
    caption = with_question(
        f"🚨 New inflation numbers just came out: prices are {'up' if up else 'down'} {abs(cpi):.1f}% from a year ago "
        f"({month:%B %Y}).\n\nBiggest mover: {biggest[0].lower()}, {biggest[1]:+.1f}%.\n\n{lines}",
        "prices", f"{month}-release", item=biggest[0].lower())
    caption += (f"\n\n📤 Send this to whoever handles the bills in your house."
                f"\n\nSource: U.S. Bureau of Labor Statistics, Consumer Price Index and average prices "
                f"(not seasonally adjusted), {month:%B %Y}.\n{DISCLAIMER}\n👉 Follow @paycheck_math\n#inflation #cpi #costofliving #money")
    return "release", hook, mp4, cover, caption


def _payday(out_dir, rep):
    """Jobs-report morning: did average pay beat prices? Only in the window after a jobs report and before
    the matching CPI month is out (pay month newer than the latest CPI month)."""
    pay_m, cpi_m = D.latest("CES0500000003")[0], D.latest("CUUR0000SA0")[0]
    if pay_m <= cpi_m:
        raise NoContent("No fresh jobs report ahead of CPI right now.")
    ids = ["CES0500000003", "CUUR0000SA0", "CUUR0000SEHA", "CUUR0000SAF11"]
    D.check_series(rep, ids)
    pay = _yoy(rep, "CES0500000003")
    rows = [("Your pay", pay)] + [(n, _yoy(rep, sid)) for sid, n in RELEASE_ROWS[:3]]
    cpi = rows[1][1]
    items = [{"label": n, "sub": f"{(pay_m if n == 'Your pay' else cpi_m):%b %Y}", "value": max(abs(v), 0.1),
              "icon": ICON[n], "value_label": f"{v:+.0f}%" if abs(v) >= 10 else f"{v:+.1f}%",
              "color": "#22C55E" if n == "Your pay" else (DOWN_GREEN if v <= pay else UP_RED)} for n, v in rows]
    won = pay > cpi
    hook = (f"Pay {pay:+.1f}%", f"prices {cpi:+.1f}%", "" if won else "red")
    mp4, cover = make_reel(out_dir, "reel_payday", hook, lambda p: L.bars(
        f"Pay {{hl}}, Prices {cpi:+.1f}%", f"{pay:+.1f}%", f"Change vs. a year ago · new jobs report ({pay_m:%B %Y})", items,
        f"BLS, pay {pay_m:%b %Y} · prices {cpi_m:%b %Y}", p=p, hl_color=DOWN_GREEN if won else UP_RED),
        "Jobs report", f"payday-{pay_m}")
    lines = "\n".join(f"{'🟢' if (n == 'Your pay' or v <= pay) else '🔴'} {n}: {v:+.1f}%" for n, v in rows)
    gap = pay - cpi
    caption = with_question(
        f"🚨 New jobs report: average hourly pay is up {pay:.1f}% from a year ago ({pay_m:%B %Y}). "
        f"Prices are up {cpi:.1f}% (latest CPI, {cpi_m:%B %Y}). "
        + (f"Pay is winning by {gap:.1f} points 💪" if won else f"Prices are winning by {-gap:.1f} points 😬")
        + f"\n\n{lines}\n\n(Green = rose less than pay. Red = rose more.)",
        "paycheck", f"{pay_m}-payday")
    caption += (f"\n\n📤 Send this to someone who's due for a raise."
                f"\n\nSource: U.S. Bureau of Labor Statistics, average hourly earnings of all private employees "
                f"({pay_m:%B %Y}) and Consumer Price Index ({cpi_m:%B %Y}), not seasonally adjusted."
                f"\n{DISCLAIMER}\n👉 Follow @paycheck_math\n#jobsreport #paycheck #inflation #money")
    return f"{pay_m:%Y-%m}-reel-payday", mp4, cover, caption


def _cpi_is_new(month, posted):
    """A CPI month counts as 'just released' only if nothing for it has posted yet and it's recent."""
    started = any(k.startswith(f"{month:%Y-%m}-reel-") for k in (posted or {}))
    return not started and (date.today() - month).days <= 75


def reel_release(out_dir, posted=None):
    """Daily early-morning watch: posts the moment BLS publishes new CPI or jobs-report data."""
    month = D.latest("CUUR0000SA0")[0]
    if _cpi_is_new(month, posted):
        rep = C.Report("release")
        _, hook, mp4, cover, caption = _release(out_dir, month, rep)
        return _post(f"{month:%Y-%m}-reel-release", mp4, cover, caption, rep)
    rep = C.Report("payday")
    key, mp4, cover, caption = _payday(out_dir, rep)      # raises NoContent outside the window
    if key in (posted or {}):
        raise NoContent("Jobs-report post already made for this month.")
    return _post(key, mp4, cover, caption, rep)


# ---------------------------------------------------------------- monthly: find your state (share-first)

def reel_find_state(out_dir, posted=None):
    """All 50 states + DC on one screen, ranked by average weekly pay. Built for 'find your state, send it
    to a friend'. Posts once per BLS state data month; idles until the next release."""
    rep = C.Report("find_state")
    month, rows = D.check_state_pay(rep)
    if not rows:
        raise DataError("State pay data failed checks: " + "; ".join(i["detail"] for i in rep.blocked))
    key = f"{month:%Y-%m}-reel-find_state"
    if key in (posted or {}):
        # Jarvis Nov 2: the first Find Your State Reel reached 1,026 (other Reels ~30-120), so the slot no longer idles
        # between BLS releases. Nov 8: the rent edition hit 15,830 views; it now runs Wed + Sat, one Census edition each.
        outage = None
        for edition in EDITIONS:
            try:
                return edition(out_dir, posted)
            except NoContent:
                continue
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                # Dec 21: EIA answered 403, which stopped the ready edition behind it. A site being down only skips its
                # own edition; failed data checks (DataError) still stop the slot.
                print(f"{edition.__name__}: source down ({e}); trying the next edition")
                outage = e
        if outage:
            raise outage                      # nothing else to post: retry later instead of "every edition is posted"
        raise NoContent("Every Find Your State edition is posted; waiting for new BLS state pay or a new ACS year.")
    prelim = any(month in D.state_weekly_pay()[r["fips"]]["prelim"] for r in rows)
    items = []
    for k, r in enumerate(rows):
        yoy = r["yoy"]
        items.append({"label": r["name"], "value_label": f"${r['value']:,.0f}",
                      "note": "" if yoy is None else f"{yoy:+.1f}%",
                      "note_color": DOWN_GREEN if (yoy or 0) >= 0 else UP_RED,
                      "color": DOWN_GREEN if k < 10 else (UP_RED if k >= len(rows) - 10 else "#1F2937")})
    top, low = rows[0], rows[-1]
    gap = top["value"] - low["value"]
    save_ranks(out_dir, f"average weekly pay ({month:%B %Y})", "",
               [(r["fips"], f"${r['value']:,.0f}/week") for r in rows])
    hook = ("Find your state", "average weekly pay")
    sub = f"Avg. weekly pay, pre-tax · {month:%b %Y} · % = vs. a year ago"
    mp4, cover = make_reel(out_dir, "reel_find_state", hook, lambda p: L.board(
        *BOARDS["find_state"], items, f"BLS, {month:%b %Y}{' (preliminary)' if prelim else ''}", p=p, hl_color=BLUE, cta=CTA,
        pill="FIND YOUR STATE", notes=(f"{month:%B %Y} · Small % = change from a year ago",)),
        "Find your state", f"states-{month}", hold=7.0, end_html=_ending("find_state"))
    medal = ["🥇", "🥈", "🥉", "4.", "5."]
    lines = "\n".join(f"{medal[k]} {r['name']}: ${r['value']:,.0f}/week" for k, r in enumerate(rows[:5]))
    bottom = "\n".join(f"{len(rows) - 2 + k}. {r['name']}: ${r['value']:,.0f}/week" for k, r in enumerate(rows[-3:]))
    caption = (f"Average weekly pay by state, {month:%B %Y} (private-sector jobs, before taxes) 💵\n\n"
               f"Highest:\n{lines}\n\nLowest:\n{bottom}\n\n"
               f"That's a ${gap:,.0f} gap every week between {top['name']} and {low['name']}.\n\n{COMMENT}")
    caption += (f"\n\n📤 Send this to someone in {low['name']}."
                f"\n\nSource: U.S. Bureau of Labor Statistics, State and Metro Area Employment (CES): average weekly "
                f"earnings of all employees, total private, not seasonally adjusted."
                f"{f' {month:%B %Y} figures are preliminary.' if prelim else ''}"
                f"\n{DISCLAIMER}\n👉 Follow @paycheck_math\n#paycheck #salary #wages {TAGS}")
    return _post(key, mp4, cover, caption, rep)


def _find_rent(out_dir, posted=None):
    """Find Your State, Census edition: the salary needed so the typical rent is 30% of pay, all 50 states + DC.
    Same board as the BLS pay Reel. Every state's rent is checked in pm.data (two Census tables agree,
    plausible range, realistic move vs. last year)."""
    rep = C.Report("find_rent")
    year, rent, us_rent = D.acs_states(rep, "rent")
    if not rent:
        raise DataError("Census rent data failed checks: " + "; ".join(i["detail"] for i in rep.blocked))
    key = f"acs{year}-reel-find_rent"
    if key in (posted or {}):
        raise NoContent("Find Your State (pay and rent) already posted; waiting for new BLS state data.")
    need = sorted(((f, v * 12 / 0.30) for f, v in rent.items()), key=lambda kv: -kv[1])
    us = us_rent * 12 / 0.30
    save_ranks(out_dir, "the salary you'd need for the typical rent to be 30% of your pay", f"${us / 1e3:,.0f}K",
               [(f, f"${v / 1e3:,.0f}K") for f, v in need])
    items = [{"label": D.STATES[f][0], "value_label": f"${v / 1e3:,.0f}K", "note": f"${v / 2080:.0f}/hr",
              "color": UP_RED if k < 10 else (DOWN_GREEN if k >= len(need) - 10 else "#1F2937")}
             for k, (f, v) in enumerate(need)]
    (tf, tv), (bf, bv) = need[0], need[-1]
    hook = ("Find your state", "salary to afford rent")
    sub = f"Pay so the typical rent is 30% of income · {year} · /hr = full-time"
    mp4, cover = make_reel(out_dir, "reel_find_rent", hook, lambda p: L.board(
        *BOARDS["find_rent"], items, f"U.S. Census Bureau, ACS {year}", p=p, hl_color=UP_RED, flip=True, pill="FIND YOUR STATE",
        notes=(sub,)), "Find your state", f"rent-{year}", hold=7.0, end_html=_ending("find_rent"))
    medal = ["🥇", "🥈", "🥉", "4.", "5."]
    lines = "\n".join(f"{medal[k]} {D.STATES[f][0]}: ${v:,.0f}/year" for k, (f, v) in enumerate(need[:5]))
    bottom = "\n".join(f"{len(need) - 2 + k}. {D.STATES[f][0]}: ${v:,.0f}/year" for k, (f, v) in enumerate(need[-3:]))
    caption = (f"The salary you'd need so the typical rent is 30% of your pay, by state ({year}) 🏠\n\n"
               f"Highest:\n{lines}\n\nLowest:\n{bottom}\n\n"
               f"U.S.: ${us:,.0f}/year (${us / 2080:.0f}/hour) for a typical rent of ${us_rent:,.0f}/month.\n\n{COMMENT}")
    caption += (f"\n\n📤 Send this to a friend who's apartment hunting."
                f"\n\nSource: U.S. Census Bureau, American Community Survey {year} 1-year estimates (median gross rent, "
                f"50 states + DC). Math: rent × 12 ÷ 30%, the common rule of thumb; hourly = salary ÷ 2,080 hours."
                f"\n{DISCLAIMER}\n👉 Follow @paycheck_math\n#rent #salary {TAGS}")
    return _post(key, mp4, cover, caption, rep)


# ---------------------------------------------------------------- Find Your State: more editions (Nov 8)
# Owner, Nov 8: the Find Your State Reels get "a ton of views" (rent edition 15,830 views, 7,749 reached, 12.3 s
# average watch; every other format ~50-130 views). Same board, new verified state measures, twice a week.

# Nov 10: Meta only lets our (development-mode) app read comments from its testers, so auto-replies can't see real
# comments yet. Ask for comments without promising a reply; restore the promise once comment access is approved.
# Dec 4: the Meta app is Live and can read every comment (12 of 12 on the rent board), so the reply promise is back.
CTA = "Comment your state · we'll reply with its rank"
COMMENT = "💬 Comment your state and we'll reply with its rank! Higher or lower than you expected?"
# The teaser each edition gets in the caption of the one before it. Series order = EDITIONS (SERIES is set below it).
DAYS = "Monday and Wednesday"   # Dec 21: Sunday's board became a second weekly scatter
SCATTER_DAYS = "Thursday and Sunday"
NEXT_UP = {"reel_find_home": "which state needs the biggest salary to buy a home?",
           "reel_find_income": "which state has the highest household income?",
           "reel_find_years": "where a home costs the most years of pay.",
           "reel_find_burden": "where rent eats the biggest share of renters' pay.",
           "reel_find_homevalue": "where the typical home is worth the most.",
           # Nov 16: every edition has a teaser (the Nov 14 editions had none, so the "next" line skipped them)
           "reel_find_owncost": "what homeowners with a mortgage really pay each month.",
           "reel_find_proptax": "where the property tax bill is the biggest.",
           "reel_find_percapita": "which state has the highest income per person?",
           "reel_find_earnings": "what the typical worker earns in every state.",
           "reel_find_paygap": "what women working full-time earn for every $1 men earn.",
           "reel_find_minhours": "how many hours a week at minimum wage it takes to afford a 2-bedroom.",
           "reel_find_power": "what you pay for electricity in every state.",
           "reel_find_rentwage": "the hourly pay you need to rent a 2-bedroom.",
           # Dec 7: then vs now (years of pay for a home, 2000 vs today) goes between rentwage and dollar
           "reel_find_thennow": "what a home cost in years of pay in 2000 vs. today.",
           "reel_find_dollar": "what $100 is really worth in every state.",
           "reel_find_sixfig": "how many households make six figures in every state.",
           "reel_find_commute": "how long the average commute is in every state.",
           "reel_find_paidoff": "where the most homes have no mortgage.",
           "reel_find_minwage": "every state's minimum wage on January 1.",
           "reel_find_bite": "what share of income goes to owning a home.",
           "reel_find_under25": "how many households live on under $25K a year.",
           "reel_find_ownrent": "how much more owning costs than renting."}


# Dec 29 (owner: "Lets just make them extra clear"): every board used to be titled "Find Your State", so the biggest words on the
# card never said what was ranked. Now: (title, highlighted words, what the number means). Every edition needs an entry.
BOARDS = {
    "find_state": ("Average {hl}\nin Every State", "Weekly Pay", "Private-sector jobs, full- and part-time, before taxes"),
    "find_rent": ("The Salary You Need\nto {hl}", "Afford Rent", "So the typical rent is 30% of your pay before taxes"),
    "find_home": ("The Salary You Need\nto {hl}", "Buy a Home", "Typical home, 20% down. Property tax and insurance not included"),
    "find_income": ("Typical {hl}\nin Every State", "Household Income", "The middle household, before taxes: half make more, half make less"),
    "find_years": ("How Many {hl}\na Home Costs", "Years of Pay", "Typical home price ÷ typical household income before taxes"),
    "find_owncost": ("What {hl}\nPay Every Month", "Homeowners", "With a mortgage. Includes property tax, insurance and utilities"),
    "find_burden": ("Share of Income\nThat Goes to {hl}", "Rent", "The middle renter household. Rent includes utilities"),
    "find_proptax": ("The Typical Yearly\n{hl}", "Property Tax Bill", "The bill in dollars, not the rate. Half pay more, half pay less"),
    "find_paygap": ("What Women Earn\nfor Every {hl}", "$1 Men Earn", "Full-time, year-round workers, before taxes"),
    "find_earnings": ("What the {hl}\nEarns in a Year", "Typical Worker", "Everyone who worked, full- or part-time, before taxes"),
    "find_homevalue": ("What the {hl}\nIs Worth", "Typical Home", "The middle home: half are worth more, half are worth less"),
    "find_percapita": ("Income {hl}\nin Every State", "Per Person", "All income ÷ everyone, kids included, before taxes"),
    "find_minhours": ("Weekly Hours at Minimum\nWage to {hl}", "Rent a 2-Bedroom", "So rent is 30% of pay before taxes"),
    "find_power": ("What {hl}\nCosts at Home", "Electricity", "Average price per kilowatt-hour, in cents"),
    "find_rentwage": ("The Hourly Pay You Need\nto {hl}", "Rent a 2-Bedroom", "Working full-time, so rent is 30% of pay before taxes"),
    "find_thennow": ("{hl} to Buy\na Home: 2000 vs Now", "Years of Pay", "Typical home price ÷ typical household income before taxes"),
    "find_dollar": ("What {hl}\nIs Really Worth", "$100", "Based on local prices. More than $100 = cheaper than average"),
    "find_sixfig": ("Households Making\n{hl}", "$100K or More", "Share of all households, everyone's income combined, before taxes"),
    "find_commute": ("The Average\n{hl}", "Commute to Work", "One way, in minutes. Working from home isn't counted"),
    "find_paidoff": ("Homes With\n{hl}", "No Mortgage", "Share of homes lived in by their owner"),
    "find_minwage": ("{hl}\non January 1, 2027", "Minimum Wage", "Statewide rate. Some cities are higher. + = raise that day"),
    "find_bite": ("Share of Income That\nGoes to {hl}", "Owning a Home", "With a mortgage. Includes property tax, insurance and utilities"),
    "find_under25": ("Households Living on\n{hl}", "Under $25K a Year", "Share of all households, before taxes, retirees included"),
    "find_ownrent": ("How Much More It Costs\nto {hl}", "Own Than Rent", "Per month, home with a mortgage vs. rent. Both include utilities"),
}
SCATTER_TOPICS = {"scatter_home": "Income vs. Home Prices", "scatter_rent": "Pay vs. Rent", "scatter_owncost": "Income vs. the Cost of Owning",
                  "scatter_commute": "Pay vs. Commute", "scatter_proptax": "Income vs. Property Tax",
                  "scatter_prices": "Income vs. Local Prices", "scatter_own": "Income vs. Homeownership"}


def _topic(name):
    return SCATTER_TOPICS.get(name) or BOARDS[name][0].replace("{hl}", BOARDS[name][1]).replace("\n", " ")


def up_next(name, today=None):
    """(topic, "New state charts Mon, Wed, Thu & Sun") for the chart after `name`: the first unposted edition in the next
    scheduled slot. Read from the live schedule and posted.json, so the Reel never teases something that already ran."""
    import json
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    from .schedule import JOBS
    today = today or datetime.now(ZoneInfo("America/Los_Angeles")).date()
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "posted.json")) as fh:
            done = {k.split("-reel-", 1)[1] for k in json.load(fh) if "-reel-" in k}
    except (OSError, ValueError):
        done = set()
    done.add(name)
    fam = {"reel_find_state": [f.__name__[1:] for f in EDITIONS], "reel_scatter": [f.__name__[1:] for f in SCATTER_EDITIONS]}
    jobs = [j for j in JOBS if j.live and j.builder in fam]
    days = sorted({d for j in jobs for d in j.days})
    names = [("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[d] for d in days]
    when = "New state charts " + (", ".join(names[:-1]) + " & " + names[-1] if len(names) > 1 else "every week")
    for n in range(1, 15):
        for j in jobs:
            if (today + timedelta(days=n)).weekday() in j.days:
                nxt = next((e for e in fam[j.builder] if e not in done), None)
                if nxt:
                    return _topic(nxt), when
    return "Another way to compare every state", when


def _ending(name):
    topic, when = up_next(name)
    return lambda p: L.ending(topic, when, p)


def _state_board(out_dir, rep, key, name, hook_line, rows, fmt, note, sub, source, flip, caption_head, us_line,
                 method, share, tags, seed, what="", us_val="", board_fmt=None, top_label="Highest", bottom_label="Lowest", tied_low=""):
    """rows: [(fips, value)] sorted high → low. Top 10 colored red (flip) or green, bottom 10 the other way.
    what/us_val feed the comment replies (pm/comments.py): '#3 of 51 for <what>, at $X. U.S.: <us_val>'.
    tied_low (Dec 21): many states share the lowest value (minimum wage): ties share a rank, replies give the state's value
    instead of a rank, and this line replaces the bottom three in the caption."""
    ask = "rate" if tied_low else "rank"
    title, hl_, defn = BOARDS[name.replace("reel_", "", 1)]
    save_ranks(out_dir, what or hook_line, us_val, [(f, fmt(v)) for f, v in rows], norank=bool(tied_low))
    hi, lo = (UP_RED, DOWN_GREEN) if flip else (DOWN_GREEN, UP_RED)
    items = [{"label": D.STATES[f][0], "value_label": (board_fmt or fmt)(v), "note": note(f, v) if note else "",
              "color": hi if k < 10 else (lo if k >= len(rows) - 10 else "#1F2937")} for k, (f, v) in enumerate(rows)]
    if tied_low:
        for it, (f, v) in zip(items, rows):
            it["rank"] = 1 + sum(x > v for _, x in rows)
            it["color"] = lo if v == rows[-1][1] else hi if it["rank"] <= 10 else "#1F2937"
    mp4, cover = make_reel(out_dir, name, ("Find your state", hook_line), lambda p: L.board(
        title, hl_, defn, items, source, p=p, hl_color=UP_RED if flip else BLUE, flip=flip, cta=CTA.replace("rank", ask),
        pill="FIND YOUR STATE", notes=(f"U.S.: {us_val} · Ranked highest to lowest" if us_val else "Ranked highest to lowest",)),
        "Find your state", seed, hold=7.0, end_html=_ending(name.replace("reel_", "", 1)))
    medal = ["🥇", "🥈", "🥉", "4.", "5."]
    top = "\n".join(f"{medal[k]} {D.STATES[f][0]}: {fmt(v)}" for k, (f, v) in enumerate(rows[:5]))
    bottom = "\n".join(f"{len(rows) - 2 + k}. {D.STATES[f][0]}: {fmt(v)}" for k, (f, v) in enumerate(rows[-3:])) if not tied_low else tied_low
    caption = f"{caption_head}\n\n{top_label}:\n{top}\n\n{bottom_label}:\n{bottom}\n\n{us_line}\n\n{COMMENT.replace('rank', ask)}"
    # Jarvis Nov 9: series cliffhanger (conversion test): name the next edition so there's a reason to follow.
    nxt = SERIES[SERIES.index(name) + 1] if name in SERIES[:-1] else None
    follow = (f"👀 Next in the series: {NEXT_UP[nxt]} New state ranking every {DAYS}. Follow so you don't miss it."
              if nxt else f"🔁 A new state ranking every {DAYS}. Follow so you don't miss yours.")
    caption += (f"\n\n📤 {share}\n{follow}"
                f"\n\nSource: {method}{' These are survey estimates, so states very close together are effectively tied.' if key.startswith('acs') else ''}"
                f"\n{DISCLAIMER}\n👉 Follow @paycheck_math\n{tags} {TAGS}")
    return _post(key, mp4, cover, caption, rep)


def _acs_edition(name, posted, need):
    """(rep, year, {measure: (vals, us)}) for an edition, or NoContent if it's already posted this ACS year."""
    rep = C.Report(name)
    year = D.acs_year()
    if year is None:
        raise DataError("Census ACS data unreachable")
    if f"acs{year}-reel-{name}" in (posted or {}):
        raise NoContent(f"{name} already posted for ACS {year}")
    got = {}
    for m in need:
        y, vals, us = D.acs_states(rep, m)
        rep.require(y == year, f"{m}: same ACS year", f"{y} vs {year}")
        if not vals or not rep.ok:
            raise DataError(f"Census {m} data failed checks: " + "; ".join(i["detail"] for i in rep.blocked))
        got[m] = (vals, us)
    return rep, year, got


ACS_SRC = "U.S. Census Bureau, American Community Survey {} 1-year estimates (50 states + DC)."


def _find_home(out_dir, posted=None):
    """Salary needed to afford the typical home: median home value, 20% down, 30-year fixed at this week's average
    rate, principal + interest ≤ 28% of gross pay (the common lender rule of thumb). All assumptions in the caption."""
    rep, year, got = _acs_edition("find_home", posted, ["home"])
    D.check_series(rep, ["MORTGAGE30"])
    rate_day, rate = D.series("MORTGAGE30")[-1]
    home, us_home = got["home"]
    r = rate / 1200

    def pay(price):
        loan = price * 0.80
        return loan * r / (1 - (1 + r) ** -360)

    # self-check against the textbook case: $200,000 at 6% for 30 years is $1,199.10 a month
    r6 = 0.06 / 12
    rep.require(abs(200_000 * r6 / (1 - (1 + r6) ** -360) - 1199.10) < 0.01, "mortgage formula self-check", "formula off")
    need = sorted(((f, pay(v) * 12 / 0.28) for f, v in home.items()), key=lambda kv: -kv[1])
    for f, v in need:
        rep.require(30_000 <= v <= 700_000, f"{D.STATES[f][1]} home salary plausible", f"${v:,.0f}")
    us = pay(us_home) * 12 / 0.28
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_home", "reel_find_home", "salary to afford a home", need,
        lambda v: f"${v / 1e3:,.0f}K", lambda f, v: f"${v * 0.28 / 12:,.0f}/mo",
        f"Salary to afford the typical home · 20% down · {rate:.2f}%", f"Census ACS {year} · Freddie Mac",
        True, "The salary you'd need to afford the typical home, by state 🏡",
        f"U.S.: ${us:,.0f}/year for a typical ${us_home:,.0f} home (${pay(us_home):,.0f}/month).",
        ACS_SRC.format(year) + f" Median home value; 20% down; 30-year fixed at {rate:.2f}% (Freddie Mac weekly average, "
        f"{rate_day:%b} {rate_day.day}); principal + interest only (taxes and insurance add more); payment = 28% of gross pay.",
        "Send this to the friend who keeps saying they'll buy next year.", "#homebuying #mortgage", f"home-{year}", what="the salary to afford the typical home", us_val=f"${us / 1e3:,.0f}K")


def _find_income(out_dir, posted=None):
    rep, year, got = _acs_edition("find_income", posted, ["income"])
    inc, us = got["income"]
    rows = sorted(inc.items(), key=lambda kv: -kv[1])
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_income", "reel_find_income", "typical household income", rows,
        lambda v: f"${v / 1e3:,.0f}K", None, f"Median household income, before taxes · {year}", f"Census ACS {year}",
        False, f"Median household income by state ({year}) 💵", f"U.S.: ${us:,.0f}.",
        ACS_SRC.format(year) + " Median household income in the past 12 months, before taxes.",
        "Send this to someone who thinks they're underpaid.", "#income #salary", f"income-{year}", what="median household income", us_val=f"${us / 1e3:,.0f}K")


def _find_years(out_dir, posted=None):
    rep, year, got = _acs_edition("find_years", posted, ["home", "income"])
    (home, us_home), (inc, us_inc) = got["home"], got["income"]
    rows = sorted(((f, home[f] / inc[f]) for f in home if f in inc), key=lambda kv: -kv[1])
    rep.require(len(rows) == 51, "years: all 50 states + DC", f"{len(rows)}")
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_years", "reel_find_years", "years of pay to buy a home", rows,
        lambda v: f"{v:.1f} yrs", None, f"Typical home ÷ typical household income · {year}", f"Census ACS {year}",
        True, f"How many years of income the typical home costs, by state ({year}) 🏠",
        f"U.S.: {us_home / us_inc:.1f} years (${us_home:,.0f} home, ${us_inc:,.0f} income). Before taxes, spending nothing.",
        ACS_SRC.format(year) + " Median value of owner-occupied homes ÷ median household income.",
        "Send this to the friend who's saving for a house.", "#homebuying #housing", f"years-{year}", what="years of income to buy the typical home", us_val=f"{us_home / us_inc:.1f} yrs")


def _find_burden(out_dir, posted=None):
    rep, year, got = _acs_edition("find_burden", posted, ["burden"])
    b, us = got["burden"]
    rows = sorted(b.items(), key=lambda kv: -kv[1])
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_burden", "reel_find_burden", "share of pay that goes to rent", rows,
        lambda v: f"{v:.1f}%", None, f"Typical renter's rent as a share of their income · {year}", f"Census ACS {year}",
        True, f"How much of their income the typical renter spends on rent, by state ({year}) 😬",
        f"U.S.: {us:.1f}%. The usual rule of thumb is 30%.",
        ACS_SRC.format(year) + " Median gross rent as a percentage of household income (renters).",
        "Send this to your roommate.", "#rent #renting", f"burden-{year}", what="the share of income renters spend on rent", us_val=f"{us:.1f}%")


def _find_homevalue(out_dir, posted=None):
    rep, year, got = _acs_edition("find_homevalue", posted, ["home"])
    home, us = got["home"]
    rows = sorted(home.items(), key=lambda kv: -kv[1])
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_homevalue", "reel_find_homevalue", "typical home price", rows,
        lambda v: f"${v / 1e6:.2f}M" if v >= 1e6 else f"${v / 1e3:,.0f}K", None, f"Median home value · {year}",
        f"Census ACS {year}", True, f"What the typical home is worth, by state ({year}) 🏡", f"U.S.: ${us:,.0f}.",
        ACS_SRC.format(year) + " Median value of owner-occupied homes (owners' estimates).",
        "Send this to someone who's thinking about moving.", "#realestate #housing", f"homevalue-{year}", what="the typical home value", us_val=f"${us / 1e3:,.0f}K")


def _find_owncost(out_dir, posted=None):
    rep, year, got = _acs_edition("find_owncost", posted, ["owncost"])
    v, us = got["owncost"]
    rows = sorted(v.items(), key=lambda kv: -kv[1])
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_owncost", "reel_find_owncost", "what homeowners pay each month", rows,
        lambda x: f"${x:,.0f}", None, f"Typical monthly cost for homeowners with a mortgage · {year}", f"Census ACS {year}",
        True, f"What homeowners with a mortgage actually pay each month, by state ({year}) 🏠",
        f"U.S.: ${us:,.0f}/month. Includes the mortgage, property taxes, insurance, utilities and condo fees where they apply.",
        ACS_SRC.format(year) + " Median selected monthly owner costs, housing units with a mortgage.",
        "Send this to the friend who says renting is throwing money away.", "#homeowner #mortgage", f"owncost-{year}",
        what="monthly costs for homeowners with a mortgage", us_val=f"${us:,.0f}")


def _find_proptax(out_dir, posted=None):
    rep, year, got = _acs_edition("find_proptax", posted, ["proptax"])
    v, us = got["proptax"]
    rows = sorted(v.items(), key=lambda kv: -kv[1])
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_proptax", "reel_find_proptax", "the typical property tax bill", rows,
        lambda x: f"${x:,.0f}", None, f"Typical yearly property tax bill · {year}", f"Census ACS {year}",
        True, f"The typical yearly property tax bill, by state ({year}) 🧾", f"U.S.: ${us:,.0f}/year.",
        ACS_SRC.format(year) + " Median real estate taxes paid, owner-occupied homes.",
        "Send this to someone who's thinking about moving states.", "#propertytax #taxes", f"proptax-{year}",
        what="the typical property tax bill", us_val=f"${us:,.0f}")


def _find_percapita(out_dir, posted=None):
    rep, year, got = _acs_edition("find_percapita", posted, ["percapita"])
    v, us = got["percapita"]
    rows = sorted(v.items(), key=lambda kv: -kv[1])
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_percapita", "reel_find_percapita", "income per person", rows,
        lambda x: f"${x / 1e3:,.0f}K", None, f"Income per person, before taxes · {year}", f"Census ACS {year}",
        False, f"Income per person by state ({year}) 💵",
        f"U.S.: ${us:,.0f}. That's total income divided by everyone, kids and retirees included.",
        ACS_SRC.format(year) + " Per capita income in the past 12 months.",
        "Send this to someone who thinks their state is the richest.", "#income #salary", f"percapita-{year}",
        what="income per person", us_val=f"${us / 1e3:,.0f}K")


# Order = most relatable first (rent posted Nov 7, home Nov 11). Nov 14: owner costs, property tax, per-person income
# added so three boards a week don't run dry before new BLS / ACS data.
def _find_earnings(out_dir, posted=None):
    """Nov 16 (Jarvis): median earnings per worker. Detailed table B20017 and profile DP03 must agree for every state."""
    rep, year, got = _acs_edition("find_earnings", posted, ["earnings"])
    v, us = got["earnings"]
    rows = sorted(v.items(), key=lambda kv: -kv[1])
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_earnings", "reel_find_earnings", "what the typical worker earns", rows,
        lambda x: f"${x / 1e3:,.0f}K", None, f"Median earnings per worker, before taxes · {year}", f"Census ACS {year}",
        False, f"What the typical worker earns, by state ({year}) 💼",
        f"U.S.: ${us:,.0f}. That's the middle worker (part-timers included): half earn more, half earn less.",
        ACS_SRC.format(year) + " Median earnings in the past 12 months, workers 16 and over with earnings.",
        "Send this to someone who thinks they're underpaid.", "#salary #paycheck", f"earnings-{year}",
        what="median earnings per worker", us_val=f"${us / 1e3:,.0f}K")


def _find_paygap(out_dir, posted=None):
    """Nov 23 (Jarvis): women's median full-time, year-round earnings per $1 of men's. Both medians must agree between
    the detailed table (B20017) and the profile (DP03) for every state; the ratio is computed from those checked values."""
    rep, year, got = _acs_edition("find_paygap", posted, ["men_ft", "women_ft"])
    (men, us_m), (women, us_w) = got["men_ft"], got["women_ft"]
    rows = sorted(((f, 100 * women[f] / men[f]) for f in men if f in women), key=lambda kv: -kv[1])
    rep.require(len(rows) == 51, "paygap: all 50 states + DC", f"{len(rows)}")
    odd = [D.STATES[f][1] for f, c in rows if not 55 <= c <= 110]
    rep.require(not odd, "paygap: cents per dollar plausible (55-110)", f"outside for {odd}")
    us_c = 100 * us_w / us_m
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_paygap", "reel_find_paygap", "women's pay per $1 men earn", rows,
        lambda v: f"{v:.0f}¢", None, f"Women's median full-time pay per $1 of men's · {year}", f"Census ACS {year}",
        False, f"What women working full-time earn for every $1 men earn, by state ({year}) 💵",
        f"U.S.: {us_c:.0f}¢ (women ${us_w:,.0f}, men ${us_m:,.0f}). Typical full-time paychecks before taxes, "
        "all jobs mixed together, not the same job side by side.",
        ACS_SRC.format(year) + " Median earnings in the past 12 months, full-time, year-round workers, women ÷ men.",
        "Send this to the person you always argue about money with.", "#paygap #salary", f"paygap-{year}",
        what="women's full-time pay per $1 of men's", us_val=f"{us_c:.0f}¢")


# ---- Nov 29 roundtable (owner: "Apply all"): new "your money" boards so Mon/Wed/Sat don't go idle after Dec 5.
_OOR = {}


def _oor(name, posted):
    rep = C.Report(name)
    if "data" not in _OOR:
        _OOR["data"] = D.housing_wage(rep)
    else:
        rep.add("pass", "oor: loaded and checked earlier this run")
    year, h, meta = _OOR["data"]
    if year is None or len(h) != 51:
        raise DataError("NLIHC Out of Reach data failed checks: " + "; ".join(i["detail"] for i in rep.blocked)[:300])
    if f"oor{year}-reel-{name}" in (posted or {}):
        raise NoContent(f"{name} already posted for Out of Reach {year}")
    return rep, year, h


OOR_SRC = ("National Low Income Housing Coalition, Out of Reach {}: the hourly wage needed to afford a 2-bedroom rental "
           "at HUD's Fair Market Rent without spending more than 30% of income (40 hours a week, 52 weeks).")


def _find_minhours(out_dir, posted=None):
    rep, year, h = _oor("find_minhours", posted)
    rows = [(f, d["hours"]) for f, d in h.items() if d.get("hours")]
    rep.require(len(rows) == 51, "oor: hours at minimum wage for every state", f"{len(rows)}")
    rows.sort(key=lambda kv: -kv[1])
    none = sum(1 for d in h.values() if d["minwage"] and d["minwage"] >= d["wage2"])
    return _state_board(
        out_dir, rep, f"oor{year}-reel-find_minhours", "reel_find_minhours", "hours at minimum wage to rent a 2-bedroom",
        rows, lambda x: f"{x:,.0f} hrs/wk", None, f"Weekly hours at minimum wage to afford a 2-bedroom · {year}",
        f"NLIHC Out of Reach {year}", True,
        f"How many hours a week you'd have to work at your state's minimum wage to afford a 2-bedroom rental ({year}) ⏰",
        f"A full-time job is 40 hours. At minimum wage, a 2-bedroom is affordable in {none} of the 50 states + DC.",
        OOR_SRC.format(year) + " Hours = that wage ÷ the state minimum wage × 40, as NLIHC publishes it.",
        "Send this to someone working two jobs.", "#minimumwage #rent", f"minhours-{year}",
        what="hours a week at minimum wage to afford a 2-bedroom", us_val="")


def _find_rentwage(out_dir, posted=None):
    rep, year, h = _oor("find_rentwage", posted)
    rows = sorted(((f, d["wage2"]) for f, d in h.items()), key=lambda kv: -kv[1])
    return _state_board(
        out_dir, rep, f"oor{year}-reel-find_rentwage", "reel_find_rentwage", "the hourly pay you need to rent a 2-bedroom",
        rows, lambda x: f"${x:,.2f}/hr", lambda f, v: f"${h[f]['fmr2']:,.0f}/mo", f"Hourly pay needed for a 2-bedroom · {year}",
        f"NLIHC Out of Reach {year}", True,
        f"The hourly wage you need to afford a 2-bedroom rental, by state ({year}) 🏠",
        "That's full-time pay, 40 hours a week, keeping rent at 30% of income.",
        OOR_SRC.format(year) + " Rent shown under each wage is HUD's 2-bedroom Fair Market Rent.",
        "Send this to the friend apartment hunting right now.", "#rent #housing", f"rentwage-{year}",
        what="the hourly pay needed to afford a 2-bedroom", us_val="")


def _find_power(out_dir, posted=None):
    rep = C.Report("find_power")
    per, e, (us_now, us_ago) = D.electricity_prices(rep)
    if len(e) != 51 or not rep.ok:
        raise DataError("EIA electricity data failed checks: " + "; ".join(i["detail"] for i in rep.blocked)[:300])
    key = f"eia{per.replace(' ', '')}-reel-find_power"
    if key in (posted or {}):
        raise NoContent("Electricity board already posted for this EIA release")
    rows = sorted(((f, v[0]) for f, v in e.items()), key=lambda kv: -kv[1])
    chg = lambda f, v: f"{(e[f][0] / e[f][1] - 1) * 100:+.0f}%"
    up = sum(1 for v in e.values() if v[0] > v[1])
    return _state_board(
        out_dir, rep, key, "reel_find_power", "what you pay for electricity", rows, lambda x: f"{x:.1f}¢",
        chg, f"Home electricity, cents per kWh · Jan-{per.split()[0][:3]} {per.split()[1]} · % = vs a year ago",
        f"EIA, Jan-{per.split()[0][:3]} {per.split()[1]}", True,
        f"What electricity costs at home, by state (January through {per}) ⚡",
        f"U.S.: {us_now:.1f}¢ per kWh, {(us_now / us_ago - 1) * 100:+.1f}% from a year ago. Prices are up from a year ago in {up} of 51 (the 50 states + DC).",
        f"U.S. Energy Information Administration, Electric Power Monthly, Table 5.6.B: average residential price, year to "
        f"date through {per} (each state checked as revenue ÷ sales).",
        "Send this to whoever controls the thermostat.", "#electricity #utilities", f"power-{per}",
        what="the price of home electricity", us_val=f"{us_now:.1f}¢/kWh")


def _find_dollar(out_dir, posted=None):
    """Dec 7 (Jarvis weekly review): what $100 really buys in each state, from BEA's price levels (U.S. = 100), checked
    against BEA's own price deflator table for every state (pm/data.py price_parities). $100 ÷ (price level / 100)."""
    rep = C.Report("find_dollar")
    year, p = D.price_parities(rep)
    if len(p) != 51 or not rep.ok:
        raise DataError("BEA price parity data failed checks: " + "; ".join(i["detail"] for i in rep.blocked)[:300])
    key = f"bea{year}-reel-find_dollar"
    if key in (posted or {}):
        raise NoContent("$100 board already posted for this BEA year")
    rows = sorted(((f, 10000 / v) for f, v in p.items()), key=lambda kv: -kv[1])
    lvl = lambda f, v: "≈ U.S. avg" if round(p[f] - 100) == 0 else f"prices {round(p[f] - 100):+d}%"
    return _state_board(
        out_dir, rep, key, "reel_find_dollar", "what $100 really buys", rows, lambda x: f"${x:,.2f}", lvl,
        f"What $100 buys vs the U.S. average · prices {year}", f"BEA {year}", False,
        f"What $100 is really worth in every state ({year}) 💵",
        "Same $100 bill, different prices. Where things cost less, it stretches further; where they cost more, it shrinks.",
        f"U.S. Bureau of Economic Analysis, Regional Price Parities {year} (all items, U.S. = 100): $100 ÷ the state's "
        "price level × 100. Each state's price level is checked against BEA's implicit regional price deflator table.",
        "Send this to the friend who keeps threatening to move.", "#moving #budget", f"dollar-{year}",
        what="what $100 really buys", us_val="$100.00")


def _find_sixfig(out_dir, posted=None):
    """Dec 14 (Jarvis weekly review): share of households making $100K+ a year, every state. Census income bins,
    every state matched against the data profile's three published $100K+ bins (pm/data.py SHARES 'sixfig')."""
    rep, year, v, us = _share_edition("find_sixfig", "sixfig", posted)
    rows = sorted(v.items(), key=lambda kv: -kv[1])
    top = D.STATES[rows[0][0]][0].rstrip(".")   # "D.C." would end the sentence with ".."
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_sixfig", "reel_find_sixfig", "households making six figures", rows,
        lambda x: f"{x:.1f}%", None, f"Share of households making $100K+ a year · {year}", f"Census ACS {year}",
        False, f"How many households make six figures in every state ({year}) 💵",
        f"U.S.: {us:.1f}% of households make $100,000 or more a year (household income before taxes, everyone in the "
        "home combined).",
        ACS_SRC.format(year) + " Household income in the past 12 months: households with $100,000 or more ÷ all "
        "households. Matches the Census data profile for every state.",
        f"Send this to someone in {top}.", "#salary #income", f"sixfig-{year}",
        what="the share of households making six figures", us_val=f"{us:.1f}%")


def _find_thennow(out_dir, posted=None):
    """Dec 7 (owner: "Yes, build it"): years of household income the typical home costs, 2000 vs now, every state,
    biggest jump first. Census 2000 SF3 (pm/data.py census2000, each median checked against its own brackets) and
    ACS (checked against the data profile). Each year's ratio uses that year's dollars, so inflation cancels out."""
    rep, year, got = _acs_edition("find_thennow", posted, ["home", "income"])
    (home, us_home), (inc, us_inc) = got["home"], got["income"]
    then, (us_v0, us_i0) = D.census2000(rep)
    if not rep.ok:
        raise DataError("Census 2000 checks failed: " + "; ".join(i["detail"] for i in rep.blocked))
    r = {f: (home[f] / inc[f] - then[f][0] / then[f][1], then[f][0] / then[f][1], home[f] / inc[f]) for f in then}
    rows = sorted(r.items(), key=lambda kv: -kv[1][0])
    rep.require(len(rows) == 51, "then vs now: all 50 states + DC", f"{len(rows)}")
    rep.require(all(1.0 <= v[1] <= 8 and 1.5 <= v[2] <= 12 for _, v in rows), "then vs now: ratios plausible", "")
    us0, us1 = us_v0 / us_i0, us_home / us_inc
    cheaper = [D.STATES[f][0] for f, v in rows if v[0] < 0]
    worse = "Not one state got cheaper." if not cheaper else f"{51 - len(cheaper)} of 51 got harder."
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_thennow", "reel_find_thennow",
        f"A home cost {us0:.1f} years of pay in 2000. Now {us1:.1f}", rows,
        lambda v: f"{v[1]:.1f} → {v[2]:.1f} years (+{v[0]:.1f})" if v[0] >= 0 else f"{v[1]:.1f} → {v[2]:.1f} years ({v[0]:.1f})",
        lambda f, v: f"+{v[0]:.1f} yrs" if v[0] >= 0 else f"{v[0]:.1f} yrs",
        f"Years of pay to buy the typical home, 2000 → {year}", f"Census 2000 & ACS {year}",
        True, f"In 2000, the typical home cost {us0:.1f} years of household income. In {year}: {us1:.1f}. {worse} 🏠😬",
        f"U.S.: {us0:.1f} → {us1:.1f} years (${us_v0:,} home ÷ ${us_i0:,} income in 2000; ${us_home:,.0f} ÷ ${us_inc:,.0f} now). "
        "Before taxes, spending nothing.",
        "U.S. Census Bureau. 2000: Census Summary File 3, median value of all owner-occupied homes ÷ median household "
        "income (income in 1999), each median checked against its own bracket table. " + ACS_SRC.format(year) +
        " Median home value ÷ median household income. Each year uses that year's dollars, so inflation cancels out.",
        "Send this to your parents.", "#housing #homebuying", f"thennow-{year}",
        what="years of pay to buy a home, 2000 vs now", us_val=f"{us0:.1f} → {us1:.1f} years",
        board_fmt=lambda v: f"{v[1]:.1f}→{v[2]:.1f}", top_label="Biggest jumps",
        bottom_label="Smallest jumps")


def _find_commute(out_dir, posted=None):
    """Dec 21 (Jarvis): average one-way commute, every state (pm/data.py commute: recomputed and matched to the profile)."""
    rep = C.Report("find_commute")
    year = D.acs_year()
    if year and f"acs{year}-reel-find_commute" in (posted or {}):
        raise NoContent(f"find_commute already posted for ACS {year}")
    year, v, us = D.commute(rep)
    if not v or not rep.ok:
        raise DataError("Commute checks failed: " + "; ".join(i["detail"] for i in rep.blocked)[:300])
    rows = sorted(v.items(), key=lambda kv: -kv[1])
    hrs = lambda m: m * 2 * 250 / 60
    top = D.STATES[rows[0][0]][0].rstrip(".")
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_commute", "reel_find_commute", "how long your commute really is", rows,
        lambda x: f"{x:.1f} min", None,
        f"Average one-way commute to work · {year}", f"Census ACS {year}", True,
        f"How long the average commute is in every state ({year}) 🚗",
        f"U.S.: {us:.1f} minutes each way. Both ways, 250 workdays a year, that's about {hrs(us):,.0f} hours a year getting to and from work.",
        ACS_SRC.format(year) + " Mean travel time to work, one way, workers 16 and over who don't work from home. "
        "Hours a year = minutes × 2 × 250 workdays ÷ 60.",
        f"Send this to someone stuck in traffic in {top}.", "#commute #work", f"commute-{year}",
        what="the longest average commute", us_val=f"{us:.1f} min", top_label="Longest", bottom_label="Shortest")


def _find_paidoff(out_dir, posted=None):
    """Dec 21 (Jarvis): share of owned homes with no mortgage, every state (matches the profile table)."""
    rep, year, v, us = _share_edition("find_paidoff", "paidoff", posted)
    rows = sorted(v.items(), key=lambda kv: -kv[1])
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_paidoff", "reel_find_paidoff", "homes with no mortgage", rows,
        lambda x: f"{x:.1f}%", None, f"Share of owned homes with no mortgage · {year}", f"Census ACS {year}", False,
        f"Share of homeowners with NO mortgage, by state ({year}) 🏠🔑",
        f"U.S.: {us:.1f}% of owner-occupied homes have no mortgage.",
        ACS_SRC.format(year) + " Mortgage status: owner-occupied homes without a mortgage ÷ all owner-occupied homes. "
        "Matches the Census data profile for every state.",
        "Send this to someone counting down their last payments.", "#mortgage #homeowner", f"paidoff-{year}",
        what="the share of owned homes with no mortgage", us_val=f"{us:.1f}%")


def _find_minwage(out_dir, posted=None):
    """Dec 21 (Jarvis): every state's minimum wage on Jan 1, 2027 (pm/data.py minimum_wage_2027). Posts Dec 28 - Jan 31."""
    key = "minwage2027-reel-find_minwage"
    if key in (posted or {}):
        raise NoContent("2027 minimum wage board already posted")
    if not date(2026, 12, 28) <= date.today() <= date(2027, 1, 31):
        raise NoContent("The 2027 minimum wage board runs Dec 28 - Jan 31")
    rep = C.Report("find_minwage")
    w = D.minimum_wage_2027(rep)
    if not rep.ok:
        raise DataError("Minimum wage checks failed: " + "; ".join(i["detail"] for i in rep.blocked)[:300])
    rows = sorted(((f, n) for f, (_, n) in w.items()), key=lambda kv: (-kv[1], D.STATES[kv[0]][0]))
    up = [f for f, (o, _) in w.items() if o]
    big = max(up, key=lambda f: w[f][1] - w[f][0])
    fed = sum(1 for _, n in w.values() if n == 7.25)
    post = _state_board(
        out_dir, rep, key, "reel_find_minwage", f"{len(up)} states get a raise January 1", rows, lambda x: f"${x:,.2f}",
        lambda f, x: f"+${x - w[f][0]:.2f}" if w[f][0] else "", "Minimum wage on January 1, 2027 · + = raise that day",
        "EPI, NLIHC, Nextep", False,
        f"The minimum wage goes up in {len(up)} states on January 1, 2027 💵",
        f"Biggest raise: {D.STATES[big][0]}, +${w[big][1] - w[big][0]:.2f} to ${w[big][1]:.2f}. New York City, Long Island and Westchester are $17.00; some other cities are higher too.",
        "state minimum wage rates in effect January 1, 2027, as listed by Nextep and checked for every state against a second "
        "source: the Economic Policy Institute's list of raises, NLIHC or Paycom. General statewide rate; small-employer, tipped and local rates can differ. Alaska goes to "
        "$15.00 on July 1, 2027.",
        "Send this to someone getting a raise.", "#minimumwage #payraise", "minwage-2027",
        what="the state minimum wage on January 1, 2027", us_val="$7.25 federal minimum",
        tied_low=f"{fed} states tied at the federal $7.25")
    # these rates come from payroll firms' lists, not the usual government releases
    post.caption = post.caption.replace("Data: official U.S. government & Freddie Mac releases. For information", "For information")
    return post


def _find_under25(out_dir, posted=None):
    """Dec 21 (Jarvis): share of households living on under $25K a year, every state (matches the profile's three bins)."""
    rep, year, v, us = _share_edition("find_under25", "under25", posted)
    rows = sorted(v.items(), key=lambda kv: -kv[1])
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_under25", "reel_find_under25", "households living on under $25K", rows,
        lambda x: f"{x:.1f}%", None, f"Share of households making under $25K a year · {year}", f"Census ACS {year}", True,
        f"How many households live on less than $25,000 a year, by state ({year})",
        f"U.S.: {us:.1f}% of households (income before taxes, everyone in the home combined, retirees included).",
        ACS_SRC.format(year) + " Household income in the past 12 months: households under $25,000 ÷ all households. "
        "Matches the Census data profile for every state.",
        "Send this to someone who'd be surprised by their state.", "#income #budget", f"under25-{year}",
        what="the share of households making under $25K", us_val=f"{us:.1f}%")


def _find_bite(out_dir, posted=None):
    """Dec 29: the fix a commenter asked for on the 291K-view chart (6 likes: "shouldn't the 'paycheck goes far' category be...
    the best fit line"). One number that already combines income and cost: the share of income owners with a mortgage spend
    on housing. Each state's median is checked against its own brackets (pm/data.py bite_check)."""
    rep, year, got = _acs_edition("find_bite", posted, ["bite"])
    v, us = got["bite"]
    D.bite_check(rep, year, v)
    if not rep.ok:
        raise DataError("Share-of-income checks failed: " + "; ".join(i["detail"] for i in rep.blocked)[:300])
    rows = sorted(v.items(), key=lambda kv: -kv[1])
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_bite", "reel_find_bite", "the share of income that goes to owning a home", rows,
        lambda x: f"{x:.1f}%", None, "", f"Census ACS {year}", True,
        f"How much of their income homeowners with a mortgage spend on housing, by state ({year}) 🏠 You asked for this one after our "
        "income vs. cost of owning chart.",
        f"U.S.: {us:.1f}% of household income.",
        ACS_SRC.format(year) + " Median monthly owner costs as a percentage of household income, homes with a mortgage. Costs = "
        "mortgage, property tax, insurance, utilities and fees. Income is before taxes.",
        "Send this to the friend who's house hunting.", "#homeowner #housing", f"bite-{year}",
        what="the share of income homeowners with a mortgage spend on housing", us_val=f"{us:.1f}%")


def _find_ownrent(out_dir, posted=None):
    """Dec 29 (Jarvis): monthly cost of owning with a mortgage minus rent, every state. Spin-off of the Dec 24 owning-cost
    scatter (291K views). Both medians match the Census profile (acs_states)."""
    rep, year, got = _acs_edition("find_ownrent", posted, ["owncost", "rent"])
    (own, us_own), (rent, us_rent) = got["owncost"], got["rent"]
    gap = {f: own[f] - rent[f] for f in own if f in rent}
    rep.require(len(gap) == 51, "owning minus rent: all 50 states + DC", f"{len(gap)}")
    rep.require(all(v > 0 for v in gap.values()), "owning costs more than renting in every state (the hook says so)", "")
    if not rep.ok:
        raise DataError("Owning vs rent checks failed: " + "; ".join(i["detail"] for i in rep.blocked)[:300])
    rows = sorted(gap.items(), key=lambda kv: -kv[1])
    return _state_board(
        out_dir, rep, f"acs{year}-reel-find_ownrent", "reel_find_ownrent", "how much more owning costs than renting", rows,
        lambda x: f"+${x:,.0f}/mo", None, f"Extra monthly cost: mortgage home vs renting · {year}", f"Census ACS {year}", True,
        f"How much more a home with a mortgage costs each month than renting, by state ({year}) 🏠",
        f"U.S.: ${us_own:,.0f} a month to own with a mortgage vs ${us_rent:,.0f} to rent. That's ${us_own - us_rent:,.0f} more.",
        ACS_SRC.format(year) + " Median monthly owner costs for homes with a mortgage (mortgage, property tax, insurance, "
        "utilities, fees) minus median gross rent (rent plus utilities). Owned homes are often bigger than rentals, and part "
        "of a mortgage payment builds equity, so this compares monthly bills, not which is the better deal.",
        "Send this to someone deciding whether to rent or buy.", "#renting #homebuying", f"ownrent-{year}",
        what="the extra monthly cost of owning with a mortgage vs renting", us_val=f"+${us_own - us_rent:,.0f}/mo",
        top_label="Biggest gap", bottom_label="Smallest gap")


# Nov 16: years moved up to keep the promise in Sat Nov 14's caption ("Next: where a home costs the most years of
# pay"); earnings added at the end. The "Next in the series" teaser follows this order.
# Nov 24 roundtable (owner: "Apply all"): "your money" topics win (paycheck 49.5K, home salary 29K, rent 28K, years
# 24K) and abstract ones flop (household income 2.5K, owner costs 1.9K). Property tax stays next because Mon Nov 23's
# caption promised it; then the pay gap (built to start arguments), typical worker pay, home values; income per
# person (the most abstract) goes last.
EDITIONS = [_find_rent, _find_home, _find_income, _find_years, _find_owncost, _find_burden, _find_proptax,
            _find_paygap, _find_earnings, _find_homevalue, _find_percapita, _find_minhours, _find_power, _find_rentwage, _find_thennow, _find_dollar,
            _find_sixfig,   # Dec 14 (Jarvis): six-figure households queued after dollar
            _find_commute, _find_paidoff, _find_minwage,   # Dec 21 (Jarvis): Dec 23, 28, 30
            _find_bite, _find_under25,   # Dec 29: Jan 4 (asked for in the comments), Jan 6
            _find_ownrent]   # Dec 29 (Jarvis): Jan 11
SERIES = ["reel" + f.__name__ for f in EDITIONS]
assert all(n in NEXT_UP for n in SERIES[1:]), "every Find Your State edition after the first needs a NEXT_UP teaser"
assert all(f.__name__[1:] in BOARDS for f in EDITIONS), "every Find Your State edition needs a plain title and definition in BOARDS"


# ---- Nov 20 (owner: "throw some charts on there that include maps of the US... color coded... most expensive states",
# "keep it focused on housing"): a US map Reel every Thursday at 5pm PT, replacing the mortgage-rate Reel (~120 views
# vs 20-29K for the state rankings). Every state's number is checked (pm/data.py acs_share / acs_states); the map's
# colors are rank groups of 10, so anyone can find their state at a glance.
MAP_HOT = [("#7F1D1D", "#fff"), ("#DC2626", "#fff"), ("#F97316", "#1F2937"), ("#FDBA74", "#1F2937"), ("#FEF3C7", "#1F2937")]
MAP_COOL = [("#1E3A8A", "#fff"), ("#2563EB", "#fff"), ("#60A5FA", "#1F2937"), ("#93C5FD", "#1F2937"), ("#DBEAFE", "#1F2937")]
MAP_DAYS = "Thursday"


def _map_post(out_dir, rep, year, name, vals, us, title, hl, sub, short, full, hot, hook_line, caption_head, us_line,
              method, share, tags, what, us_val):
    rows = sorted(vals.items(), key=lambda kv: -kv[1])
    rep.require(len(rows) == 51, f"{name}: all 50 states + DC", f"{len(rows)}")
    ranks = {f: k + 1 for k, (f, _) in enumerate(rows)}
    groups = [rows[0:10], rows[10:20], rows[20:30], rows[30:40], rows[40:51]]
    names = ("#1–10", "#11–20", "#21–30", "#31–40", "#41–51")
    pal = MAP_HOT if hot else MAP_COOL
    bins = [(pal[k][0], pal[k][1], names[k], f"{short(g[-1][1])}–{short(g[0][1])}") for k, g in enumerate(groups)]
    save_ranks(out_dir, what, us_val, [(f, full(v)) for f, v in rows])
    st = lambda f: D.STATES[f][0]
    top3 = [(st(f), full(v)) for f, v in rows[:3]]
    low3 = [(st(f), full(v)) for f, v in rows[::-1][:3]]
    mp4, cover = make_reel(out_dir, f"reel_{name}", ("Find your state", hook_line), lambda p: L.usmap(
        title, hl, sub, ranks, {f: short(v) for f, v in vals.items()}, bins, f"Census ACS {year}", p=p,
        hl_color=UP_RED if hot else BLUE, cta=CTA, top=top3, bottom=low3), "Find your state", f"{name}-{year}", hold=8.0)
    medal = ["🥇", "🥈", "🥉", "4.", "5."]
    top = "\n".join(f"{medal[k]} {st(f)}: {full(v)}" for k, (f, v) in enumerate(rows[:5]))
    bottom = "\n".join(f"{len(rows) - 2 + k}. {st(f)}: {full(v)}" for k, (f, v) in enumerate(rows[-3:]))
    caption = (f"{caption_head}\n\nHighest:\n{top}\n\nLowest:\n{bottom}\n\n{us_line}\n\n{COMMENT}"
               f"\n\n📤 {share}\n🔁 A new state map every {MAP_DAYS}, a state ranking every {DAYS}. Follow so you don't miss yours."
               f"\n\nSource: {method}\n{DISCLAIMER}\n👉 Follow @paycheck_math\n{tags} {TAGS}")
    return _post(f"acs{year}-reel-{name}", mp4, cover, caption, rep)


def _pct_short(v):
    return f"{v:.0f}%" if v >= 9.95 else f"{v:.1f}%"


def _share_edition(name, which, posted):
    rep = C.Report(name)
    year = D.acs_year()
    if year is None:
        raise DataError("Census ACS data unreachable")
    if f"acs{year}-reel-{name}" in (posted or {}):
        raise NoContent(f"{name} already posted for ACS {year}")
    y, vals, us = D.acs_share(rep, which)
    if not vals or not rep.ok or y != year:
        raise DataError(f"Census {which} shares failed checks: " + "; ".join(i["detail"] for i in rep.blocked))
    return rep, year, vals, us


def _map_million(out_dir, posted=None):
    rep, year, v, us = _share_edition("map_million", "million", posted)
    top = D.STATES[max(v, key=v.get)][0]
    return _map_post(
        out_dir, rep, year, "map_million", v, us, "Where {hl} Homes\nAre Most Common", "$1M+",
        f"Share of owned homes worth $1 million or more · {year}", _pct_short, lambda x: f"{x:.1f}%", True,
        "homes worth $1M+", f"Where million-dollar homes are most common: the share of owned homes worth $1M or more, "
        f"by state ({year}) 🏡💰", f"U.S.: {us:.1f}% of owned homes are worth $1 million or more.",
        ACS_SRC.format(year) + " Value of owner-occupied homes (owners' estimates): homes worth $1,000,000 or more ÷ all "
        "owner-occupied homes. Matches the Census data profile for every state.",
        f"Send this to someone in {top}.", "#realestate #housing", "the share of homes worth $1M+", f"{us:.1f}%")


def _map_rent30(out_dir, posted=None):
    rep, year, v, us = _share_edition("map_rent30", "rent30", posted)
    return _map_post(
        out_dir, rep, year, "map_rent30", v, us, "Where Rent Is\n{hl}", "Crushing",
        f"Share of renters paying 30%+ of their income on rent · {year}", _pct_short, lambda x: f"{x:.1f}%", True,
        "renters paying 30%+ on rent", f"Where rent is crushing: the share of renters who spend 30% or more of their "
        f"income on rent, by state ({year}) 😬",
        f"U.S.: {us:.1f}% of renters." + (" More than half are over the usual 30% rule of thumb." if us > 50 else ""),
        ACS_SRC.format(year) + " Gross rent as a percentage of household income, renter households where it can be "
        "computed: 30% or more ÷ all. Matches the Census data profile for every state.",
        "Send this to your roommate.", "#rent #renting", "the share of renters paying 30%+ of income on rent", f"{us:.1f}%")


def _map_own(out_dir, posted=None):
    rep, year, v, us = _share_edition("map_own", "own", posted)
    low = D.STATES[min(v, key=v.get)][0]
    return _map_post(
        out_dir, rep, year, "map_own", v, us, "Where Most People\n{hl} Their Home", "Own",
        f"Share of households that own their home · {year}", _pct_short, lambda x: f"{x:.1f}%", False,
        "who owns their home", f"Where people own their home vs. rent, by state ({year}) 🏠🔑",
        f"U.S.: {us:.1f}% of households own their home.",
        ACS_SRC.format(year) + " Housing tenure: owner-occupied homes ÷ all occupied homes. Matches the Census data "
        "profile for every state.", f"Send this to a renter in {low}.", "#homeownership #housing",
        "the share of households that own their home", f"{us:.1f}%")


def _map_rent(out_dir, posted=None):
    rep, year, got = _acs_edition("map_rent", posted, ["rent"])
    v, us = got["rent"]
    return _map_post(
        out_dir, rep, year, "map_rent", v, us, "What Rent Costs\nin {hl} State", "Every",
        f"Median monthly rent, utilities included · {year}",
        lambda x: f"${x / 1e3:.1f}K" if x >= 1000 else f"${x:.0f}", lambda x: f"${x:,.0f}", True, "what rent costs",
        f"What the typical rent costs in every state ({year}) 🏢", f"U.S.: ${us:,.0f}/month.",
        ACS_SRC.format(year) + " Median gross rent (contract rent plus utilities and fuels).",
        "Send this to someone who's thinking about moving.", "#rent #renting", "the typical monthly rent", f"${us:,.0f}")


def _map_years(out_dir, posted=None):
    rep, year, got = _acs_edition("map_years", posted, ["home", "income"])
    (home, us_home), (inc, us_inc) = got["home"], got["income"]
    v = {f: home[f] / inc[f] for f in home if f in inc}
    return _map_post(
        out_dir, rep, year, "map_years", v, us_home / us_inc, "{hl} of Pay to Buy\nthe Typical Home", "Years",
        f"Typical home ÷ typical household income · {year}", lambda x: f"{x:.1f}", lambda x: f"{x:.1f} years", True,
        "years of pay to buy a home", f"How many years of income the typical home costs, on the map ({year}) 🏠",
        f"U.S.: {us_home / us_inc:.1f} years (${us_home:,.0f} home, ${us_inc:,.0f} income). Before taxes, spending nothing.",
        ACS_SRC.format(year) + " Median value of owner-occupied homes ÷ median household income.",
        "Send this to the friend who's saving for a house.", "#homebuying #housing",
        "years of income to buy the typical home", f"{us_home / us_inc:.1f} yrs")


# New measures first (never posted as boards), then the best boards (rent, years) redrawn as maps.
MAP_EDITIONS = [_map_million, _map_rent30, _map_own, _map_rent, _map_years]


def reel_map(out_dir, posted=None):
    for edition in MAP_EDITIONS:
        try:
            return edition(out_dir, posted)
        except NoContent:
            continue
    raise NoContent("Every map edition is posted for this ACS year.")


# ------------------------------------------------------------------ every state on one chart (Thursdays, Dec 7)
# Owner, Dec 7: Paycheck Math is "kind of struggling... can we spice it up... maybe throw out a new type of chart"; on the
# scatter mockup: "I do like the idea... as long as we can just see everyone's state." Thursday maps peaked at 2.3K views
# (some under 200); SharpCharts' everyone-on-one-chart scatters do 15-43K. So Thursdays: every state as a dot, two
# numbers people feel, four corners that give the verdict. Every state is on the card, listed by corner in the caption,
# and "comment your state" replies with its two numbers (ranks.json: states ranked by pay vs home price).
SCATTER_CTA = "Comment your state · we'll reply with its numbers"


def _state_scatter(out_dir, posted, name, load, x, y, title, claim, emoji, defn, ask, share, method, tags, r=25, low_good=True):
    """Two numbers, every state. Rebuilt Dec 29 (owner: "some of the posts are confusing people... I dont want any ambiguity").
    What commenters tripped on, and the rule that answers it:
      - "misleading, and hard to read" (flipped axis)      -> up and right always mean a bigger number
      - "shouldn't 'paycheck goes far' be..." / "VT? Haha"  -> corners state facts (higher income, lower rent), no verdicts
      - Vermont won by about $1K of income                  -> a state inside the margin of error is gray, never a winner
      - "you are missing property taxes" / "my mortgage is" -> the card says what is counted (defn)
      - "DC is not a state"                                 -> "50 states + D.C.", and D.C. never counts toward the headline
    load() -> (rep, year, x values, U.S. x, y values, U.S. y, too-close set). x / y: dict(word, axis, fmt, tick, div, hi, lo)."""
    rep, year, xv, us_x, yv, us_y, close = load()
    both = [f for f in D.STATES if f in xv and f in yv]
    rep.require(len(both) == 51, f"{name}: all 50 states + DC have both numbers", f"{len(both)}")
    side = lambda f: ("r" if xv[f] > us_x else "l", "t" if yv[f] > us_y else "b")
    good, bad = ("br", "tl") if low_good else ("tr", "bl")
    corner = {f: "close" if f in close else side(f)[1] + side(f)[0] for f in both}
    words = {c: f"{'Higher' if c[1] == 'r' else 'Lower'} {x['word']}\n{y['hi'] if c[0] == 't' else y['lo']}" for c in ("tr", "tl", "br", "bl")}
    color = {good: "#16A34A", bad: "#DC2626", "close": L.GRAY}
    color.update({c: "#F59E0B" if c[1] == "r" else "#3B82F6" for c in words if c not in color})
    dot = {good: "🟢", bad: "🔴"}
    dot.update({c: "🟠" if c[1] == "r" else "🔵" for c in words if c not in dot})
    groups = {c: sorted((f for f in both if corner[f] == c), key=lambda f: D.STATES[f][0]) for c in (*words, "close")}
    wins = [f for f in groups[good] if f != "11"]                      # D.C. is on the chart but isn't a state
    n = len(wins)
    rep.require(sum(map(len, groups.values())) == 51, f"{name}: every state in exactly one group", "")
    rep.require(1 <= n <= 25, f"{name}: a sensible number of headline states", f"{n}")
    rep.require(len(groups["close"]) <= 20, f"{name}: most states are clear of the margin of error", f"{len(groups['close'])} too close")
    if not rep.ok:
        raise DataError("Scatter checks failed: " + "; ".join(q["detail"] for q in rep.blocked)[:300])
    st = lambda f: D.STATES[f][0]
    fx, fy = x["fmt"], y["fmt"]
    pair = lambda a, b: f"{fx(a)} {x['word']}, {fy(b)}"
    flat = lambda c: words[c].replace("\n", ", ").lower()
    save_ranks(out_dir, claim, pair(us_x, us_y),
               [(f, f"{pair(xv[f], yv[f])}: " + ("too close to the U.S. figure to call" if corner[f] == "close" else
                                                f"{flat(corner[f])} than the U.S")) for f in both], norank=True)
    pts = [{"x": xv[f] / x.get("div", 1), "y": yv[f] / y.get("div", 1), "abbr": D.STATES[f][1], "color": color[corner[f]]} for f in both]
    head = f"{'Only ' if n <= 8 else ''}{{hl}} State{'s Have' if n != 1 else ' Has'}\n{title}"
    mp4, cover = make_reel(out_dir, f"reel_{name}", ("Find your state", title.replace("\n", " ")), lambda p: L.scatter(
        head, str(n), f"Compared with the U.S.: {pair(us_x, us_y)}", pts, x["axis"] + " (higher →)", y["axis"] + " (higher →)",
        x.get("source", "Census ACS {}").format(year) + " · 50 states + D.C.", (us_x / x.get("div", 1), us_y / y.get("div", 1)), words, good=good, p=p,
        xfmt=x["tick"], yfmt=y["tick"], r=r, cta=SCATTER_CTA, hl_color=color[good],
        notes=(defn,), legend="Too close to the U.S. to call" if groups["close"] else ""),
        "Find your state", f"{name}-{year}", hold=8.0, end_html=_ending(name))
    order = [good, bad] + [c for c in words if c not in (good, bad)]
    lines = [f"{dot[c]} {words[c].replace(chr(10), ', ')}: " + ", ".join(map(st, groups[c])) + "\n" for c in order if groups[c]]
    if groups["close"]:
        lines.append("⚪ Too close to the U.S. figure to call: " + ", ".join(map(st, groups["close"])) + "\n")
    caption = "\n".join([
        f"{'Only ' if n <= 8 else ''}{n} state{'s have' if n != 1 else ' has'} {claim}: {', '.join(map(st, wins))} {emoji}", "", *lines,
        f"How to read it: each dot is a state (plus D.C.). Farther right = higher {x['word']}. Farther up = {y['hi']}. Dashed lines = "
        f"the U.S.: {pair(us_x, us_y)} ({year}).", "",
        f"💬 Comment your state and we'll reply with its numbers. {ask} 👇", f"📤 {share}",
        f"🔁 A new state chart every {SCATTER_DAYS}. Follow so you don't miss yours.", "",
        f"What's counted: {method} \"Typical\" means the middle: half are higher, half are lower. These are statewide figures, so "
        "cities can differ a lot. Dots that would overlap are nudged slightly apart.",
        "Source: " + ACS_SRC.format(year) + x.get("extra", ""), DISCLAIMER, "👉 Follow @paycheck_math", tags + " " + TAGS])
    return _post(f"acs{year}-reel-{name}", mp4, cover, caption, rep)


_USD = lambda v: f"${v:,.0f}"
_KT = lambda v: f"${v:g}K"
INCOME = {"word": "income", "axis": "Typical household income", "fmt": _USD, "tick": _KT, "div": 1e3}
PAY = {"word": "pay", "axis": "Typical yearly pay per worker", "fmt": _USD, "tick": _KT, "div": 1e3}
_INC_M = "household income before taxes"
_PAY_M = "yearly pay before taxes, for everyone who worked, full- or part-time"


def _pair(name, posted, a, b):
    """Two ACS medians plus the states inside the margin of error on either one."""
    rep, year, got = _acs_edition(name, posted, [a, b])
    (av, ua), (bv, ub) = got[a], got[b]
    close = D.too_close(av, ua, *D.acs_moe(rep, year, D.ACS[a][0])) | D.too_close(bv, ub, *D.acs_moe(rep, year, D.ACS[b][0]))
    return rep, year, av, ua, bv, ub, close


def _scatter_home(out_dir, posted=None):
    return _state_scatter(
        out_dir, posted, "scatter_home", lambda: _pair("scatter_home", posted, "income", "home"), INCOME,
        {"axis": "Typical home price", "fmt": lambda v: f"{_USD(v)} home price", "tick": _KT, "div": 1e3,
         "hi": "higher home prices", "lo": "lower home prices"},
        "Higher Income AND\nLower Home Prices", "higher household income than the U.S. AND lower home prices", "🏠💵",
        "The middle household and the middle home in each state", "Would you move?",
        "Send this to the friend who keeps saying they're moving.",
        f"{_INC_M}, and what owners say their home is worth.", "#moving #housing")


def _scatter_rent(out_dir, posted=None):
    return _state_scatter(
        out_dir, posted, "scatter_rent", lambda: _pair("scatter_rent", posted, "earnings", "rent"), PAY,
        {"axis": "Typical monthly rent", "fmt": lambda v: f"{_USD(v)}/mo rent", "tick": _USD, "hi": "higher rent", "lo": "lower rent"},
        "Higher Pay AND\nLower Rent", "higher worker pay than the U.S. AND lower rent", "🏠💵",
        "The middle worker and the middle rent. Rent includes utilities", "Is your rent worth it?",
        "Send this to the friend who keeps saying they're moving.", f"{_PAY_M}, and monthly rent including utilities.", "#rent #moving")


def _scatter_owncost(out_dir, posted=None):
    return _state_scatter(
        out_dir, posted, "scatter_owncost", lambda: _pair("scatter_owncost", posted, "income", "owncost"), INCOME,
        {"axis": "Monthly cost of owning with a mortgage", "fmt": lambda v: f"{_USD(v)}/mo to own", "tick": _USD,
         "hi": "higher cost to own", "lo": "lower cost to own"},
        "Higher Income AND\nLower Cost to Own", "higher household income than the U.S. AND a lower monthly cost to own a home with a mortgage",
        "🏠💵", "Cost = mortgage + property tax + insurance + utilities", "Is your house payment above or below this?",
        "Send this to the friend who's house hunting.",
        f"{_INC_M}, and the monthly cost of a home with a mortgage: mortgage, property tax, insurance, utilities and fees.",
        "#housing #homeowner")


def _scatter_commute(out_dir, posted=None):
    def load():
        rep, year, got = _acs_edition("scatter_commute", posted, ["earnings"])
        (pay, us_pay), (y2, mins, us) = got["earnings"], D.commute(rep)
        rep.require(y2 == year, "commute and pay: same ACS year", f"{y2} vs {year}")
        close = (D.too_close(pay, us_pay, *D.acs_moe(rep, year, D.ACS["earnings"][0]))
                 | D.too_close(mins, us, *D.acs_moe(rep, year, "DP03_0025E", profile=True)))
        return rep, year, pay, us_pay, mins, us, close
    return _state_scatter(
        out_dir, posted, "scatter_commute", load, PAY,
        {"axis": "Average one-way commute", "fmt": lambda v: f"{v:.1f} min commute", "tick": lambda v: f"{v:g} min",
         "hi": "longer commute", "lo": "shorter commute"},
        "Higher Pay AND\na Shorter Commute", "higher worker pay than the U.S. AND a shorter commute", "🚗💵",
        "One-way trip. People who work from home aren't counted", "How long is yours?", "Send this to the coworker with the worst commute.",
        f"{_PAY_M}, and the average one-way trip to work for people who don't work from home.", "#commute #salary")


def _scatter_proptax(out_dir, posted=None):
    return _state_scatter(
        out_dir, posted, "scatter_proptax", lambda: _pair("scatter_proptax", posted, "income", "proptax"), INCOME,
        {"axis": "Typical yearly property tax bill", "fmt": lambda v: f"{_USD(v)}/yr property tax", "tick": _KT, "div": 1e3,
         "hi": "higher property tax", "lo": "lower property tax"},
        "Higher Income AND\nLower Property Tax", "higher household income than the U.S. AND a lower property tax bill", "🏠🧾",
        "The bill in dollars, not the rate. Income and sales tax not included", "Higher or lower than your bill?",
        "Send this to a homeowner who just got their bill.",
        f"{_INC_M}, and the yearly property tax bill homeowners pay, in dollars (not the tax rate). Income and sales taxes aren't included.",
        "#propertytax #homeowner")


def _price_gap(v):
    """BEA price level (U.S. = 100) in words: 93.4 -> 'prices 6.6% below average'."""
    g = round(v - 100, 1)
    return "average prices" if g == 0 else f"prices {abs(g):.1f}% {'above' if g > 0 else 'below'} average"


def _scatter_prices(out_dir, posted=None):
    """Dec 29 (Jarvis): household income (Census) vs the overall price level (BEA regional price parities, U.S. = 100). BEA
    publishes no margin of error, so prices within 1% of the U.S. average count as too close to call."""
    def load():
        rep, year, got = _acs_edition("scatter_prices", posted, ["income"])
        (inc, us_inc), (y2, lvl) = got["income"], D.price_parities(rep)
        rep.require(y2 == year, "income and price levels: same year", f"{y2} vs {year}")
        close = D.too_close(inc, us_inc, *D.acs_moe(rep, year, D.ACS["income"][0])) | {f for f, v in lvl.items() if abs(v - 100) <= 1}
        return rep, year, inc, us_inc, lvl, 100.0, close
    return _state_scatter(
        out_dir, posted, "scatter_prices", load, dict(INCOME, source="Census ACS + BEA {}", extra=" U.S. Bureau of Economic "
        "Analysis, Regional Price Parities (all items, U.S. = 100), checked against BEA's price deflator table."),
        {"axis": "Prices compared with the U.S.", "fmt": _price_gap, "tick": lambda v: f"{v - 100:+g}%" if v != 100 else "U.S.",
         "hi": "higher prices", "lo": "lower prices"},
        "Higher Income AND\nLower Prices", "higher household income than the U.S. AND lower prices", "🛒💵",
        "Prices = everything people buy, housing included", "Does it feel that way where you live?",
        "Send this to the friend who keeps saying they're moving.",
        f"{_INC_M}, and the overall price of what people buy: housing, goods and services. Prices within 1% of the U.S. average count as "
        "too close to call.", "#moving #salary")


def _scatter_own(out_dir, posted=None):
    """Dec 29 (Jarvis): household income vs homeownership rate (pm/data.py acs_share 'own', matched to the profile)."""
    def load():
        rep, year, got = _acs_edition("scatter_own", posted, ["income"])
        (inc, us_inc), (y2, own, us) = got["income"], D.acs_share(rep, "own")
        rep.require(y2 == year, "income and homeownership: same ACS year", f"{y2} vs {year}")
        close = (D.too_close(inc, us_inc, *D.acs_moe(rep, year, D.ACS["income"][0]))
                 | D.too_close(own, us, *D.acs_moe(rep, year, "DP04_0046PE", profile=True)))
        return rep, year, inc, us_inc, own, us, close
    return _state_scatter(
        out_dir, posted, "scatter_own", load, INCOME,
        {"axis": "Share of homes lived in by their owner", "fmt": lambda v: f"{v:.1f}% homeownership", "tick": lambda v: f"{v:g}%",
         "hi": "higher homeownership", "lo": "lower homeownership"},
        "Higher Income AND\nHigher Homeownership", "higher household income than the U.S. AND higher homeownership", "🏠🔑",
        "Homeownership = share of occupied homes lived in by the owner", "Do you own or rent?",
        "Send this to someone trying to buy their first home.",
        f"{_INC_M}, and the share of occupied homes lived in by their owner.", "#homeownership #homebuying", low_good=False)


# Dec 21 (Jarvis): Thu Dec 24, Sun Dec 27, Thu Dec 31. Dec 29 (Jarvis): prices Sun Jan 3, own Thu Jan 7
SCATTER_EDITIONS = [_scatter_home, _scatter_rent, _scatter_owncost, _scatter_commute, _scatter_proptax,
                    _scatter_prices, _scatter_own]


assert all(f.__name__[1:] in SCATTER_TOPICS for f in SCATTER_EDITIONS), "every scatter needs a SCATTER_TOPICS name"


def reel_scatter(out_dir, posted=None):
    for edition in SCATTER_EDITIONS:
        try:
            return edition(out_dir, posted)
        except NoContent:
            continue
    raise NoContent("Every scatter edition is posted for this ACS year.")


BUILDERS = {"reel_mortgage": lambda out_dir, posted=None: reel_mortgage(out_dir),
            "reel_monthly": reel_monthly,
            "reel_find_state": reel_find_state,
            "reel_release": reel_release,
            "reel_map": reel_map,
            "reel_scatter": reel_scatter,
            "reel_voice": lambda out_dir, posted=None: __import__("pm.voiced", fromlist=["reel_voice"]).reel_voice(out_dir, posted),
            "reel_voice_preview": lambda out_dir, posted=None: __import__("pm.voiced", fromlist=["reel_voice"]).reel_voice(
                out_dir, posted, previews_only=True)}
