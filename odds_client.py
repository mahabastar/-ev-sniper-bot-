"""
Handles all communication with The Odds API.
"""
import os
import requests

ODDS_API_KEY = os.environ.get("ODDS_API_KEY")
ODDS_API_BASE = "https://api.the-odds-api.com/v4/sports"
SPORT = os.environ.get("ODDS_SPORT", "upcoming")  # e.g. "basketball_nba", or "upcoming" for all

SOFT_BOOKS = ["draftkings", "fanduel", "betmgm", "williamhill_us", "bovada"]
SHARP_BOOK = "pinnacle"

ALL_BOOKMAKERS = ",".join([SHARP_BOOK] + SOFT_BOOKS)


class OddsAPIError(Exception):
    pass


def fetch_odds():
    """
    Pulls h2h (moneyline) odds for the configured sport(s).
    Returns a list of game dicts, or raises OddsAPIError on failure.
    """
    if not ODDS_API_KEY:
        raise OddsAPIError("ODDS_API_KEY environment variable is not set.")

    url = f"{ODDS_API_BASE}/{SPORT}/odds"
    params = {
        "apiKey": ODDS_API_KEY,
        "regions": "us,eu",
        "markets": "h2h",
        "oddsFormat": "decimal",
        "bookmakers": ALL_BOOKMAKERS,
    }

    try:
        resp = requests.get(url, params=params, timeout=15)
    except requests.exceptions.RequestException as e:
        raise OddsAPIError(f"Network error contacting The Odds API: {e}")

    if resp.status_code == 401:
        raise OddsAPIError("Invalid or missing Odds API key (401).")
    if resp.status_code == 429:
        raise OddsAPIError("Odds API rate limit reached (429). Try again later.")
    if resp.status_code != 200:
        raise OddsAPIError(f"Odds API returned status {resp.status_code}: {resp.text[:300]}")

    remaining = resp.headers.get("x-requests-remaining")
    if remaining is not None:
        print(f"[OddsAPI] Requests remaining this cycle: {remaining}")

    try:
        data = resp.json()
    except ValueError:
        raise OddsAPIError("Failed to parse JSON from Odds API response.")

    if not isinstance(data, list):
        raise OddsAPIError(f"Unexpected Odds API response shape: {data}")

    return data
