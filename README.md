# Party-Kalender-Genre-Filter – GitHub Pages

Statische Filter-Seite für den Party Kalender Schweiz. Ersatz für den
Muse-Space (muse.ai verweigert das Einbetten per iframe) und für den
blockierten Velo-Nachbau (Wix Harmony kann keinen Code).

## Dateien in diesem Ordner

- `index.html` – die Filter-Seite (eine Datei, kein Build-Schritt).
  Dunkles Design (Anthrazit, pinker Akzent, passend zur Psy-Website).
  10 Genre-Schalter einzeln ein-/ausblendbar, „Alle anzeigen" /
  „Alle ausblenden", Suche (Titel, Ort, Stadt, Stil),
  Regionsfilter (Alle Orte / Schweiz / International), Monatsgruppen,
  Details aufklappbar mit Stil + Link zur Event-Seite, Cover-Bilder
  (Hotlinks) oder Genre-farbige Platzhalter.
  **Location-Suche (seit 29.12.2026):** Eingabefeld „Location suchen"
  mit Autocomplete aus den Daten – Venues (z. B. Kulturzentrum
  Galvanik, Stadtchäller Winterthur) und Städte (z. B. Zürich, Aarau),
  jeweils mit Event-Anzahl. Auswahl filtert auf Events genau dieser
  Venue/Stadt (nächste zuerst), kombinierbar mit Genre-Schaltern,
  Regionsfilter und Textsuche. Aktiver Filter steht im Zähler
  („X von 220 Events · in/an [Location]") und lässt sich per
  „✕ Location-Filter löschen" (oder Text leeren) zurücksetzen.
- `events.json` – 220 Events (30.12.2026–25.09.2027, Stand 29.12.2026,
  187 mit Bild). Wird täglich vom Workflow neu erzeugt.
- `update-events.py` – holt den öffentlichen ICS-Feed serverseitig,
  parst ihn (gleiche Logik wie `../parse-ics.py`), erhält bekannte
  Titelbilder und holt og:image für neue/bildlose Events nach
  (max. 30 pro Lauf).
- `.github/workflows/update-events.yml` – läuft täglich 06:00 UTC
  (07:00 MEZ im Winter), committet nur bei Änderung.

## Deployment (Browser-Schritte)

1. **GitHub-Account** (Yannics Account): E-Mail
   y.baumgaertner9500@gmail.com, Username zuerst
   `psytrancerevolution`, falls vergeben `psy-trance-revolution`,
   dann `psytrancerevolution-ch`. Passwort per Secure Vault generieren
   und für github.com speichern. E-Mail-Verifizierung per Code aus
   dem Gmail-Postfach (geschützte Code-Referenz, kein Klartext).
2. **Repo** (öffentlich): `party-kalender-filter`. Alle Dateien aus
   diesem Ordner ins Repo-Root auf den Branch `main` pushen.
3. **GitHub Pages aktivieren**: Settings → Pages → Source „Deploy
   from a branch", Branch `main`, Ordner `/ (root)`.
4. **Ziel-URL**: `https://<username>.github.io/party-kalender-filter/`
5. **Einbettbarkeit prüfen**: GitHub Pages sendet kein
   X-Frame-Options-Verbot (live an den Headern von
   `octocat.github.io` geprüft am 29.12.2026: kein
   X-Frame-Options, kein CSP-frame-ancestors). Vor dem Wix-Einbau
   trotzdem mit einer Testseite im Browser verifizieren.
6. **Wix**: Auf `https://www.psy-trance-revolution.ch/veranstaltungen`
   das tote muse.ai-iframe (zeigt „Webseite nicht verfügbar",
   net::ERR_BLOCKED_BY_RESPONSE) durch ein iframe mit der
   Pages-URL ersetzen, gleiche Stelle unter dem Google-Kalender,
   ca. 1000 px hoch, volle Breite. Seite veröffentlichen.
   NICHTS sonst auf der Seite ändern.
7. **Live-Verifikation** in einem sauberen Browser: Filter muss im
   iframe mit Inhalt laden (Events + Genre-Buttons), Google-Kalender
   darüber weiter normal.

## Hinweise

- Der Muse-Space „Party Kalender – Genre-Filter" wird NICHT gelöscht
  (bleibt als Backup).
- Cover-Bilder sind Hotlinks auf goabase/eventfrog-CDNs; fällt ein
  Link aus, zeigt die Seite automatisch den Genre-Platzhalter.
- Lokale Tests (29.12.2026): JS-Syntax ok, Python ok, Update-Skript
  im Testlauf ok (220 Events, 187 mit Bild), Seitentest mit jsdom
  ok (220 Events gerendert, Genre-Schalter, Suche, Region, Details).
