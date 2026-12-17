import json
import re
from datetime import datetime, timezone
from curl_cffi import requests

LEAGUES = ["EPL", "La_liga", "Bundesliga", "Serie_A", "Ligue_1"]
SEASON = "2026"


def fetch_league_xg(league: str, season: str) -> dict:
    url = f"https://understat.com/league/{league}/{season}"
    resp = requests.get(url, impersonate="chrome120", timeout=20)
    resp.raise_for_status()
    match = re.search(r"teamsData\s*=\s*JSON\.parse\('([^']+)'\)", resp.text)
    if not match:
        raise ValueError(f"Nem található teamsData a(z) {league} oldalon.")
    raw_json = match.group(1).encode("utf-8").decode("unicode_escape")
    teams_raw = json.loads(raw_json)
    parsed_teams = {}
    for _, team in teams_raw.items():
        name = team["title"]
        history = team.get("history", [])
        n = len(history)
        if n == 0:
            continue
        avg_xg = round(sum(float(m["xG"]) for m in history) / n, 2)
        avg_xga = round(sum(float(m["xGA"]) for m in history) / n, 2)
        parsed_teams[name] = {"matches": n, "avg_xG": avg_xg, "avg_xGA": avg_xga, "league": league}
    return parsed_teams


def main():
    output = {"updated_at": datetime.now(timezone.utc).isoformat(), "source": "understat", "season": SEASON, "teams": {}}
    for league in LEAGUES:
        try:
            teams = fetch_league_xg(league, SEASON)
            output["teams"].update(teams)
            print(f"[OK] {league}: {len(teams)} csapat betöltve.")
        except Exception as e:
            print(f"[HIBA] {league}: {e}")
    with open("prematch_xg.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"Kész! Összesen {len(output['teams'])} csapat mentve -> prematch_xg.json")


if __name__ == "__main__":
    main()
