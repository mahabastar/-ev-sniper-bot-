"""
AWS Lambda entrypoint. Orchestrates fetch -> EV calc -> alert.
Runs on an hourly EventBridge (CloudWatch Events) schedule.
"""
import json

from odds_client import fetch_odds, OddsAPIError
from ev_engine import find_all_value_bets, get_top_n
from notifier import send_discord_alert, NotifierError


def lambda_handler(event, context):
    # 1. Fetch odds
    try:
        games = fetch_odds()
    except OddsAPIError as e:
        print(f"[ERROR] Odds fetch failed: {e}")
        return _response(502, {"error": str(e)})

    if not games:
        print("[INFO] No games returned from Odds API.")
        return _response(200, {"message": "No games available."})

    # 2. Run EV pipeline
    all_value_bets = find_all_value_bets(games)
    print(f"[INFO] Found {len(all_value_bets)} +EV bets across {len(games)} games.")

    top_bets = get_top_n(all_value_bets, n=2)

    # 3. Send alert (fire even if empty, so you know the bot is alive)
    try:
        send_discord_alert(top_bets)
    except NotifierError as e:
        print(f"[ERROR] Discord webhook failed: {e}")
        return _response(502, {"error": str(e)})

    return _response(200, {
        "top_bets": top_bets,
        "total_value_bets_found": len(all_value_bets),
    })


def _response(status_code, body):
    return {
        "statusCode": status_code,
        "body": json.dumps(body, default=str),
    }
