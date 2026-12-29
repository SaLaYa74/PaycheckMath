"""Paycheck Math 'light' look: warm white, big friendly type, chunky bright bars, an icon above each bar.
One idea per graphic. All artwork (icons, Penny) is original."""
from html import escape

HANDLE = "@paycheck_math"
PALETTE = ["#EF4444", "#F97316", "#22C55E", "#3B82F6", "#A855F7", "#EAB308", "#14B8A6"]
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
         '<link href="https://fonts.googleapis.com/css2?family=Baloo+2:wght@600;700;800&family=Nunito:wght@600;700;800&display=block" rel="stylesheet">')

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:100%;height:100%}
body{background:#FFFDF7;color:#1F2937;font-family:Nunito,Arial,sans-serif;overflow:hidden;-webkit-font-smoothing:antialiased}
.f{width:100%;height:100%;display:flex;flex-direction:column;padding:70px 64px 60px;
   background:radial-gradient(1100px 700px at 50% 0%,#FFF4DC 0%,#FFFDF7 60%)}
.f.tall{padding:190px 60px 250px}
.t{font-family:"Baloo 2",Arial,sans-serif;font-weight:800;font-size:104px;line-height:.95;text-align:center;letter-spacing:-1px}
.t em{font-style:normal;color:var(--hl)}
.s{font-size:32px;font-weight:700;color:#6B7280;text-align:center;margin-top:16px}
.chart{flex:1;display:flex;align-items:flex-end;gap:22px;padding:0 6px;margin-top:20px;min-height:0;border-bottom:5px solid #1F2937}
.col{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%;min-width:0}
.bar{width:100%;border-radius:22px 22px 6px 6px;position:relative;display:flex;justify-content:center;
     box-shadow:inset 0 -14px 0 rgba(0,0,0,.08)}
.val{font-family:"Baloo 2";font-weight:800;color:#fff;font-size:54px;margin-top:10px;text-shadow:0 2px 0 rgba(0,0,0,.15);white-space:nowrap}
.val.out{position:absolute;bottom:100%;margin:0 0 6px;color:#1F2937;text-shadow:none}
.icon{width:118px;height:118px;border-radius:50%;background:#fff;border:5px solid #1F2937;display:flex;
      align-items:center;justify-content:center;margin-bottom:14px;box-shadow:0 6px 0 rgba(0,0,0,.08)}
.labels{display:flex;gap:22px;padding:14px 6px 0}
.lab{flex:1;text-align:center;font-weight:800;font-size:30px;line-height:1.1;min-width:0}
.lab small{display:block;font-size:22px;color:#6B7280;font-weight:700;margin-top:4px}
.foot{display:flex;justify-content:space-between;align-items:center;margin-top:26px;font-size:24px;color:#6B7280;font-weight:700}
.handle{font-size:22px;opacity:.6}
"""

# Simple original icons (viewBox 0 0 64 64)
ICONS = {
    "egg": '<ellipse cx="32" cy="35" rx="17" ry="22" fill="#FFF7E6" stroke="#1F2937" stroke-width="3.5"/><ellipse cx="26" cy="27" rx="4" ry="6" fill="#fff"/>',
    "milk": '<path d="M22 14h20v8l6 8v24H16V30l6-8z" fill="#fff" stroke="#1F2937" stroke-width="3.5" stroke-linejoin="round"/><path d="M16 38h32v10H16z" fill="#60A5FA"/>',
    "beef": '<path d="M14 34c0-12 12-20 24-18s14 12 12 20-12 14-22 12-14-6-14-14z" fill="#F87171" stroke="#1F2937" stroke-width="3.5"/><ellipse cx="38" cy="30" rx="5" ry="4" fill="#fff"/>',
    "bread": '<path d="M12 30c0-10 10-14 20-14s20 4 20 14c0 4-3 5-5 5v15H17V35c-2 0-5-1-5-5z" fill="#F4B860" stroke="#1F2937" stroke-width="3.5" stroke-linejoin="round"/>',
    "coffee": '<path d="M14 24h30v16a12 12 0 0 1-12 12h-6a12 12 0 0 1-12-12z" fill="#fff" stroke="#1F2937" stroke-width="3.5"/><path d="M44 28h4a6 6 0 0 1 0 12h-4" fill="none" stroke="#1F2937" stroke-width="3.5"/><path d="M24 10c-3 4 3 6 0 10M32 10c-3 4 3 6 0 10" stroke="#9CA3AF" stroke-width="3" fill="none" stroke-linecap="round"/>',
    "bulb": '<path d="M32 10a16 16 0 0 0-9 29v7h18v-7a16 16 0 0 0-9-29z" fill="#FDE047" stroke="#1F2937" stroke-width="3.5"/><path d="M24 52h16" stroke="#1F2937" stroke-width="3.5" stroke-linecap="round"/>',
    "gas": '<rect x="14" y="12" width="24" height="40" rx="4" fill="#F87171" stroke="#1F2937" stroke-width="3.5"/><rect x="19" y="18" width="14" height="10" fill="#fff"/><path d="M38 24l8 6v16a4 4 0 0 1-8 0V36" fill="none" stroke="#1F2937" stroke-width="3.5" stroke-linecap="round"/>',
    "house": '<path d="M10 32L32 12l22 20" fill="none" stroke="#1F2937" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round"/><path d="M16 30v22h32V30" fill="#FDBA74" stroke="#1F2937" stroke-width="3.5"/><rect x="27" y="38" width="10" height="14" fill="#1F2937"/>',
    "pay": '<rect x="8" y="18" width="48" height="28" rx="5" fill="#86EFAC" stroke="#1F2937" stroke-width="3.5"/><circle cx="32" cy="32" r="7" fill="#fff" stroke="#1F2937" stroke-width="3"/><text x="32" y="36" text-anchor="middle" font-family="Arial" font-weight="900" font-size="11" fill="#1F2937">$</text>',
    "prices": '<path d="M12 14h22l18 18-20 20-20-18z" fill="#C4B5FD" stroke="#1F2937" stroke-width="3.5" stroke-linejoin="round"/><circle cx="22" cy="24" r="4" fill="#fff" stroke="#1F2937" stroke-width="3"/>',
    "rent": '<rect x="14" y="10" width="36" height="44" rx="3" fill="#93C5FD" stroke="#1F2937" stroke-width="3.5"/><g fill="#fff"><rect x="20" y="16" width="8" height="8"/><rect x="36" y="16" width="8" height="8"/><rect x="20" y="30" width="8" height="8"/><rect x="36" y="30" width="8" height="8"/></g><rect x="28" y="42" width="8" height="12" fill="#1F2937"/>',
    "cart": '<path d="M8 14h8l6 26h26l6-18H20" fill="none" stroke="#1F2937" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round"/><circle cx="26" cy="48" r="4" fill="#1F2937"/><circle cx="44" cy="48" r="4" fill="#1F2937"/><path d="M22 22h28l-4 12H25z" fill="#FCD34D"/>',
    # proteins (Oct 28)
    "chicken": '<path d="M40 10c9 0 15 7 14 16-1 10-11 15-20 13l-9 9" fill="none" stroke="#1F2937" stroke-width="3.5"/><path d="M40 10c9 0 15 7 14 16-1 10-11 15-20 13-6-2-8-8-6-14 2-9 6-15 12-15z" fill="#F4B860" stroke="#1F2937" stroke-width="3.5"/><path d="M28 36l-9 9" stroke="#1F2937" stroke-width="7" stroke-linecap="round"/><circle cx="15" cy="47" r="5" fill="#fff" stroke="#1F2937" stroke-width="3"/><circle cx="19" cy="51" r="5" fill="#fff" stroke="#1F2937" stroke-width="3"/>',
    "breast": '<path d="M14 40c-2-14 10-26 24-26 9 0 14 6 14 13 0 14-14 25-26 25-7 0-11-5-12-12z" fill="#FBCFE8" stroke="#1F2937" stroke-width="3.5"/><path d="M24 40c6-2 12-8 16-16" fill="none" stroke="#F9A8D4" stroke-width="3" stroke-linecap="round"/>',
    "pork": '<path d="M12 30c0-10 10-16 22-16s20 8 20 18-8 18-20 18c-6 0-9-4-12-4s-10 2-10-16z" fill="#FCA5A5" stroke="#1F2937" stroke-width="3.5"/><path d="M17 28c1-7 8-11 17-11" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round"/><circle cx="38" cy="33" r="5" fill="#fff" stroke="#1F2937" stroke-width="3"/>',
    "steak": '<path d="M10 34c0-12 12-20 26-20 11 0 18 6 18 15 0 13-14 22-28 22-10 0-16-7-16-17z" fill="#DC2626" stroke="#1F2937" stroke-width="3.5"/><path d="M22 36c5 0 8-6 14-6s8 4 8 4" fill="none" stroke="#FEE2E2" stroke-width="4" stroke-linecap="round"/>',
    "bacon": '<path d="M8 22c8-6 14 6 22 0s14 6 22 0l4 10c-8 6-14-6-22 0s-14-6-22 0z" fill="#F87171" stroke="#1F2937" stroke-width="3.5" stroke-linejoin="round"/><path d="M10 40c8-6 14 6 22 0s14 6 22 0" fill="none" stroke="#1F2937" stroke-width="3.5"/><path d="M14 27c6-3 10 3 16 0s10 3 16 0" fill="none" stroke="#FFF7ED" stroke-width="3"/>',
    "clock": '<circle cx="32" cy="32" r="22" fill="#fff" stroke="#1F2937" stroke-width="3.5"/><path d="M32 18v14l10 6" fill="none" stroke="#1F2937" stroke-width="3.5" stroke-linecap="round"/>',
}


def icon(name, px=78):
    return f'<svg width="{px}" height="{px}" viewBox="0 0 64 64">{ICONS.get(name, ICONS["prices"])}</svg>'

GOOD_TO_BAD = ("#16A34A", "#65A30D", "#CA8A04", "#EA580C", "#DC2626")


def ramp(k, n, stops=GOOD_TO_BAD):
    """Color k of n along a gradient (default green → red), for coloring ranked rows."""
    t = k / max(1, n - 1) * (len(stops) - 1)
    i = min(int(t), len(stops) - 2)
    f = t - i
    a, b = (tuple(int(c[j:j + 2], 16) for j in (1, 3, 5)) for c in (stops[i], stops[i + 1]))
    return "#" + "".join(f"{round(x + (y - x) * f):02X}" for x, y in zip(a, b))


def _page(body, tall, source):
    return f'''<!doctype html><html><head><meta charset="utf-8">{FONTS}<style>{CSS}</style></head>
<body><div class="f{' tall' if tall else ''}">{body}
<div class="foot"><div>Source: {escape(source)}</div><div class="handle">{HANDLE}</div></div></div></body></html>'''


def bars(title, highlight, subtitle, items, source, tall=True, p=1.0, hl_color="#F97316", fmt=None):
    """Big vertical bar chart. title may contain {hl} where the highlighted word goes.
    items: [dict(label, sub, value, icon, value_label?, color?)] — values must be >= 0."""
    n = len(items)
    hi = max(i["value"] for i in items) or 1
    cols, labs = [], []
    for k, it in enumerate(items):
        color = it.get("color") or PALETTE[k % len(PALETTE)]
        h = max(3.0, it["value"] / hi * 100 * p)
        short = h < 16
        vl = it.get("value_label") or (fmt(it["value"]) if fmt else f'{it["value"]:g}')
        op = f"opacity:{min(1, p * 1.3):.2f}"
        above = f'<div class="val" style="color:#1F2937;text-shadow:none;margin:0 0 8px;{op}">{escape(vl)}</div>' if short else ""
        inside = "" if short else f'<div class="val" style="{op}">{escape(vl)}</div>'
        cols.append(f'''<div class="col"><div class="icon" style="opacity:{min(1, p * 1.6):.2f}">{icon(it.get("icon"))}</div>
  {above}<div class="bar" style="height:{h:.1f}%;background:{color}">{inside}</div></div>''')
        sub = f'<small>{escape(it["sub"])}</small>' if it.get("sub") else ""
        labs.append(f'<div class="lab">{escape(it["label"])}{sub}</div>')
    t = escape(title).replace("{hl}", f"<em>{escape(highlight)}</em>")
    body = f'''<div class="t" style="--hl:{hl_color}">{t}</div><div class="s">{escape(subtitle)}</div>
<div class="chart" style="gap:{22 if n > 3 else 60}px">{''.join(cols)}</div><div class="labels" style="gap:{22 if n > 3 else 60}px">{''.join(labs)}</div>'''
    return _page(body, tall, source)


def line(title, highlight, subtitle, pts, fmt, source, color="#3B82F6", marker=None, tall=True, p=1.0, hl_color="#3B82F6"):
    """Light-theme trend line, drawn left→right; optional labeled reference point (e.g. 'a year ago')."""
    vals = [v for _, v in pts]
    W, H, pl, pt, pb = 900, 900, 30, 90, 70
    pr = 200 + 38 * max(0, len(fmt(vals[-1])) - 5)   # room for the end label ("$37.81" needs more than "$6.79"; "7.32%" clipped at 170)
    lo, hi = min(vals), max(vals)
    sp = (hi - lo) or 1
    lo, hi = lo - sp * .15, hi + sp * .2
    xs = [pl + i * (W - pl - pr) / (len(pts) - 1) for i in range(len(pts))]
    ys = [pt + (hi - v) / (hi - lo) * (H - pt - pb) for v in vals]
    n = max(2, int(round(p * (len(pts) - 1))) + 1)
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs[:n], ys[:n]))
    area = f"{xs[0]:.1f},{H - pb} " + path + f" {xs[n - 1]:.1f},{H - pb}"
    ticks, seen = "", set()
    for i, (d, _) in enumerate(pts):
        if d.month == 1 and d.year not in seen:
            seen.add(d.year)
            ticks += f'<text x="{xs[i]:.0f}" y="{H - 20}" text-anchor="middle" font-family="Nunito" font-weight="800" font-size="30" fill="#6B7280">{d.year}</text>'
    mk = ""
    if marker and marker[0] < n:
        i, text = marker
        mk = (f'<line x1="{xs[i]:.1f}" y1="{ys[i]:.1f}" x2="{xs[i]:.1f}" y2="{H - pb}" stroke="#9CA3AF" stroke-width="3" stroke-dasharray="8 8"/>'
              f'<circle cx="{xs[i]:.1f}" cy="{ys[i]:.1f}" r="14" fill="#fff" stroke="#1F2937" stroke-width="5"/>'
              f'<text x="{xs[i]:.1f}" y="{ys[i] - 30:.1f}" text-anchor="middle" font-family="Baloo 2" font-weight="800" font-size="40" fill="#1F2937">{escape(text)}</text>')
    end = (f'<circle cx="{xs[n-1]:.1f}" cy="{ys[n-1]:.1f}" r="18" fill="{color}" stroke="#fff" stroke-width="5"/>'
           f'<text x="{xs[n-1] + 26:.1f}" y="{ys[n-1] + 20:.1f}" font-family="Baloo 2" font-weight="800" font-size="70" fill="{color}" opacity="{min(1, p * 1.3):.2f}">{escape(fmt(vals[n-1]))}</text>')
    svg = f'''<svg width="100%" viewBox="0 0 {W} {H}" style="overflow:visible">
 <polygon points="{area}" fill="{color}" opacity=".12"/>
 <line x1="{pl}" y1="{H - pb}" x2="{W - pr}" y2="{H - pb}" stroke="#1F2937" stroke-width="5"/>
 <polyline points="{path}" fill="none" stroke="{color}" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>{mk}{end}{ticks}</svg>'''
    t = escape(title).replace("{hl}", f"<em>{escape(highlight)}</em>")
    body = f'''<div class="t" style="--hl:{hl_color}">{t}</div><div class="s">{escape(subtitle)}</div>
<div style="flex:1;display:flex;align-items:center;margin-top:20px">{svg}</div>'''
    return _page(body, tall, source)


def board(title, highlight, subtitle, rows, source, tall=True, p=1.0, hl_color="#3B82F6", flip=False, cta="", pill="", notes=()):
    """'Find your state' board: every row on one screen, two columns, highest → lowest.
    flip=True runs the rank colors red → green (for boards where the top is the bad end, e.g. rent).
    rows: [dict(label, value_label, note?, note_color?, color?)] in display order. Rows fade in top-down with p."""
    n = len(rows)
    half = (n + 1) // 2
    html_cols = []
    for c, part in enumerate((rows[:half], rows[half:])):
        cells = []
        for j, r in enumerate(part):
            k = c * half + j
            op = max(0.0, min(1.0, (p - k / n * 0.6) / 0.4))
            note = (f'<div class="nt" style="color:{r.get("note_color", "#6B7280")}">{escape(r["note"])}</div>'
                    if r.get("note") else "")
            tint = ramp(n - 1 - k if flip else k, n)
            cells.append(f'''<div class="row" style="opacity:{op:.2f};background:{tint}1A;box-shadow:inset 7px 0 0 {tint}"><div class="rk" style="background:{tint}">{r.get("rank", k + 1)}</div>
  <div class="nm">{escape(r["label"])}</div>{note}
  <div class="vl" style="color:{r.get("color", "#1F2937")}">{escape(r["value_label"])}</div></div>''')
        html_cols.append(f'<div class="bcol">{"".join(cells)}</div>')
    fs, t = fit(title, highlight, size=104 if not pill else 84)
    tag = (f'<div style="align-self:center;background:#1F2937;color:#FDE047;font-family:\'Baloo 2\';font-weight:800;font-size:28px;'
           f'letter-spacing:2px;border-radius:999px;padding:4px 26px;margin-bottom:14px">{escape(pill)}</div>' if pill else "")
    css = f"""<style>.board{{flex:1;display:flex;gap:22px;margin-top:18px;min-height:0}}
.bcol{{flex:1;display:flex;flex-direction:column;justify-content:space-between;min-width:0}}
.row{{display:flex;align-items:center;gap:8px;background:#fff;border-radius:14px;padding:0 14px 0 6px;
     box-shadow:0 3px 0 rgba(0,0,0,.06);height:{92 / half:.2f}%}}
.rk{{width:32px;height:32px;border-radius:50%;flex:none;margin-left:8px;font-family:"Baloo 2";font-weight:800;font-size:18px;
     color:#fff;display:flex;align-items:center;justify-content:center;line-height:1}}
.nm{{flex:1;font-weight:800;font-size:26px;line-height:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}}
.nt{{font-size:18px;font-weight:800;white-space:nowrap}}
.vl{{font-family:"Baloo 2";font-weight:800;font-size:30px;line-height:1;white-space:nowrap;min-width:92px;text-align:right}}</style>"""
    body = f'''{css}{tag}<div class="t" style="--hl:{hl_color};font-size:{fs}px">{t}</div><div class="s">{escape(subtitle)}</div>{_notes(notes)}
<div class="board">{"".join(html_cols)}</div>'''
    if cta:      # Nov 8: the board Reels reach thousands but convert ~0 to follows; say what following gets you
        body += (f'<div style="align-self:center;margin-top:18px;background:#1F2937;color:#fff;font-family:\'Baloo 2\';'
                 f'font-weight:800;font-size:30px;padding:8px 28px;border-radius:999px">{escape(cta)}</div>')
    return _page(body, tall, source)


def hbars(title, highlight, subtitle, rows, source, hl_color="#3B82F6", tall=False, note=""):
    """Simple side-by-side comparison: one horizontal bar per row, biggest first, big type.
    rows: [dict(label, value, value_label, sub?, color?, icon? (ICONS name), img? (image URI, e.g. a flag),
    chip? (short text badge), mark? (highlight this row, e.g. the U.S.))]. Values must be >= 0."""
    n = len(rows)
    hi = max(r["value"] for r in rows) or 1
    out = []
    for k, r in enumerate(rows):
        color = r.get("color") or PALETTE[k % len(PALETTE)]
        if r.get("img"):
            badge = f'<img src="{r["img"]}" style="width:96px;height:64px;object-fit:cover;border-radius:10px;border:4px solid #1F2937">'
        elif r.get("chip"):
            badge = (f'<div style="width:84px;height:84px;border-radius:50%;background:{color};border:5px solid #1F2937;display:flex;'
                     f'align-items:center;justify-content:center;font-family:\'Baloo 2\';font-weight:800;font-size:30px;color:#fff">{escape(r["chip"])}</div>')
        else:
            badge = (f'<div style="width:96px;height:96px;border-radius:50%;background:#fff;border:5px solid #1F2937;display:flex;'
                     f'align-items:center;justify-content:center">{icon(r.get("icon"), 74)}</div>')
        w = max(1.5, r["value"] / hi * 100)
        inside = w > 30
        val = f'<div class="hv{" in" if inside else ""}">{escape(r["value_label"])}</div>'
        sub = f'<small>{escape(r["sub"])}</small>' if r.get("sub") else ""
        out.append(f'''<div class="hr{" mk" if r.get("mark") else ""}"><div class="hb">{badge}</div>
  <div class="hl">{escape(r["label"])}{sub}</div>
  <div class="ht"><div class="hf" style="width:{w:.1f}%;background:{color}">{val if inside else ""}</div>{"" if inside else val}</div></div>''')
    css = f"""<style>.hrs{{flex:1;display:flex;flex-direction:column;justify-content:space-evenly;margin-top:24px;min-height:0}}
.hr{{display:flex;align-items:center;gap:18px;height:{min(13, 88 / n):.2f}%;padding:0 14px;border-radius:22px}}
.hr.mk{{background:#fff;box-shadow:0 0 0 5px {hl_color} inset,0 6px 0 rgba(0,0,0,.06)}}
.hb{{width:100px;display:flex;justify-content:center;flex:none}}
.hl{{width:{250 if n > 6 else 300}px;flex:none;font-weight:800;font-size:{32 if n > 6 else 38}px;line-height:1.05}}
.hl small{{display:block;font-size:{20 if n > 6 else 24}px;color:#6B7280;font-weight:700;margin-top:4px}}
.ht{{flex:1;display:flex;align-items:center;gap:12px;height:100%;min-width:0}}
.hf{{height:{58 if n > 6 else 76}%;max-height:84px;border-radius:14px;display:flex;align-items:center;justify-content:flex-end;
     box-shadow:inset 0 -8px 0 rgba(0,0,0,.08)}}
.hv{{font-family:"Baloo 2";font-weight:800;font-size:{42 if n > 6 else 52}px;white-space:nowrap;color:#1F2937;line-height:1}}
.hv.in{{color:#fff;padding:0 18px;text-shadow:0 2px 0 rgba(0,0,0,.15)}}
.nt{{text-align:center;font-size:26px;font-weight:700;color:#6B7280;margin-top:10px}}</style>"""
    t = escape(title).replace("{hl}", f"<em>{escape(highlight)}</em>")
    size = 104 if len(title.replace("{hl}", highlight)) <= 16 else 88          # keep short titles on one line
    body = f'''{css}<div class="t" style="--hl:{hl_color};font-size:{size}px">{t}</div><div class="s">{escape(subtitle)}</div>
<div class="hrs">{"".join(out)}</div>{f'<div class="nt">{escape(note)}</div>' if note else ""}'''
    return _page(body, tall, source)


# ---- Nov 20 (owner: "maps of the US... color coded based on... most expensive states"): choropleth map card ----
def map_svg(ranks, labels, bins, p=1.0, outline=(), show=(), small_list=True, colors=None):
    """The US map as an SVG string (used by the map card and the voiced videos). outline: FIPS codes drawn with a
    thick dark border, for the states the narrator is talking about."""
    from . import usmap as U
    from .data import STATES
    S = U.shapes()
    grp = lambda r: min((r - 1) // 10, 4)
    paths, texts = [], []
    small = sorted((f for f in S if f in U.SMALL), key=lambda f: S[f]["cy"])
    for f, s in S.items():
        r = ranks[f]
        d = 0.08 + 0.62 * (51 - r) / 50
        op = 1.0 if f in show else max(0.0, min(1.0, (p - d) / 0.12))
        fill, ink = colors[f] if colors else (bins[grp(r)][0], bins[grp(r)][1])   # colors: {fips: (fill, ink)}
        paths.append(f'<path d="{s["d"]}" fill="#E5E7EB" stroke="#fff" stroke-width="1.6"/>'
                     f'<path d="{s["d"]}" fill="{fill}" opacity="{op:.2f}" stroke="#fff" stroke-width="1.6"/>')
        if f in U.SMALL:
            continue
        tiny = s["area"] < 1500                      # Hawaii: label beside the islands, not on them
        x, y = (s["cx"] + 58, s["cy"] + 4) if tiny else (s["cx"], s["cy"])
        fs = 24 if tiny else max(17.0, min(27.0, 0.85 * s["w"] / (0.62 * max(len(labels[f]), 3))))
        ink = "#1F2937" if tiny else ink
        halo = "#FFFFFF" if ink != "#fff" else "rgba(0,0,0,.35)"
        texts.append(f'<text x="{x:.1f}" y="{y + fs * 0.35:.1f}" text-anchor="middle" font-family="Baloo 2" font-weight="800" '
                     f'font-size="{fs:.1f}" fill="{ink}" stroke="{halo}" stroke-width="{3.5 if ink != "#fff" else 2.5}" '
                     f'paint-order="stroke" stroke-linejoin="round" opacity="{op:.2f}">{escape(labels[f])}</text>')
    for k, f in enumerate(small if small_list else ()):
        s, r = S[f], ranks[f]
        d = 0.08 + 0.62 * (51 - r) / 50
        op = max(0.0, min(1.0, (p - d) / 0.12))
        y = 150 + k * 40
        texts.append(f'<line x1="{s["cx"]:.1f}" y1="{s["cy"]:.1f}" x2="968" y2="{y - 7}" stroke="#9CA3AF" stroke-width="1.5"/>'
                     f'<rect x="970" y="{y - 22}" width="22" height="22" rx="5" fill="{colors[f][0] if colors else bins[grp(r)][0]}" opacity="{max(op, .25):.2f}"/>'
                     f'<text x="999" y="{y - 4}" font-family="Baloo 2" font-weight="800" font-size="24" fill="#1F2937" '
                     f'opacity="{op:.2f}">{STATES[f][1]} {escape(labels[f])}</text>')
    hi = "".join(f'<path d="{S[f]["d"]}" fill="none" stroke="#111827" stroke-width="5" stroke-linejoin="round"/>'
                 for f in outline if f in S)
    return f'<svg viewBox="-6 -4 1122 622" style="width:calc(100% + 80px);margin:0 -40px">{"".join(paths)}{hi}{"".join(texts)}</svg>'


def usmap(title, highlight, subtitle, ranks, labels, bins, source, tall=True, p=1.0, hl_color="#EF4444", cta="",
          top=(), bottom=(), top_label="Highest", bottom_label="Lowest"):
    """Every state colored by its rank group. ranks: {fips: 1..51}; labels: {fips: short value like '24%'};
    bins: [(fill, text color, legend label, legend range)] for ranks 1-10, 11-20, 21-30, 31-40, 41-51.
    top/bottom: [(name, value)] for the two lists under the map. States fill in from the bottom rank up as p rises."""
    svg = map_svg(ranks, labels, bins, p)
    legend = "".join(f'<div class="lg"><i style="background:{b[0]}"></i><b>{escape(b[2])}</b><small>{escape(b[3])}</small></div>'
                     for b in bins)
    lists = ""
    if top or bottom:
        col = lambda head, rows, color: (f'<div class="ls"><div class="lh" style="color:{color}">{escape(head)}</div>' + "".join(
            f'<div class="lr"><span>{escape(n)}</span><b>{escape(v)}</b></div>' for n, v in rows) + "</div>")
        lists = f'<div class="lists">{col(top_label, top, bins[0][0])}{col(bottom_label, bottom, "#6B7280")}</div>'
    t = escape(title).replace("{hl}", f"<em>{escape(highlight)}</em>").replace("\n", "<br>")
    css = """<style>.mapw{margin-top:12px;flex:1;min-height:0;display:flex;align-items:center;justify-content:center}
.legend{display:flex;gap:10px;justify-content:center;margin-top:6px}
.lg{flex:1;display:flex;flex-direction:column;align-items:center;font-weight:800;line-height:1.05;min-width:0}
.lg i{display:block;width:100%;height:20px;border-radius:6px;margin-bottom:6px}
.lg b{font-size:22px}.lg small{font-size:20px;color:#6B7280;white-space:nowrap}
.lists{display:flex;gap:18px;margin-top:22px}
.ls{flex:1;background:#fff;border-radius:18px;padding:12px 18px;box-shadow:0 3px 0 rgba(0,0,0,.06)}
.lh{font-family:"Baloo 2";font-weight:800;font-size:28px;line-height:1.1}
.lr{display:flex;justify-content:space-between;font-weight:800;font-size:27px;line-height:1.35}
.lr b{font-family:"Baloo 2"}</style>"""
    body = f'''{css}<div class="t" style="--hl:{hl_color};font-size:92px">{t}</div><div class="s">{escape(subtitle)}</div>
<div class="mapw"><div style="width:100%">{svg}
<div class="legend">{legend}</div></div></div>{lists}'''
    if cta:
        body += (f'<div style="align-self:center;margin-top:20px;background:#1F2937;color:#fff;font-family:\'Baloo 2\';'
                 f'font-weight:800;font-size:30px;padding:8px 28px;border-radius:999px">{escape(cta)}</div>')
    return _page(body, tall, source)


# ------------------------------------------------------------------ every state on one chart (Dec 7)
# Owner, Dec 7: Paycheck Math is "struggling... maybe we can throw out a new type of chart". SharpCharts' everyone-on-
# one-chart scatters are its best format (15-43K views), so the same idea here: every state as a dot, two numbers
# that matter, four quadrants that tell you the verdict at a glance. Ported from SharpCharts' scatter (layout only).
def _ticks(lo, hi, n=5):
    step = (hi - lo) / n
    mag = 10 ** len(str(int(step))) / 10 if step >= 1 else 1
    step = next(s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= step)
    first = -(-lo // step) * step
    out, v = [], first
    while v <= hi + 1e-9:
        out.append(round(v, 2))
        v += step
    return out


def _spread(xs, ys, gap=54, limit=30, rounds=200, lines=None):
    """Nudge dots apart so none hides another, moving none more than `limit` px from its true spot (layout only).
    lines=(ax, ay), Dec 29 (Jarvis): no dot may cross a dashed line. On Dec 24 Idaho and Arizona (income just under the
    U.S. figure) were nudged over the line into the green corner, so their spot disagreed with their color."""
    side = lambda v, true, line: max(v, line + min(true - line, 8)) if true >= line else min(v, line - min(line - true, 8))
    ox, oy, xs, ys = list(xs), list(ys), list(xs), list(ys)
    for _ in range(rounds):
        moved = False
        for i in range(len(xs)):
            for j in range(i + 1, len(xs)):
                dx, dy = xs[j] - xs[i], ys[j] - ys[i]
                dist = (dx * dx + dy * dy) ** .5
                if dist >= gap:
                    continue
                if dist < 1e-6:
                    dx, dy, dist = 1.0, 0.0, 1.0
                push = (gap - dist) / 2 / dist
                xs[i] -= dx * push; ys[i] -= dy * push; xs[j] += dx * push; ys[j] += dy * push
                moved = True
        for i in range(len(xs)):
            if lines:      # before the limit below: that one only moves a dot back toward its true spot, so it stays put
                xs[i], ys[i] = side(xs[i], ox[i], lines[0]), side(ys[i], oy[i], lines[1])
            ddx, ddy = xs[i] - ox[i], ys[i] - oy[i]
            dd = (ddx * ddx + ddy * ddy) ** .5
            if dd > limit:
                xs[i], ys[i] = ox[i] + ddx * limit / dd, oy[i] + ddy * limit / dd
        if not moved:
            break
    return xs, ys


def fit(title, highlight, size=88, width=930):
    """Title HTML plus a font size at which its longest line fits (Baloo 2 averages about half an em per character)."""
    lines = title.replace("{hl}", highlight).split("\n")
    fs = min(size, int(width / (0.5 * max(len(x) for x in lines))))
    return fs, escape(title).replace("{hl}", f"<em>{escape(highlight)}</em>").replace("\n", "<br>")


def _notes(lines):
    return "".join(f'<div style="text-align:center;font-size:25px;font-weight:800;color:#6B7280;margin-top:7px;line-height:1.15">'
                   f'{escape(x)}</div>' for x in lines if x)


GRAY = "#9CA3AF"


def scatter(title, highlight, subtitle, points, xlab, ylab, source, avg, corners, good="br", tall=True, p=1.0,
            hl_color="#16A34A", xfmt=None, yfmt=None, r=25, cta="", notes=(), legend=""):
    """Every state as a colored chip. points: [dict(x, y, abbr, color)]. avg: (x, y) dashed lines (the U.S. figures).
    Dec 29 (owner: "make sure our graphs are clear, I dont want any ambiguity"): the axes are never flipped, so up always
    means a bigger number and right always means a bigger number (a commenter called the flipped version "misleading").
    corners: dict tr/tl/br/bl -> label (two lines, split on a newline), plain facts and no verdicts. good: the corner
    shaded green ('br' when a lower y is better); the opposite corner is shaded red. legend: what the gray chips mean."""
    W, H, L0, R0, T0, B0 = 960, 985, 132, 6, 8, 88
    xfmt, yfmt = xfmt or (lambda v: f"{v:g}"), yfmt or (lambda v: f"{v:g}")
    xs, ys = [q["x"] for q in points], [q["y"] for q in points]
    padx = (max(xs) - min(xs)) * .07 or 1
    dpp = (max(ys) - min(ys)) / (H - T0 - B0 - 230) or .01
    x0, x1, y0, y1 = min(xs) - padx, max(xs) + padx, min(ys) - 115 * dpp, max(ys) + 115 * dpp
    X = lambda v: L0 + (v - x0) / (x1 - x0) * (W - L0 - R0)
    Y = lambda v: T0 + (y1 - v) / (y1 - y0) * (H - T0 - B0)
    ax, ay, right, bot = X(avg[0]), Y(avg[1]), W - R0, H - B0
    box = {"tr": (ax, T0, right - ax, ay - T0), "tl": (L0, T0, ax - L0, ay - T0),
           "br": (ax, ay, right - ax, bot - ay), "bl": (L0, ay, ax - L0, bot - ay)}
    bad = {"tr": "bl", "bl": "tr", "br": "tl", "tl": "br"}[good]
    g = [f'<rect x="{a:.0f}" y="{b:.0f}" width="{w:.0f}" height="{h:.0f}" fill="{c}" opacity=".10"/>'
         for (a, b, w, h), c in ((box[good], "#16A34A"), (box[bad], "#DC2626"))]
    for v in _ticks(x0, x1, 4):
        g.append(f'<line x1="{X(v):.0f}" y1="{T0}" x2="{X(v):.0f}" y2="{bot}" stroke="#EDE7DA" stroke-width="2"/>'
                 f'<text x="{X(v):.0f}" y="{bot + 40}" text-anchor="middle" font-size="28" font-weight="800" fill="#6B7280">{escape(xfmt(v + 0))}</text>')
    for v in _ticks(y0, y1, 5):
        g.append(f'<line x1="{L0}" y1="{Y(v):.0f}" x2="{right}" y2="{Y(v):.0f}" stroke="#EDE7DA" stroke-width="2"/>'
                 f'<text x="{L0 - 12}" y="{Y(v) + 10:.0f}" text-anchor="end" font-size="26" font-weight="800" fill="#6B7280">{escape(yfmt(v + 0))}</text>')
    g.append(f'<rect x="{L0}" y="{T0}" width="{right - L0}" height="{bot - T0}" fill="none" stroke="#1F2937" stroke-width="4"/>')
    g.append(f'<line x1="{ax:.0f}" y1="{T0}" x2="{ax:.0f}" y2="{bot}" stroke="#1F2937" stroke-width="3" stroke-dasharray="12 10" opacity=".5"/>'
             f'<line x1="{L0}" y1="{ay:.0f}" x2="{right}" y2="{ay:.0f}" stroke="#1F2937" stroke-width="3" stroke-dasharray="12 10" opacity=".5"/>')
    for c, text in corners.items():
        col = "#15803D" if c == good else "#DC2626" if c == bad else "#6B7280"
        x, anchor = (right - 16, "end") if c[1] == "r" else (L0 + 16, "start")
        rows = text.split("\n")
        y = T0 + 38 if c[0] == "t" else bot - 18 - 30 * (len(rows) - 1)
        g += [f'<text x="{x}" y="{y + 30 * n}" text-anchor="{anchor}" font-family="Baloo 2" font-size="30" font-weight="800" '
              f'fill="{col}">{escape(t)}</text>' for n, t in enumerate(rows)]
    g.append(f'<text x="{(L0 + right) / 2:.0f}" y="{H - 6}" text-anchor="middle" font-size="31" font-weight="800" fill="#1F2937">{escape(xlab)}</text>'
             f'<text transform="translate(26 {(T0 + bot) / 2:.0f}) rotate(-90)" text-anchor="middle" font-size="30" font-weight="800" '
             f'fill="#1F2937">{escape(ylab)}</text>')
    cx, cy = (L0 + right) / 2, (T0 + bot) / 2
    pts = sorted(points, key=lambda q: q["abbr"])
    tx, ty = [X(q["x"]) for q in pts], [Y(q["y"]) for q in pts]
    # Everyone must be able to find their state: use the largest chip at which no chip hides another (centers at least 1.7
    # radii apart, so every label stays readable), rather than pushing dots farther from their true spots.
    for r in range(r, 15, -1):
        fx, fy = _spread(tx, ty, gap=2 * r + 2, lines=(ax, ay))
        near = min(((fx[a] - fx[b]) ** 2 + (fy[a] - fy[b]) ** 2) ** .5 for a in range(len(pts)) for b in range(a))
        if near >= 1.7 * r:
            break
    else:
        raise ValueError(f"scatter: chips overlap too much to read (closest pair {near:.0f}px apart)")
    crossed = [q["abbr"] for q, a, b, c, d in zip(pts, tx, fx, ty, fy) if (a >= ax) != (b >= ax) or (c >= ay) != (d >= ay)]
    if crossed:            # a dot on the wrong side of a dashed line is a wrong chart: never publish it
        raise ValueError(f"scatter: dots drawn on the wrong side of a dashed line: {crossed}")
    n = len(pts)
    for i, q in enumerate(pts):
        k = max(0.0, min(1.0, (p - i / n * .45) / .55))
        e = 1 - (1 - k) ** 3
        px, py = cx + (fx[i] - cx) * e, cy + (fy[i] - cy) * e
        g.append(f'<g opacity="{min(1, k * 1.8):.2f}"><circle cx="{px:.1f}" cy="{py:.1f}" r="{r}" fill="{q["color"]}" '
                 f'stroke="#1F2937" stroke-width="2.5"/><text x="{px:.1f}" y="{py + r * .33:.1f}" text-anchor="middle" '
                 f'font-family="Baloo 2" font-size="{r * .95:.0f}" font-weight="800" fill="#fff">{escape(q["abbr"])}</text></g>')
    fs, t = fit(title, highlight)
    chip = (f'<span style="width:28px;height:28px;border-radius:50%;background:{GRAY};border:2.5px solid #1F2937;margin-left:22px"></span>'
            f'{escape(legend)}' if legend else "")
    key = ('<div style="display:flex;align-items:center;justify-content:center;gap:10px;font-size:25px;font-weight:800;color:#4B5563">'
           f'<span style="width:44px;border-top:4px dashed #6B7280"></span>U.S. as a whole{chip}</div>')
    body = f'''<div class="t" style="--hl:{hl_color};font-size:{fs}px">{t}</div><div class="s" style="font-size:30px;margin-top:12px">{escape(subtitle)}</div>{_notes(notes)}
<div style="flex:1;display:flex;align-items:center;justify-content:center;margin-top:6px;min-height:0">
<svg viewBox="0 0 {W} {H}" style="width:100%;height:100%" font-family="Nunito, Arial, sans-serif">{"".join(g)}</svg></div>{key}'''
    if cta:
        body += (f'<div style="align-self:center;margin-top:12px;background:#1F2937;color:#fff;font-family:\'Baloo 2\';'
                 f'font-weight:800;font-size:30px;padding:8px 28px;border-radius:999px">{escape(cta)}</div>')
    return _page(body, tall, source)


def ending(topic, days, p=1.0):
    """The Reel's last beat (Dec 29, owner: "still struggling to convert views into likes and followers"; "Yes, build both").
    Until now the only branding was a small gray handle. Who we are, what's next, why to follow. p: 0 -> 1 slides in."""
    from .templates import mascot_svg
    e = 1 - (1 - p) ** 3
    return f'''<!doctype html><html><head><meta charset="utf-8">{FONTS}<style>{CSS}
.e{{width:100%;height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:0 70px 60px;
   background:radial-gradient(1100px 900px at 50% 35%,#FFF4DC 0%,#FFFDF7 65%);text-align:center}}
.e .n{{font-family:"Baloo 2";font-weight:800;font-size:104px;line-height:1;margin-top:26px}}
.e .h{{font-size:40px;font-weight:800;color:#6B7280;margin-top:8px}}
.e .u{{margin-top:70px;background:#fff;border-radius:34px;padding:34px 44px 40px;box-shadow:0 10px 0 rgba(0,0,0,.06);width:100%}}
.e .u small{{font-family:"Baloo 2";font-weight:800;font-size:36px;letter-spacing:3px;color:#16A34A}}
.e .u div{{font-family:"Baloo 2";font-weight:800;font-size:70px;line-height:1.05;margin-top:6px;text-wrap:balance}}
.e .b{{margin-top:56px;background:#1F2937;color:#fff;font-family:"Baloo 2";font-weight:800;font-size:58px;border-radius:999px;padding:16px 60px}}
.e .d{{font-size:36px;font-weight:800;color:#6B7280;margin-top:24px}}</style></head>
<body><div class="e"><div style="opacity:{e:.2f};transform:translateY({(1 - e) * 90:.0f}px);width:100%;display:flex;flex-direction:column;align-items:center">
{mascot_svg(300)}<div class="n">Paycheck Math</div><div class="h">{HANDLE}</div>
<div class="u"><small>UP NEXT</small><div>{escape(topic)}</div></div>
<div class="b">+ Follow so you don’t miss it</div><div class="d">{escape(days)}</div></div></div></body></html>'''
