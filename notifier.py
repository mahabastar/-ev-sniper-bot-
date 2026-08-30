"""
Formats and sends the alert to Discord.
"""
import os
import requests

DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL")


class NotifierError(Exception):
    pass


def _format_bet_block(bet, rank):
    return (
        f"**#{rank} — {bet['team']}**  (+{bet['ev_pct']:.2f}% EV)\n"
        f"🏟️ {bet['game']}\n"
        f"📖 Book: **{bet['book']}**  |  Odds: `{bet['odds']}`\n"
        f"🕒 Starts: {bet['commence_time']}\n"
    )


def build_discord_payload(top_bets):
    if not top_bets:
        description = "No +EV opportunities found this cycle. All quiet."
    else:
        description = "\n".join(_format_bet_block(b, i + 1) for i, b in enumerate(top_bets))

    return {
        "embeds": [
            {
                "title": "🎯 +EV Sniper — Top Picks",
                "description": description,
                "color": 3066993 if top_bets else 8421504,  # green / grey
            }
        ]
    }


def send_discord_alert(top_bets):
    if not DISCORD_WEBHOOK_URL:
        raise NotifierError("DISCORD_WEBHOOK_URL environment variable is not set.")

    payload = build_discord_payload(top_bets)

    try:
        resp = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=10)
    except requests.exceptions.RequestException as e:
        raise NotifierError(f"Network error posting to Discord: {e}")

    if resp.status_code not in (200, 204):
        raise NotifierError(f"Discord webhook failed ({resp.status_code}): {resp.text[:300]}")

    return True
