"""
Core math: vig removal on the sharp book, and +EV detection against soft books.
"""

SOFT_BOOKS = ["draftkings", "fanduel", "betmgm", "williamhill_us", "bovada"]
SHARP_BOOK = "pinnacle"

BOOK_DISPLAY_NAMES = {
    "draftkings": "DraftKings",
    "fanduel": "FanDuel",
    "betmgm": "BetMGM",
    "williamhill_us": "Caesars",
    "bovada": "Bovada",
    "pinnacle": "Pinnacle",
}


def _get_bookmaker(game, key):
    """Return the bookmaker dict for `key`, or None if not offered on this game."""
    for bm in game.get("bookmakers", []):
        if bm.get("key") == key:
            return bm
    return None


def _get_h2h_outcomes(bookmaker):
    """Return the h2h market's outcomes list, or None if missing."""
    if not bookmaker:
        return None
    for market in bookmaker.get("markets", []):
        if market.get("key") == "h2h":
            outcomes = market.get("outcomes")
            if outcomes and len(outcomes) >= 2:
                return outcomes
    return None


def calculate_true_probabilities(game):
    """
    Uses Pinnacle's two-way moneyline to back out vig-free ("true") probabilities.

    Returns: dict {team_name: true_probability} or None if Pinnacle has no
    usable h2h line for this game.
    """
    pinnacle = _get_bookmaker(game, SHARP_BOOK)
    outcomes = _get_h2h_outcomes(pinnacle)
    if not outcomes:
        return None

    implied = {}
    for outcome in outcomes:
        name = outcome.get("name")
        price = outcome.get("price")
        if not name or not price or price <= 1.0:
            return None  # malformed odds, bail on this game
        implied[name] = 1.0 / price

    overround = sum(implied.values())  # the "vig", e.g. 1.05 = 5% margin
    if overround <= 0:
        return None

    true_probs = {name: prob / overround for name, prob in implied.items()}
    return true_probs


def calculate_ev(true_prob, decimal_odds):
    """Standard EV formula: (True Probability * Decimal Odds) - 1."""
    return (true_prob * decimal_odds) - 1.0


def find_best_ev_per_team(game, true_probs):
    """
    For each team in true_probs, scans all soft books and keeps only the
    single best (highest EV) price offered.

    Returns a list of value-bet dicts (may be empty).
    """
    results = []
    game_label = f"{game.get('away_team', '?')} @ {game.get('home_team', '?')}"
    commence_time = game.get("commence_time", "TBD")

    for team_name, true_prob in true_probs.items():
        best_for_team = None  # {"ev": float, "book": str, "odds": float}

        for book_key in SOFT_BOOKS:
            bookmaker = _get_bookmaker(game, book_key)
            outcomes = _get_h2h_outcomes(bookmaker)
            if not outcomes:
                continue  # this book doesn't have a line for this game

            price = None
            for outcome in outcomes:
                if outcome.get("name") == team_name:
                    price = outcome.get("price")
                    break

            if not price or price <= 1.0:
                continue  # this book doesn't have this specific side priced

            ev = calculate_ev(true_prob, price)

            if best_for_team is None or ev > best_for_team["ev"]:
                best_for_team = {"ev": ev, "book": book_key, "odds": price}

        if best_for_team and best_for_team["ev"] > 0:
            results.append({
                "game": game_label,
                "commence_time": commence_time,
                "team": team_name,
                "ev_pct": best_for_team["ev"] * 100.0,
                "book": BOOK_DISPLAY_NAMES.get(best_for_team["book"], best_for_team["book"]),
                "odds": best_for_team["odds"],
            })

    return results


def find_all_value_bets(games):
    """
    Runs the full pipeline over every game and returns a sorted, filtered
    list of +EV bets (highest EV first).
    """
    all_bets = []

    for game in games:
        true_probs = calculate_true_probabilities(game)
        if not true_probs:
            # Pinnacle has no usable line for this game — skip it
            continue

        bets = find_best_ev_per_team(game, true_probs)
        all_bets.extend(bets)

    all_bets.sort(key=lambda b: b["ev_pct"], reverse=True)
    return all_bets


def get_top_n(bets, n=2):
    return bets[:n]
