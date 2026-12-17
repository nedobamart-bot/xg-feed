import csv
import io
import json
from collections import defaultdict
from datetime import datetime, timezone
import urllib.request

SEASON = "2627"

# 1. Fő európai ligák (/mmz4281/2627/{code}.csv) - tartalmaznak lövést, SOT-ot, szögletet, félidőt
MAIN_LEAGUES = {
    "E0": "Premier League",
    "E1": "Championship",
    "E2": "League One",
    "E3": "League Two",
    "EC": "National League",
    "SP1": "La Liga",
    "SP2": "La Liga 2",
    "D1": "Bundesliga",
    "D2": "2. Bundesliga",
    "I1": "Serie A",
    "I2": "Serie B",
    "F1": "Ligue 1",
    "F2": "Ligue 2",
    "N1": "Eredivisie",
    "B1": "Pro League",
    "P1": "Primeira Liga",
    "T1": "Super Lig",
    "G1": "Greek Super League",
    "SC0": "Scottish Premiership",
    "SC1": "Scottish Championship",
    "SC2": "Scottish League One",
    "SC3": "Scottish League Two",
}

# 2. Extra ligák (/new/{code}.csv) - vegyes oszlopnevek (Home/Away, HG/AG), lövés/SOT sokszor nincs
EXTRA_LEAGUES = {
    "AUT": "Austrian Bundesliga",
    "SWZ": "Swiss Super League",
    "DNK": "Danish Superliga",
    "NOR": "Norwegian Eliteserien",
    "SWE": "Swedish Allsvenskan",
    "FIN": "Finnish Veikkausliiga",
    "POL": "Polish Ekstraklasa",
    "ROU": "Romanian Liga 1",
    "RUS": "Russian Premier League",
    "IRL": "Irish Premier Division",
    "BRA": "Brazilian Serie A",
    "ARG": "Argentine Primera",
    "MEX": "Mexican Liga MX",
    "USA": "USA MLS",
    "JPN": "Japanese J1 League",
    "CHN": "Chinese Super League",
}


def fetch_csv(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        text = resp.read().decode("utf-8-sig", errors="replace")
    return list(csv.DictReader(io.StringIO(text)))


def to_int(val, default=None):
    if val is None or str(val).strip() == "":
        return default
    try:
        return int(float(str(val).strip()))
    except ValueError:
        return default


def main():
    stats = defaultdict(
        lambda: {
            "matches": 0,
            "sot_matches": 0,
            "ck_matches": 0,
            "ht_matches": 0,
            "gf": 0,
            "ga": 0,
            "ht_gf": 0,
            "ht_ga": 0,
            "sh_f": 0,
            "sh_a": 0,
            "sot_f": 0,
            "sot_a": 0,
            "ck_f": 0,
            "ck_a": 0,
            "league": "",
            "tier": "main",
        }
    )

    loaded_leagues = 0

    def process_rows(rows, league_name, tier, is_extra=False):
        count = 0
        for r in rows:
            if is_extra:
                ht = (r.get("Home") or r.get("HomeTeam") or "").strip()
                at = (r.get("Away") or r.get("AwayTeam") or "").strip()
                fthg = to_int(r.get("HG") if r.get("HG") is not None else r.get("FTHG"))
                ftag = to_int(r.get("AG") if r.get("AG") is not None else r.get("FTAG"))
            else:
                ht = (r.get("HomeTeam") or "").strip()
                at = (r.get("AwayTeam") or "").strip()
                fthg = to_int(r.get("FTHG"))
                ftag = to_int(r.get("FTAG"))

            if not ht or not at or fthg is None or ftag is None:
                continue

            hthg = to_int(r.get("HTHG"))
            htag = to_int(r.get("HTAG"))
            hs = to_int(r.get("HS"))
            as_ = to_int(r.get("AS"))
            hst = to_int(r.get("HST"))
            ast = to_int(r.get("AST"))
            hc = to_int(r.get("HC"))
            ac = to_int(r.get("AC"))

            for team, gf, ga, hgf, hga, shf, sha, sotf, sota, ckf, cka in [
                (ht, fthg, ftag, hthg, htag, hs, as_, hst, ast, hc, ac),
                (at, ftag, fthg, htag, hthg, as_, hs, ast, hst, ac, hc),
            ]:
                s = stats[team]
                s["matches"] += 1
                s["gf"] += gf
                s["ga"] += ga
                s["league"] = league_name
                s["tier"] = tier

                if hgf is not None and hga is not None:
                    s["ht_matches"] += 1
                    s["ht_gf"] += hgf
                    s["ht_ga"] += hga

                if sotf is not None and sota is not None:
                    s["sot_matches"] += 1
                    s["sot_f"] += sotf
                    s["sot_a"] += sota
                    s["sh_f"] += shf if shf is not None else sotf
                    s["sh_a"] += sha if sha is not None else sota

                if ckf is not None and cka is not None:
                    s["ck_matches"] += 1
                    s["ck_f"] += ckf
                    s["ck_a"] += cka
            count += 1
        return count

    # 1. Fő ligák betöltése
    for code, league_name in MAIN_LEAGUES.items():
        url = f"https://www.football-data.co.uk/mmz4281/{SEASON}/{code}.csv"
        try:
            rows = fetch_csv(url)
            c = process_rows(rows, league_name, tier="main", is_extra=False)
            if c > 0:
                loaded_leagues += 1
            print(f"[OK][MAIN] {league_name} ({code}): {c} meccs")
        except Exception as e:
            print(f"[HIBA][MAIN] {league_name} ({code}): {e}")

    # 2. Extra ligák betöltése
    for code, league_name in EXTRA_LEAGUES.items():
        url = f"https://www.football-data.co.uk/new/{code}.csv"
        try:
            rows = fetch_csv(url)
            # Naptári éves ligáknál csak az utolsó ~400 meccset dolgozzuk fel (friss szezon)
            c = process_rows(rows[-400:], league_name, tier="extra", is_extra=True)
            if c > 0:
                loaded_leagues += 1
            print(f"[OK][EXTRA] {league_name} ({code}): {c} meccs")
        except Exception as e:
            print(f"[HIBA][EXTRA] {league_name} ({code}): {e}")

    teams_out = {}
    for team, s in stats.items():
        n = s["matches"]
        if n == 0:
            continue

        avg_gf = round(s["gf"] / n, 2)
        avg_ga = round(s["ga"] / n, 2)

        if s["sot_matches"] > 0:
            sn = s["sot_matches"]
            avg_sot_f = s["sot_f"] / sn
            avg_sot_a = s["sot_a"] / sn
            avg_sh_f = s["sh_f"] / sn
            avg_sh_a = s["sh_a"] / sn
            proxy_xg = round(avg_sot_f * 0.25 + max(0.0, avg_sh_f - avg_sot_f) * 0.05, 2)
            proxy_xga = round(avg_sot_a * 0.25 + max(0.0, avg_sh_a - avg_sot_a) * 0.05, 2)
            avg_sot_out = round(avg_sot_f, 2)
            xg_method = "sot_shots_proxy"
        else:
            proxy_xg = avg_gf
            proxy_xga = avg_ga
            avg_sot_out = None
            xg_method = "goals_fallback"

        entry = {
            "matches": n,
            "avg_xG": proxy_xg,
            "avg_xGA": proxy_xga,
            "avg_GF": avg_gf,
            "avg_GA": avg_ga,
            "avg_SOT": avg_sot_out,
            "xg_method": xg_method,
            "league": s["league"],
            "tier": s["tier"],
        }

        if s["ck_matches"] > 0:
            entry["avg_CK"] = round(s["ck_f"] / s["ck_matches"], 2)
            entry["avg_CKA"] = round(s["ck_a"] / s["ck_matches"], 2)

        if s["ht_matches"] > 0:
            entry["avg_HTGF"] = round(s["ht_gf"] / s["ht_matches"], 2)
            entry["avg_HTGA"] = round(s["ht_ga"] / s["ht_matches"], 2)

        teams_out[team] = entry

    if not teams_out:
        raise RuntimeError("0 csapat jött vissza!")

    output = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "source": "football-data.co.uk_proxy",
        "season": SEASON,
        "league_count": loaded_leagues,
        "team_count": len(teams_out),
        "teams": teams_out,
    }

    with open("prematch_xg.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Kész! {loaded_leagues} liga, {len(teams_out)} csapat mentve -> prematch_xg.json")


if __name__ == "__main__":
    main()
