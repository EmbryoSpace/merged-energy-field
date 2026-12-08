#!/usr/bin/env python3
"""Merged energy field, without the page.

A standard-library port of the model in merged-energy/index.html: personal
calibration on a logarithmic power scale (20 to 1000), the influence matrix,
the merged field, lingering remarks, vision horizon, future held fixed, and the
seeded Monte Carlo timelines. It also carries the page's keyword fallback
reader, for when no one (Claude included) is reading the words by hand.

Usage
  python field.py TEAM.json [--now WHEN] [--runs N] [--fan] [--compact]
      Merge the people in TEAM.json and print the field and timelines as JSON.
      ("merge" may be given as the first word; it is the default.)
  python field.py read TRANSCRIPT.txt [--team TEAM.json] [--date YYYY-MM-DD]
      Keyword readings, one per speaker, in the reading schema.
  python field.py tag "what someone said in the meeting"
      Keyword tags for one remark: emotions, life events, future as fixed/open.
  python field.py apply TEAM.json [-o OUT.json] [--now WHEN]
      Fold each person's "reading" (and relative times) into a team file with
      absolute dates, the way the page's Apply button does.

WHEN is an ISO date or datetime (local time if no offset) or epoch milliseconds.
The numbers are mappings for reflection, not measurements.
"""

import argparse
import json
import math
import re
import struct
import sys
from datetime import datetime, timedelta

# ---------------------------------------------------------------- basics
DAY = 864e5
HOUR = 36e5
MINUTE = 6e4
LG = math.log10


def clamp(x, a, b):
    return max(a, min(b, x))


def mean(a):
    a = list(a)
    if not a:
        return 0
    s = 0
    for v in a:
        s += v
    return s / len(a)


def sdev(a):
    a = list(a)
    m = mean(a)
    return math.sqrt(mean([(v - m) ** 2 for v in a]))


def js_round(x):
    """Math.round: halves go up, also for negatives."""
    return math.floor(x + 0.5)


def num(v, d):
    if v is None or v == '' or isinstance(v, (dict, list)):
        return d
    try:
        n = float(v)
    except (TypeError, ValueError):
        return d
    return n if math.isfinite(n) else d


def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]


def argmax(a):
    b = 0
    for i, v in enumerate(a):
        if v > a[b]:
            b = i
    return b


def r4(x):
    return None if x is None else round(x, 4)


def pct(v):
    return f"{js_round(v * 100)}%"


def sgn(v):
    return ('+' if v >= 0 else '−') + f"{abs(v):.2f}"


def span(d):
    d = abs(d)
    if d < 45:
        n = js_round(d)
        return f"{n} day" if n == 1 else f"{n} days"
    return f"{js_round(d / 30.44)} months"


# ---------------------------------------------------------------- the systems
LEVELS = [(20, 'Shame', 'humiliation'), (30, 'Guilt', 'blame'), (50, 'Apathy', 'despair'),
          (75, 'Grief', 'regret'), (100, 'Fear', 'anxiety'), (125, 'Desire', 'craving'),
          (150, 'Anger', 'hate'), (175, 'Pride', 'scorn'), (200, 'Courage', 'affirmation'),
          (250, 'Neutrality', 'trust'), (310, 'Willingness', 'optimism'),
          (350, 'Acceptance', 'forgiveness'), (400, 'Reason', 'understanding'),
          (500, 'Love', 'reverence'), (540, 'Joy', 'serenity'), (600, 'Peace', 'bliss'),
          (700, 'Enlightenment', 'ineffable')]
ELS = [('Wood', 'anger, frustration, growth'), ('Fire', 'joy, excitement, love'),
       ('Earth', 'worry, care, trust'), ('Metal', 'grief, letting go, clarity'),
       ('Water', 'fear, stillness, peace')]
CHK = [('Root', 'safety'), ('Sacral', 'desire, creativity'), ('Solar plexus', 'will, power'),
       ('Heart', 'love, connection'), ('Throat', 'expression'), ('Third eye', 'insight'),
       ('Crown', 'transcendence')]
EMO = [dict(id=i, n=n, l=l, el=el, ch=ch) for i, n, l, el, ch in [
    ('shame', 'Shame', 20, 4, 0), ('guilt', 'Guilt', 30, 2, 2), ('despair', 'Hopelessness', 50, 3, 3),
    ('grief', 'Grief', 75, 3, 3), ('sadness', 'Sadness', 80, 3, 3), ('lonely', 'Loneliness', 85, 3, 3),
    ('rejection', 'Rejection', 90, 1, 3), ('fear', 'Fear', 100, 4, 0), ('anxiety', 'Anxiety', 100, 4, 0),
    ('worry', 'Worry', 105, 2, 2), ('doubt', 'Doubt', 110, 2, 5), ('overwhelm', 'Overwhelm', 120, 2, 2),
    ('jealousy', 'Jealousy', 125, 0, 1), ('craving', 'Craving', 125, 1, 1), ('anger', 'Anger', 150, 0, 2),
    ('resent', 'Resentment', 150, 0, 3), ('frustration', 'Frustration', 160, 0, 2),
    ('critic', 'Self-criticism', 170, 3, 4), ('pride', 'Pride', 175, 1, 2), ('courage', 'Courage', 200, 0, 2),
    ('trust', 'Trust', 250, 2, 0), ('calm', 'Calm', 250, 4, 5), ('hope', 'Hope', 310, 0, 3),
    ('enthus', 'Enthusiasm', 310, 1, 1), ('curious', 'Curiosity', 320, 0, 5),
    ('confident', 'Confidence', 330, 0, 2), ('accept', 'Acceptance', 350, 2, 3),
    ('forgive', 'Forgiveness', 350, 3, 3), ('clarity', 'Clarity', 400, 3, 5),
    ('gratitude', 'Gratitude', 460, 1, 3), ('love', 'Love', 500, 1, 3), ('compassion', 'Compassion', 510, 2, 3),
    ('joy', 'Joy', 540, 1, 3), ('peace', 'Peace', 600, 4, 6)]]
EMO_BY = {e['id']: e for e in EMO}
CATS = ['Loss', 'Health', 'Work', 'Home and family', 'Money', 'Growth and joy']
EV = [dict(id=i, n=n, lcu=lcu, v=v, cat=CATS[c]) for i, n, lcu, v, c in [
    ('ev_spouse', 'Death of spouse or partner', 100, -1, 0), ('ev_famdeath', 'Death of close family member', 63, -1, 0),
    ('ev_friend', 'Death of close friend', 37, -1, 0), ('ev_divorce', 'Divorce', 73, -1, 0),
    ('ev_separation', 'Separation from partner', 65, -1, 0),
    ('ev_ill', 'Personal injury or illness', 53, -1, 1), ('ev_famhealth', 'Change in health of family member', 44, -1, 1),
    ('ev_sleep', 'Change in sleep habits', 16, -1, 1), ('ev_eat', 'Change in eating habits', 15, 0, 1),
    ('ev_fired', 'Dismissal from work', 47, -1, 2), ('ev_retire', 'Retirement', 45, 0, 2),
    ('ev_business', 'Business readjustment', 39, 0, 2), ('ev_newline', 'Change to a different line of work', 36, 0, 2),
    ('ev_resp', 'Change in responsibilities at work', 29, 0, 2), ('ev_boss', 'Trouble with boss', 23, -1, 2),
    ('ev_hours', 'Change in work hours', 20, 0, 2),
    ('ev_marriage', 'Marriage', 50, 1, 3), ('ev_reconcile', 'Reconciliation with partner', 45, 1, 3),
    ('ev_pregnancy', 'Pregnancy', 40, 1, 3), ('ev_newmember', 'New family member', 39, 1, 3),
    ('ev_argue', 'More arguments with partner', 35, -1, 3), ('ev_childleaves', 'Child leaving home', 29, 0, 3),
    ('ev_inlaws', 'Trouble with in-laws', 29, -1, 3), ('ev_move', 'Change in residence', 20, 0, 3),
    ('ev_gather', 'Family gathering', 15, 1, 3),
    ('ev_fin', 'Change in financial state', 38, 0, 4), ('ev_mortgage', 'Major mortgage or loan', 32, 0, 4),
    ('ev_foreclose', 'Foreclosure', 30, -1, 4),
    ('ev_achieve', 'Outstanding personal achievement', 28, 1, 5), ('ev_school', 'Beginning or ending school', 26, 1, 5),
    ('ev_habits', 'Revision of personal habits', 24, 1, 5), ('ev_recreation', 'Change in recreation', 19, 1, 5),
    ('ev_spiritual', 'Change in spiritual practice', 19, 1, 5), ('ev_social', 'Change in social activities', 18, 1, 5),
    ('ev_vacation', 'Vacation', 13, 1, 5), ('ev_holiday', 'Holiday season', 12, 1, 5),
    ('ev_violation', 'Minor violation of the law', 11, -1, 5)]]
EV_BY = {e['id']: e for e in EV}
CHN = [('m', 'Mental'), ('e', 'Emotional'), ('p', 'Physical'), ('pr', 'Prana, vitality'), ('chi', 'Chi flow')]
CHN_IDS = [c for c, _ in CHN]
EXP = [('t', 'Thoughts'), ('w', 'Words'), ('a', 'Actions'), ('d', 'Deeds')]
EXP_IDS = [c for c, _ in EXP]
PRAC = [dict(id=i, n=n, k=k, drift=dr, vol=vo, coh=co, rate=ra) for i, n, k, dr, vo, co, ra in [
    ('tap', 'Tapping round before meetings', 'p', .020, .9, .05, 1),
    ('intent', 'Shared intention, spoken each week', 'p', .015, 1, .10, 1.03),
    ('grat', 'Gratitude round', 'p', .012, 1, .04, 1),
    ('forgive', 'Forgiveness and release work', 'p', .018, .95, .06, 1),
    ('breath', 'Coherence breathing or meditation', 'p', .012, .8, .05, 1),
    ('rest', 'Protected rest and recovery', 'p', .010, .9, .03, 1.05),
    ('truth', 'Honest dialogue, no hidden agendas', 'p', .020, 1.1, .08, 1.04),
    ('celebrate', 'Celebrating milestones', 'p', .010, 1, .04, 1.02),
    ('push', 'Deadline pressure and overwork', 'f', -.015, 1.2, -.04, 1.12),
    ('fear', 'Fear-based messaging', 'f', -.025, 1.3, -.06, 1),
    ('blame', 'Blame and fault-finding', 'f', -.030, 1.15, -.10, .95),
    ('avoid', 'Avoiding hard conversations', 'f', -.010, .9, -.06, .97)]]
PR_BY = {p['id']: p for p in PRAC}
WORLDS = [dict(id='fixed', n='Fixed track', w=.85), dict(id='prob', n='Likely course', w=.5),
          dict(id='open', n='Co-created', w=.15)]
WORLD_BY = {w['id']: w for w in WORLDS}
BUCKETS = [dict(n='Contracted', d='arrives in force, below 200', lo=0, hi=200),
           dict(n='Workable', d='200 to 349', lo=200, hi=350),
           dict(n='Clear', d='350 to 499', lo=350, hi=500),
           dict(n='Expansive', d='500 and above', lo=500, hi=1e9)]

# sensors: score curves (straight lines between set points), channels, half-life kind
MET = [
    dict(id='hr', n='Heart rate', u='bpm', k='body', min=25, max=240, ch=['p', 'pr'], pts=[[50, 8.5], [62, 8], [75, 6.8], [90, 5], [110, 3], [140, 2]]),
    dict(id='hrv', n='Heart rate variability', u='ms', k='body', min=2, max=300, ch=['e', 'chi', 'pr'], pts=[[12, 3], [25, 5], [40, 6.8], [60, 8], [90, 9]]),
    dict(id='coh', n='Heart coherence', u='of 10', k='body', min=0, max=10, ch=['e', 'chi'], pts=[[0, 3], [3, 5], [6, 7.5], [10, 9.5]]),
    dict(id='br', n='Breathing rate', u='per min', k='body', min=2, max=60, ch=['chi', 'e'], pts=[[5, 9], [7, 8.5], [10, 7.5], [14, 6], [20, 4], [28, 2.5]]),
    dict(id='eda', n='Skin conductance', u='uS', k='body', min=0, max=60, ch=['e'], pts=[[1, 8], [4, 6.5], [10, 4.5], [20, 2.5]]),
    dict(id='att', n='Attention on the page', u='%', k='page', min=0, max=100, ch=['m'], pts=[[20, 4], [50, 5.5], [80, 7.5], [100, 8]]),
    dict(id='rst', n='Restlessness on the page', u='%', k='page', min=0, max=100, ch=['m', 'chi'], pts=[[5, 8], [25, 7], [50, 5.5], [80, 3.5], [100, 2.5]]),
    dict(id='co2', n='CO2 in the room', u='ppm', k='env', min=250, max=10000, ch=['m', 'pr'], pts=[[450, 9], [700, 8.5], [1000, 6.5], [1400, 4.5], [2500, 2.5]]),
    dict(id='pm25', n='Fine particles, PM2.5', u='ug/m3', k='env', min=0, max=1000, ch=['pr', 'p'], pts=[[5, 9], [12, 8], [35, 5.5], [55, 4], [150, 2]]),
    dict(id='noise', n='Sound level', u='dB', k='env', min=10, max=130, ch=['m', 'e'], pts=[[30, 9], [40, 8.5], [50, 7.5], [60, 6], [70, 4.5], [85, 2.5]]),
    dict(id='lux', n='Light', u='lux', k='env', min=0, max=150000, ch=['pr', 'm'], pts=[[10, 3], [100, 5], [300, 7], [750, 8.5], [5000, 9]], log=True),
    dict(id='temp', n='Temperature', u='C', k='env', min=-30, max=60, ch=['p'], pts=[[12, 3.5], [17, 6], [20, 8], [23, 8.5], [26, 6.5], [30, 4], [35, 2.5]]),
    dict(id='hum', n='Humidity', u='%', k='env', min=0, max=100, ch=['p', 'pr'], pts=[[15, 4], [30, 6.5], [40, 8.5], [60, 8.5], [70, 6.5], [85, 4]]),
    dict(id='mag', n='Magnetic field', u='uT', k='env', min=0, max=5000, ch=[], pts=None)]
MET_BY = {m['id']: m for m in MET}
HL = {'page': 5 * MINUTE, 'body': 30 * MINUTE, 'env': 60 * MINUTE}

Y0, Y1 = LG(20), LG(1000)
LVLOG = [LG(l[0]) for l in LEVELS]


def norm(L):
    return (LG(clamp(L, 20, 1000)) - Y0) / (Y1 - Y0)


def level_of(L):
    r = LEVELS[0]
    for v in LEVELS:
        if L >= v[0]:
            r = v
    return r


def near_lv(y):
    b = LVLOG[0]
    for v in LVLOG:
        if abs(v - y) < abs(b - y):
            b = v
    return b


# ---------------------------------------------------------------- time
def to_ms(dt):
    return dt.timestamp() * 1000


def iso_of(ms):
    return datetime.fromtimestamp(ms / 1000).astimezone().isoformat(timespec='seconds')


def date_of(ms):
    return datetime.fromtimestamp(ms / 1000).strftime('%Y-%m-%d')


def nice_date(ms):
    d = datetime.fromtimestamp(ms / 1000)
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def parse_date(s):
    """YYYY-MM-DD as local midnight, in ms, or None (the page's parseDate)."""
    m = re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})', str(s or ''))
    if not m:
        return None
    try:
        return to_ms(datetime(int(m[1]), int(m[2]), int(m[3])))
    except ValueError:
        return None


def parse_now(v):
    if v is None or v == '':
        return to_ms(datetime.now())
    if isinstance(v, (int, float)) or re.fullmatch(r'\d{10,}', str(v)):
        return float(v)
    d = parse_date(v)
    if d is not None:
        return d + 12 * HOUR
    return to_ms(datetime.fromisoformat(str(v)))


def add_months_js(ms, n):
    """Date.setMonth(getMonth()+n), with JavaScript's day overflow."""
    d = datetime.fromtimestamp(ms / 1000)
    m0 = d.month - 1 + int(n)
    y, m = d.year + m0 // 12, m0 % 12 + 1
    return datetime(y, m, 1) + timedelta(days=d.day - 1)


def when_of(o, now, date_only_noon=True):
    """A moment from an object carrying at / date / daysAgo / hoursAgo / minutesAgo."""
    if not isinstance(o, dict):
        return None
    for k, unit in (('minutesAgo', MINUTE), ('hoursAgo', HOUR), ('daysAgo', DAY)):
        if o.get(k) is not None:
            v = num(o.get(k), None)
            if v is not None:
                return now - v * unit
    at = o.get('at')
    if isinstance(at, (int, float)) and not isinstance(at, bool):
        return float(at)
    for k in ('at', 'date', 'when'):
        s = o.get(k)
        if isinstance(s, str) and s:
            d = parse_date(s)
            if d is not None:
                if not date_only_noon:
                    return d
                return now if date_of(d) == date_of(now) else min(now, d + 12 * HOUR)
            try:
                return to_ms(datetime.fromisoformat(s))
            except ValueError:
                return None
    return None


# ---------------------------------------------------------------- cleaning input
def clean_person(pid, o, warn):
    o = o or {}
    ch_in, ex_in = o.get('ch') or {}, o.get('ex') or {}
    p = dict(id=pid, name=str(o.get('name') or '')[:40], c=o.get('c'),
             ch={c: clamp(num(ch_in.get(c), 6), 0, 10) for c in CHN_IDS},
             ex={c: clamp(num(ex_in.get(c), 0), -5, 5) for c in EXP_IDS},
             emo={}, ev=[])
    emo = o.get('emo') or {}
    if isinstance(emo, list):
        emo = {e.get('id'): e.get('sud', e.get('v', 5)) for e in emo if isinstance(e, dict)}
    for k, v in emo.items():
        if k in EMO_BY:
            p['emo'][k] = clamp(num(v, 5), 0, 10)
        else:
            warn(f"{p['name'] or pid}: unknown emotion id '{k}' ignored")
    return p


def clean_remark(o, now, ids, names, warn):
    t = o.get('tags') if isinstance(o.get('tags'), dict) else o
    who = str(o.get('who') or '')
    if who not in ids:
        hit = names.get(nk(who))
        if hit:
            who = hit
        else:
            warn(f"remark by '{who}' does not match anyone in the field")
    at = when_of(o, now)
    if at is None:
        at = now
    emo = [x for x in (t.get('emo') or []) if x in EMO_BY][:4]
    ev = [x for x in (t.get('ev') or []) if x in EV_BY][:3]
    for x in (t.get('emo') or []):
        if x not in EMO_BY:
            warn(f"remark: unknown emotion id '{x}' ignored")
    for x in (t.get('ev') or []):
        if x not in EV_BY:
            warn(f"remark: unknown life event id '{x}' ignored")
    time = t.get('time') if t.get('time') in ('fixed', 'open') else 'none'
    return dict(id=str(o.get('id') or ''), who=who, at=at, text=str(o.get('text') or '')[:500],
                k=clamp(num(o.get('k'), 5), 1, 10), why=str(o.get('why') or '')[:240],
                ci=bool(o.get('ci')), tags=dict(emo=emo, ev=ev, time=time))


def clean_read(v, warn=None, who=''):
    """The page's cleanRead: a reading in the schema Claude returns."""
    v = v if isinstance(v, dict) else {}
    ch_in, ex_in = v.get('ch') or {}, v.get('ex') or {}
    ch = {c: js_round(clamp(num(ch_in.get(c), 6), 0, 10)) for c in CHN_IDS}
    ex = {c: js_round(clamp(num(ex_in.get(c), 0), -5, 5)) for c in EXP_IDS}
    emo, ev = [], []
    for e in (v.get('emo') or []):
        if isinstance(e, dict) and e.get('id') in EMO_BY and not any(x['id'] == e['id'] for x in emo):
            emo.append(dict(id=e['id'], sud=js_round(clamp(num(e.get('sud'), 5), 1, 10)),
                            quote=str(e.get('quote') or e.get('q') or '')[:140]))
        elif warn and isinstance(e, dict) and e.get('id') not in EMO_BY:
            warn(f"{who}: reading has unknown emotion id '{e.get('id')}', ignored")
        if len(emo) >= 6:
            break
    for e in (v.get('ev') or []):
        if isinstance(e, dict) and e.get('id') in EV_BY and not any(x['id'] == e['id'] for x in ev):
            d = e.get('daysAgo') if e.get('daysAgo') is not None else e.get('days')
            ev.append(dict(id=e['id'], daysAgo=js_round(clamp(num(d, 7), 0, 180)),
                           quote=str(e.get('quote') or e.get('q') or '')[:140]))
        elif warn and isinstance(e, dict) and e.get('id') not in EV_BY:
            warn(f"{who}: reading has unknown life event id '{e.get('id')}', ignored")
        if len(ev) >= 4:
            break
    lv = num(v.get('level'), None)
    return dict(ch=ch, ex=ex, emo=emo, ev=ev,
                level=int(lv) if lv is not None and any(l[0] == lv for l in LEVELS) else None,
                time=v.get('time') if v.get('time') in ('fixed', 'open') else 'none',
                timeQuote=str(v.get('timeQuote') or v.get('tq') or '')[:140],
                summary=str(v.get('summary') or '')[:320],
                confidence=v.get('confidence') if v.get('confidence') in ('low', 'medium', 'high') else
                (v.get('conf') if v.get('conf') in ('low', 'medium', 'high') else 'medium'))


def clean_sense(rec, now, who, warn):
    """Sensor readings: {metric: value} | {metric: {value, minutesAgo|at|date}} | page {v,t}."""
    out = {}
    if not isinstance(rec, dict):
        return out
    if isinstance(rec.get('v'), dict):
        tt = rec.get('t') or {}
        items = [(k, x, tt.get(k)) for k, x in rec['v'].items()]
    else:
        items = []
        for k, x in rec.items():
            if isinstance(x, dict):
                t = when_of(x, now, date_only_noon=False)
                items.append((k, x.get('value', x.get('v')), t))
            else:
                items.append((k, x, None))
    for k, x, t in items:
        m = MET_BY.get(k)
        if not m:
            warn(f"{who}: unknown sensor reading '{k}' ignored")
            continue
        v = num(x, None)
        if v is None:
            continue
        if k == 'temp' and 45 <= v <= 120:
            v = (v - 32) * 5 / 9
        if v < m['min'] or v > m['max']:
            warn(f"{who}: {m['n']} {x} is outside {m['min']} to {m['max']} {m['u']}, ignored")
            continue
        t = now if t is None else min(now, float(t))
        if now - t > 7 * DAY:
            continue
        out[k] = dict(v=js_round(v * 100) / 100, t=t)
    return out


# ---------------------------------------------------------------- the model
def ev_decay(e, now):
    d = EV_BY.get(e['id'])
    if not d:
        return 0
    age = max(0, (now - e['at']) / DAY)
    return 0.5 ** (age / (5 + 0.6 * d['lcu']))


def m_score(m, v):
    P = m['pts']
    if not P:
        return None
    f = (lambda x: LG(max(1, x))) if m.get('log') else (lambda x: x)
    x = f(v)
    if x <= f(P[0][0]):
        return P[0][1]
    for i in range(1, len(P)):
        x1 = f(P[i][0])
        if x <= x1:
            x0 = f(P[i - 1][0])
            return P[i - 1][1] + (P[i][1] - P[i - 1][1]) * (x - x0) / ((x1 - x0) or 1)
    return P[-1][1]


def eff_ch(p, sense, now):
    """Channels with fresh sensor readings blended in (halfway, times freshness)."""
    out = dict(ch=dict(p['ch']), n=0, est={})
    if not sense:
        return out
    acc = {}
    for mid, rec in sense.items():
        m = MET_BY.get(mid)
        if not m or not m['pts']:
            continue
        f = 0.5 ** (max(0, now - rec['t']) / HL[m['k']])
        if f < 0.05:
            continue
        out['n'] += 1
        s = m_score(m, rec['v'])
        for c in m['ch']:
            a = acc.setdefault(c, dict(w=0, s=0, f=0))
            a['w'] += f
            a['s'] += f * s
            a['f'] = max(a['f'], f)
    for c in CHN_IDS:
        a = acc.get(c)
        if not a:
            continue
        E = a['s'] / a['w']
        out['est'][c] = E
        out['ch'][c] = clamp(p['ch'][c] + 0.5 * a['f'] * (E - p['ch'][c]), 0, 10)
    return out


def calc(p, log, sense, now):
    emo = {k: num(v, 0) or 0 for k, v in p['emo'].items() if k in EMO_BY}
    imp = 0
    for m in log:
        if m['who'] == p['id'] and not m['ci']:
            d = 0.5 ** ((now - m['at']) / (3 * DAY))
            if d < 0.02:
                continue
            imp += d * m['k'] / 10
            for i in m['tags']['emo']:
                emo[i] = emo.get(i, 0) + m['k'] * d * 0.6
    sw = sl = 0
    el, ck = [0] * 5, [0] * 7
    for i, s in emo.items():
        if s <= 0:
            continue
        e = EMO_BY[i]
        sw += s
        sl += s * LG(e['l'])
        el[e['el']] += s
        ck[e['ch']] += s
    E = 10 ** (sl / sw) if sw else 250
    ef = eff_ch(p, sense, now)
    ch = [ef['ch'][c] for c in CHN_IDS]
    V = mean(ch) / 10
    bal = 1 - sdev(ch) / 5
    X = mean([p['ex'][c] for c in EXP_IDS])
    St = U = 0
    for e in p['ev']:
        d = EV_BY[e['id']]
        k = ev_decay(e, now) * d['lcu']
        if d['v'] < 0:
            St += k
        elif d['v'] > 0:
            U += k * 0.6
            St += k * 0.35
        else:
            St += k * 0.6
    mV = 0.8 + 0.4 * V
    mX = 10 ** (0.1 * X / 5)
    mS = 10 ** (-0.0012 * St + 0.003 * U)
    L = clamp(E * mV * mX * mS, 20, 1000)
    es, cs = sum(el), sum(ck)
    return dict(L=L, E=E, V=V, X=X, bal=bal, St=St, U=U, mV=mV, mX=mX, mS=mS, imp=imp,
                sn=ef['n'] > 0, est=ef['est'], ch=ef['ch'],
                el=[v / es for v in el] if es else [.2] * 5,
                ck=[v / cs for v in ck] if cs else [1 / 7] * 7)


def g5(a, b):
    if a == b:
        return .3
    if b == (a + 1) % 5:
        return .6
    if b == (a + 2) % 5:
        return -.5
    if a == (b + 1) % 5:
        return -.05
    return -.2


def rel_word(a, b):
    if a == b:
        return 'matches'
    if b == (a + 1) % 5:
        return 'feeds'
    if b == (a + 2) % 5:
        return 'restrains'
    if a == (b + 1) % 5:
        return 'draws on'
    return 'pushes back on'


def infl(A, B):
    dl = LG(A['L']) - LG(B['L'])
    if A['L'] >= 200:
        u = min(1, dl * 2.2) if dl > 0 else 0.05
    else:
        u = -min(0.8, -dl) if dl < 0 else -0.15
    r = 0
    for a in range(5):
        for b in range(5):
            r += A['el'][a] * B['el'][b] * g5(a, b)
    r = clamp(r * 1.4, -1, 1)
    s = math.exp(-abs(dl) / 0.12)
    x = clamp((A['X'] / 5) * (0.5 + A['V']), -1, 1)
    tu, tr, tx = 0.5 * u, 0.3 * r * (0.7 + 0.3 * s), 0.2 * x
    return dict(M=clamp(tu + tr + tx, -1, 1), u=u, r=r, s=s, x=x, tu=tu, tr=tr, tx=tx, dl=dl)


def merge(cs):
    if not cs:
        return None
    M = [[None if i == j else infl(a, b) for j, b in enumerate(cs)] for i, a in enumerate(cs)]
    sw = swl = pw = 0
    el, ck = [0] * 5, [0] * 7
    for c in cs:
        w = c['L'] * (0.5 + c['V'])
        sw += w
        swl += w * LG(c['L'])
        if c['L'] >= 200:
            pw += w
        for k, v in enumerate(c['el']):
            el[k] += v * w
        for k, v in enumerate(c['ck']):
            ck[k] += v * w
    C = k = 0
    for row in M:
        for m in row:
            if m:
                C += m['M']
                k += 1
    C = C / k if k else 0
    Lw = 10 ** (swl / sw)
    Lm = clamp(Lw * 10 ** (0.12 * C), 20, 1000)
    return dict(M=M, Lw=Lw, C=C, Lm=Lm, pshare=pw / sw, el=[v / sw for v in el],
                ck=[v / sw for v in ck], V=mean([c['V'] for c in cs]))


def stance(log, now):
    f = o = 0
    for m in log:
        d = 0.5 ** ((now - m['at']) / (14 * DAY))
        if m['tags']['time'] == 'fixed':
            f += d
        elif m['tags']['time'] == 'open':
            o += d
    return dict(f=f, o=o, d=(f + 1) / (f + o + 2))


def rng(seed):
    s = (abs(math.floor(seed)) % 2147483646) + 1

    def nxt():
        nonlocal s
        s = s * 16807 % 2147483647
        return s / 2147483647
    return nxt


def gauss(r):
    u = 0
    while not u:
        u = r()
    return math.sqrt(-2 * math.log(u)) * math.cos(2 * math.pi * r())


def qnt(s, p):
    if not s:
        return float('nan')
    i = (len(s) - 1) * p
    lo, hi = math.floor(i), math.ceil(i)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)


def simulate(Lm, C, D, cfg, seed, N, keep, now):
    tgt = cfg['tgt']
    planM = max(0.5, (tgt - now) / DAY / 30.44)
    H = min(36, max(planM * 1.8, planM + 3))
    steps = 72
    dt = H / steps
    pr = dict(drift=0, vol=1, coh=0, rate=1)
    for i in cfg['prac']:
        p = PR_BY.get(i)
        if not p:
            continue
        pr['drift'] += p['drift']
        pr['vol'] *= p['vol']
        pr['coh'] += p['coh']
        pr['rate'] *= p['rate']
    y0, yI = LG(Lm), LG(cfg['intent'])
    coh = clamp((C + 1) / 2 + pr['coh'], 0, 1)
    r0, yRef, r = 1 / planM, LG(310), rng(seed)
    sig = 0.05 * pr['vol'] * (1 - 0.7 * D) + 0.01
    anc, damp = D, (1 - D) ** 1.5
    paths, arr, ya, fin = [], [], [], []
    sq = math.sqrt(dt)
    for _ in range(N):
        y, P, at, yat = y0, 0, None, None
        pts = [f32(y)]
        for k in range(1, steps + 1):
            hold = 1 if 10 ** y >= 200 else 0.4
            drift = (pr['drift'] + 0.25 * (yI - y) * hold) * damp + 0.2 * (near_lv(y) - y)
            y = clamp(y + drift * dt + sig * sq * gauss(r), Y0, Y1)
            inc = ((1 - anc) * r0 * (y / yRef) ** 3 * (0.8 + 0.4 * coh) * pr['rate'] + anc * r0) * dt
            P += inc
            if at is None and P >= 1:
                at = k * dt - (P - 1) / inc * dt
                yat = y
            pts.append(f32(y))
        if keep:
            paths.append(pts)
        arr.append(at)
        ya.append(yat)
        fin.append(y)
    out = dict(H=H, planM=planM, steps=steps, dt=dt, tgt=tgt, now=now, N=N, arr=arr, ya=ya)
    srt = sorted(float('inf') if a is None else a for a in arr)

    def pick(p):
        v = srt[math.floor((N - 1) * p)]
        return v if math.isfinite(v) else None
    out['a10'], out['a50'], out['a90'] = pick(.1), pick(.5), pick(.9)
    out['onTime'] = len([a for a in arr if a is not None and a <= planM + 1e-6]) / N
    arrived = [10 ** v for v in ya if v is not None]
    out['buckets'] = [len([L for L in arrived if b['lo'] <= L < b['hi']]) / N for b in BUCKETS]
    out['never'] = 1 - len(arrived) / N
    out['power'] = len([L for L in arrived if L >= 200]) / N
    out['l50'] = qnt(sorted(arrived), .5) if arrived else None
    if keep:
        out['paths'] = paths
        out['rank'] = sorted(range(N), key=lambda i: fin[i])
        out['q'] = []
        for k in range(steps + 1):
            col = sorted(pth[k] for pth in paths)
            out['q'].append([qnt(col, p) for p in (.1, .25, .5, .75, .9)])
    return out


# ---------------------------------------------------------------- loading a team
def load_team(obj, now, warn):
    c = obj.get('circle') or obj.get('cfg') or {}
    if parse_date(c.get('date')) is not None:
        date = c['date']
    elif c.get('monthsAhead') is not None:
        date = add_months_js(now, num(c['monthsAhead'], 3)).strftime('%Y-%m-%d')
    else:
        if c.get('date'):
            warn(f"circle date '{c.get('date')}' is not YYYY-MM-DD; using three months ahead")
        date = add_months_js(now, 3).strftime('%Y-%m-%d')
    world = c.get('world') if c.get('world') in WORLD_BY else 'prob'
    prac_in = c.get('prac') if c.get('prac') is not None else c.get('practices') or []
    for x in prac_in:
        if x not in PR_BY:
            warn(f"unknown practice '{x}' ignored")
    cfg = dict(name=str(c.get('name') or 'Our circle')[:60], event=str(c.get('event') or 'Our shared goal')[:80],
               date=date, world=world, intent=clamp(num(c.get('intent'), 400), 200, 700),
               prac=[x for x in prac_in if x in PR_BY], seed=num(c.get('seed'), 7))
    cfg['tgt'] = parse_date(date)

    raw = obj.get('people') or []
    if isinstance(raw, dict):
        items = [(pid, p) for pid, p in raw.items()]
    else:
        items = [(str((p or {}).get('id') or f"p{i + 1}"), p) for i, p in enumerate(raw)]
    people, order = {}, []
    for i, (pid, o) in enumerate(items):
        o = o or {}
        p = clean_person(pid, o, warn)
        if p['c'] is None:
            p['c'] = i + 1
        for e in (o.get('ev') or [])[:60]:
            if not isinstance(e, dict) or e.get('id') not in EV_BY:
                warn(f"{p['name'] or pid}: unknown life event '{(e or {}).get('id') if isinstance(e, dict) else e}' ignored")
                continue
            at = when_of(e, now)
            if at is None:
                warn(f"{p['name'] or pid}: life event '{e['id']}' has no time (daysAgo, date or at); ignored")
                continue
            p['ev'].append(dict(id=e['id'], at=at))
        people[pid] = (p, o)
        order.append(pid)
    order.sort(key=lambda pid: (num(people[pid][0]['c'], 0), pid))
    ids = set(order)
    names = {nk(people[pid][0]['name']): pid for pid in order if people[pid][0]['name']}

    lr = obj.get('remarks') if obj.get('remarks') is not None else obj.get('log')
    lr = list(lr.values()) if isinstance(lr, dict) else (lr or [])
    log = [clean_remark(m, now, ids, names, warn) for m in lr if isinstance(m, dict)]

    # fold readings, the way the page's Apply does
    readings = []
    for pid in order:
        p, o = people[pid]
        if not isinstance(o.get('reading'), dict):
            continue
        r = clean_read(o['reading'], warn, p['name'] or pid)
        rd = o['reading'].get('date') or o.get('readingDate')
        if isinstance(rd, (int, float)) and not isinstance(rd, bool):
            when = min(now, float(rd))
        else:
            when = when_of({'date': rd}, now) if rd else now
        when = now if when is None else when
        p['ch'] = dict(r['ch'])
        p['ex'] = dict(r['ex'])
        p['emo'] = {e['id']: e['sud'] for e in r['emo']}
        for e in r['ev']:
            at = when - e['daysAgo'] * DAY
            if not any(x['id'] == e['id'] and abs(x['at'] - at) < 14 * DAY for x in p['ev']):
                p['ev'].append(dict(id=e['id'], at=at))
        top = [e['id'] for e in sorted(r['emo'], key=lambda e: -e['sud'])[:3]]
        log.append(dict(id=f"ci-{pid}", who=pid, at=when, ci=True, k=5,
                        text=('Check-in: ' + (r['summary'] or 'read from a transcript'))[:500],
                        why=f"read from a check-in, {r['confidence']} confidence",
                        tags=dict(emo=top, ev=[e['id'] for e in r['ev'] if e['daysAgo'] < 14][:3], time=r['time'])))
        readings.append(dict(pid=pid, r=r, when=when))

    sense = {}
    top_sense = obj.get('sense') if isinstance(obj.get('sense'), dict) else {}
    for pid in order:
        p, o = people[pid]
        rec = o.get('sense') if isinstance(o.get('sense'), dict) else top_sense.get(pid)
        if rec:
            s = clean_sense(rec, now, p['name'] or pid, warn)
            if s:
                sense[pid] = s
    log.sort(key=lambda m: -m['at'])
    return cfg, [people[pid][0] for pid in order], log, sense, readings


# ---------------------------------------------------------------- the report
VERB = [(0.25, 'lifts'), (0.08, 'supports'), (-0.08, 'is neutral to'), (-0.25, 'weighs on')]


def verb(m):
    for t, w in VERB:
        if m > t:
            return w
    return 'pulls down'


def mix(v, names):
    return {n[0]: r4(x) for n, x in zip(names, v)}


def report(cfg, people, log, sense, readings, now, runs=None, fan=False):
    cs = [calc(p, log, sense.get(p['id']), now) for p in people]
    nm = lambda p: p['name'] or 'Unnamed'
    out = dict(model='merged-energy-field: a port of the merged energy page; mappings for reflection, not measurements',
               now=iso_of(now))
    W = WORLD_BY[cfg['world']]
    out['circle'] = dict(name=cfg['name'], event=cfg['event'], date=cfg['date'], world=cfg['world'], worldName=W['n'],
                         intent=cfg['intent'], intentLevel=level_of(cfg['intent'])[1],
                         practices=[dict(id=i, name=PR_BY[i]['n'], kind='power' if PR_BY[i]['k'] == 'p' else 'force')
                                    for i in cfg['prac']], seed=cfg['seed'])
    rd = {x['pid']: x for x in readings}
    plist = []
    for p, c in zip(people, cs):
        lv = level_of(c['L'])
        e = dict(id=p['id'], name=nm(p), L=r4(c['L']), calibration=js_round(c['L']), level=lv[1], emotion=lv[2],
                 side='power' if c['L'] >= 200 else 'force', element=ELS[argmax(c['el'])][0],
                 centre=CHK[argmax(c['ck'])][0],
                 factors=dict(felt=r4(c['E']), vitality=r4(c['mV']), expression=r4(c['mX']), lifeEvents=r4(c['mS'])),
                 vitalityV=r4(c['V']), meanExpression=r4(c['X']), balance=r4(c['bal']),
                 eventLoad=r4(c['St']), eventLift=r4(c['U']), remarksLingering=c['imp'] > 0.05,
                 channels={k: r4(v) for k, v in c['ch'].items()},
                 elements=mix(c['el'], ELS), centres=mix(c['ck'], CHK),
                 working=f"felt {js_round(c['E'])} x vitality {c['mV']:.2f} x expression {c['mX']:.2f} x life events {c['mS']:.2f}")
        if c['sn']:
            e['sensed'] = {k: r4(v) for k, v in c['est'].items()}
        if p['id'] in rd:
            r = rd[p['id']]['r']
            e['reading'] = dict(date=date_of(rd[p['id']]['when']), confidence=r['confidence'], summary=r['summary'],
                                claudeLevel=r['level'],
                                claudeLevelName=level_of(r['level'])[1] if r['level'] else None)
        plist.append(e)
    out['people'] = plist
    mg = merge(cs)
    out['warnings'] = []
    if not mg:
        out['field'] = None
        out['note'] = 'No one is in the field yet; add people to merge.'
        return out, cs, None
    lv = level_of(mg['Lm'])
    cw = 'mostly nourishing' if mg['C'] > 0.08 else 'mostly draining' if mg['C'] < -0.08 else 'mixed currents'
    out['field'] = dict(L=r4(mg['Lm']), calibration=js_round(mg['Lm']), level=lv[1], emotion=lv[2],
                        side='power' if mg['Lm'] >= 200 else 'force', weightedMean=r4(mg['Lw']),
                        coherence=r4(mg['C']), coherenceWord=cw, powerShare=r4(mg['pshare']),
                        meanVitality=r4(mg['V']), elements=mix(mg['el'], ELS), centres=mix(mg['ck'], CHK))
    act = [m for m in log if 0.5 ** ((now - m['at']) / (3 * DAY)) > 0.1]
    out['lingering'] = dict(count=len(act), remarks=[
        dict(who=next((nm(p) for p in people if p['id'] == m['who']), 'Someone'), text=m['text'],
             hoursAgo=r4((now - m['at']) / HOUR), stillLingering=r4(0.5 ** ((now - m['at']) / (3 * DAY))),
             time=m['tags']['time'], checkIn=m['ci']) for m in act])
    nL = norm(mg['Lm'])
    hz, br = 1 + 23 * nL ** 1.5, 1 + js_round(8 * nL ** 2)
    out['visionHorizon'] = dict(months=r4(hz), futuresInView=br)
    st = stance(log, now)
    D = 0.6 * W['w'] + 0.4 * st['d']
    out['futureHeldFixed'] = dict(D=r4(D), worldview=W['n'], worldWeight=W['w'], fixedRemarks=r4(st['f']),
                                  openRemarks=r4(st['o']), fixedShareOfTalk=r4(st['d']))
    # matrix
    n = len(cs)
    cells = []
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            m = mg['M'][i][j]
            A, B = cs[i], cs[j]
            ea, eb = argmax(A['el']), argmax(B['el'])
            lift = ('lifts: a power level above a lower field' if m['dl'] > 0 else 'steady support from a power level') \
                if A['L'] >= 200 else ('drag: force pulling on a higher field' if m['dl'] < 0 else 'counter-force: force meeting force')
            cells.append(dict(i=i, j=j, M=m['M'], cell=dict(
                **{'from': nm(people[i]), 'to': nm(people[j])}, influence=r4(m['M']), verb=verb(m['M']),
                level=r4(m['tu']), levelWhy=lift, elements=r4(m['tr']),
                elementsWhy=f"{ELS[ea][0]} {rel_word(ea, eb)} {ELS[eb][0]}, resonance {m['s']:.2f}",
                expression=r4(m['tx']))))
    srt = sorted(cells, key=lambda x: -abs(x['M']))
    pos = next((x for x in srt if x['M'] > 0), None)
    neg = next((x for x in srt if x['M'] < 0), None)
    if pos and neg:
        head = f"{nm(people[pos['i']])} lifts the field most; {nm(people[neg['i']])} {verb(neg['M'])} {nm(people[neg['j']])}"
    elif pos:
        head = f"{nm(people[pos['i']])} lifts the field most"
    else:
        head = 'Merged energy matrix'
    out['matrix'] = dict(headline=head if n > 1 else 'Add at least two people to see how their energies meet.',
                         order=[nm(p) for p in people],
                         values=[[js_round(cs[i]['L']) if i == j else r4(mg['M'][i][j]['M']) for j in range(n)] for i in range(n)],
                         strongest=[f"{x['cell']['from']} {x['cell']['verb']} {x['cell']['to']} {sgn(x['M'])}" for x in srt[:6]],
                         cells=[x['cell'] for x in cells])
    # timelines
    N1 = runs or 160
    N2 = runs or 120
    s = simulate(mg['Lm'], mg['C'], D, cfg, cfg['seed'], N1, True, now)
    bi = argmax(s['buckets'])
    tl = dict(heldAs=W['n'], namedDate=cfg['date'], planMonths=r4(s['planM']), horizonMonths=r4(s['H']), runs=N1)
    if s['a50'] is None:
        tl['resultantTime'] = None
        tl['resultantText'] = f"Beyond {nice_date(now + s['H'] * 30.44 * DAY)}: fewer than half the runs complete within {js_round(s['H'])} months."
    else:
        t = now + s['a50'] * 30.44 * DAY
        dd = (t - s['tgt']) / DAY
        rel = 'On the named date' if abs(dd) <= 3 else span(dd) + (' after' if dd > 0 else ' before') + ' the named date'
        tl['resultantTime'] = dict(date=date_of(t), months=r4(s['a50']), daysFromNamedDate=r4(dd))
        tl['resultantText'] = f"{nice_date(t)}. {rel}, {pct(s['onTime'])} of runs on time."
    tl['middle80'] = (dict(**{'from': date_of(now + s['a10'] * 30.44 * DAY), 'to': date_of(now + s['a90'] * 30.44 * DAY)})
                      if s['a10'] is not None and s['a90'] is not None else 'wide, some runs never arrive')
    tl['onTime'] = r4(s['onTime'])
    tl['arriveAtPower'] = r4(s['power'])
    tl['outcomes'] = [dict(bucket=b['n'], range=b['d'], share=r4(v)) for b, v in zip(BUCKETS, s['buckets'])] + \
        [dict(bucket='Not yet arrived', range=f"beyond {js_round(s['H'])} months", share=r4(s['never']))]
    tl['mostOften'] = f"Most often arrives {BUCKETS[bi]['n'].lower()} ({pct(s['buckets'][bi])}), {BUCKETS[bi]['d']}"
    tl['fieldOnArrivalMedian'] = r4(s['l50'])
    if fan:
        tl['fan'] = [dict(month=r4(k * s['dt']), **{f"p{int(p * 100)}": r4(10 ** v) for p, v in zip((.1, .25, .5, .75, .9), q)})
                     for k, q in enumerate(s['q'])]
    out['timelines'] = tl
    cmp = []
    for w in WORLDS:
        D2 = 0.6 * w['w'] + 0.4 * st['d']
        r = simulate(mg['Lm'], mg['C'], D2, cfg, cfg['seed'], N2, False, now)
        cmp.append(dict(worldview=w['n'], current=w['id'] == cfg['world'], heldFixed=r4(D2),
                        resultantTime=date_of(now + r['a50'] * 30.44 * DAY) if r['a50'] is not None else 'Not yet',
                        onTime=r4(r['onTime']),
                        fieldOnArrival=None if r['l50'] is None else f"{js_round(r['l50'])} {level_of(r['l50'])[1]}"))
    out['worldviews'] = cmp
    sensed = len([c for c in cs if c['sn']])
    out['headline'] = dict(
        field=f"{js_round(mg['Lm'])} {lv[1]}: {lv[2]}, {'power' if mg['Lm'] >= 200 else 'force'} side of the 200 line",
        powerShare=f"{pct(mg['pshare'])} of the field's weight at 200 or above",
        coherence=f"{sgn(mg['C'])}, {cw}",
        lingering=f"{len(act)} recent remark{'' if len(act) == 1 else 's'} still in the room",
        visionHorizon=f"about {js_round(hz)} months ahead, {br} future{'' if br == 1 else 's'} in view",
        futureHeldFixed=f"{pct(D)}: {W['n'].lower()}, plus {js_round(st['f'])} fixed and {js_round(st['o'])} open remarks",
        resultantTime=tl['resultantText'], mostOften=tl['mostOften'])
    if sensed:
        out['headline']['sensed'] = f"{sensed} {'person has' if sensed == 1 else 'people have'} fresh sensor readings blended into their channels"
    return out, cs, dict(mg=mg, sim=s, D=D, st=st, hz=hz, br=br, act=len(act))


# ---------------------------------------------------------------- picture (SVG)
CS = [(20, (90, 21, 48)), (75, (150, 32, 44)), (150, (214, 69, 42)), (199, (240, 138, 36)), (200, (25, 179, 138)),
      (310, (34, 167, 201)), (400, (63, 123, 230)), (500, (233, 181, 42)), (600, (246, 226, 160)), (1000, (255, 255, 255))]
INK, MUT, LINE, PAN, BG = '#ecebf4', '#a9a5ba', '#2c2939', '#16141f', '#0b0f1e'
POW, FRC, GOLD = '#35d0a2', '#ff6d55', '#ecbd3a'
SERIF = "Marcellus, Georgia, 'Times New Roman', serif"
SANS = "Figtree, 'Segoe UI', system-ui, -apple-system, sans-serif"


def lc(L, a=1):
    """The page's colour for a level: log-interpolated along the scale."""
    L = clamp(L, 20, 1000)
    y = LG(L)
    for i in range(1, len(CS)):
        l1, c1 = CS[i]
        if L <= l1:
            l0, c0 = CS[i - 1]
            t = (y - LG(l0)) / ((LG(l1) - LG(l0)) or 1)
            r, g, b = (js_round(v + (c1[k] - v) * t) for k, v in enumerate(c0))
            return f"rgb({r},{g},{b})" if a == 1 else f"rgba({r},{g},{b},{a})"
    return 'rgb(255,255,255)'


def xe(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def fit(s, px, size):
    """Trim text to roughly px wide at a font size (average glyph about 0.55 em)."""
    s = str(s)
    n = max(4, int(px / (0.55 * size)))
    return s if len(s) <= n else s[:n - 1].rstrip() + '…'


def txt(x, y, s, size=13, fill=INK, anchor='start', family=SANS, weight=None, extra=''):
    w = f' font-weight="{weight}"' if weight else ''
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}"{w}{extra}>{xe(s)}</text>')


def wrap(s, px, size):
    """Break text into lines roughly px wide."""
    n, lines, cur = max(8, int(px / (0.55 * size))), [], ''
    for w in str(s).split():
        if cur and len(cur) + 1 + len(w) > n:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return lines + ([cur] if cur else [])


# ---- the page's 3D views, as stills from its starting camera angle
DIM = '#a9b0c8'


def cam3(cx, cy, f, yaw=-0.65, pitch=0.4, dist=4.4):
    """The page's camera: (x, y, z) to (screen x, screen y, depth, scale)."""
    c, s, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)

    def P3(x, y, z):
        x1, z1 = x * c - z * s, x * s + z * c
        y2, z2 = y * cp + z1 * sp, z1 * cp - y * sp
        k = dist / (dist + z2)
        return (cx + x1 * f * k, cy - y2 * f * k, z2, k)
    return P3


def lab3(t, x, y, col=INK, anchor='start'):
    """A label with a dark halo, as the page draws them on the canvas."""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{SANS}" font-size="13" font-weight="600" fill="{col}" '
            f'text-anchor="{anchor}" stroke="rgba(11,15,30,.92)" stroke-width="4" stroke-linejoin="round" '
            f'paint-order="stroke">{xe(t)}</text>')


def pline(pts, col, w=1.0, dash=None, close=False):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    tag = 'polygon' if close else 'polyline'
    return (f'<{tag} points="{" ".join(f"{p[0]:.1f},{p[1]:.1f}" for p in pts)}" fill="none" stroke="{col}" '
            f'stroke-width="{w:.2f}" stroke-linejoin="round"{d}/>')


class Glow:
    """Radial glows, one gradient each, like the canvas's createRadialGradient."""
    def __init__(self, pre):
        self.pre, self.defs = pre, []

    def __call__(self, x, y, r, rgb, a):
        gid = f'{self.pre}{len(self.defs)}'
        self.defs.append(f'<radialGradient id="{gid}"><stop offset="0" stop-color="{rgb}" stop-opacity="{a}"/>'
                         f'<stop offset="1" stop-color="{rgb}" stop-opacity="0"/></radialGradient>')
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="url(#{gid})"/>'


def field3d(x0, y0, w, h, people, cs, log, mg, now):
    """The 3D power map: people as pillars on the merged field's terrain, arcs of influence, lingering remarks."""
    o, glow = [], Glow('fg')
    P3 = cam3(x0 + w / 2, y0 + h * 0.44, min(w / 2.75, h * 0.42))
    hY = lambda L: -0.5 + norm(L) * 1.25
    n = len(people)
    R = 0 if n <= 1 else 0.68
    pts = []
    for k, (p, c) in enumerate(zip(people, cs)):
        a = k / n * math.pi * 2 - math.pi / 2
        pts.append(dict(x=math.cos(a) * R, z=math.sin(a) * R, y=hY(c['L']), L=c['L'], V=c['V'],
                        name=p['name'] or 'Unnamed', id=p['id']))
    imp = []
    for m in log:
        d = 0.5 ** ((now - m['at']) / (3 * DAY))
        pt = next((q for q in pts if q['id'] == m['who']), None)
        if d < 0.05 or not pt:
            continue
        ml = mean([LG(EMO_BY[i]['l']) for i in m['tags']['emo']]) if m['tags']['emo'] else LG(pt['L'])
        imp.append(dict(pt=pt, d=d, ml=ml, k=m['k'], seed=sum(ord(ch) for ch in m['id'])))
    G, ext, yM = 24, 1.15, LG(mg['Lm'])
    grid = []
    for i in range(G + 1):
        for j in range(G + 1):
            x, z = -ext + 2 * ext * i / G, -ext + 2 * ext * j / G
            sw, sl = 0.35, 0.35 * yM
            for q in pts:
                wq = math.exp(-((x - q['x']) ** 2 + (z - q['z']) ** 2) / (2 * 0.26 ** 2))
                sw += wq
                sl += wq * LG(q['L'])
            lv = sl / sw
            for m in imp:
                lv += m['d'] * (m['ml'] - yM) * 0.35 * math.exp(-((x - m['pt']['x']) ** 2 + (z - m['pt']['z']) ** 2) / (2 * 0.2 ** 2))
            f = clamp((ext - math.hypot(x, z)) / 0.35, 0, 1)
            L = 10 ** lv
            grid.append(dict(x=x, z=z, y=-0.5 + norm(L) * 1.25 * f, L=L, f=f))

    def ring(r, y, col, dash=None):
        return pline([P3(math.cos(i / 72 * math.pi * 2) * r, y, math.sin(i / 72 * math.pi * 2) * r) for i in range(73)], col, 1.2, dash)
    o.append(ring(1.15, -0.5, 'rgba(150,170,230,.2)'))
    o.append(ring(0.68, -0.5, 'rgba(150,170,230,.1)'))
    PP = [P3(q['x'], q['y'], q['z']) for q in grid]
    qs = []
    for i in range(G):
        for j in range(G):
            a = i * (G + 1) + j
            b = a + G + 1
            ks = (a, b, b + 1, a + 1)
            if sum(grid[k]['f'] for k in ks) <= 0:
                continue
            cq = [grid[k] for k in ks]
            col = lc(10 ** mean([LG(q['L']) for q in cq]), round(0.14 + 0.42 * mean([q['f'] for q in cq]), 3))
            qs.append((ks, sum(PP[k][2] for k in ks) / 4, col))
    qs.sort(key=lambda u: -u[1])
    for ks, _, col in qs:
        o.append(f'<polygon points="{" ".join(f"{PP[k][0]:.1f},{PP[k][1]:.1f}" for k in ks)}" fill="{col}" '
                 f'stroke="rgba(255,255,255,.07)" stroke-width=".6"/>')
    y200 = hY(200)
    o.append(ring(1.15, y200, 'rgba(53,208,162,.6)', '5 5'))
    best = min((P3(math.cos(i / 36 * math.pi * 2) * 1.15, y200, math.sin(i / 36 * math.pi * 2) * 1.15) for i in range(36)), key=lambda p: p[0])
    o.append(lab3('200, courage', best[0] + 4, best[1] - 8, POW))
    M = mg['M']
    for i in range(n):
        for j in range(i + 1, n):
            mm = (M[i][j]['M'] + M[j][i]['M']) / 2
            if abs(mm) < 0.1:
                continue
            A, B = pts[i], pts[j]
            mx, mz = (A['x'] + B['x']) / 2 * 0.55, (A['z'] + B['z']) / 2 * 0.55
            my = max(A['y'], B['y']) + 0.16 + 0.22 * abs(mm)
            arc = []
            for t in range(19):
                u = t / 18
                w0, w1, w2 = (1 - u) ** 2, 2 * u * (1 - u), u * u
                arc.append(P3(w0 * A['x'] + w1 * mx + w2 * B['x'], w0 * A['y'] + w1 * my + w2 * B['y'], w0 * A['z'] + w1 * mz + w2 * B['z']))
            al = f"{0.3 + 0.6 * abs(mm):.2f}"
            o.append(pline(arc, f"rgba(53,208,162,{al})" if mm > 0 else f"rgba(255,109,85,{al})", 1 + 3.5 * abs(mm)))
    for m in imp:
        for t in range(3 + js_round(m['k'] / 2)):
            a, rr = m['seed'] * 0.7 + t * 2.39, 0.05 + 0.03 * (t % 3)
            p = P3(m['pt']['x'] + math.cos(a) * rr, m['pt']['y'] + 0.06 + (1 - m['d']) * 0.32 + t * 0.025, m['pt']['z'] + math.sin(a) * rr)
            o.append(f'<circle cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="{2.6 * p[3]:.2f}" fill="{lc(10 ** m["ml"], round(0.85 * m["d"], 3))}"/>')
    labs = []
    for q, p in sorted(((q, P3(q['x'], q['y'], q['z'])) for q in pts), key=lambda e: -e[1][2]):
        b = P3(q['x'], -0.5, q['z'])
        o.append(f'<line x1="{b[0]:.1f}" y1="{b[1]:.1f}" x2="{p[0]:.1f}" y2="{p[1]:.1f}" stroke="{lc(q["L"], .85)}" stroke-width="2.5"/>')
        r = (8 + 8 * q['V']) * p[3]
        o.append(glow(p[0], p[1], r * 2.6, lc(q['L']), .55))
        o.append(f'<circle cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="{r * 0.55:.1f}" fill="{lc(q["L"])}"/>')
        labs.append(dict(t=f"{q['name']} {js_round(q['L'])}", x=p[0] + r * 0.7 + 4, y=p[1] + 4, d=p[2]))
    c0, c1 = P3(0, -0.5, 0), P3(0, hY(mg['Lm']), 0)
    o.append(f'<line x1="{c0[0]:.1f}" y1="{c0[1]:.1f}" x2="{c1[0]:.1f}" y2="{c1[1]:.1f}" stroke="rgba(236,189,58,.6)" stroke-width="1.5" stroke-dasharray="3 4"/>')
    o.append(glow(c1[0], c1[1], 34 * c1[3], GOLD, .65))
    o.append(f'<circle cx="{c1[0]:.1f}" cy="{c1[1]:.1f}" r="{6 * c1[3]:.1f}" fill="{GOLD}"/>')
    tw = lambda t: 7.1 * len(t)
    mt = f"Merged {js_round(mg['Lm'])}"
    boxes = [dict(x=c1[0] - tw(mt) / 2, y=c1[1] - 18 * c1[3] - 17, w=tw(mt), h=16)]
    o.append(lab3(mt, c1[0], c1[1] - 18 * c1[3] - 4, GOLD, 'middle'))
    for lb in sorted(labs, key=lambda e: e['d']):
        wl, y = tw(lb['t']), lb['y']
        for _ in range(6):
            if not any(lb['x'] < b['x'] + b['w'] and lb['x'] + wl > b['x'] and y - 13 < b['y'] + b['h'] and y + 3 > b['y'] for b in boxes):
                break
            y += 16
        boxes.append(dict(x=lb['x'], y=y - 13, w=wl, h=16))
        o.append(lab3(lb['t'], lb['x'], y))
    return ''.join(glow.defs), ''.join(o)


def time3d(x0, y0, w, h, s):
    """The 3D timeline cone: every run as a line, ranked front to back by where it ends."""
    o = []
    P3 = cam3(x0 + w / 2 - w * 0.06, y0 + h * 0.47, min(w / 2.75, h * 0.42) * 0.8, yaw=-0.2, pitch=0.3)   # the page's Timelines camera
    lo, hi = min(q[0] for q in s['q']), max(q[4] for q in s['q'])
    lo, hi = min(lo, LG(185)), max(hi, LG(215))
    pd = (hi - lo) * 0.1
    lo, hi = lo - pd, hi + pd
    H = s['H']
    X = lambda t: -1.2 + 2.4 * t / H
    YT = lambda v: -0.5 + (v - lo) / (hi - lo) * 1.1
    Z0, Z1, n = -0.9, 0.9, len(s['paths'])
    step = 3 if H > 18 else 2 if H > 8 else 1
    seg = lambda a, b, col, wd=1.0, dash=None: pline([P3(*a), P3(*b)], col, wd, dash)
    k = 0
    while k <= H + 1e-6:
        o.append(seg((X(k), -0.5, Z0), (X(k), -0.5, Z1), 'rgba(150,170,230,.13)'))
        p = P3(X(k), -0.5, Z1 + 0.1)
        o.append(lab3('Now' if k == 0 else datetime.fromtimestamp((s['now'] + k * 30.44 * DAY) / 1000).strftime('%b'), p[0], p[1] + 14, DIM, 'middle'))
        k += step
    o.append(pline([P3(*q) for q in ((X(0), -0.5, Z0), (X(H), -0.5, Z0), (X(H), -0.5, Z1), (X(0), -0.5, Z1))], 'rgba(150,170,230,.2)', 1.2, close=True))
    for l in LEVELS:
        v = LG(l[0])
        if v < lo or v > hi:
            continue
        y = YT(v)
        o.append(seg((X(0), y, Z0), (X(H), y, Z0), 'rgba(53,208,162,.6)' if l[0] == 200 else 'rgba(150,170,230,.16)', 1, '5 5' if l[0] == 200 else None))
        p = P3(X(H) + 0.03, y, Z0)
        o.append(lab3(f"{l[1]} {l[0]}", p[0] + 4, p[1] + 4, POW if l[0] == 200 else DIM))

    def plane(qs, fill, stroke, dash):
        pp = ' '.join(f"{p[0]:.1f},{p[1]:.1f}" for p in (P3(*q) for q in qs))
        return f'<polygon points="{pp}" fill="{fill}" stroke="{stroke}" stroke-width="1.2" stroke-dasharray="{dash}"/>'
    y2 = YT(LG(200))
    o.append(plane(((X(0), y2, Z0), (X(H), y2, Z0), (X(H), y2, Z1), (X(0), y2, Z1)), 'rgba(53,208,162,.06)', 'rgba(53,208,162,.45)', '5 5'))
    xt = X(min(s['planM'], H))
    o.append(plane(((xt, -0.5, Z0), (xt, 0.62, Z0), (xt, 0.62, Z1), (xt, -0.5, Z1)), 'rgba(255,255,255,.04)', 'rgba(255,255,255,.45)', '4 4'))
    items = sorted(((pi, Z0 + (Z1 - Z0) * r / max(1, n - 1)) for r, pi in enumerate(s['rank'])), key=lambda it: -P3(X(H / 2), 0, it[1])[2])
    for pi, z in items:
        ys = s['paths'][pi]
        o.append(pline([P3(X(k * s['dt']), YT(v), z) for k, v in enumerate(ys)], lc(10 ** ys[-1], .45), 1.1))
        a = s['arr'][pi]
        if a is not None:
            p = P3(X(a), YT(s['ya'][pi]), z)
            o.append(f'<circle cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="{2.4 * p[3]:.2f}" fill="{lc(10 ** s["ya"][pi])}"/>')
    o.append(pline([P3(X(k * s['dt']), YT(q[2]), 0) for k, q in enumerate(s['q'])], GOLD, 3))
    tp = P3(xt, 0.66, Z0)
    o.append(lab3('Named date', tp[0], tp[1], INK, 'middle'))
    if s['a50'] is not None:
        xr = X(s['a50'])
        o.append(seg((xr, -0.5, Z0), (xr, -0.5, Z1), GOLD, 2.5))
        p = P3(xr, -0.5, Z1 + 0.1)
        o.append(lab3('Resultant time', p[0], p[1] + 32, GOLD, 'middle'))
    return ''.join(o)


def stage(sid, x, y, w, h, defs, body):
    """A dark panel clipped like the page's canvas."""
    return (f'<defs><clipPath id="{sid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12"/></clipPath>{defs}</defs>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{BG}" stroke="#1d2440"/>'
            f'<g clip-path="url(#{sid})">{body}</g>')


def svg_picture(out, ctx, cfg, people, cs, now, log=()):
    """One picture of the field: the 3D power map, the scale with everyone on it, the headline figures,
    the 3D timeline cone and the flat timeline fan."""
    mg, s, D, st = ctx['mg'], ctx['sim'], ctx['D'], ctx['st']
    W, P = 1000, 40
    iw = W - 2 * P
    o = []
    nm = lambda p: p['name'] or 'Unnamed'
    lv = level_of(mg['Lm'])
    # header
    o.append(txt(P, 52, 'Merged energy field', 30, INK, family=SERIF))
    o.append(txt(P, 78, fit(f"{cfg['name']}, heading toward {cfg['event']} on {nice_date(cfg['tgt'])}", 520, 14), 14, MUT))
    col = POW if mg['Lm'] >= 200 else FRC
    o.append(txt(P, 152, js_round(mg['Lm']), 64, col, family=SERIF))
    nx = P + 0.6 * 64 * len(str(js_round(mg['Lm']))) + 16
    o.append(txt(nx, 124, lv[1], 26, INK, family=SERIF))
    o.append(txt(nx, 148, f"{lv[2]}, {'power' if mg['Lm'] >= 200 else 'force'} side of the 200 line", 14, MUT))
    rx = 600
    o.append(txt(rx, 104, fit(f"Resultant time for {cfg['event']}", 360, 13), 13, MUT))
    if s['a50'] is None:
        o.append(txt(rx, 134, f"Beyond {nice_date(now + s['H'] * 30.44 * DAY)}", 26, INK, family=SERIF))
        o.append(txt(rx, 156, f"Fewer than half the runs complete within {js_round(s['H'])} months", 13, INK))
    else:
        t = now + s['a50'] * 30.44 * DAY
        dd = (t - s['tgt']) / DAY
        rel = 'On the named date' if abs(dd) <= 3 else span(dd) + (' after' if dd > 0 else ' before') + ' the named date'
        o.append(txt(rx, 134, nice_date(t), 26, INK, family=SERIF))
        o.append(txt(rx, 156, f"{rel}, {pct(s['onTime'])} of runs on time", 13, INK))
    bi = argmax(s['buckets'])
    o.append(txt(rx, 176, f"Most often arrives {BUCKETS[bi]['n'].lower()} ({pct(s['buckets'][bi])}), {BUCKETS[bi]['d']}", 13, MUT))

    # the 3D power map, as the page first shows it
    sy, sh = 196, 470
    fd, fb = field3d(P - 12, sy, iw + 24, sh, people, cs, log, mg, now)
    o.append(stage('clipF', P - 12, sy, iw + 24, sh, fd, fb))
    cap = wrap('Pillars are people, their height is calibration on the log scale. Arcs: teal lifts, red pulls down. '
               'The surface is the merged field, with recent remarks still lingering above the speaker.', iw, 12)
    for i, line in enumerate(cap):
        o.append(txt(P, sy + sh + 20 + i * 17, line, 12, MUT))

    # the scale: people as dots above a coloured bar, rows stacked so dots never overlap
    y = sy + sh + 20 + (len(cap) - 1) * 17 + 30
    mk = sorted(((p, c, norm(c['L'])) for p, c in zip(people, cs)), key=lambda m: m[2])
    rows, placed = [], []
    for p, c, x in mk:
        r = 0
        while r < len(rows) and x - rows[r] < 0.075:
            r += 1
        if r == len(rows):
            rows.append(x)
        else:
            rows[r] = x
        placed.append((p, c, x, r))
    nr = max(1, len(rows))
    bt = y + nr * 32 + 8
    stops = ''.join(f'<stop offset="{norm(l) * 100:.1f}%" stop-color="rgb{c}"/>' for l, c in CS)
    o.append(f'<defs><linearGradient id="scale" x1="0" x2="1" y1="0" y2="0">{stops}</linearGradient></defs>')
    o.append(f'<rect x="{P}" y="{bt}" width="{iw}" height="10" rx="5" fill="url(#scale)"/>')
    x200 = P + iw * norm(200)
    o.append(f'<line x1="{x200:.1f}" x2="{x200:.1f}" y1="{y - 4}" y2="{bt + 10}" stroke="{POW}" stroke-width="1.2" stroke-dasharray="4 4" opacity=".7"/>')
    for i, l in enumerate((20, 100, 200, 400, 1000)):
        a = 'start' if i == 0 else 'end' if l == 1000 else 'middle'
        o.append(txt(P + iw * norm(l), bt + 28, l, 13, MUT, a))
    xm = P + iw * norm(mg['Lm'])
    o.append(f'<rect x="{xm - 2:.1f}" y="{bt - 7}" width="4" height="24" rx="2" fill="{GOLD}" stroke="{BG}" stroke-width="2"/>')
    for p, c, x, r in placed:
        cx, cy = P + iw * x, bt - 20 - r * 32
        o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="14" fill="{lc(c["L"])}" stroke="{BG}" stroke-width="2"/>')
        o.append(txt(cx, cy + 4.5, initials(p['name']), 12, BG, 'middle', weight='700'))
    # legend chips: who is who
    ly, lx = bt + 70, P
    for p, c, x, r in sorted(placed, key=lambda m: -m[1]['L']):
        label = f"{nm(p)} {js_round(c['L'])} {level_of(c['L'])[1]}"
        w = 30 + 0.55 * 13 * len(label) + 18
        if lx + w > W - P:
            lx, ly = P, ly + 26
        o.append(f'<circle cx="{lx + 9:.1f}" cy="{ly - 4:.1f}" r="9" fill="{lc(c["L"])}"/>')
        o.append(txt(lx + 9, ly, initials(p['name']), 9, BG, 'middle', weight='700'))
        o.append(txt(lx + 24, ly, label, 13, INK))
        lx += w
    xmt = clamp(xm, P + 60, W - P - 60)
    o.append(txt(xmt, bt + 44, f"merged {js_round(mg['Lm'])}", 12, GOLD, 'middle'))

    # headline tiles
    y = ly + 26
    W_ = WORLD_BY[cfg['world']]
    tiles = [('Power share', pct(mg['pshare']), 'of the weight', 'at 200 or above'),
             ('Coherence', sgn(mg['C']), 'mostly nourishing' if mg['C'] > 0.08 else 'mostly draining' if mg['C'] < -0.08 else 'mixed currents', ''),
             ('Lingering', str(ctx['act']), f"recent remark{'' if ctx['act'] == 1 else 's'}", 'still in the room'),
             ('Vision horizon', f"{js_round(ctx['hz'])} months", f"{ctx['br']} future{'' if ctx['br'] == 1 else 's'} in view", ''),
             ('Future held fixed', pct(D), W_['n'].lower(), f"{js_round(st['f'])} fixed, {js_round(st['o'])} open remarks")]
    tw = (iw - 4 * 12) / 5
    for i, (k, v, s1, s2) in enumerate(tiles):
        tx = P + i * (tw + 12)
        o.append(f'<rect x="{tx:.1f}" y="{y}" width="{tw:.1f}" height="92" rx="10" fill="{PAN}" stroke="{LINE}"/>')
        o.append(txt(tx + 14, y + 22, k, 12, MUT))
        o.append(txt(tx + 14, y + 50, v, 24, INK, family=SERIF))
        o.append(txt(tx + 14, y + 68, fit(s1, tw - 24, 11.5), 11.5, MUT))
        if s2:
            o.append(txt(tx + 14, y + 83, fit(s2, tw - 24, 11.5), 11.5, MUT))
    y += 92 + 30
    if len(people) > 1:
        o.append(txt(P, y, fit(out['matrix']['headline'], iw, 15), 15, INK, family=SERIF))
        o.append(txt(P, y + 20, fit('Strongest: ' + '; '.join(out['matrix']['strongest'][:3]), iw, 12.5), 12.5, MUT))
        y += 48
    else:
        y += 8

    # the timeline fan, as on the page
    t50 = None if s['a50'] is None else now + s['a50'] * 30.44 * DAY
    head = (f"Held as {W_['n'].lower()}, {cfg['event']} arrives about {nice_date(t50)}" if t50 else
            f"Held as {W_['n'].lower()}, {cfg['event']} does not arrive within {js_round(s['H'])} months")
    o.append(txt(P, y, fit(head, iw, 18), 18, INK, family=SERIF))
    ty, th = y + 16, 440
    o.append(stage('clipT', P - 12, ty, iw + 24, th, '', time3d(P - 12, ty, iw + 24, th, s)))
    cap = wrap('Each line is one run of the months ahead, its height the merged level, ranked front to back by where it ends; '
               'dots mark completion. Gold: the median run and, on the floor, the resultant time. White plane: the named date.', iw, 12)
    for i, line in enumerate(cap):
        o.append(txt(P, ty + th + 20 + i * 17, line, 12, MUT))
    ft, fh = ty + th + 20 + (len(cap) - 1) * 17 + 26, 300
    m = dict(l=P, r=130, t=ft + 10, b=96)
    fw = W - m['l'] - m['r']
    ih = fh - 10 - m['b']
    lo, hi = math.inf, -math.inf
    for q in s['q']:
        lo, hi = min(lo, q[0]), max(hi, q[4])
    lo, hi = min(lo, LG(185)), max(hi, LG(215))
    pd = (hi - lo) * .08
    lo, hi = lo - pd, hi + pd
    X = lambda t: m['l'] + fw * t / s['H']
    Y = lambda v: m['t'] + ih * (1 - (v - lo) / (hi - lo))
    o.append(f'<rect x="{P - 12}" y="{ft - 4}" width="{iw + 24}" height="{fh + 8}" rx="12" fill="{PAN}" stroke="{LINE}"/>')
    for i, l in enumerate(LEVELS):
        a, b = LG(l[0]), LG(LEVELS[i + 1][0]) if i < len(LEVELS) - 1 else Y1
        if b <= lo or a >= hi:
            continue
        yt, yb = Y(min(b, hi)), Y(max(a, lo))
        o.append(f'<rect x="{m["l"]}" y="{yt:.1f}" width="{fw:.1f}" height="{yb - yt:.1f}" fill="{lc(l[0], .13)}"/>')
        if yb - yt > 18:
            o.append(txt(m['l'] + fw + 8, (yb + yt) / 2 + 4, f"{l[1]} {l[0]}", 12, MUT))
    y2 = Y(LG(200))
    if m['t'] <= y2 <= m['t'] + ih:
        o.append(f'<line x1="{m["l"]}" x2="{m["l"] + fw:.1f}" y1="{y2:.1f}" y2="{y2:.1f}" stroke="{POW}" stroke-width="1.5" stroke-dasharray="5 4"/>')

    def area(a, b):
        d = ''.join(('L' if k else 'M') + f"{X(k * s['dt']):.1f},{Y(q[a]):.1f}" for k, q in enumerate(s['q']))
        d += ''.join(f"L{X(k * s['dt']):.1f},{Y(s['q'][k][b]):.1f}" for k in range(len(s['q']) - 1, -1, -1))
        return d + 'Z'
    o.append(f'<path d="{area(0, 4)}" fill="{INK}" fill-opacity=".09"/><path d="{area(1, 3)}" fill="{INK}" fill-opacity=".14"/>')
    med = ''.join(('L' if k else 'M') + f"{X(k * s['dt']):.1f},{Y(q[2]):.1f}" for k, q in enumerate(s['q']))
    o.append(f'<path d="{med}" fill="none" stroke="{INK}" stroke-width="2.2"/>')
    bottom = ft + fh - 18
    xt = X(min(s['planM'], s['H']))
    o.append(f'<line x1="{xt:.1f}" x2="{xt:.1f}" y1="{m["t"]}" y2="{bottom}" stroke="{INK}" stroke-dasharray="3 4"/>')
    xr = None if s['a50'] is None else X(s['a50'])
    early = xr is None or xr <= xt   # labels face away from each other
    o.append(txt(xt + 6 if early else xt - 6, m['t'] + 14, 'Named date', 12, INK, 'start' if early else 'end'))
    if xr is not None:
        o.append(f'<line x1="{xr:.1f}" x2="{xr:.1f}" y1="{m["t"] + 22}" y2="{bottom}" stroke="{GOLD}" stroke-width="2"/>')
        o.append(txt(xr - 6 if early else xr + 6, m['t'] + 32, 'Resultant time', 12, GOLD, 'end' if early else 'start'))
    base = m['t'] + ih
    step = 3 if s['H'] > 18 else 2 if s['H'] > 8 else 1
    k = 0
    while k <= s['H'] + 1e-6:
        x = X(k)
        d = datetime.fromtimestamp((now + k * 30.44 * DAY) / 1000)
        o.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{base:.1f}" y2="{base + 5:.1f}" stroke="{MUT}"/>')
        if x < m['l'] + fw - 24 or k == 0:
            o.append(txt(x, base + 19, 'Now' if k == 0 else d.strftime('%b'), 12, MUT, 'start' if k == 0 else 'middle'))
        k += step
    o.append(f'<line x1="{m["l"]}" x2="{m["l"] + fw:.1f}" y1="{base:.1f}" y2="{base:.1f}" stroke="{LINE}"/>')
    bins = 36
    cnt = [0] * bins
    for a in s['arr']:
        if a is not None:
            cnt[min(bins - 1, math.floor(a / s['H'] * bins))] += 1
    mx, hb, bw = max([1] + cnt), 40, fw / bins
    for i, c in enumerate(cnt):
        if c:
            hh = c / mx * hb
            o.append(f'<rect x="{m["l"] + i * bw + 1:.1f}" y="{bottom - hh:.1f}" width="{max(1, bw - 2):.1f}" height="{hh:.1f}" rx="2" fill="{GOLD}" fill-opacity=".75"/>')
    o.append(f'<line x1="{m["l"]}" x2="{m["l"] + fw:.1f}" y1="{bottom}" y2="{bottom}" stroke="{LINE}"/>')
    o.append(txt(m['l'] + fw + 8, bottom - 4, f"Arrivals, {s['N']} runs", 12, MUT))
    y = ft + fh + 30
    o.append(txt(P, y, f"Shaded: middle 50% and 80% of runs; line: the median run. Dashed teal: the 200 line. "
                       f"Worldview {W_['n'].lower()}, vision {js_round(cfg['intent'])}, seed {js_round(cfg['seed'])}.", 12, MUT))
    o.append(txt(P, y + 20, f"A reflective mapping for group conversation, not a measurement. {nice_date(now)}.", 12, MUT))
    H = y + 40
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H:.0f}" viewBox="0 0 {W} {H:.0f}" '
            f'role="img" aria-label="Merged energy field: {xe(js_round(mg["Lm"]))} {xe(lv[1])}">'
            f'<rect width="100%" height="100%" fill="{BG}"/>' + ''.join(o) + '</svg>\n')


# ---------------------------------------------------------------- keyword fallback reader
F = re.I | re.A
KW_EMO = [(i, re.compile(p, F)) for i, p in [
    ('worry', r"worr|scattered|stress|nervous|concern|on edge"), ('anxiety', r"anxi|panic|uneasy"),
    ('fear', r"afraid|scared|\bfear|terrif|crash|disaster|dread"), ('anger', r"angry|furious|pissed|mad at|\brage"),
    ('frustration', r"frustrat|annoy|irritat|\bstuck|fed up|\bslip"), ('resent', r"resent|unfair|bitter"),
    ('grief', r"passed away|\bdied|funeral|memorial|griev|loss of|lost my"),
    ('sadness', r"\bsad\b|feeling down|crying|heartbroken"),
    ('overwhelm', r"overwhelm|too much|swamped|drowning|my plate|buried"), ('guilt', r"guilt|my fault|should have"),
    ('shame', r"ashamed|embarrass|humiliat"), ('doubt', r"not sure|doubt|uncertain|don'?t know if"),
    ('despair', r"hopeless|pointless|give up|no point"), ('lonely', r"lonely|\balone\b|isolated"),
    ('enthus', r"excit|can'?t wait|thrilled|pumped"), ('joy', r"\bhappy\b|\bjoy|delight|great news|wonderful"),
    ('gratitude', r"grateful|thank|apprecia|blessed"), ('love', r"\blove\b|adore"),
    ('calm', r"\bcalm|relaxed|centered|centred|grounded|tapping|breath"), ('hope', r"\bhope|could still|might work"),
    ('confident', r"confident|got this|on track"), ('clarity', r"clarity|figured out|makes sense"),
    ('peace', r"\bpeace|at ease|serene"), ('courage', r"brave|courage|step up|take the risk"),
    ('curious', r"curious|wonder if|what if"), ('pride', r"proud|better than|told you"),
    ('accept', r"accept|it is what it is"), ('forgive', r"forgive|let it go|letting go"), ('trust', r"\btrust|rely on")]]
FAM = re.compile(r"\b(mom|mum|mother|dad|father|wife|husband|partner|son|daughter|sister|brother|grand\w*|aunt|uncle|family|kid)", F)
DEATH = re.compile(r"passed away|\bdied|funeral|memorial", F)
SICK = re.compile(r"surgery|hospital|\bsick|diagnos|illness|cancer|injur", F)


def _rx(p):
    r = re.compile(p, F)
    return lambda t: bool(r.search(t))


KW_EV = [('ev_famhealth', lambda t: bool(SICK.search(t) and FAM.search(t))),
         ('ev_ill', lambda t: bool(SICK.search(t) and not FAM.search(t))),
         ('ev_famdeath', lambda t: bool(DEATH.search(t) and FAM.search(t))),
         ('ev_friend', lambda t: bool(DEATH.search(t) and not FAM.search(t)))] + [(i, _rx(p)) for i, p in [
    ('ev_divorce', r"divorc"), ('ev_separation', r"separat"), ('ev_marriage', r"married|wedding|engaged"),
    ('ev_pregnancy', r"pregnan|expecting a"), ('ev_newmember', r"new baby|was born|adopt"),
    ('ev_fired', r"laid off|\bfired|redundan"), ('ev_resp', r"reorg|new role|promot|more responsib|took over"),
    ('ev_boss', r"\bboss|my manager"), ('ev_move', r"\bmoved|moving house|new apartment|new house|relocat"),
    ('ev_fin', r"money|financ|\bbills|\bdebt|salary|paycheck"), ('ev_mortgage', r"mortgage|\bloan"),
    ('ev_achieve', r"closed the|\bwon\b|award|published|launched"), ('ev_vacation', r"vacation|holiday|time off"),
    ('ev_sleep', r"sleep|insomnia|exhausted"), ('ev_argue', r"argu|fight with|fighting"),
    ('ev_school', r"graduat|\bschool|degree"), ('ev_spiritual', r"retreat|church|temple|meditat")]]
FIXED = re.compile(r"no matter what|inevitabl|bound to|going to (happen|slip|fail|crash|collapse)|can'?t (stop|change|avoid)"
                   r"|too late|doomed|headed for|is coming|destined|always happens|nothing we can do|unstoppable|\banyway\b|set in stone", F)
OPEN = re.compile(r"we could|we can\b|let'?s|what if|if we|\bchoose|possible|imagine|together we|\boptions?\b|\btry\b|could still|\bcreate", F)
INTENS = re.compile(r"\b(really|so|very|extremely|totally|completely)\b", F)
HARD = re.compile(r"\b(really|so|very|extremely|totally|completely|incredibly)\b", F)
CHW = {k: (re.compile(a, F), re.compile(b, F)) for k, a, b in [
    ('m', r"\bfocus|clear[- ]headed|sharp|productive|learning|ideas|curious|figured out",
     r"scattered|foggy|can'?t (think|focus|concentrate)|distracted|confus|forgetful|burn(ed|t) out|overwhelm|too much on"),
    ('p', r"\bgym|running|\bran\b|workout|exercis|hik(e|ing)|\bwalk|\bstrong\b|healthy|sleeping well|well rested|good sleep",
     r"tired|exhausted|\bsick|\bpain|injur|surgery|not sleeping|insomnia|headache|waking (up )?at|\bill\b"),
    ('pr', r"energi[sz]ed|\balive\b|vibrant|refreshed|rested|outdoors|nature|sunshine|buzzing",
     r"drained|depleted|exhausted|worn out|no energy|running on empty|burn(ed|t) out"),
    ('chi', r"\bflow|balanced|centered|centred|grounded|\bcalm|meditat|yoga|tai chi|qigong|breath|at ease",
     r"\bstuck|blocked|\btense|tight|restless|wired|on edge|\bknot")]}
EXW = {k: (re.compile(a, F), re.compile(b, F)) for k, a, b in [
    ('w', r"thank|appreciat|encourag|\bkind\b|proud of (you|them|the team|her|him)|celebrat",
     r"complain|vent|snapp|yell|shout|argu|blam|criticis|criticiz"),
    ('a', r"finished|shipped|closed|built|started|running|\bran\b|\bwalk|exercis|organi[sz]ed|helped|fixed|cooked|made progress",
     r"procrastinat|avoid|skipp|cancel|haven'?t (done|started)|can'?t get|\bstuck|put off"),
    ('d', r"volunteer|helped|\bgave|donat|looked after|cared for|supported|mentor|visited",
     r"\blied|cheat|ignored|blew off|let (them|him|her|the team) down")]}
NUMW = {'a': 1, 'an': 1, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'couple': 2,
        'couple of': 2, 'few': 3, 'several': 4}
UNIT = {'day': 1, 'week': 7, 'month': 30, 'year': 365}


def days_in(s):
    s = str(s).lower()
    if re.search(r"\btoday\b|this morning|tonight|right now|just now", s, re.A):
        return 0
    if re.search(r"yesterday|last night", s):
        return 1
    m = re.search(r"\b(\d+|an?|one|two|three|four|five|six|couple of|couple|few|several)\s+(day|week|month|year)s?\s+ago", s, re.A)
    if m:
        n = int(m[1]) if m[1].isdigit() else 0
        return min(180, (n or NUMW.get(m[1]) or 1) * UNIT[m[2]])
    if 'last week' in s:
        return 7
    if re.search(r"this week|on (mon|tues|wednes|thurs|fri|satur|sun)day|(this|last|over the) weekend|the other day|recently|lately", s):
        return 3
    if 'last month' in s:
        return 30
    if 'this month' in s:
        return 14
    if re.search(r"last year|this year", s):
        return 120
    return 7


def sents(t):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", str(t or '')) if s and s.strip()]


def clip(s):
    w = re.split(r"\s+", str(s))
    return ' '.join(w[:12]) + '…' if len(w) > 12 else str(s)


def quick_read(t):
    """The page's keyword reading of one speaker's words (low confidence)."""
    ss = sents(t)

    def hit(rx):
        return [s for s in ss if rx.search(s)]
    emo = []
    for i, rx in KW_EMO:
        h = hit(rx)
        if not h:
            continue
        hard = any(HARD.search(s) for s in h)
        emo.append(dict(id=i, sud=clamp(3 + 2 * len(h) + (1 if hard else 0), 2, 9), quote=clip(h[0])))
    emo = sorted(emo, key=lambda e: -e['sud'])[:6]
    ev = []
    for i, f in KW_EV:
        h = [s for s in ss if f(s)]
        if h:
            ev.append(dict(id=i, daysAgo=days_in(h[0]), quote=clip(h[0])))
        if len(ev) >= 4:
            break
    pos = len([e for e in emo if EMO_BY[e['id']]['l'] >= 200])
    neg = len(emo) - pos
    ch = {}
    for c in CHN_IDS:
        if c == 'e':
            ch['e'] = clamp(js_round(6 + 1.2 * (pos - neg)), 1, 10)
            continue
        p, n = CHW[c]
        ch[c] = clamp(js_round(6 + 1.5 * (len(hit(p)) - len(hit(n)))), 1, 10)
    fx, op = hit(FIXED), hit(OPEN)
    ex = {}
    for c in EXP_IDS:
        if c == 't':
            ex['t'] = clamp(js_round(1.2 * (pos - neg) + len(op) - len(fx)), -5, 5)
            continue
        p, n = EXW[c]
        ex[c] = clamp(js_round(1.5 * (len(hit(p)) - len(hit(n))) - (1 if c == 'w' and fx else 0)), -5, 5)
    time = 'fixed' if len(fx) > len(op) else 'open' if op else 'none'
    tq = clip(fx[0]) if time == 'fixed' else clip(op[0]) if time == 'open' else ''
    summary = (('Mentions ' + ', '.join(EMO_BY[e['id']]['n'].lower() for e in emo[:3])) if emo else 'No clear feelings named') + \
        (('; ' + ', '.join(EV_BY[e['id']]['n'].lower() for e in ev)) if ev else '') + \
        (f"; speaks of the future as {time}" if time != 'none' else '') + '.'
    return dict(ch=ch, ex=ex, emo=emo, ev=ev, time=time, timeQuote=tq, level=None, summary=summary, confidence='low')


def map_text(t):
    """The page's keyword tags for one remark in the meeting log."""
    emo = [i for i, rx in KW_EMO if rx.search(t)][:3]
    ev = [i for i, f in KW_EV if f(t)][:2]
    f, o = bool(FIXED.search(t)), bool(OPEN.search(t))
    k = 5 + (1 if '!' in t else 0) + (1 if INTENS.search(t) else 0) + (1 if len(emo) > 1 else 0)
    time = 'fixed' if f and not o else 'open' if o else 'none'
    return dict(emo=emo, ev=ev, time=time, k=clamp(k, 1, 9))


NOTNAME = re.compile(r"^(so|well|and|but|then|now|note|notes|update|today|yesterday|tomorrow|honestly|basically|also|ok|okay|yes|no|re|subject|date|time|agenda|action items?|summary|q|a|monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|march|april|may|june|july|august|september|october|november|december|ps|edit)$", re.I)


def nk(s):
    s = re.sub(r"[^a-zÀ-ɏ0-9 ]", '', str(s or '').lower())
    return re.sub(r"\s+", ' ', s).strip()


def initials(n):
    return ''.join(w[0] for w in str(n or '').strip().split() if w)[:2].upper() or '?'


def parse_transcript(raw, known=()):
    """Split a pasted, VTT or SRT transcript by speaker (the page's parseTranscript)."""
    known = {nk(n) for n in known if nk(n)}
    order, by = [], {}
    sp = ''

    def add(name, t):
        t = re.sub(r"\s+", ' ', re.sub(r"<[^>]+>", '', str(t))).strip()
        if not t:
            return
        name = re.sub(r"\s+", ' ', str(name or '')).strip()[:40]
        if name not in by:
            by[name] = []
            order.append(name)
        by[name].append(t)
    for ln in str(raw or '').replace('\r', '').split('\n'):
        ln = ln.strip()
        if not ln or re.match(r"WEBVTT", ln, re.I) or re.match(r"NOTE\b", ln) or re.fullmatch(r"\d+", ln) or '-->' in ln:
            continue
        m = re.match(r"<v(?:\.[\w.-]+)?\s+([^>]+)>(.*)$", ln, re.I | re.A)
        if m:
            sp = m[1]
            add(sp, m[2])
            continue
        ln = re.sub(r"^[\[(]?\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d+)?[\])]?\s*[-–—]?\s*", '', ln, count=1, flags=re.A)
        m = re.match(r"([^:]{1,40}):\s*(.*)$", ln)
        if m and nk(m[1]) and nk(m[1]) in known:
            sp = m[1].strip()
            add(sp, m[2])
            continue
        m = re.match(r"([A-Z][\w.'’-]*(?:\s+[A-Z][\w.'’-]*){0,2})\s*(?:[\[(]\d{1,2}:\d{2}(?::\d{2})?[\])])?\s*:\s*(.*)$", ln, re.A)
        if m and not NOTNAME.match(m[1]) and len(m[1]) <= 30:
            sp = m[1]
            add(sp, m[2])
            continue
        m = re.match(r"([A-Z][\w.'’-]*(?:\s+[A-Z][\w.'’-]*){0,2})\s+\d{1,2}:\d{2}(?::\d{2})?$", ln, re.A)
        if m and not NOTNAME.match(m[1]):
            sp = m[1]
            continue
        add(sp, ln)
    segs = [dict(speaker=n, text=' '.join(by[n])) for n in order]
    if any(s['speaker'] for s in segs):
        segs = [s for s in segs if s['speaker']]
    else:
        segs = [dict(speaker='', text=' '.join(s['text'] for s in segs))] if segs else []
    return segs[:12]


def match_person(name, people):
    """Which person a speaker is: exact name, a unique first name, or initials. '+' means new."""
    n = nk(name)
    if not n:
        return '+'
    for p in people:
        if nk(p['name']) == n:
            return p['id']
    f = n.split(' ')[0]
    fs = [p for p in people if nk(p['name']).split(' ')[0] == f]
    if len(fs) == 1:
        return fs[0]['id']
    ii = nk(initials(name))
    ins = [p for p in people if nk(p['name']) == ii]
    if ' ' in n and len(ins) == 1:
        return ins[0]['id']
    return '+'


# ---------------------------------------------------------------- folding (apply)
def fold(obj, now, warn):
    cfg, people, log, sense, readings = load_team(obj, now, warn)
    raw = obj.get('people') or []
    src = raw if isinstance(raw, dict) else {str((p or {}).get('id') or f"p{i + 1}"): p for i, p in enumerate(raw)}
    rd = {x['pid']: x for x in readings}
    outp = []
    for p in people:
        o = dict(src.get(p['id']) or {})
        q = dict(id=p['id'], name=p['name'], ch=p['ch'], ex=p['ex'], emo=p['emo'],
                 ev=[dict(id=e['id'], at=iso_of(e['at'])) for e in p['ev']])
        if p['id'] in rd:
            r = rd[p['id']]
            q['lastReading'] = dict(date=date_of(r['when']), summary=r['r']['summary'],
                                    confidence=r['r']['confidence'], level=r['r']['level'])
        elif o.get('lastReading'):
            q['lastReading'] = o['lastReading']
        if sense.get(p['id']):
            q['sense'] = {k: dict(value=r['v'], at=iso_of(r['t'])) for k, r in sense[p['id']].items()}
        outp.append(tidy(q))
    circle = dict((obj.get('circle') or obj.get('cfg') or {}))
    circle.pop('monthsAhead', None)
    circle.pop('practices', None)
    circle.update(date=cfg['date'], world=cfg['world'], intent=cfg['intent'], prac=cfg['prac'], seed=cfg['seed'],
                  name=cfg['name'], event=cfg['event'])
    rem = [dict(id=m['id'] or f"m{i + 1}", who=m['who'], at=iso_of(m['at']), text=m['text'], emo=m['tags']['emo'],
                ev=m['tags']['ev'], time=m['tags']['time'], k=m['k'], **({'ci': True} if m['ci'] else {}),
                **({'why': m['why']} if m['why'] else {}))
           for i, m in enumerate(sorted(log, key=lambda m: m['at']))]
    return tidy(dict(circle=circle, people=outp, remarks=rem))


def tidy(o):
    """Whole floats back to ints, for hand-editable files."""
    if isinstance(o, float) and o.is_integer():
        return int(o)
    if isinstance(o, dict):
        return {k: tidy(v) for k, v in o.items()}
    if isinstance(o, list):
        return [tidy(v) for v in o]
    return o


# ---------------------------------------------------------------- command line
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = 'merge'
    if argv and argv[0] in ('merge', 'read', 'tag', 'apply'):
        cmd = argv.pop(0)
    ap = argparse.ArgumentParser(prog='field.py', description=__doc__.split('\n\n')[0])
    ap.add_argument('input', help='team JSON (merge, apply), transcript file or - for stdin (read), text (tag)')
    ap.add_argument('--now', help='ISO date/datetime or epoch ms; default: the team file\'s "now", else the clock')
    ap.add_argument('--runs', type=int, help='Monte Carlo runs (page: 160 for the main run, 120 per worldview)')
    ap.add_argument('--fan', action='store_true', help='include the quantile fan of levels, step by step')
    ap.add_argument('--compact', action='store_true', help='leave out the per-pair matrix cells')
    ap.add_argument('--svg', metavar='PATH', help='also draw the field and its timelines as an SVG picture at PATH')
    ap.add_argument('--team', help='read: team JSON whose names match speakers')
    ap.add_argument('--date', help='read: conversation date, YYYY-MM-DD (default today)')
    ap.add_argument('-o', '--out', help='apply: write the folded team file here (default: print it)')
    a = ap.parse_args(argv)
    warnings = []
    warn = warnings.append

    def dump(o):
        sys.stdout.reconfigure(encoding='utf-8')
        print(json.dumps(o, indent=2, ensure_ascii=False))

    if cmd == 'tag':
        dump(map_text(a.input))
        return 0
    if cmd == 'read':
        raw = sys.stdin.read() if a.input == '-' else open(a.input, encoding='utf-8-sig').read()
        people = []
        if a.team:
            team = json.load(open(a.team, encoding='utf-8-sig'))
            pr = team.get('people') or []
            items = pr.items() if isinstance(pr, dict) else [(str(p.get('id') or f"p{i + 1}"), p) for i, p in enumerate(pr)]
            people = [dict(id=pid, name=str((p or {}).get('name') or '')) for pid, p in items]
        segs = parse_transcript(raw, [p['name'] for p in people])
        res = []
        for s in segs:
            if len(s['text'].split()) < 3:
                continue
            r = quick_read(s['text'])
            if a.date:
                r['date'] = a.date
            res.append(dict(speaker=s['speaker'], target=match_person(s['speaker'], people), words=len(s['text'].split()),
                            source='keyword', reading=r))
        dump(dict(readings=res, note='Keyword readings are rough (confidence low). Prefer reading the words yourself '
                                     'with the reading schema; use these as a fallback or a cross-check.'))
        return 0
    obj = json.load(open(a.input, encoding='utf-8-sig'))
    now = parse_now(a.now if a.now is not None else obj.get('now'))
    if cmd == 'apply':
        folded = fold(obj, now, warn)
        if warnings:
            folded['warnings'] = warnings
        if a.out:
            with open(a.out, 'w', encoding='utf-8') as fh:
                json.dump(folded, fh, indent=2, ensure_ascii=False)
            print(f"wrote {a.out}" + (f" ({len(warnings)} warnings)" if warnings else ''))
        else:
            dump(folded)
        return 0
    cfg, people, log, sense, readings = load_team(obj, now, warn)
    out, cs, ctx = report(cfg, people, log, sense, readings, now, a.runs, a.fan)
    if a.svg:
        if ctx is None:
            warn('no picture drawn: no one is in the field yet')
        else:
            with open(a.svg, 'w', encoding='utf-8') as fh:
                fh.write(svg_picture(out, ctx, cfg, people, cs, now, log))
            out['picture'] = a.svg
    out['warnings'] = warnings
    if a.compact and 'matrix' in out:
        out['matrix'].pop('cells', None)
    dump(tidy(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
