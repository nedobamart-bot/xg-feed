import json
import re
import sys
from datetime import datetime, timezone
from curl_cffi import requests

LEAGUES = ["EPL", "La_liga", "Bundesliga", "Serie_A", "Ligue_1"]
# Elsődleges aktuális szezon, fallback előző szezon ligánként.
# Understat szezonjelölés: kezdő év (2026 = 2026/27).
SEASONS = ["2026", "2025"]
PLACEHOLDER_MARKERS = ("We will come back soon", "will come back soon")


def parse_teams_data(html: str, league: str) -> dict:
    for marker in PLACEHOLDER_MARKERS:
        if marker in html:
            raise ValueError(f"Understat placeholder oldal ({marker!r}), teamsData nincs.")
    match = re.search(r"teamsData\s*=\s*JSON\.parse\('([^']+)'\)", html)
    if not match:
        match = re.search(r'teamsData\s*=\s*JSON\.parse\("([^"]+)"\)', html)
    if not match:
        raise ValueError(f"Nem található teamsData a(z) {league} oldalon "
                         f"(html {len(html)} byte).")
    raw = match.group(1).encode("utf-8").decode("unicode_escape")
    try:
        raw = raw.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    teams_raw = json.loads(raw)

    parsed_teams = {}
    for _, team in teams_raw.items():
        name = team["title"]
        history = team.get("history", [])
        n = len(history)
        if n == 0:
            continue
        avg_xg = round(sum(float(m["xG"]) for m in history) / n, 2)
        avg_xga = round(sum(float(m["xGA"]) for m in history) / n, 2)
        parsed_teams[name] = {
            "matches": n,
            "avg_xG": avg_xg,
            "avg_xGA": avg_xga,
            "league": league,
        }
    if not parsed_teams:
        raise ValueError(f"teamsData megvan, de 0 csapat historyval ({league}).")
    return parsed_teams


def fetch_league_xg(league: str, season: str) -> dict:
    url = f"https://understat.com/league/{league}/{season}"
    resp = requests.get(url, impersonate="chrome120", timeout=20)
    resp.raise_for_status()
    return parse_teams_data(resp.text, league)


def main() -> int:
    output = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "source": "understat",
        "season": SEASONS[0],
        "league_seasons": {},
        "errors": [],
        "teams": {},
    }

    for league in LEAGUES:
        last_error = None
        for season in SEASONS:
            try:
                teams = fetch_league_xg(league, season)
            except Exception as e:
                last_error = f"{league}/{season}: {e}"
                print(f"[HIBA] {last_error}")
                continue
            for team in teams.values():
                team["season"] = season
            output["teams"].update(teams)
            output["league_seasons"][league] = season
            print(f"[OK] {league}/{season}: {len(teams)} csapat betöltve.")
            last_error = None
            break
        if last_error:
            output["errors"].append(last_error)

    with open("prematch_xg.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Kész! Összesen {len(output['teams'])} csapat mentve -> prematch_xg.json")
    if not output["teams"]:
        # Üres eredmény nem lehet zöld workflow: hibajelzés kötelező.
        print("[HIBA] 0 csapat minden ligában/szezonban, kilépés hibával.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
