"""Official economic data for Paycheck Math, straight from the agencies that publish it.

- Bureau of Labor Statistics public API (prices, rent, groceries, gas, wages, inflation)
- Freddie Mac Primary Mortgage Market Survey file (30-year mortgage rate, weekly)

Checks: data is current, values are in a plausible range, and the latest move vs. the
prior period is realistic (catches typos/glitches). Anything failing blocks the post.
"""
import csv
import io
import json
import os
import re
import subprocess
import time
import http.client
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime

UA = {"User-Agent": "PaycheckMath/1.0 (public-data charts; contact via instagram @paycheck_math)"}
BLS_API = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
# Dec 14: v1 (no key) allows 25 requests a day PER IP ADDRESS, and GitHub's runners share addresses with everyone, so
# strangers used up "our" 25 (Dec 10 and 13: "daily threshold... reached" on the first run of the day). With a free
# registration key (GitHub secret BLS_KEY) the v2 API allows 500 a day for our key alone and 50 series per request.
BLS_API_V2 = "https://api.bls.gov/publicAPI/v2/timeseries/data/"


class BLSRateLimited(ConnectionError):
    """BLS's daily request limit was hit: the runner treats this like a network blip (waits, retries quietly)."""
PMMS_CSV = "https://www.freddiemac.com/pmms/docs/PMMS_history.csv"

# id: (label, unit, source, max_age_days, plausible (lo, hi), max realistic one-period move as a fraction)
SERIES = {
    "MORTGAGE30": ("30-year mortgage rate", "%", "Freddie Mac", 12, (2, 12), 0.10),
    "APU000074714": ("Regular gas (gallon)", "$", "BLS", 80, (1.5, 7), 0.20),
    "CUUR0000SA0": ("Overall prices (CPI)", "index", "BLS", 80, (200, 500), 0.03),
    "CUUR0000SEHA": ("Rent", "index", "BLS", 80, (200, 700), 0.03),
    "CUUR0000SAF11": ("Groceries", "index", "BLS", 80, (200, 450), 0.04),
    "CES0500000003": ("Average hourly pay", "$", "BLS", 80, (20, 60), 0.03),
    "APU0000708111": ("Eggs (dozen)", "$", "BLS", 80, (0.8, 8), 0.40),
    "APU0000709112": ("Milk (gallon)", "$", "BLS", 80, (2, 7), 0.15),
    "APU0000703112": ("Ground beef (lb)", "$", "BLS", 80, (3, 12), 0.15),
    "APU0000702111": ("Bread (lb)", "$", "BLS", 80, (1, 4), 0.15),
    "APU0000717311": ("Coffee (lb)", "$", "BLS", 80, (3, 15), 0.20),
    "APU000072610": ("Electricity (kWh)", "$", "BLS", 80, (0.08, 0.35), 0.15),
    # Added Oct 26 2026 (Jarvis) for more single-item trend Reels; ranges bracket the 2016-2026 history.
    "APU0000704111": ("Bacon (lb)", "$", "BLS", 80, (3, 12), 0.15),
    "APU0000712311": ("Tomatoes (lb)", "$", "BLS", 80, (1, 4), 0.25),
    "APU0000701111": ("Flour (lb)", "$", "BLS", 80, (0.3, 1.2), 0.15),
    "APU000072620": ("Utility gas (therm)", "$", "BLS", 80, (0.7, 3.5), 0.25),
    # Added Oct 28 2026 for comparison charts: price per pound of common proteins, and gas by Census region.
    "APU0000706111": ("Whole chicken (lb)", "$", "BLS", 80, (1, 4), 0.15),
    "APU0000FF1101": ("Chicken breast, boneless (lb)", "$", "BLS", 80, (2.5, 8), 0.15),
    "APU0000FD3101": ("Pork chops (lb)", "$", "BLS", 80, (2.5, 8), 0.15),
    "APU0000703511": ("Round steak, boneless (lb)", "$", "BLS", 80, (5, 15), 0.15),
    "APU010074714": ("Regular gas, Northeast (gallon)", "$", "BLS", 80, (1.5, 8), 0.20),
    "APU020074714": ("Regular gas, Midwest (gallon)", "$", "BLS", 80, (1.5, 8), 0.20),
    "APU030074714": ("Regular gas, South (gallon)", "$", "BLS", 80, (1.5, 8), 0.20),
    "APU040074714": ("Regular gas, West (gallon)", "$", "BLS", 80, (1.5, 8), 0.20),
}
BLS_IDS = [s for s, v in SERIES.items() if v[2] == "BLS"]
assert len(BLS_IDS) <= 25, "the free BLS API takes at most 25 series per request; split _load_bls first"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"


def _get(url, data=None, tries=4, timeout=60):
    headers = {**UA, **({"Content-Type": "application/json"} if data else {})}
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == tries - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, http.client.IncompleteRead):
            if attempt == tries - 1:
                raise
        time.sleep(3 * (attempt + 1))


def _plain_get(url, tries=3, timeout=45):
    """GET without our custom User-Agent: FRED and the IMF drop or refuse requests that carry it."""
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, http.client.IncompleteRead) as e:
            # Jan 1, 2027: "not found" won't change on a retry. Every January the Census year check asks for a year that isn't out yet.
            if attempt == tries - 1 or getattr(e, "code", None) == 404:
                raise
            time.sleep(3 * (attempt + 1))


_cache = {}


def bls_key():
    """BLS_KEY env var (GitHub secret) or the Mac Keychain item 'paycheckmath-bls'. Never printed. '' if none."""
    k = os.environ.get("BLS_KEY", "").strip()
    if not k:
        try:
            k = subprocess.run(["security", "find-generic-password", "-s", "paycheckmath-bls", "-a", "bls", "-w"],
                               capture_output=True, text=True, timeout=10).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            k = ""
    return k


def bls_request(series, start, end):
    """One BLS timeseries request: v2 with our key when there is one, else the keyless v1. A hit daily limit raises
    BLSRateLimited (retried quietly); any other refusal raises RuntimeError."""
    q = {"seriesid": series, "startyear": str(start), "endyear": str(end)}
    key = bls_key()
    if key:
        q["registrationkey"] = key
    d = json.loads(_get(BLS_API_V2 if key else BLS_API, data=json.dumps(q).encode()))
    if d.get("status") != "REQUEST_SUCCEEDED":
        msg = " ".join(d.get("message", []))
        if "threshold" in msg.lower():
            raise BLSRateLimited(f"BLS API daily limit reached ({'our key' if key else 'shared keyless limit'}); will retry")
        raise RuntimeError(f"BLS API: {d.get('status')}: {msg}")
    return d


def bls_batch():
    """Series per request: 50 with a key (v2), 25 without (v1)."""
    return 50 if bls_key() else 25


def _load_bls():
    """One request for every BLS series (the free API allows 25 series and 10 years per request)."""
    year = date.today().year
    d = bls_request(BLS_IDS, year - 9, year)
    for s in d["Results"]["series"]:
        pts = []
        for p in s["data"]:
            if p["period"].startswith("M") and p["period"] != "M13" and p["value"] not in ("-", ""):
                pts.append((date(int(p["year"]), int(p["period"][1:]), 1), float(p["value"])))
        _cache[s["seriesID"]] = sorted(pts)


def _load_pmms():
    rows = csv.DictReader(io.StringIO(_get(PMMS_CSV).decode()))
    pts = []
    for r in rows:
        if r.get("pmms30", "").strip():
            pts.append((datetime.strptime(r["date"], "%m/%d/%Y").date(), float(r["pmms30"])))
    _cache["MORTGAGE30"] = sorted(pts)


def series(sid):
    """[(date, value)] oldest→newest."""
    if sid not in _cache:
        _load_pmms() if sid == "MORTGAGE30" else _load_bls()
    return _cache[sid]


def latest(sid):
    return series(sid)[-1]


def value_on_or_before(sid, when):
    pts = [p for p in series(sid) if p[0] <= when]
    return pts[-1] if pts else None


def year_ago(sid):
    d, _ = latest(sid)
    return value_on_or_before(sid, date(d.year - 1, d.month, min(d.day, 28)))


# Months BLS never published: the Oct 1 - Nov 12, 2025 federal shutdown stopped price collection, so there is no
# October 2025 CPI or average-price data. A post that needs one of these as its year-ago month can't be made honestly;
# it skips itself (NoContent) and the rotation moves on, instead of sitting blocked until the run fails (Nov 11).
BLS_GAPS = {(2025, 10)}


def year_ago_checked(rep, sid):
    """The value from exactly one year before the latest point. Blocks the post if that exact
    month (or, for weekly data, a week within 7 days) is missing, rather than silently comparing
    against the wrong period."""
    d, _ = latest(sid)
    label = SERIES[sid][0]
    target = date(d.year - 1, d.month, min(d.day, 28))
    ya = value_on_or_before(sid, target)
    if sid == "MORTGAGE30":
        ok = ya is not None and abs((target - ya[0]).days) <= 7
    else:
        ok = ya is not None and (ya[0].year, ya[0].month) == (d.year - 1, d.month)
    if not ok and sid != "MORTGAGE30" and (target.year, target.month) in BLS_GAPS:
        from .core import NoContent
        raise NoContent(f"{label}: BLS never published {target:%B %Y} (2025 shutdown), so there's no year-ago month")
    rep.require(ok, f"{label}: year-ago comparison uses the same period",
                f"wanted {target:%b %Y}, nearest available is {ya[0] if ya else None}")
    return ya


def check_series(rep, ids):
    """Freshness, plausible range and realistic latest move for each series used in a post."""
    today = date.today()
    for sid in ids:
        label, unit, src, max_age, (lo, hi), max_move = SERIES[sid]
        pts = series(sid)
        if not rep.require(len(pts) >= 13, f"{label}: enough history", f"only {len(pts)} data points from {src}"):
            continue
        (d0, v0), (d1, v1) = pts[-2], pts[-1]
        rep.require(lo <= v1 <= hi, f"{label}: value plausible", f"{v1} outside {lo}-{hi}")
        rep.require((today - d1).days <= max_age, f"{label}: data is current", f"latest {src} data is {d1}")
        move = abs(v1 - v0) / v0
        rep.require(move <= max_move, f"{label}: realistic change", f"{v0} → {v1} ({move:.0%}) looks like a data error")


def fred_check(rep, ids, when):
    """Second source for comparison charts: the St. Louis Fed (FRED) republishes these BLS series through its
    own pipeline. Every value we chart for month `when` must match FRED's to the published 3 decimals."""
    try:
        rows = list(csv.DictReader(io.StringIO(_plain_get(FRED_CSV.format(",".join(ids))).decode())))
    except Exception as e:
        rep.require(False, "FRED cross-check reachable", str(e)[:120])
        return
    row = next((r for r in rows if r.get("observation_date") == when.isoformat()), None)
    if not rep.require(row is not None, f"FRED has {when:%b %Y}", "FRED hasn't published this month yet"):
        return
    for sid in ids:
        mine = value_on_or_before(sid, when)
        theirs = row.get(sid, "")
        ok = mine is not None and mine[0] == when and theirs not in ("", ".") and abs(float(theirs) - mine[1]) < 0.0015
        rep.require(ok, f"{SERIES[sid][0]}: BLS matches FRED", f"BLS {mine} vs FRED {theirs!r}")


# ---------------- countries (IMF World Economic Outlook, checked against the World Bank) ----------------

# ISO3: (label, flag code)
COUNTRIES = {"USA": ("U.S.", "us"), "CAN": ("Canada", "ca"), "MEX": ("Mexico", "mx"), "BRA": ("Brazil", "br"),
             "GBR": ("U.K.", "gb"), "DEU": ("Germany", "de"), "FRA": ("France", "fr"), "JPN": ("Japan", "jp"),
             "CHN": ("China", "cn"), "IND": ("India", "in")}
IMF_URL = "https://www.imf.org/external/datamapper/api/v1/{}/{}?periods={}"
WB_URL = "https://api.worldbank.org/v2/country/{}/indicator/{}?format=json&date={}&per_page=100"


def world_inflation(rep):
    """(year, {iso3: % change in consumer prices}) for the latest year the World Bank has actual data.
    Numbers shown are the IMF's (complete, one methodology). Each must be within 1 point of the World Bank's
    figure; the U.S. (often missing at the World Bank) must match our own BLS CPI annual average within 0.3."""
    iso = list(COUNTRIES)
    year = None
    for y in (date.today().year - 1, date.today().year - 2):
        wb = json.loads(_plain_get(WB_URL.format(";".join(iso), "FP.CPI.TOTL.ZG", y)))
        got = {r["countryiso3code"]: r["value"] for r in (wb[1] if len(wb) > 1 and wb[1] else []) if r["value"] is not None}
        if len(got) >= len(iso) - 2:
            year = y
            break
    if not rep.require(year is not None, "World Bank has a recent full year", "no year with data for most countries"):
        return None, {}
    imf = json.loads(_plain_get(IMF_URL.format("PCPIPCH", "/".join(iso), year)))["values"]["PCPIPCH"]
    out = {}
    for c in iso:
        v = (imf.get(c) or {}).get(str(year))
        if not rep.require(v is not None, f"{COUNTRIES[c][0]}: IMF {year} inflation", "missing"):
            continue
        rep.require(-5 <= v <= 60, f"{COUNTRIES[c][0]}: inflation plausible", f"{v}")
        if c in got:
            rep.require(abs(v - got[c]) <= 1.0, f"{COUNTRIES[c][0]}: IMF matches World Bank",
                        f"IMF {v} vs World Bank {got[c]:.2f}")
        elif c == "USA":
            # Average of the months BLS has in both years (2025 has no October: the shutdown stopped collection).
            by = {(d.year, d.month): x for d, x in series("CUUR0000SA0")}
            months = [m for m in range(1, 13) if (year, m) in by and (year - 1, m) in by]
            bls = ((sum(by[(year, m)] for m in months) / sum(by[(year - 1, m)] for m in months) - 1) * 100
                   if len(months) >= 10 else None)
            rep.require(bls is not None and abs(v - bls) <= 0.3, "U.S.: IMF matches BLS CPI (yearly average)",
                        f"IMF {v} vs BLS {bls}")
        else:
            rep.require(False, f"{COUNTRIES[c][0]}: second source", "not in World Bank data")
        out[c] = v
    return year, out


# ---------------- states: Census American Community Survey (ACS 1-year) ----------------

CENSUS = "https://api.census.gov/data/{}/acs/acs1{}?get=NAME,{}&for={}&key={}"
# name: (detailed-table variable, same estimate in the data-profile table or None, plausible state range,
#        max realistic change vs. the year before)
ACS = {
    "rent":   ("B25064_001E", "DP04_0134E", (500, 3500), 0.15),        # median gross rent, $/month
    "home":   ("B25077_001E", "DP04_0089E", (80_000, 1_500_000), 0.20),  # median home value, owner-occupied
    "income": ("B19013_001E", "DP03_0062E", (35_000, 160_000), 0.15),    # median household income
    "burden": ("B25071_001E", None, (20, 45), 0.15),                    # median rent as % of renters' income
    # Nov 14: more Find Your State editions
    "owncost": ("B25088_002E", "DP04_0101E", (700, 4500), 0.15),         # median monthly owner costs, with a mortgage
    # Dec 29: housing's share of income for owners with a mortgage (a commenter's fix for the 291K-view chart; see bite_check)
    "bite": ("B25092_002E", None, (12, 40), 0.15),
    "proptax": ("B25103_001E", None, (300, 15_000), 0.25),               # median real estate taxes paid, $/year
    "percapita": ("B19301_001E", "DP03_0088E", (20_000, 130_000), 0.15),  # per capita income, $/year
    # Nov 16: median earnings for workers 16+ with earnings (B20017 total = DP03 "Median earnings for workers")
    "earnings": ("B20017_001E", "DP03_0092E", (25_000, 110_000), 0.15),
    # Nov 23 (Jarvis): full-time, year-round workers by sex (B20017 male/female FTYR = DP03 male/female FTYR)
    "men_ft": ("B20017_003E", "DP03_0093E", (35_000, 160_000), 0.15),
    "women_ft": ("B20017_006E", "DP03_0094E", (30_000, 140_000), 0.15),
}


def census_key():
    """CENSUS_KEY env var (GitHub secret) or the Mac Keychain item 'paycheckmath-census'. Never printed."""
    k = os.environ.get("CENSUS_KEY", "").strip()
    if not k:
        try:
            k = subprocess.run(["security", "find-generic-password", "-s", "paycheckmath-census", "-a", "census", "-w"],
                               capture_output=True, text=True, timeout=10).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            k = ""
    return k


def _acs(year, var, geo, profile=False):
    rows = json.loads(_plain_get(CENSUS.format(year, "/profile" if profile else "", var, geo, census_key())))
    return {r[-1]: float(r[1]) for r in rows[1:] if r[1] not in (None, "", "-666666666")}


def acs_year():
    """Newest ACS 1-year release (the Census publishes each year's in September of the next year)."""
    if "acs_year" in _cache:                      # one answer per run: the queue asks once for every chart it has already posted
        return _cache["acs_year"]
    for y in (date.today().year - 1, date.today().year - 2, date.today().year - 3):
        try:
            if _acs(y, "B25064_001E", "us:1"):
                _cache["acs_year"] = y
                return y
        except (urllib.error.HTTPError, ValueError):
            continue
    return None


def acs_states(rep, which):
    """(year, {fips: value} for the 50 states + DC, U.S. value), every value checked."""
    var, prof, (lo, hi), max_move = ACS[which]
    if not rep.require(bool(census_key()), "Census API key available", "CENSUS_KEY not set"):
        return None, {}, None
    year = acs_year()
    if not rep.require(year is not None, "Census ACS data reachable", "no recent ACS 1-year release found"):
        return None, {}, None
    vals = {f: v for f, v in _acs(year, var, "state:*").items() if f in STATES}
    rep.require(len(vals) == len(STATES), f"ACS {year} {which}: all 50 states + DC", f"{len(vals)} found")
    for f, v in vals.items():
        rep.require(lo <= v <= hi, f"{STATES[f][1]} {which}: value plausible", f"{v} outside {lo}-{hi}")
    if prof:
        same = _acs(year, prof, "state:*", profile=True)
        bad = [STATES[f][1] for f, v in vals.items() if same.get(f) != v]
        rep.require(not bad, f"ACS {year} {which}: detailed and profile tables agree", f"differ for {bad[:6]}")
    prev = year - 1 if year - 1 != 2020 else 2019          # no standard 2020 1-year release (pandemic)
    before = _acs(prev, var, "state:*")
    jumpy = [STATES[f][1] for f, v in vals.items() if f in before and abs(v / before[f] - 1) > max_move * (year - prev)]
    rep.require(not jumpy, f"ACS {year} {which}: realistic change vs. {prev}", f"big jumps in {jumpy[:6]}")
    us = _acs(year, var, "us:1").get("1")
    rep.require(us is not None and min(vals.values()) <= us <= max(vals.values()),
                f"ACS {year} {which}: U.S. value between the states", f"U.S. {us}")
    return year, vals, us


# ---------------- state pay (BLS State and Metro Area Employment, CES) ----------------

# FIPS: (state, postal abbreviation). All 50 states + DC.
STATES = {
    "01": ("Alabama", "AL"), "02": ("Alaska", "AK"), "04": ("Arizona", "AZ"), "05": ("Arkansas", "AR"),
    "06": ("California", "CA"), "08": ("Colorado", "CO"), "09": ("Connecticut", "CT"), "10": ("Delaware", "DE"),
    "11": ("D.C.", "DC"), "12": ("Florida", "FL"), "13": ("Georgia", "GA"), "15": ("Hawaii", "HI"),
    "16": ("Idaho", "ID"), "17": ("Illinois", "IL"), "18": ("Indiana", "IN"), "19": ("Iowa", "IA"),
    "20": ("Kansas", "KS"), "21": ("Kentucky", "KY"), "22": ("Louisiana", "LA"), "23": ("Maine", "ME"),
    "24": ("Maryland", "MD"), "25": ("Massachusetts", "MA"), "26": ("Michigan", "MI"), "27": ("Minnesota", "MN"),
    "28": ("Mississippi", "MS"), "29": ("Missouri", "MO"), "30": ("Montana", "MT"), "31": ("Nebraska", "NE"),
    "32": ("Nevada", "NV"), "33": ("New Hampshire", "NH"), "34": ("New Jersey", "NJ"), "35": ("New Mexico", "NM"),
    "36": ("New York", "NY"), "37": ("North Carolina", "NC"), "38": ("North Dakota", "ND"), "39": ("Ohio", "OH"),
    "40": ("Oklahoma", "OK"), "41": ("Oregon", "OR"), "42": ("Pennsylvania", "PA"), "44": ("Rhode Island", "RI"),
    "45": ("South Carolina", "SC"), "46": ("South Dakota", "SD"), "47": ("Tennessee", "TN"), "48": ("Texas", "TX"),
    "49": ("Utah", "UT"), "50": ("Vermont", "VT"), "51": ("Virginia", "VA"), "53": ("Washington", "WA"),
    "54": ("West Virginia", "WV"), "55": ("Wisconsin", "WI"), "56": ("Wyoming", "WY"),
}
# Average weekly earnings of all employees, total private, not seasonally adjusted.
STATE_WEEKLY = "SMU{}000000500000011"
STATE_WEEKLY_RANGE = (700, 2800)    # $/week; anything outside is a data error
STATE_YOY_RANGE = (-12, 15)         # % change vs. a year ago; outside = likely a glitch or series break
_state_cache = {}


def state_weekly_pay():
    """{fips: {"pts": [(date, value)] oldest→newest, "prelim": {date, ...}}} for all 51.
    The free API allows 25 series per request, so this is 3 requests."""
    if _state_cache:
        return _state_cache
    year = date.today().year
    fips = list(STATES)
    n = bls_batch()
    for i in range(0, len(fips), n):
        ids = [STATE_WEEKLY.format(f) for f in fips[i:i + n]]
        d = bls_request(ids, year - 2, year)
        for s in d["Results"]["series"]:
            pts, prelim = [], set()
            for p in s["data"]:
                if p["period"].startswith("M") and p["period"] != "M13" and p["value"] not in ("-", ""):
                    when = date(int(p["year"]), int(p["period"][1:]), 1)
                    pts.append((when, float(p["value"])))
                    if any(f.get("code") == "P" for f in p.get("footnotes") or []):
                        prelim.add(when)
            _state_cache[s["seriesID"][3:5]] = {"pts": sorted(pts), "prelim": prelim}
    return _state_cache


def check_state_pay(rep):
    """All 51 present, same latest month everywhere, current, plausible values, exact year-ago month,
    realistic year-over-year change. Returns (month, rows sorted high→low) where each row is
    dict(fips, name, abbr, value, year_ago, yoy)."""
    data = state_weekly_pay()
    missing = [STATES[f][1] for f in STATES if not data.get(f, {}).get("pts")]
    rep.require(not missing, "State pay: all 50 states + DC present", f"no data for {missing}")
    extra = sorted(set(data) - set(STATES))
    rep.require(not extra, "State pay: no unexpected series", f"unexpected FIPS {extra}")
    if missing:
        return None, []
    latest = {f: data[f]["pts"][-1][0] for f in STATES}
    month = max(latest.values())
    behind = [f"{STATES[f][1]} ({d:%b %Y})" for f, d in latest.items() if d != month]
    rep.require(not behind, "State pay: same latest month for every state", f"{month:%b %Y} for most, but {behind}")
    rep.require((date.today() - month).days <= 80, "State pay: data is current", f"latest BLS state data is {month:%b %Y}")
    lo, hi = STATE_WEEKLY_RANGE
    ylo, yhi = STATE_YOY_RANGE
    rows, no_ya = [], []
    for f, (name, abbr) in STATES.items():
        d, v = data[f]["pts"][-1]
        rep.require(lo <= v <= hi, f"{abbr}: weekly pay plausible", f"${v:,.2f} outside ${lo:,}-${hi:,}")
        ya = next((x for dd, x in data[f]["pts"] if (dd.year, dd.month) == (d.year - 1, d.month)), None)
        yoy = None
        if ya is None:
            no_ya.append(abbr)
        else:
            yoy = (v - ya) / ya * 100
            rep.require(ylo <= yoy <= yhi, f"{abbr}: realistic change vs. a year ago",
                        f"${ya:,.2f} → ${v:,.2f} ({yoy:+.1f}%) looks like a data error")
        rows.append({"fips": f, "name": name, "abbr": abbr, "value": v, "year_ago": ya, "yoy": yoy})
    rep.expect(not no_ya, "State pay: year-ago month available for every state", f"missing {month.year - 1} value for {no_ya}")
    rows.sort(key=lambda r: -r["value"])
    rep.require(len({r["name"] for r in rows}) == 51, "State pay: 51 unique rows", f"{len(rows)} rows")
    return month, rows


# ---- Nov 20: shares for the US map Reels (owner: "maps of the US... color coded"). Computed from the detailed table,
# bins chosen by their Census label (bin codes shift between years: B25075_026E was $1M+ once, $700K now), and the
# result must match the data-profile table's own published percentage for every state.
# name: (detailed group, numerator bin labels (or a test on the label), bin excluded from the total or None,
#        [(profile var, text its label must contain)], plausible state range in %)
SHARES = {
    "million": ("B25075", lambda lab: _low(lab) >= 1_000_000, None,
                [("DP04_0088PE", "$1,000,000 or more")], (0, 60)),
    "own": ("B25003", ("Owner occupied",), None, [("DP04_0046PE", "Owner-occupied")], (30, 85)),
    # Dec 14 (Jarvis): six-figure households (Find Your State board). Income bins of $100,000+ ÷ all households; the
    # profile publishes the three bins separately ($100-150K, $150-200K, $200K+), so the check sums them.
    "sixfig": ("B19001", lambda lab: _low(lab) >= 100_000, None,
               [("DP03_0059PE", "$100,000 to $149,999"), ("DP03_0060PE", "$150,000 to $199,999"),
                ("DP03_0061PE", "$200,000 or more")], (15, 75)),
    # Dec 21 (Jarvis): homes owned with no mortgage; households living on less than $25,000 a year. (Renters paying $2,000+
    # was tried and dropped: four states moved more than the 6-point limit in one year, so it blocks.)
    "paidoff": ("B25081", ("Housing units without a mortgage",), None,
                [("DP04_0092PE", "Housing units without a mortgage")], (15, 70)),
    "under25": ("B19001", lambda lab: _low(lab) < 25_000, None,
                [("DP03_0052PE", "Less than $10,000"), ("DP03_0053PE", "$10,000 to $14,999"),
                 ("DP03_0054PE", "$15,000 to $24,999")], (4, 35)),
    "rent30": ("B25070", ("30.0 to 34.9 percent", "35.0 to 39.9 percent", "40.0 to 49.9 percent", "50.0 percent or more"),
               "Not computed", [("DP04_0141PE", "30.0 to 34.9 percent"), ("DP04_0142PE", "35.0 percent or more")], (25, 75)),
}
VARS = "https://api.census.gov/data/{}/acs/acs1{}/variables/{}.json"
GROUP = "https://api.census.gov/data/{}/acs/acs1/groups/{}.json"


def _low(label):
    """Lower dollar bound of a bin label: '$1,250,000 to $1,499,999' -> 1250000, 'Less than $10,000' -> 0."""
    import re
    m = re.match(r"\$([\d,]+)", label)
    return int(m.group(1).replace(",", "")) if m else 0


def _bins(year, group):
    """{last label segment: variable} for a detailed table's estimates, e.g. {'Owner occupied': 'B25003_002E'}."""
    v = json.loads(_plain_get(GROUP.format(year, group)))["variables"]
    return {d["label"].split("!!")[-1].rstrip(":"): k for k, d in v.items() if k.endswith("E") and k.startswith(group)}


def _share(year, which, geo):
    group, num, excl, _, _ = SHARES[which]
    from .core import DataError
    bins = _bins(year, group)
    if callable(num):
        num = tuple(b for b in bins if b != "Total" and num(b))
        if not num:
            raise DataError(f"ACS {year} {group}: no bins match")
    missing = [b for b in num + ((excl,) if excl else ()) + ("Total",) if b not in bins]
    if missing:
        raise DataError(f"ACS {year} {group}: bins not found {missing}")
    get = lambda lab: _acs(year, bins[lab], geo)
    total, excl_v = get("Total"), (get(excl) if excl else {})
    parts = [get(b) for b in num]
    return {f: 100 * sum(p.get(f, 0) for p in parts) / (total[f] - excl_v.get(f, 0)) for f in total if total[f] > excl_v.get(f, 0)}


def acs_share(rep, which):
    """(year, {fips: % for 50 states + DC}, U.S. %), every value checked against the profile table."""
    group, num, excl, prof, (lo, hi) = SHARES[which]
    if not rep.require(bool(census_key()), "Census API key available", "CENSUS_KEY not set"):
        return None, {}, None
    year = acs_year()
    if not rep.require(year is not None, "Census ACS data reachable", "no recent ACS 1-year release found"):
        return None, {}, None
    vals = {f: v for f, v in _share(year, which, "state:*").items() if f in STATES}
    rep.require(len(vals) == len(STATES), f"ACS {year} {which}: all 50 states + DC", f"{len(vals)} found")
    for f, v in vals.items():
        rep.require(lo <= v <= hi, f"{STATES[f][1]} {which}: share plausible", f"{v:.1f}% outside {lo}-{hi}")
    pub = {}
    for var, must in prof:
        label = json.loads(_plain_get(VARS.format(year, "/profile", var))).get("label", "")
        rep.require(must in label, f"ACS {year} profile {var} is '{must}'", f"label is '{label}'")
        for f, v in _acs(year, var, "state:*", profile=True).items():
            pub[f] = pub.get(f, 0) + v
    tol = 0.06 + 0.05 * len(prof)                    # the profile rounds each percent to one decimal
    bad = [f"{STATES[f][1]} {v:.2f} vs {pub.get(f)}" for f, v in vals.items() if f not in pub or abs(v - pub[f]) > tol]
    rep.require(not bad, f"ACS {year} {which}: matches the profile table's published % for every state", "; ".join(bad[:5]))
    prev = year - 1 if year - 1 != 2020 else 2019
    before = {f: v for f, v in _share(prev, which, "state:*").items() if f in STATES}
    jumpy = [STATES[f][1] for f, v in vals.items() if f in before and abs(v - before[f]) > 6 * (year - prev)]
    rep.require(not jumpy, f"ACS {year} {which}: realistic change vs. {prev}", f"big jumps in {jumpy[:6]}")
    us = _share(year, which, "us:1").get("1")
    rep.require(us is not None and min(vals.values()) <= us <= max(vals.values()), f"ACS {year} {which}: U.S. between the states",
                f"U.S. {us}")
    return year, vals, us


# ---------------------------------------------------------------- Nov 29 roundtable: new "your money" boards

EIA_EPM = "https://www.eia.gov/electricity/monthly/epm_table_grapher.php?t=epmt_{}"


def _epm(table):
    """An EIA Electric Power Monthly table: (title, {row name: [values or None]})."""
    import html as _html
    import re as _re
    s = _get(EIA_EPM.format(table)).decode("utf-8", "replace")
    title, out = "", {}
    for r in _re.findall(r"<tr[^>]*>(.*?)</tr>", s, _re.S):
        cells = [_html.unescape(_re.sub(r"<[^>]+>", "", c)).strip()
                 for c in _re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, _re.S)]
        if not cells:
            continue
        if cells[0].startswith("Table "):
            title = cells[0]
        elif cells[0].startswith("by State"):
            title += " " + cells[0]
        elif len(cells) >= 3:
            vals = []
            for c in cells[1:]:
                try:
                    vals.append(float(c.replace(",", "")))
                except ValueError:
                    vals.append(None)
            out[cells[0]] = vals
    return title, out


def electricity_prices(rep):
    """Residential electricity price by state, year to date, this year and last (cents/kWh), from EIA's Electric
    Power Monthly Table 5.6.B. Check: every state's price must equal its residential revenue (Table 5.5.B) divided by
    its residential sales (Table 5.4.B), within rounding. Returns (period label, {fips: (now, year ago)}, (us now, us ago))."""
    import re as _re
    t6, price = _epm("5_6_b")
    t4, sales = _epm("5_4_b")
    t5, rev = _epm("5_5_b")
    per = [_re.search(r"Year-to-Date through (\w+ \d{4})", t) for t in (t6, t4, t5)]
    rep.require(all(per) and len({m.group(1) for m in per}) == 1, "eia: price, sales and revenue cover the same months",
                f"{[m.group(1) if m else None for m in per]}")
    if not all(per):
        raise DataError("EIA tables didn't parse")
    name = {f: ("District of Columbia" if f == "11" else n) for f, (n, _) in STATES.items()}
    out = {}
    for f, n in name.items():
        p, s_, r_ = price.get(n), sales.get(n), rev.get(n)
        ok = p and s_ and r_ and p[0] and p[1] and s_[0] and r_[0]
        if not rep.require(bool(ok), f"eia: {n} residential price, sales and revenue present", f"{p} {s_} {r_}"):
            continue
        calc = 100 * r_[0] / s_[0]
        rep.require(abs(calc - p[0]) <= max(0.15, 0.01 * p[0]), f"eia: {n} price = revenue / sales",
                    f"published {p[0]} vs revenue/sales {calc:.2f}")
        rep.require(5 <= p[0] <= 60, f"eia: {n} price plausible", f"{p[0]}")
        out[f] = (p[0], p[1])
    us = price.get("U.S. Total")
    rep.require(len(out) == 51 and bool(us), "eia: 50 states + DC + U.S. total", f"{len(out)} states")
    return per[0].group(1), out, (us[0], us[1]) if us else (None, None)


OOR_STATE = "https://nlihc.org/oor/state/{}"
OOR_US = "https://nlihc.org/oor"


def _oor_page(url):
    import html as _html
    import re as _re
    s = _get(url).decode("utf-8", "replace")
    x = _html.unescape(_re.sub(r"\s+", " ", _re.sub(r"<[^>]+>", " ", s)))
    num = lambda pat: (lambda m: float(m.group(1).replace(",", "")) if m else None)(_re.search(pat, x))
    year = _re.search(r"(\d{4})-OOR-", x) or _re.search(r"Out of Reach (\d{4})", x)
    return {"wage2": num(r"2-Bedroom Housing Wage \$ ?([\d,]+\.\d\d)"),
            "fmr2": num(r"2-Bedroom Fair Market Rent \$ ?([\d,]+)/mo"),
            "minwage": num(r"State Facts Minimum Wage \$ ?([\d.]+)") or num(r"Minimum Wage \$ ?([\d.]+)"),
            "year": int(year.group(1)) if year else None}


def housing_wage(rep):
    """NLIHC Out of Reach: the hourly wage needed to afford a 2-bedroom at HUD's Fair Market Rent (rent <= 30% of
    income, 40 hours a week, 52 weeks), by state. Check: every state's published Housing Wage must equal its published
    2-bedroom Fair Market Rent x 12 / 0.30 / 2,080 hours, to the cent (+/- 2 cents for rounding).
    Returns (year, {fips: dict(wage2, fmr2, minwage)}, us dict)."""
    out, years = {}, set()
    for f, (n, ab) in STATES.items():
        d = _oor_page(OOR_STATE.format(ab.lower()))
        ok = d["wage2"] and d["fmr2"]
        if not rep.require(bool(ok), f"oor: {ab} housing wage and rent found", f"{d}"):
            continue
        rep.require(abs(d["fmr2"] * 12 / 0.30 / 2080 - d["wage2"]) <= 0.02, f"oor: {ab} housing wage = rent x 12 / 0.3 / 2080",
                    f"wage {d['wage2']} vs rent {d['fmr2']}")
        out[f] = d
        years.add(d["year"])
        time.sleep(0.4)
    rep.require(len(out) == 51 and len(years) == 1 and None not in years, "oor: 50 states + DC from the same edition",
                f"{len(out)} states, editions {years}")
    # Second read: NLIHC's main page lists every state's housing wage again ("8 th Highest Housing Wage $39.24 /hr").
    import html as _html
    import re as _re
    x = _html.unescape(_re.sub(r"\s+", " ", _re.sub(r"<[^>]+>", " ", _get(OOR_US).decode("utf-8", "replace"))))
    main = {m.group(1).strip(): (float(m.group(2)), int(m.group(3).replace(",", ""))) for m in
            _re.finditer(r"([A-Z][A-Za-z. ]+?) \d+ ?[a-z]{2} Highest Housing Wage \$([\d.]+) /hr Required to afford a 2 "
                         r"bedroom rental home ([\d,]+) /wk", x)}
    seen = 0
    for f, d in out.items():
        n = "District of Columbia" if f == "11" else STATES[f][0]
        hit = next((v for k, v in main.items() if k.endswith(n)), None)
        if hit is not None:
            seen += 1
            rep.require(abs(hit[0] - d["wage2"]) < 0.005, f"oor: {STATES[f][1]} main page = state page", f"{hit[0]} vs {d['wage2']}")
            d["hours"] = hit[1]                    # NLIHC: weekly hours at the minimum wage to afford a 2-bedroom
            if d["minwage"]:
                rep.require(abs(d["wage2"] / d["minwage"] * 40 - hit[1]) <= 1.0, f"oor: {STATES[f][1]} hours = wage / min wage x 40",
                            f"{hit[1]} vs {d['wage2']} / {d['minwage']} x 40")
    rep.expect(seen >= 40, "oor: main page cross-check covers most states", f"{seen} matched")
    return (years.pop() if len(years) == 1 else None), out, {"matched": seen}


# ---------------- what $100 is really worth (BEA Regional Price Parities) ----------------
# Dec 7 (Jarvis weekly review): a "your money" Find Your State edition. One free BEA download (no key), two tables in
# it: the price levels (SARPP, U.S. = 100) and the implicit regional price deflators (SAIRPD). BEA builds the deflator
# as price level x the national price index / 100, so every state's published deflator must equal that recomputation
# from its published price level (within 0.02 for rounding). If BEA's two tables disagree for any state, it blocks.
BEA_RPP_ZIP = "https://apps.bea.gov/regional/zip/SARPP.zip"


def price_parities(rep):
    """Returns (year, {fips: all-items price level, U.S. = 100}) for the newest year in the file."""
    import zipfile
    z = zipfile.ZipFile(io.BytesIO(_get(BEA_RPP_ZIP)))

    def table(prefix, line):
        name = next(n for n in z.namelist() if n.startswith(prefix + "_STATE") and n.endswith(".csv"))
        rows = [r for r in csv.DictReader(io.StringIO(z.read(name).decode("latin-1"))) if (r.get("GeoFIPS") or "").strip()]
        return {r["GeoFIPS"].strip().strip('"')[:2]: r for r in rows if str(r.get("LineCode", "")).strip() == line}

    rpp, irpd = table("SARPP", "1"), table("SAIRPD", "1")
    years = [k for k in next(iter(rpp.values())) if k.strip().isdigit()]
    year = max(years, key=int)
    num = lambda r: float(r[year]) if r and r.get(year, "").strip() not in ("", "(NA)", "(D)") else None
    us_rpp, us_irpd = num(rpp.get("00")), num(irpd.get("00"))
    rep.require(us_rpp == 100.0 and us_irpd and 80 <= us_irpd <= 200, f"bea rpp: U.S. = 100 and a national deflator ({year})",
                f"U.S. price level {us_rpp}, deflator {us_irpd}")
    out = {}
    for f, (n, ab) in STATES.items():
        p, d = num(rpp.get(f)), num(irpd.get(f))
        if not rep.require(p is not None and d is not None, f"bea rpp: {ab} in both tables", f"{p} / {d}"):
            continue
        rep.require(70 <= p <= 130, f"bea rpp: {ab} price level plausible", f"{p}")
        rep.require(abs(p * us_irpd / 100 - d) <= 0.02, f"bea rpp: {ab} deflator = price level x U.S. deflator",
                    f"price level {p} x {us_irpd} / 100 = {p * us_irpd / 100:.3f} vs published {d}")
        out[f] = p
    rep.require(len(out) == 51, "bea rpp: 50 states + DC", f"{len(out)}")
    return int(year), out


# ------------------------------------------------------------------ Census 2000 (Dec 7: "then vs now")
# Owner, Dec 7: "Yes, build it" (years of pay to buy the typical home, 2000 vs today). Census 2000 Summary File 3 has
# the same two measures our ACS boards use: median value of ALL owner-occupied homes (H085, the same universe as ACS
# B25077) and median household income (P053, income in 1999). Second check, per the two-source rule: each published
# median must sit inside the bracket where its own distribution table (H084 values, P052 incomes) crosses 50%, and a
# straight-line estimate within that bracket must land within 3% of it.
SF3_2000 = "https://api.census.gov/data/2000/dec/sf3"


def _sf3(cols, geo):
    q = urllib.parse.urlencode({"get": ",".join(cols), "for": geo, "key": census_key() or ""})
    r = json.loads(_get(f"{SF3_2000}?{q}"))
    head, key = r[0], geo.split(":")[0]
    return {row[head.index(key)]: {c: row[head.index(c)] for c in cols} for row in r[1:]}


def _sf3_brackets(group):
    """[(variable, low, high)] for a 2000 SF3 dollar-bracket table, parsed from the Census API's own labels."""
    d = json.loads(_get(f"{SF3_2000}/groups/{group}.json"))["variables"]
    out = []
    for k, v in d.items():
        if not re.fullmatch(group + r"\d{3}", k) or k.endswith("001"):
            continue
        lab = v.get("label", "")
        nums = [int(x.replace(",", "")) for x in re.findall(r"\$([\d,]+)", lab)]
        if "Less than" in lab:
            out.append((k, 0, nums[0]))
        elif "or more" in lab:
            out.append((k, nums[0], None))
        else:
            out.append((k, nums[0], nums[1] + 1))
    return sorted(out, key=lambda t: t[1])


def _median_check(rep, label, median, counts, brackets):
    total = sum(counts[k] for k, _, _ in brackets)
    half, cum = total / 2, 0
    for k, lo, hi in brackets:
        if cum + counts[k] >= half:
            inside = lo <= median and (hi is None or median < hi)
            rep.require(inside, f"2000: {label} median sits in its own distribution's middle bracket",
                        f"median {median:,} vs bracket {lo:,}-{hi if hi else 'up'}")
            if hi is not None and counts[k]:
                est = lo + (half - cum) / counts[k] * (hi - lo)
                rep.require(abs(est - median) <= 0.03 * median, f"2000: {label} median matches its brackets within 3%",
                            f"published {median:,}, from brackets {est:,.0f}")
            return
        cum += counts[k]
    rep.require(False, f"2000: {label} distribution adds up", "never reached 50%")


def census2000(rep):
    """({fips: (median home value, median household income in 1999)} for 50 states + DC, (U.S. value, U.S. income))."""
    vb, ib = _sf3_brackets("H084"), _sf3_brackets("P052")
    rep.require(len(vb) == 24 and len(ib) == 16, "2000: bracket tables have the expected 24 value / 16 income brackets",
                f"{len(vb)} / {len(ib)}")
    cols = ["H085001", "P053001"] + [k for k, _, _ in vb] + [k for k, _, _ in ib]
    out, us = {}, None
    for geo in ("state:*", "us:1"):
        rows = _sf3(cols, geo)
        for f, r in rows.items():
            if geo == "state:*" and f not in STATES:
                continue
            name = "U.S." if geo == "us:1" else STATES[f][0]
            val, inc = int(r["H085001"]), int(r["P053001"])
            rep.require(20_000 <= val <= 400_000 and 20_000 <= inc <= 100_000, f"2000: {name} values plausible",
                        f"home {val:,}, income {inc:,}")
            _median_check(rep, f"{name} home value", val, {k: int(r[k]) for k, _, _ in vb}, vb)
            _median_check(rep, f"{name} household income", inc, {k: int(r[k]) for k, _, _ in ib}, ib)
            if geo == "us:1":
                us = (val, inc)
            else:
                out[f] = (val, inc)
    rep.require(len(out) == 51, "2000: all 50 states + DC", f"{len(out)}")
    rep.require(us is not None, "2000: U.S. totals", "")
    return out, us


# ---------------- commute time (Census ACS) ----------------
def commute(rep):
    """Dec 21 (Jarvis): (year, {fips: average one-way commute in minutes}, U.S.). Recomputed as total travel time (B08013)
    ÷ workers who commute (B08303); must match the data profile's published mean (DP03_0025E) for every state."""
    if not rep.require(bool(census_key()), "Census API key available", "CENSUS_KEY not set"):
        return None, {}, None
    year = acs_year()
    if not rep.require(year is not None, "Census ACS data reachable", "no recent ACS 1-year release found"):
        return None, {}, None
    label = json.loads(_plain_get(VARS.format(year, "/profile", "DP03_0025E"))).get("label", "")
    rep.require("Mean travel time to work" in label, "commute: profile variable is the mean travel time", label)
    agg, n = _acs(year, "B08013_001E", "state:*"), _acs(year, "B08303_001E", "state:*")
    pub = {f: v for f, v in _acs(year, "DP03_0025E", "state:*", profile=True).items() if f in STATES}
    rep.require(len(pub) == 51, f"ACS {year} commute: all 50 states + DC", f"{len(pub)}")
    bad = [STATES[f][1] for f, v in pub.items() if f not in agg or not n.get(f) or abs(agg[f] / n[f] - v) > 0.06]
    rep.require(not bad, f"ACS {year} commute: total minutes ÷ commuters matches the published mean", f"differ for {bad[:6]}")
    rep.require(all(10 <= v <= 45 for v in pub.values()), "commute: minutes plausible (10-45)", "")
    prev = year - 1 if year - 1 != 2020 else 2019
    before = _acs(prev, "DP03_0025E", "state:*", profile=True)
    jumpy = [STATES[f][1] for f, v in pub.items() if f in before and abs(v - before[f]) > 3 * (year - prev)]
    rep.require(not jumpy, f"commute: realistic change vs. {prev}", f"{jumpy}")
    us = _acs(year, "DP03_0025E", "us:1", profile=True).get("1")
    rep.require(us is not None and min(pub.values()) <= us <= max(pub.values()), "commute: U.S. between the states", f"{us}")
    return year, pub, us


# ---------------- state minimum wages on January 1, 2027 ----------------
# Dec 21 (Jarvis), hand-checked: general statewide rate in effect on Jan 1, 2027 (federal $7.25 where the state has none or
# a lower one). (old, new): old = 2026 rate for the 16 states whose rate rises on Jan 1; None = no change that day.
# Raises checked in 4 places that agree (GTM, Nextep, Workforce.com, WorldatWork quoting EPI's table); the rest match
# NLIHC's state pages (2026) or, for Florida ($15 since Sept 30, 2026), GTM + Nextep. Alaska is $14 until July 1, 2027.
# minimum_wage_2027() re-reads the sources at build time and blocks if any state disagrees. Dec 29 (Jarvis): GTM now sits
# behind a bot check, so each state's second source (besides Nextep) is: the 16 raises = EPI's table as printed by
# WorldatWork and/or Workforce.com's table; the other 34 = NLIHC's state pages; Florida = Paycom (NLIHC still has the
# rate from before Sept 30, 2026).
MINWAGE_2027 = {
    "AL": (None, 7.25), "AK": (None, 14.00), "AZ": (15.15, 15.65), "AR": (None, 11.00), "CA": (16.90, 17.40),
    "CO": (15.16, 15.71), "CT": (16.94, 17.48), "DE": (None, 15.00), "DC": (None, 18.40), "FL": (None, 15.00),
    "GA": (None, 7.25), "HI": (None, 16.00), "ID": (None, 7.25), "IL": (None, 15.00), "IN": (None, 7.25),
    "IA": (None, 7.25), "KS": (None, 7.25), "KY": (None, 7.25), "LA": (None, 7.25), "ME": (15.10, 15.70),
    "MD": (None, 15.00), "MA": (None, 15.00), "MI": (13.73, 15.00), "MN": (11.41, 11.87), "MS": (None, 7.25),
    "MO": (None, 15.00), "MT": (10.85, 11.20), "NE": (15.00, 15.26), "NV": (None, 12.00), "NH": (None, 7.25),
    "NJ": (15.92, 16.48), "NM": (None, 12.00), "NY": (None, 16.00), "NC": (None, 7.25), "ND": (None, 7.25),
    "OH": (11.00, 11.40), "OK": (None, 7.25), "OR": (None, 15.55), "PA": (None, 7.25), "RI": (16.00, 17.00),
    "SC": (None, 7.25), "SD": (11.85, 12.30), "TN": (None, 7.25), "TX": (None, 7.25), "UT": (None, 7.25),
    "VT": (14.42, 14.91), "VA": (12.77, 13.75), "WA": (17.13, 17.73), "WV": (None, 8.75), "WI": (None, 7.25),
    "WY": (None, 7.25)}
MINWAGE_RAISES = {"EPI via WorldatWork": "https://worldatwork.org/publications/worldatwork-today/16-u-s-states-raising-minimum-wage-rates-on-jan-1",
                  "Workforce.com": "https://www.workforce.com/news/minimum-wage-in-2027"}
MINWAGE_FL = "https://www.paycom.com/resources/blog/minimum-wage-rate-by-state/"
MINWAGE_NEXTEP = "https://www.nextep.com/blog/2027-minimum-wage-increases-for-states-and-cities/"


def minimum_wage_2027(rep):
    """{fips: (old or None, new)}; every state's Jan 1, 2027 rate must match Nextep and a second source, read fresh."""
    import html as _html
    import re as _re
    from concurrent.futures import ThreadPoolExecutor
    clean = lambda s: _re.sub(r"\s+", " ", _html.unescape(_re.sub(r"<[^>]+>", " ", _re.sub(
        r"<(script|style)\b.*?</\1>", " ", s, flags=_re.S)))).strip()
    want = {STATES[f][0]: MINWAGE_2027[ab] for f, (_, ab) in STATES.items() if MINWAGE_2027[ab][0]}
    read = 0
    for src, url in MINWAGE_RAISES.items():
        try:
            x = clean(_get(url).decode("utf-8", "replace"))
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            rep.expect(False, f"minimum wage: {src} reachable", f"{e}")      # one down is fine: the other must match
            continue
        read += 1
        i = x.find("Arizona $")
        table = x[i:x.find("Washington $", i) + 40] if i >= 0 else ""
        got = {m.group(1): (float(m.group(2)), float(m.group(3))) for m in _re.finditer(
            r"([A-Z][a-z]+(?: [A-Z][a-z]+)?) \$(\d+(?:\.\d\d)?) \$(\d+(?:\.\d\d)?)", table)}
        rep.require(got == want, f"minimum wage: {src} lists the same raises, old and new",
                    f"{sorted(set(got.items()) ^ set(want.items()))[:4]}")
    if not read:
        raise urllib.error.URLError("neither list of the Jan 1 raises could be read")
    same = [ab for ab, (old, _) in MINWAGE_2027.items() if old is None and ab != "FL"]
    with ThreadPoolExecutor(3) as ex:
        oor = dict(zip(same, ex.map(lambda ab: _oor_page(OOR_STATE.format(ab.lower()))["minwage"], same)))
    for ab in same:
        rep.require(oor[ab] == MINWAGE_2027[ab][1], f"minimum wage: {ab} matches NLIHC", f"{MINWAGE_2027[ab][1]} vs {oor[ab]}")
    fl = clean(_get(MINWAGE_FL).decode("utf-8", "replace"))
    m = _re.search(r"On Sept\. 30, 2026, the minimum wage in Florida will rise to \$(\d+\.\d\d)", fl)
    rep.require(bool(m) and float(m.group(1)) == MINWAGE_2027["FL"][1], "minimum wage: FL matches Paycom", f"{m and m.group(1)}")
    nx = clean(_get(MINWAGE_NEXTEP).decode("utf-8", "replace"))
    i = nx.find("Alabama $")
    j = nx.find("Local Minimum Wage Increases", max(i, 0))    # the phrase is also in the page's contents list
    rep.require(0 <= i < j, "minimum wage: Nextep's state list found", f"{i}, {j}")
    nx = nx[i:j]
    out = {}
    for f, (n, ab) in STATES.items():
        old, new = MINWAGE_2027[ab]
        full = "District of Columbia" if ab == "DC" else n
        m = _re.search(r"(?<!West )" + _re.escape(full) + r"(?: \(Washington DC\))? \$(\d+\.\d\d)", nx)
        rep.require(bool(m) and float(m.group(1)) == new, f"minimum wage: {ab} matches Nextep", f"{new} vs {m and m.group(1)}")
        rep.require(old is None or 0 < new - old <= 2, f"minimum wage: {ab} raise plausible", f"{old} -> {new}")
        out[f] = (old, new)
    raised = sum(1 for o, _ in out.values() if o)
    rep.require(len(out) == 51 and raised == 16, "minimum wage: 50 states + DC, 16 raises on Jan 1 (EPI's count)", f"{len(out)}, {raised}")
    return out


# ---------------- margins of error (Dec 29) ----------------
# Owner, Dec 29: "I dont want any ambiguity in them to leave any room for debate on whether its right or wrong." The Dec 24
# scatter called Vermont and Nevada winners on incomes inside the Census's own margin of error of the U.S. figure. A state
# is only put in a corner when its gap from the U.S. is bigger than the combined 90% margin of error on both numbers.
def acs_moe(rep, year, var, profile=False):
    """({fips: margin}, U.S. margin) for an estimate variable ('..._001E' -> '..._001M'). Negative codes mean 'no margin
    needed' (a controlled count) and count as 0."""
    mv = var[:-1] + "M"
    st = {f: max(0.0, v) for f, v in _acs(year, mv, "state:*", profile=profile).items() if f in STATES}
    us = max(0.0, _acs(year, mv, "us:1", profile=profile).get("1", 0.0))
    rep.require(len(st) == 51, f"ACS {year} {mv}: margins of error for all 50 states + DC", f"{len(st)}")
    return st, us


def too_close(vals, us, moe, us_moe):
    """States whose difference from the U.S. figure is within the combined margin of error."""
    return {f for f, v in vals.items() if abs(v - us) <= (moe.get(f, 0.0) ** 2 + us_moe ** 2) ** 0.5}


BITE_BINS = [("B25091_%03dE" % (3 + i), lo, hi) for i, (lo, hi) in enumerate(
    ((0, 10), (10, 15), (15, 20), (20, 25), (25, 30), (30, 35), (35, 40), (40, 50), (50, 101)))]


def bite_check(rep, year, vals):
    """Second check for 'bite': each state's median must sit in the bracket where its own distribution (B25091, homes with
    a mortgage) crosses 50%."""
    label = json.loads(_plain_get(VARS.format(year, "", BITE_BINS[0][0]))).get("label", "")
    rep.require("with a mortgage" in label and "Less than 10.0 percent" in label, "bite: B25091 brackets are homes with a mortgage", label)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(5) as ex:
        cols = list(ex.map(lambda b: _acs(year, b[0], "state:*"), BITE_BINS))
    for f, v in vals.items():
        n = [c.get(f, 0.0) for c in cols]
        half, cum = sum(n) / 2, 0.0
        for x, (_, lo, hi) in zip(n, BITE_BINS):
            cum += x
            if cum >= half:
                rep.require(lo - 0.05 <= v <= hi + 0.05, f"{STATES[f][1]} bite: median sits in its middle bracket", f"{v} vs {lo}-{hi}%")
                break
