#!/usr/bin/env python3
"""Party Kalender Schweiz ICS -> events.json (GitHub Pages).
Laeuft taeglich per GitHub Actions: holt den oeffentlichen ICS-Feed
serverseitig (kein CORS-Problem), parst ihn mit derselben Logik wie
parse-ics.py, erhaelt bereits bekannte Titelbilder aus der bisherigen
events.json und holt og:image nur fuer neue/bildlose Events nach
(max. 30 pro Lauf, Best-Effort).
"""
import json, os, re, unicodedata, urllib.request, urllib.parse
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

ICS_URL = ('https://calendar.google.com/calendar/ical/'
           '0c8f7fc11eb3c1bd678766eba21f4e9c66a6e7a3f7b511bafd909c071abad2af'
           '%40group.calendar.google.com/public/basic.ics')
OUT = 'events.json'
ZURICH = ZoneInfo('Europe/Zurich')
UA = {'User-Agent': 'Mozilla/5.0 (Party-Kalender-Filter; +https://www.psy-trance-revolution.ch)'}
MAX_IMAGE_FETCHES_PER_RUN = 30

CANONICAL = ['Psytrance', 'Progressive', 'Techno', 'Trance', 'Hardstyle',
             'Darkpsy/Forest', 'Hi-Tech', 'Psycore', 'Hardcore', 'House/Electronic']

GENERIC_IMAGE_PATTERNS = [
    'goabase-og-image', 'goabase-party--', 'hard-dance-festivals-2027-calendar',
    'thecatrave.com/img/og/', 'placeholder', 'no-image', 'default-image',
    'og-default', 'blank.gif',
]

def norm_token(t):
    t = t.lower().strip()
    t = re.sub(r'\s+', ' ', t)
    return t

def map_token(tok):
    t = norm_token(tok)
    if not t:
        return set()
    out = set()
    if 'psycore' in t:
        out.add('Psycore')
    if 'hi-tech' in t or 'hitech' in t or 'hi tech' in t:
        out.add('Hi-Tech')
    if 'darkpsy' in t or 'dark psy' in t:
        out.add('Darkpsy/Forest')
    if 'forest' in t:
        out.add('Darkpsy/Forest')
    if 'hardstyle' in t or 'harder styles' in t or 'rawstyle' in t:
        out.add('Hardstyle')
    if 'hardcore' in t or 'uptempo' in t:
        out.add('Hardcore')
    if 'psytrance' in t or t in ('psy', 'psychedelic') or 'psychedelic trance' in t \
       or 'goa' in t or 'fullon' in t or 'full on' in t or 'nightpsy' in t \
       or 'night psy' in t or 'psytech' in t or 'psy dub' in t or 'psydub' in t:
        out.add('Psytrance')
    if 'progressive' in t or re.search(r'\bprog\b', t) or 'proggy' in t:
        out.add('Progressive')
    if 'techno' in t or 'schranz' in t or 'industrial' in t:
        out.add('Techno')
    if 'trance' in t and 'psytrance' not in t and 'progressive' not in t \
       and 'goa' not in t and 'psychedelic' not in t:
        out.add('Trance')
    if 'house' in t or 'electronic' in t or 'elektronik' in t or 'electro' in t \
       or t == 'edm' or 'tech house' in t:
        out.add('House/Electronic')
    return out

def extract_genres(stil_text, prefix):
    genres = set()
    for src in (stil_text or '', prefix or ''):
        s = re.sub(r'\([^)]*\)', ' ', src)
        for tok in re.split(r'[/,&]', s):
            genres |= map_token(tok)
    return [g for g in CANONICAL if g in genres]

COUNTRIES = set('''deutschland österreich frankreich italien spanien portugal
niederlande belgien luxemburg tschechien slowakei ungarn polen dänemark schweden
norwegen finnland irland vereinigtes königreich uk england schottland wales
kroatien slowenien serbien bosnien montenegro albanien griechenland türkei türkiye
malta zypern island estland lettland litauen rumänien bulgarien ukraine russland
usa kanada mexiko brasilien argentinien chile peru kolumbien australien neuseeland
thailand vietnam kambodscha laos malaysia singapur indonesien philippinen japan
südkorea china indien nepal sri lanka israel ägypten marokko tunesien südafrika
ecuador bolivien uruguay paraguay venezuela costa rica panama guatemala kuba
marokko algerien libanon georgien armenien aserbaidschan kasachstan usbekistan
mongolei taiwan hongkong myanmar bangladesch pakistan iran irak jordanien'''.split())

def clean_title(summary):
    s = summary or ''
    for _ in range(4):
        s = re.sub(r'^[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F\s]*', '', s)
        s2 = re.sub(r'^\[[^\]]+\]\s*', '', s)
        if s2 == s:
            break
        s = s2
    return s.strip()

def prefix_of(summary):
    m = re.match(r'^\[([^\]]+)\]', summary or '')
    return m.group(1) if m else ''

def parse_dt(s):
    s = (s or '').strip()
    for fmt in ('%Y%m%dT%H%M%SZ', '%Y%m%d'):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return None

def clean_city_token(tok):
    t = tok.strip()
    t = re.sub(r'^\d{4,5}\s+', '', t)
    t = re.sub(r'\s+\d{4,5}$', '', t)
    t = re.sub(r'\s+[A-Z]{2,3}$', '', t)
    return t.strip()

def parse_location(loc):
    loc = (loc or '').strip()
    if not loc:
        return '', '', 'Schweiz', 'Schweiz'
    parts = [p.strip() for p in loc.split(',') if p.strip()]
    low = loc.lower()
    is_ch = 'schweiz' in low or 'switzerland' in low or 'suisse' in low
    country = ''
    city = ''
    for p in parts:
        m = re.match(r'^(\d{4})\s+(.+)$', p)
        if m:
            city = m.group(2).strip()
            break
    if is_ch:
        country = 'Schweiz'
        region = 'Schweiz'
        if not city and len(parts) >= 2:
            city = clean_city_token(parts[-2])
        elif not city:
            city = clean_city_token(parts[0])
    else:
        country = parts[-1] if parts else ''
        region = 'International'
        if not city:
            if len(parts) >= 2:
                city = clean_city_token(parts[-2])
                if re.fullmatch(r'[A-Z]{2,3}', city or ''):
                    city = clean_city_token(parts[-3]) if len(parts) >= 3 else ''
                if not city and len(parts) >= 3:
                    city = clean_city_token(parts[-3])
            elif len(parts) == 1:
                if parts[0].lower() in COUNTRIES:
                    country = parts[0]
                    city = ''
                else:
                    country = 'Schweiz'
                    region = 'Schweiz'
                    city = parts[0]
    venue = parts[0] if parts else ''
    return venue, city, country, region

def extract_link(desc):
    m = re.search(r'(?:Link|Quelle)\s*:?\s*(https?://\S+)', desc or '')
    if m:
        return m.group(1).rstrip('.,)')
    m = re.search(r'(https?://\S+)', desc or '')
    return m.group(1).rstrip('.,)') if m else None

def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    s = re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')
    return s or 'event'

def fetch_og_image(url):
    """Best-Effort: og:image (Fallback twitter:image) der Event-Seite holen."""
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=10) as r:
            if r.status != 200:
                return None
            html = r.read(300000).decode('utf-8', 'ignore')
        m = re.search(
            r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
            html, re.I)
        if not m:
            m = re.search(
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
                html, re.I)
        if not m:
            m = re.search(
                r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)["\']',
                html, re.I)
        if not m:
            return None
        img = urllib.parse.urljoin(url, m.group(1).strip())
        if not img.startswith('http'):
            return None
        low = img.lower()
        if any(p in low for p in GENERIC_IMAGE_PATTERNS):
            return None
        return img
    except Exception:
        return None

# ---- ICS holen ----
req = urllib.request.Request(ICS_URL, headers=UA)
with urllib.request.urlopen(req, timeout=60) as r:
    raw = r.read().decode('utf-8', 'ignore')

# ---- Cutoff: heute 00:00 Europe/Zurich ----
today_zurich = datetime.now(ZURICH).date()
cutoff_dt = datetime(today_zurich.year, today_zurich.month, today_zurich.day,
                     tzinfo=ZURICH).astimezone(timezone.utc)

lines = []
for ln in raw.splitlines():
    if ln.startswith((' ', '\t')) and lines:
        lines[-1] += ln[1:]
    else:
        lines.append(ln)
events, cur = [], {}
for ln in lines:
    if ln == 'BEGIN:VEVENT':
        cur = {}
    elif ln == 'END:VEVENT':
        events.append(cur)
    elif ':' in ln:
        k, v = ln.split(':', 1)
        cur[k.split(';')[0]] = v.replace('\\,', ',').replace('\\n', '\n')

upcoming = []
for e in events:
    dt = parse_dt(e.get('DTSTART', ''))
    if dt and dt >= cutoff_dt:
        e['_dt'] = dt
        upcoming.append(e)

def richness(e):
    d = e.get('DESCRIPTION', '')
    return (1 if 'http' in d else 0) + (1 if 'Stil:' in d else 0) \
        + (1 if e.get('LOCATION', '').strip() else 0)

best = {}
for e in upcoming:
    key = (slug(clean_title(e.get('SUMMARY', ''))), e['DTSTART'][:8])
    if key not in best or richness(e) > richness(best[key]):
        best[key] = e

out = []
for e in best.values():
    dt_utc = e['_dt']
    dt_local = dt_utc.astimezone(ZURICH)
    all_day = 'T' not in e.get('DTSTART', '')
    desc = e.get('DESCRIPTION', '')
    m = re.search(r'Stil:\s*([^\n]+)', desc)
    stil = m.group(1).strip() if m else ''
    title = clean_title(e.get('SUMMARY', ''))
    venue, city, country, region = parse_location(e.get('LOCATION', ''))
    if not city:
        m = re.search(r'\(([^0-9()]{2,30})\)\s*$', title)
        if m:
            city = m.group(1).strip()
    genres = extract_genres(stil, prefix_of(e.get('SUMMARY', '')))
    key = f"{dt_local.strftime('%Y%m%d')}-{slug(title)}"
    out.append({
        'key': key,
        'uid': e.get('UID', ''),
        'title': title,
        'datetime': dt_local.isoformat(),
        'date': dt_local.strftime('%Y-%m-%d'),
        'time': '' if all_day else dt_local.strftime('%H:%M'),
        'allDay': all_day,
        'venue': venue,
        'city': city,
        'country': country,
        'region': region,
        'genres': genres,
        'style': stil,
        'sourceUrl': extract_link(desc),
        'locationRaw': e.get('LOCATION', ''),
        'imageUrl': None,
    })

out.sort(key=lambda x: (x['datetime'], x['title'].lower()))
seen_keys = {}
for ev in out:
    k = ev['key']
    if k in seen_keys:
        seen_keys[k] += 1
        ev['key'] = f"{k}-{seen_keys[k]}"
    else:
        seen_keys[k] = 1

# ---- Titelbilder aus bisheriger events.json erhalten ----
prev_images = {}
if os.path.exists(OUT):
    try:
        prev = json.load(open(OUT, encoding='utf-8'))
        for pev in prev.get('events', []):
            if pev.get('imageUrl'):
                prev_images[pev.get('key')] = pev['imageUrl']
                if pev.get('uid'):
                    prev_images.setdefault('uid:' + pev['uid'], pev['imageUrl'])
    except Exception as ex:
        print('Hinweis: alte events.json nicht lesbar:', ex)

fetches = 0
for ev in out:
    img = prev_images.get(ev['key']) or prev_images.get('uid:' + ev['uid'])
    if img:
        ev['imageUrl'] = img
    elif ev.get('sourceUrl') and fetches < MAX_IMAGE_FETCHES_PER_RUN:
        fetches += 1
        ev['imageUrl'] = fetch_og_image(ev['sourceUrl'])

today_str = today_zurich.isoformat()
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump({'generated': today_str,
               'source': 'Party Kalender Schweiz (Google Calendar ICS)',
               'cutoff': today_str, 'count': len(out), 'events': out},
              f, ensure_ascii=False, indent=1)

from collections import Counter
gc = Counter()
for ev in out:
    for g in ev['genres']:
        gc[g] += 1
print(f"Events gesamt: {len(out)}")
print(f"Events ohne Genre: {sum(1 for ev in out if not ev['genres'])}")
print(f"Events ohne Quellen-Link: {sum(1 for ev in out if not ev['sourceUrl'])}")
print(f"Events mit Bild: {sum(1 for ev in out if ev.get('imageUrl'))} (neu geholt: {fetches})")
print(f"Events Region Schweiz: {sum(1 for ev in out if ev['region'] == 'Schweiz')}")
print(f"Events Region International: {sum(1 for ev in out if ev['region'] == 'International')}")
print(f"Zeitraum: {out[0]['date']} bis {out[-1]['date']}" if out else "Keine Events")
