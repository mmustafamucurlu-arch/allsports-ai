#!/usr/bin/env python3
"""ALLSPORTS AI - Asama 1: gunluk mac verisi cekici.

ESPN'in anahtar gerektirmeyen acik veri uclarindan maclari ceker ve
tek bir matches.json dosyasi uretir. Sadece standart Python kutuphanesi kullanir.

Kullanim: python scripts/fetch_matches.py site/data/matches.json
"""
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

TR = ZoneInfo("Europe/Istanbul")
BASE = "https://site.api.espn.com/apis/site/v2/sports"

# (spor anahtari, ESPN spor, ESPN lig, gorunen ad)
LEAGUES = [
    ("futbol", "soccer", "tur.1", "Trendyol Süper Lig"),
    ("futbol", "soccer", "eng.1", "İngiltere Premier Lig"),
    ("futbol", "soccer", "eng.2", "İngiltere Championship"),
    ("futbol", "soccer", "eng.fa", "İngiltere FA Cup"),
    ("futbol", "soccer", "eng.league_cup", "İngiltere Lig Kupası"),
    ("futbol", "soccer", "esp.1", "İspanya La Liga"),
    ("futbol", "soccer", "esp.2", "İspanya La Liga 2"),
    ("futbol", "soccer", "esp.copa_del_rey", "İspanya Kral Kupası"),
    ("futbol", "soccer", "ger.1", "Almanya Bundesliga"),
    ("futbol", "soccer", "ger.2", "Almanya 2. Bundesliga"),
    ("futbol", "soccer", "ger.dfb_pokal", "Almanya DFB Pokal"),
    ("futbol", "soccer", "ita.1", "İtalya Serie A"),
    ("futbol", "soccer", "ita.2", "İtalya Serie B"),
    ("futbol", "soccer", "ita.coppa_italia", "İtalya Kupası"),
    ("futbol", "soccer", "fra.1", "Fransa Ligue 1"),
    ("futbol", "soccer", "fra.2", "Fransa Ligue 2"),
    ("futbol", "soccer", "ned.1", "Hollanda Eredivisie"),
    ("futbol", "soccer", "por.1", "Portekiz Primeira Liga"),
    ("futbol", "soccer", "bel.1", "Belçika Pro League"),
    ("futbol", "soccer", "sco.1", "İskoçya Premiership"),
    ("futbol", "soccer", "gre.1", "Yunanistan Süper Lig"),
    ("futbol", "soccer", "uefa.champions", "UEFA Şampiyonlar Ligi"),
    ("futbol", "soccer", "uefa.europa", "UEFA Avrupa Ligi"),
    ("futbol", "soccer", "uefa.europa.conf", "UEFA Konferans Ligi"),
    ("futbol", "soccer", "usa.1", "ABD MLS"),
    ("futbol", "soccer", "mex.1", "Meksika Liga MX"),
    ("futbol", "soccer", "bra.1", "Brezilya Serie A"),
    ("futbol", "soccer", "arg.1", "Arjantin Liga Profesional"),
    ("futbol", "soccer", "fifa.friendly", "Hazırlık Maçları (Milli)"),
    ("basketbol", "basketball", "nba", "NBA"),
    ("basketbol", "basketball", "wnba", "WNBA"),
    ("basketbol", "basketball", "mens-college-basketball", "ABD Üniversite Basketbol"),
    ("buz-hokeyi", "hockey", "nhl", "NHL"),
    ("beyzbol", "baseball", "mlb", "MLB"),
    ("amerikan-futbolu", "football", "nfl", "NFL"),
    ("amerikan-futbolu", "football", "college-football", "ABD Üniversite Futbol"),
    ("tenis", "tennis", "atp", "ATP"),
    ("tenis", "tennis", "wta", "WTA"),
    ("mma", "mma", "ufc", "UFC"),
    ("voleybol", "volleyball", "womens-college-volleyball", "ABD Üniversite Voleybol (K)"),
    ("voleybol", "volleyball", "mens-college-volleyball", "ABD Üniversite Voleybol (E)"),
]


def http_json(url, tries=3):
    """JSON getirir. Lig yoksa (400/404) None doner, gecici hatada tekrar dener."""
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 allsports-ai", "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
            last = e
        except Exception as e:  # ag hatasi, zaman asimi, bozuk JSON
            last = e
        time.sleep(1.5 * (i + 1))
    raise last


def score_of(v):
    if isinstance(v, dict):
        v = v.get("displayValue", v.get("value"))
    if v in ("", None):
        return None
    try:
        f = float(v)
        return int(f) if f == int(f) else f
    except (TypeError, ValueError):
        return str(v)


def side(c):
    t = c.get("team") or {}
    a = c.get("athlete") or {}
    name = t.get("displayName") or a.get("displayName") or a.get("fullName") or t.get("name") or "?"
    logo = t.get("logo")
    if not logo and t.get("logos"):
        logo = t["logos"][0].get("href")
    if not logo:
        flag = a.get("flag")
        head = a.get("headshot")
        logo = (flag or {}).get("href") or (head.get("href") if isinstance(head, dict) else head)
    record = None
    for r in c.get("records") or []:
        if r.get("type") == "total" or r.get("name") == "overall":
            record = r.get("summary")
    lines = [score_of(x.get("value")) for x in (c.get("linescores") or []) if isinstance(x, dict)]
    return {
        "name": name,
        "abbr": t.get("abbreviation") or a.get("shortName"),
        "logo": logo,
        "score": score_of(c.get("score")),
        "winner": bool(c.get("winner")),
        "record": record,
        "lines": lines,
    }


def status_info(st):
    st = st or {}
    t = st.get("type") or {}
    name = t.get("name", "")
    state = t.get("state")
    if "POSTPONED" in name or "SUSPENDED" in name:
        key = "postponed"
    elif "CANCEL" in name:
        key = "canceled"
    elif state == "in":
        key = "live"
    elif state == "post":
        key = "finished"
    else:
        key = "upcoming"
    return {
        "status": key,
        "statusText": t.get("shortDetail") or t.get("detail") or t.get("description") or "",
        "clock": st.get("displayClock"),
        "period": st.get("period"),
    }


def comps_of(ev):
    """Takim sporlarinda tek karsilasma, tenis/MMA'de turnuva icindeki tum karsilasmalar."""
    if ev.get("competitions"):
        return ev["competitions"]
    out = []
    for g in ev.get("groupings") or []:
        out.extend(g.get("competitions") or [])
    return out


def parse_league(data, sport, espn_sport, league_id, label):
    matches = []
    lg_name = label
    for ev in data.get("events") or []:
        comps = comps_of(ev)
        multi = len(comps) > 1 or espn_sport in ("tennis", "mma")
        for comp in comps:
            cs = comp.get("competitors") or []
            if len(cs) != 2:
                continue
            if all(c.get("homeAway") in ("home", "away") for c in cs):
                cs = sorted(cs, key=lambda c: 0 if c["homeAway"] == "home" else 1)
            home, away = side(cs[0]), side(cs[1])
            st = status_info(comp.get("status") or ev.get("status"))
            start = comp.get("date") or comp.get("startDate") or ev.get("date")
            if not start:
                continue
            venue = (comp.get("venue") or ev.get("venue") or {}).get("fullName")
            matches.append({
                "id": f"{league_id}:{comp.get('id') or ev.get('id')}",
                "sport": sport,
                "league": (ev.get("name") if multi else lg_name) or lg_name,
                "leagueGroup": lg_name,
                "start": start,
                "venue": venue,
                "home": home,
                "away": away,
                **st,
            })
    return matches


def main(out_path):
    now_tr = datetime.now(TR)
    d0 = (now_tr - timedelta(days=2)).strftime("%Y%m%d")
    d1 = (now_tr + timedelta(days=9)).strftime("%Y%m%d")
    all_matches = {}
    meta = []
    failures = 0
    for sport, espn_sport, league_id, label in LEAGUES:
        url = f"{BASE}/{espn_sport}/{league_id}/scoreboard?dates={d0}-{d1}&limit=400"
        try:
            data = http_json(url)
        except Exception as e:
            failures += 1
            meta.append({"league": label, "ok": False, "count": 0, "error": str(e)[:80]})
            print(f"HATA {league_id}: {e}", file=sys.stderr)
            continue
        if data is None:
            meta.append({"league": label, "ok": False, "count": 0, "error": "lig bulunamadi"})
            print(f"YOK  {league_id}", file=sys.stderr)
            continue
        found = parse_league(data, sport, espn_sport, league_id, label)
        for m in found:
            all_matches[m["id"]] = m
        meta.append({"league": label, "ok": True, "count": len(found)})
        print(f"OK   {league_id}: {len(found)} mac")
        time.sleep(0.3)

    matches = sorted(all_matches.values(), key=lambda m: (m["start"], m["league"]))
    ok_leagues = sum(1 for m in meta if m["ok"])
    if not matches or ok_leagues == 0:
        print("Hic mac alinamadi, mevcut veri korunuyor.", file=sys.stderr)
        sys.exit(1)

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "ESPN (acik veri uclari)",
        "range": [d0, d1],
        "matches": matches,
        "leagues": meta,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Toplam {len(matches)} mac, {ok_leagues}/{len(LEAGUES)} lig basarili, {failures} gecici hata.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "matches.json")
