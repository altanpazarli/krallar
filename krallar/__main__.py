"""Entry point: python -m krallar"""

from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .client import ApiError, Client
from .compute import EXCLUDED_UNTIL_GW, add_rank_changes, adjusted_standings, back_in_play, collect_chips, idle_weeks, purchased_chips
from .render import STATIC_FILES, render

ROOT = Path(__file__).resolve().parent.parent
CACHE_PATH = ROOT / "data" / "history-cache.json"
SITE_PATH = ROOT / "site" / "index.html"
STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_GW = 34


def find_latest_gameweek(client: Client) -> tuple[int, list[dict]]:
    """Walk forward from MH2; for weeks not played yet the API returns the latest
    week's table (with a different gameweekId), which marks the end."""
    latest: tuple[int, list[dict]] | None = None
    for gw in range(EXCLUDED_UNTIL_GW, MAX_GW + 1):
        try:
            data = client.get_standings(gw)
        except ApiError:
            data = None
        rows = (data or {}).get("standings") or []
        if not rows or rows[0].get("gameweekId") != gw:
            if latest:
                break
            continue
        latest = (gw, rows)
    if latest is None:
        raise ApiError("Lig sıralaması bulunamadı.")
    return latest


def load_env() -> None:
    """Load KEY=VALUE pairs from a local .env (never committed) if present."""
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def copy_static(site_dir: Path) -> None:
    """Share image and icons (krallar/static/) next to the page."""
    site_dir.mkdir(parents=True, exist_ok=True)
    for name in STATIC_FILES:
        shutil.copyfile(STATIC_DIR / name, site_dir / name)


def load_cache() -> dict:
    if CACHE_PATH.exists():
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    return {}


def final_gameweeks(fixtures: dict | None) -> set[int]:
    """Gameweeks whose matches are over and whose points and bonuses are all added.

    During a gameweek the history endpoint already reports `live: False` with partial
    points, so `live` alone cannot tell whether a week is safe to cache.
    """
    final = set()
    for g in (fixtures or {}).get("gameweeks") or []:
        days = g.get("matchDays") or []
        if g.get("finished") and days and all(d.get("allPointsAdded") and d.get("allBonusesAdded") for d in days):
            final.add(int(g["id"]))
    return final


def _squad_signature(data: dict) -> dict | None:
    """The week's 15 players and captains; starting XI and bench order are left out
    because teamBreakdown shows them after automatic substitutions."""
    breakdown = data.get("teamBreakdown")
    if not breakdown:
        return None
    players = breakdown.get("players") or []
    # the score endpoint has no captainPlayerId/viceCaptainPlayerId, only the per-player flags
    flagged = lambda flag: next((p["playerId"] for p in players if p.get(flag)), None)
    return {
        "players": sorted(p["playerId"] for p in players),
        "captain": data.get("captainPlayerId", flagged("captain")),
        "vice": data.get("viceCaptainPlayerId", flagged("viceCaptain")),
    }


def update_cache(client: Client, cache: dict, team_ids: list[int], latest_gw: int, final: set[int]) -> dict:
    """Fill `cache` with final weeks; return {teamId: {gw: entry}} for weeks still in progress.

    Only final weeks are cached (and never fetched again). Weeks in progress are fetched
    on every run and kept out of the cache; a cached entry for a week that is not final
    (written by an older version) is dropped and refetched.
    """
    pending: dict[str, dict] = {}
    for team_id in team_ids:
        weeks = cache.setdefault(str(team_id), {})
        for gw in range(1, latest_gw + 1):
            key = str(gw)
            if gw in final and key in weeks and (weeks[key] is None or "squad" in weeks[key]):
                continue  # entries without "squad" were written by an older version: refetch once
            old = weeks.pop(key, None)
            data = client.get_history(team_id, gw)
            if data is None and gw in final and old is not None:
                weeks[key] = old  # refetch of an older entry failed: keep its points, retry next run
                continue
            if data is not None and "teamBreakdown" not in data and data.get("chipUsedAt"):
                # while a week is on, history omits teamBreakdown (and so the chip code)
                data = client.get_gameweek_score(team_id, gw) or data
            if data is None:
                entry = None  # team had no entry that week (e.g. joined later)
            else:
                entry = {
                    "totalPoints": data.get("totalPoints"),
                    "chipCode": (data.get("teamBreakdown") or {}).get("chipCode") or None,
                    "nostradamusPoints": data.get("nostradamusPoints"),
                    "squad": _squad_signature(data),
                }
            if gw in final:
                weeks[key] = entry
            else:
                pending.setdefault(str(team_id), {})[key] = entry
    return pending


def live_returns(client: Client, weeks: dict, idle: dict, last_final_gw: int | None, latest_gw: int) -> set[int]:
    """Teams idle in the last finished week that are already active in the week in progress.

    Only those few teams are fetched (history has no squad while a week is on).
    """
    if last_final_gw is None or latest_gw == last_final_gw:
        return set()
    back = set()
    for team_id, gws in idle.items():
        if last_final_gw not in gws:
            continue
        score = client.get_gameweek_score(team_id, latest_gw)
        live = None if score is None else {
            "squad": _squad_signature(score), "nostradamusPoints": score.get("nostradamusPoints")}
        if back_in_play(weeks.get(str(team_id), {}).get(str(last_final_gw)), live):
            back.add(team_id)
    return back


def merge_weeks(cache: dict, pending: dict) -> dict:
    merged = {team: dict(weeks) for team, weeks in cache.items()}
    for team, weeks in pending.items():
        merged.setdefault(team, {}).update(weeks)
    return merged


def main() -> int:
    load_env()
    email = os.environ.get("TFF_EMAIL")
    password = os.environ.get("TFF_PASSWORD")
    if not email or not password:
        print("TFF_EMAIL ve TFF_PASSWORD ortam değişkenleri gerekli.", file=sys.stderr)
        return 2

    client = Client()
    client.login(email, password)

    latest_gw, current = find_latest_gameweek(client)
    print(f"Son maç haftası: MH{latest_gw}, takım sayısı: {len(current)}")

    final = final_gameweeks(client.get_fixtures())
    in_progress = latest_gw not in final
    if in_progress:
        print(f"MH{latest_gw} devam ediyor: puanları geçici, cache'e yazılmıyor.")

    cache = load_cache()
    pending = update_cache(client, cache, [row["teamId"] for row in current], latest_gw, final)
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    weeks = merge_weeks(cache, pending)

    rows = adjusted_standings(current, weeks)
    previous_gw = add_rank_changes(rows, weeks, latest_gw)
    print(f"\n{'Takım':<26}{'Lig':>6}{'MH3+':>6}{'Fark':>6}{'MH1-2':>7}")
    for r in rows:
        diff = r["leaguePoints"] - r["points"]
        print(f"{r['teamName'][:25]:<26}{r['leaguePoints']:>6}{r['points']:>6}{diff:>6}{r['excludedPoints']:>7}")
    print("(Fark = sitedeki lig puanı - bizim puan; MH1-2 = takımın kendi MH1+MH2 puanı)\n")

    chips, unknown = collect_chips(weeks)
    for code in sorted(unknown):
        print(f"UYARI: bilinmeyen joker kodu: {code} (krallar/compute.py CHIPS tablosunu güncelleyin)")

    histories = {}
    for row in current:
        try:
            histories[row["teamId"]] = client.get_chip_history(row["teamId"]) or []
        except ApiError as exc:
            print(f"UYARI: {row['teamName']} joker geçmişi alınamadı ({exc}); satın alma işaretlenmeyecek.")
    purchased = purchased_chips(histories)
    for team_id, keys in purchased.items():
        print(f"Satın alınmış joker: takım {team_id}: {', '.join(f'{k} MH{sorted(v)}' for k, v in keys.items())}")

    idle = idle_weeks(weeks, final)
    last_final_gw = max((g for g in final if g <= latest_gw), default=None)
    returned = live_returns(client, weeks, idle, last_final_gw, latest_gw)
    names = {row["teamId"]: row["teamName"] for row in current}
    for team_id in sorted(returned, key=lambda t: names.get(t, "")):
        print(f"MH{latest_gw}'te geri döndü (rozet soluk): {names.get(team_id, team_id)}")
    for team_id, gws in sorted(idle.items(), key=lambda kv: names.get(kv[0], "")):
        print(f"Boş geçen haftalar: {names.get(team_id, team_id)}: {', '.join(f'MH{g}' for g in gws)}")

    now = datetime.now(ZoneInfo("Europe/Istanbul"))
    SITE_PATH.parent.mkdir(parents=True, exist_ok=True)
    html = render(
        rows, chips, latest_gw, now, in_progress=in_progress, previous_gw=previous_gw, purchased=purchased,
        idle=idle, last_final_gw=last_final_gw, returned=returned,
    )
    copy_static(SITE_PATH.parent)
    SITE_PATH.write_text(html, encoding="utf-8")
    print(f"{SITE_PATH.relative_to(ROOT)} yazıldı. Toplam istek: {client.requests_made}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ApiError as exc:
        print(f"HATA: {exc}", file=sys.stderr)
        sys.exit(1)
