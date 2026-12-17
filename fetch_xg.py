import csv
import io
import json
from collections import defaultdict
from datetime import datetime, timezone
import urllib.request

# 2026/27-es szezon kódja a football-data.co.uk-n: 2627
SEASON = "2627"

LEAGUES = {
    "E0": "Premier League",
    "SP1": "La Liga",
    "D1": "Bundesliga",
    "I1": "Serie A",
    "F1": "Ligue 1",
    "N1": "Eredivisie",
    "B1": "Pro League",
    "P1": "Primeira Liga",
    "T1": "Super Lig",
}


def fetch_csv(league_code: str, season: str):
    url = f"https://www.football-data.co.uk/mmz4281/{season}/{league_code}.csv"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        text = resp.read().decode("utf-8-sig", errors="replace")
    return list(csv.DictReader(io.StringIO(text)))


def main():
    stats = defaultdict(lambda: {"matches": 0, "gf": 0, "ga": 0, "sot_f": 0, "sot_a": 0, "sh_f": 0, "sh_a": 0, "league": ""})

    for code, league_name in LEAGUES.items():
        try:
            rows = fetch_csv(code, SEASON)
            count = 0
            for r in rows:
                ht = r.get("HomeTeam", "").strip()
                at = r.get("AwayTeam", "").strip()
                if not ht or not at or r.get("FTHG", "") == "":
                    continue
                try:
                    fthg, ftag = int(r["FTHG"]), int(r["FTAG"])
                    hs, as_ = int(r.get("HS", 0) or 0), int(r.get("AS", 0) or 0)
                    hst, ast = int(r.get("HST", 0) or 0), int(r.get("AST", 0) or 0)
                except ValueError:
                    continue

                for team, gf, ga, shf, sha, sotf, sota in [
                    (ht, fthg, ftag, hs, as_, hst, ast),
                    (at, ftag, fthg, as_, hs, ast, hst),
                ]:
                    s = stats[team]
                    s["matches"] += 1
                    s["gf"] += gf
                    s["ga"] += ga
                    s["sh_f"] += shf
                    s["sh_a"] += sha
                    s["sot_f"] += sotf
                    s["sot_a"] += sota
                    s["league"] = league_name
                count += 1
            print(f"[OK] {league_name} ({code}): {count} meccs feldolgozva.")
        except Exception as e:
            print(f"[HIBA] {league_name} ({code}): {e}")

    teams_out = {}
    for team, s in stats.items():
        n = s["matches"]
        if n == 0:
            continue
        # Proxy xG képlet: SOT * 0.25 + (off-target lövés) * 0.05
        avg_sot_f = s["sot_f"] / n
        avg_sot_a = s["sot_a"] / n
        avg_sh_f = s["sh_f"] / n
        avg_sh_a = s["sh_a"] / n

        proxy_xg = round(avg_sot_f * 0.25 + max(0.0, avg_sh_f - avg_sot_f) * 0.05, 2)
        proxy_xga = round(avg_sot_a * 0.25 + max(0.0, avg_sh_a - avg_sot_a) * 0.05, 2)

        teams_out[team] = {
            "matches": n,
            "avg_xG": proxy_xg,
            "avg_xGA": proxy_xga,
            "avg_GF": round(s["gf"] / n, 2),
            "avg_GA": round(s["ga"] / n, 2),
            "avg_SOT": round(avg_sot_f, 2),
            "league": s["league"],
        }

    if not teams_out:
        raise RuntimeError("0 csapat jött vissza a football-data.co.uk forrásból!")

    output = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "source": "football-data.co.uk_proxy",
        "season": SEASON,
        "team_count": len(teams_out),
        "teams": teams_out,
    }

    with open("prematch_xg.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Kész! {len(teams_out)} csapat mentve -> prematch_xg.json")


if __name__ == "__main__":
    main()
