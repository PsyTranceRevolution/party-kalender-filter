#!/usr/bin/env python3
"""Venues aus events.json geocodieren -> venues.json (Nominatim/OSM).

Einmalig bzw. bei Bedarf manuell laufen lassen (NICHT Teil des taeglichen
Workflows – der erzeugt nur events.json neu). Bereits geocodierte Venues
aus einer bestehenden venues.json werden uebernommen, nur neue/fehlende
Keys werden nachgeschlagen.

Ablauf pro Venue (venue|city|country):
  1. "Venue, Stadt, Land" (Nominatim)
  2. Falls kein Treffer: markantes Venue-Stichwort + Stadt
     (z. B. "Kulturzentrum Galvanik" -> "Galvanik")
  3. Falls kein Treffer: "Stadt, Land" (Stadt-Pin)
  4. Falls kein Treffer: level "none" (kein Pin; die Seite versucht es
     clientseitig erneut, wenn der Key in venues.json fehlt)

Nominatim-Nutzungsbedingungen: max. 1 Anfrage/Sekunde, eigener
User-Agent. Das Skript wartet 1,1 s zwischen Anfragen und cacht
Ergebnisse pro Anfrage-String, damit gleiche Orte nicht doppelt
angefragt werden.

Ausgabe venues.json:
  { "generated": "YYYY-MM-DD",
    "source": "Nominatim (OpenStreetMap)",
    "count": <Anzahl Keys>,
    "venues": { "Venue|Stadt|Land": {"lat": .., "lon": ..,
                 "display": "<Anzeigename von Nominatim>",
                 "level": "venue"|"city"|"country"},
               "Venue|Stadt|Land": {"level": "none"}, ... } }
"""
import json, os, re, sys, time, urllib.parse, urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
EVENTS = os.path.join(BASE, 'events.json')
OUT = os.path.join(BASE, 'venues.json')
UA = {'User-Agent': 'PsyTranceRevolution-PartyMap/1.0 (https://www.psy-trance-revolution.ch)'}
NOMINATIM = 'https://nominatim.openstreetmap.org/search'
SLEEP = 1.1

# Venues, die keinen echten Ort bezeichnen -> direkt Stadt-Fallback.
SKIP_VENUE = ('tba', 'secret location', 'hidden', 'secret',
              'wird noch angekündigt', 'wird noch angekuendigt',
              'location tba', 'unbekannt', 'online')

# Führende Allerweltswörter, die beim Stichwort-Versuch entfernt werden.
GENERIC_LEAD = (
    'kulturzentrum', 'kulturfabrik', 'kulturclub', 'kultur', 'club',
    'halle', 'festhalle', 'cafe', 'café', 'bar', 'lounge', 'eventhalle',
    'fabrik', 'garage', 'werk', 'saal', 'festzelt', 'bergstation',
    'berggasthaus', 'gasthaus', 'gasthof', 'restaurant', 'hotel',
    'strand', 'farm', 'village', 'resort', 'park',
)


def strip_parens(s):
    return re.sub(r'\([^)]*\)', ' ', s or '').strip()


def clean_city(city):
    c = strip_parens(city or '')
    c = re.sub(r'^\d{4,5}\s+', '', c)          # führende PLZ
    c = re.sub(r'\s+\d{4,5}$', '', c)          # PLZ am Ende
    c = re.sub(r'\s+', ' ', c).strip(' ,')
    return c


def distinctive_venue(venue):
    """Markantes Stichwort aus dem Venue-Namen, z. B. Galvanik."""
    v = strip_parens(venue or '')
    # Bei "A - B" / "A & B" / "A / B" meist den ersten Teil nehmen.
    v = re.split(r'\s+[-–/&]\s+', v)[0].strip()
    v = re.sub(r'\s+', ' ', v).strip()
    low = v.lower()
    for g in GENERIC_LEAD:
        if low.startswith(g + ' '):
            v = v[len(g):].strip()
            low = v.lower()
            break
    # Reine Zahlen oder zu kurze Reste taugen nichts.
    if not v or len(v) < 2 or v.isdigit():
        return ''
    return v


_cache = {}


def nominatim(q):
    """Ein Nominatim-Lookup (gecacht). Gibt (lat, lon, display) oder None."""
    q = re.sub(r'\s+', ' ', (q or '').strip(' ,'))
    if not q:
        return None
    if q in _cache:
        return _cache[q]
    url = NOMINATIM + '?' + urllib.parse.urlencode(
        {'format': 'jsonv2', 'limit': 1, 'q': q})
    res = None
    for attempt in (1, 2):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.load(r)
            if data:
                res = (float(data[0]['lat']), float(data[0]['lon']),
                       data[0].get('display_name', ''))
            break
        except Exception as ex:
            print(f'    !! Fehler bei "{q}" (Versuch {attempt}): {ex}',
                  flush=True)
            time.sleep(2.0)
    _cache[q] = res
    time.sleep(SLEEP)
    return res


def geocode(venue, city, country):
    """Gibt (lat, lon, display, level) oder (None, None, '', 'none')."""
    v = (venue or '').strip()
    c = clean_city(city)
    co = (country or '').strip()
    v_low = strip_parens(v).lower()

    venue_usable = bool(v) and not any(s in v_low for s in SKIP_VENUE) \
        and v_low != c.lower() and v_low != co.lower()

    # 1. Vollständig: Venue, Stadt, Land
    if venue_usable and c:
        r = nominatim(', '.join(x for x in (v, c, co) if x))
        if r:
            return r[0], r[1], r[2], 'venue'
    # 2. Stichwort: markantes Venue-Wort + Stadt
    if venue_usable and c:
        dv = distinctive_venue(v)
        if dv and dv.lower() != v_low:
            r = nominatim(', '.join(x for x in (dv, c, co) if x))
            if r:
                return r[0], r[1], r[2], 'venue'
    # 3. Stadt (oder Land, wenn die Stadt nur das Land ist)
    if c and c.lower() != co.lower():
        r = nominatim(', '.join(x for x in (c, co) if x))
        if r:
            return r[0], r[1], r[2], 'city'
    if co:
        r = nominatim(co)
        if r:
            return r[0], r[1], r[2], 'country'
    return None, None, '', 'none'


def main():
    with open(EVENTS, encoding='utf-8') as f:
        data = json.load(f)
    combos = sorted({(e.get('venue', ''), e.get('city', ''),
                      e.get('country', '')) for e in data.get('events', [])})
    print(f'{len(combos)} eindeutige Venues aus {len(data.get("events", []))} Events')

    prev = {}
    if os.path.exists(OUT):
        try:
            prev = json.load(open(OUT, encoding='utf-8')).get('venues', {})
            print(f'{len(prev)} Einträge aus bestehender venues.json übernommen')
        except Exception as ex:
            print('Hinweis: alte venues.json nicht lesbar:', ex)

    venues = {}
    todo = []
    for v, c, co in combos:
        key = '|'.join((v, c, co))
        if key in prev and prev[key].get('level') in ('venue', 'city', 'country'):
            venues[key] = prev[key]
        else:
            todo.append((key, v, c, co))
    print(f'{len(todo)} Venues neu zu geocodieren, {len(venues)} bereits vorhanden')

    from datetime import date
    today = date.today().isoformat()
    n_ok = n_city = n_country = n_none = 0
    try:
        for i, (key, v, c, co) in enumerate(todo, 1):
            lat, lon, disp, level = geocode(v, c, co)
            if level == 'venue':
                venues[key] = {'lat': lat, 'lon': lon, 'display': disp,
                               'level': 'venue'}
                n_ok += 1
            elif level in ('city', 'country'):
                venues[key] = {'lat': lat, 'lon': lon, 'display': disp,
                               'level': level}
                if level == 'city':
                    n_city += 1
                else:
                    n_country += 1
            else:
                venues[key] = {'level': 'none'}
                n_none += 1
            print(f'[{i}/{len(todo)}] {key!r} -> {level}'
                  + (f' ({lat:.4f}, {lon:.4f})' if lat else ''), flush=True)
    except KeyboardInterrupt:
        print('\nAbgebrochen – Zwischenergebnis wird gespeichert.', flush=True)

    out = {'generated': today,
           'source': 'Nominatim (OpenStreetMap)',
           'count': len(venues), 'venues': venues}
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    stats = {'venue': n_ok, 'city': n_city, 'country': n_country,
             'none': n_none}
    print(f'Fertig: {len(venues)} Keys in venues.json '
          f'(neu: Venue {n_ok}, Stadt {n_city}, Land {n_country}, ohne Treffer {n_none})')
    print(f'Bereits vorhanden übernommen: {len(venues) - len(todo)}')


if __name__ == '__main__':
    main()
