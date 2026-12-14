import json
from datetime import datetime
from pathlib import Path

from krallar.compute import adjusted_standings, collect_chips, purchased_chips
from krallar.render import render

FIXTURES = Path(__file__).parent / "fixtures"


def standings_fixture():
    return json.loads((FIXTURES / "siralama.json").read_text(encoding="utf-8"))["data"]["standings"]


def test_score_is_sum_of_weeks_after_two_and_handles_late_joiners():
    current = [
        {"teamId": 1, "teamName": "A", "points": 300, "gameweekPoints": 70},
        {"teamId": 2, "teamName": "Late", "points": 200, "gameweekPoints": 60},
    ]
    cache = {
        "1": {"1": {"totalPoints": 47}, "2": {"totalPoints": 76}, "3": {"totalPoints": 80}, "4": {"totalPoints": 70}},
        "2": {"1": None, "2": None, "3": {"totalPoints": 90}, "4": {"totalPoints": 60}},
    }
    rows = {r["teamName"]: r for r in adjusted_standings(current, cache)}
    assert rows["A"]["points"] == 150
    assert rows["A"]["excludedPoints"] == 123
    assert rows["Late"]["points"] == 150 and rows["Late"]["excludedPoints"] == 0
    assert (rows["A"]["rank"], rows["Late"]["rank"]) == (1, 2)  # tie: last GW 70 > 60


def test_ties_broken_by_last_gameweek_points():
    current = [
        {"teamId": 1, "teamName": "beta", "gameweekPoints": 30},
        {"teamId": 2, "teamName": "Alfa", "gameweekPoints": 30},
        {"teamId": 3, "teamName": "Gama", "gameweekPoints": 10},
        {"teamId": 4, "teamName": "Delta", "gameweekPoints": 20},
        {"teamId": 5, "teamName": "Epsilon", "gameweekPoints": 99},
    ]
    cache = {"1": {"3": {"totalPoints": 50}}, "2": {"3": {"totalPoints": 50}},
             "3": {"3": {"totalPoints": 60}}, "4": {"3": {"totalPoints": 50}},
             "5": {"3": {"totalPoints": 40}}}
    rows = adjusted_standings(current, cache)
    # 50-point tie broken by last gameweek points; equal on both -> shared rank
    assert [(r["teamName"], r["rank"]) for r in rows] == [
        ("Gama", 1), ("Alfa", 2), ("beta", 2), ("Delta", 4), ("Epsilon", 5)]


def test_all_teams_from_fixture_present():
    rows = adjusted_standings(standings_fixture(), {})
    assert len(rows) == 18


def test_collect_chips_from_history_fixture_and_unknown_codes():
    takim = json.loads((FIXTURES / "takim.json").read_text(encoding="utf-8"))["data"]
    cache = {
        "101": {
            "1": {"totalPoints": 40, "chipCode": "chip.mystery"},
            "2": None,
            "9": {"totalPoints": 50, "chipCode": None},
            "10": {"totalPoints": takim["totalPoints"], "chipCode": takim["teamBreakdown"]["chipCode"]},
        }
    }
    chips, unknown = collect_chips(cache)
    assert chips[101]["3K"] == [10]
    assert collect_chips({"1": {"5": {"chipCode": "chip.benchboost"}}})[0][1] == {"TTS": [5]}
    assert chips[101]["chip.mystery"] == [1]
    assert unknown == {"chip.mystery"}


def test_render_marks_early_chip_and_escapes_names():
    rows = [{"teamId": 1, "teamName": "<b>X</b>", "points": 10, "gameweekPoints": 5, "rank": 1}]
    chips = {1: {"3K": [10], "LB": [2]}}
    html = render(rows, chips, 10, datetime(2026, 11, 3, 10, 0))
    assert "&lt;b&gt;X&lt;/b&gt;" in html
    # mobile card badges
    assert '<span class="b early" title="Limitsiz Bütçe: MH2 (sayılmaz, joker geçersiz)">LB · 2</span>' in html
    assert '<span class="b used" title="Tripleks Kaptan: MH10">3K · 10</span>' in html
    assert '<span class="b free" title="Hücum!: kullanılmadı">HÜ</span>' in html
    # desktop table cells
    assert '<td><span class="b used" title="Tripleks Kaptan: MH10">10</span></td>' in html
    assert ('Güncelleme: <time data-local datetime="2026-11-03T10:00+03:00" '
            'title="Türkiye saati: 03.11.2026 10:00">03.11.2026 10:00 TSİ</time>') in html
    assert "MH3 – MH10" in html


class FakeClient:
    def __init__(self, points):
        self.points = points  # {(team, gw): totalPoints or None}
        self.calls = []

    def get_history(self, team_id, gw):
        self.calls.append((team_id, gw))
        p = self.points.get((team_id, gw))
        if p is None:
            return None
        return {"totalPoints": p, "live": False, "nostradamusPoints": 0,
                "teamBreakdown": {"chipCode": None, "players": []}}


def test_final_gameweeks_needs_finished_points_and_bonuses():
    from krallar.__main__ import final_gameweeks
    day = lambda pts, bon: {"allPointsAdded": pts, "allBonusesAdded": bon}
    fx = {"gameweeks": [
        {"id": 10, "finished": True, "matchDays": [day(True, True)]},
        {"id": 11, "finished": True, "matchDays": [day(True, False)]},
        {"id": 12, "finished": False, "matchDays": [day(False, False)]},
    ]}
    assert final_gameweeks(fx) == {10}


def test_week_in_progress_is_not_cached_and_is_refetched():
    from krallar.__main__ import merge_weeks, update_cache
    # week 3 is in progress but an older run cached a partial score for it
    old = {"chipCode": None, "nostradamusPoints": 0, "squad": None}
    cache = {"1": {"1": {"totalPoints": 40, **old}, "3": {"totalPoints": 2, **old}}}
    client = FakeClient({(1, 1): 40, (1, 2): 50, (1, 3): 8})
    pending = update_cache(client, cache, [1], 3, final={1, 2})
    assert client.calls == [(1, 2), (1, 3)]               # final + cached week 1 is not refetched
    assert cache["1"]["2"]["totalPoints"] == 50           # newly final week is cached
    assert "3" not in cache["1"]                          # in-progress week is never cached (stale entry dropped)
    merged = merge_weeks(cache, pending)
    assert merged["1"]["3"]["totalPoints"] == 8           # but its current points are used


def test_legend_says_early_chips_are_not_spent():
    html = render([], {}, 10, datetime(2026, 11, 3, 10, 0))
    assert "joker de harcanmış sayılmaz" in html
    assert "Eşit puanda son maç haftası puanı yüksek olan önde" in html


def _weeks(table):
    """{teamId: [gw3, gw4, ...]} -> history cache shape."""
    return {str(t): {str(gw): {"totalPoints": p} for gw, p in enumerate(pts, start=3)} for t, pts in table.items()}


def test_rank_changes_against_previous_week():
    from krallar.compute import add_rank_changes
    weeks = _weeks({1: [50, 10], 2: [40, 30], 3: [30, 10], 4: [45, 5]})
    # after MH3: 1(50) 2. 4(45) 3. 2(40) 4. 3(30)  ->  after MH4: 2(70) 1(60) 4(50) 3(40)
    current = [{"teamId": t, "teamName": n, "gameweekPoints": weeks[str(t)]["4"]["totalPoints"]}
               for t, n in [(1, "A"), (2, "B"), (3, "C"), (4, "D")]]
    rows = adjusted_standings(current, weeks)
    assert add_rank_changes(rows, weeks, 4) == 3
    got = {r["teamName"]: (r["rank"], r["previousRank"], r["rankChange"]) for r in rows}
    assert got == {"B": (1, 3, 2), "A": (2, 1, -1), "D": (3, 2, -1), "C": (4, 4, 0)}


def test_previous_ranks_break_ties_by_that_weeks_points():
    from krallar.compute import ranks_after
    weeks = _weeks({1: [30, 20, 99], 2: [10, 40, 0]})
    rows = [{"teamId": 1, "teamName": "A"}, {"teamId": 2, "teamName": "B"}]
    # after MH4 both have 50; B scored more in MH4 (40 > 20). MH5 is ignored.
    assert ranks_after(rows, weeks, 4) == {2: 1, 1: 2}


def test_no_rank_change_when_previous_week_is_not_counted():
    from krallar.compute import add_rank_changes
    weeks = _weeks({1: [50]})
    rows = adjusted_standings([{"teamId": 1, "teamName": "A", "gameweekPoints": 50}], weeks)
    assert add_rank_changes(rows, weeks, 3) is None  # MH2 doesn't count, nothing to compare
    assert rows[0]["rankChange"] is None and rows[0]["previousRank"] is None
    html = render(rows, {}, 3, datetime(2026, 11, 3, 10, 0))
    assert 'class="mv' not in html and "Sıra değişimi" not in html


def test_render_rank_change_badges_movers_and_column():
    rows = [
        {"teamId": 1, "teamName": "Casino", "points": 600, "gameweekPoints": 93, "rank": 1, "previousRank": 4, "rankChange": 3},
        {"teamId": 2, "teamName": "Alz", "points": 590, "gameweekPoints": 60, "rank": 2, "previousRank": 2, "rankChange": 0},
        {"teamId": 3, "teamName": "Amsterdam", "points": 580, "gameweekPoints": 56, "rank": 3, "previousRank": 1, "rankChange": -2},
        {"teamId": 4, "teamName": "Mimi", "points": 570, "gameweekPoints": 30, "rank": 4, "previousRank": 3, "rankChange": -1},
    ]
    html = render(rows, {}, 10, datetime(2026, 11, 3, 10, 0), previous_gw=9)
    assert '<span class="mv up" title="Önceki hafta 4. sıradaydı">' in html
    assert '<span class="sr">3 sıra yükseldi</span>' in html
    assert '<span class="mv down" title="Önceki hafta 1. sıradaydı">' in html
    assert '<span class="sr">2 sıra düştü</span>' in html
    assert html.count('<span class="mv same" title="Sırası değişmedi">') == 2 + 1  # card + table + legend
    assert '<th class="cond" title="Önceki haftaya göre sıra değişimi">±</th>' in html
    assert "değişim: MH9 sırasına göre" in html
    movers = html.split('<section class="movers"')[1].split("</section>")[0]
    up, down = movers.split('<div class="mover">')[1:]
    assert "En çok yükselen" in up and '<span class="name">Casino</span> <span class="muted">4. → 1.</span>' in up
    assert "En çok düşen" in down and '<span class="name">Amsterdam</span> <span class="muted">1. → 3.</span>' in down


def test_movers_list_all_teams_sharing_the_biggest_move_and_skip_empty_side():
    rows = [
        {"teamId": 1, "teamName": "A", "points": 9, "gameweekPoints": 0, "rank": 1, "previousRank": 2, "rankChange": 1},
        {"teamId": 2, "teamName": "B", "points": 8, "gameweekPoints": 0, "rank": 2, "previousRank": 3, "rankChange": 1},
        {"teamId": 3, "teamName": "C", "points": 7, "gameweekPoints": 0, "rank": 3, "previousRank": 1, "rankChange": -2},
    ]
    movers = render(rows, {}, 10, datetime(2026, 11, 3), previous_gw=9).split('<section class="movers"')[1].split("</section>")[0]
    # every team sharing the biggest move gets its own previous -> current rank
    assert '<span class="name">A</span> <span class="muted">2. → 1.</span>' in movers
    assert '<span class="name">B</span> <span class="muted">3. → 2.</span>' in movers
    assert '<span class="name">C</span> <span class="muted">1. → 3.</span>' in movers
    assert movers.count('class="mv up"') == 1  # one badge for the shared move
    still = [dict(r, rankChange=0) for r in rows]
    assert '<section class="movers"' not in render(still, {}, 10, datetime(2026, 11, 3), previous_gw=9)



def test_update_time_is_turkish_time_and_marked_for_local_display():
    from zoneinfo import ZoneInfo
    utc = datetime(2026, 11, 7, 21, 9, tzinfo=ZoneInfo("UTC"))
    html = render([], {}, 11, utc)
    assert '<time data-local datetime="2026-11-08T00:09+03:00"' in html  # converted to TSİ
    assert ">08.11.2026 00:09 TSİ</time>" in html  # fallback text without JavaScript
    assert "time[data-local]" in html and "getHours()" in html  # browser rewrites it to local time


def test_movers_come_first_on_wide_screens_without_extra_markup():
    from krallar.render import CSS
    wide = CSS.split("@media (min-width:760px)")[1]
    assert ".movers{order:-1}" in wide and ".mover{flex-direction:row" in wide
    rows = [{"teamId": 1, "teamName": "A", "points": 9, "gameweekPoints": 0, "rank": 1, "previousRank": 2, "rankChange": 1}]
    html = render(rows, {}, 10, datetime(2026, 11, 3), in_progress=True, previous_gw=9)
    assert "geçici" not in html.split('<section class="movers"')[1].split("</section>")[0]  # no provisional tag in the boxes


def test_second_counted_use_of_a_chip_is_marked_as_against_league_rule():
    rows = [{"teamId": 1, "teamName": "X", "points": 10, "gameweekPoints": 5, "rank": 1}]
    # MH1 use does not count, so MH5 is the one allowed use; MH18 breaks the once-a-season rule.
    chips = {1: {"3K": [1, 5, 18]}}
    html = render(rows, chips, 18, datetime(2026, 11, 3, 10, 0))
    rule = "lig kuralına aykırı, joker sezonda bir kez kullanılabilir"
    assert '<span class="b early" title="Tripleks Kaptan: MH1 (sayılmaz, joker geçersiz)">3K · 1</span>' in html
    assert '<span class="b used" title="Tripleks Kaptan: MH5">3K · 5</span>' in html
    assert f'<span class="b repeat" title="Tripleks Kaptan: MH18 ({rule})">3K · 18 !</span>' in html
    assert f'<span class="b repeat" title="Tripleks Kaptan: MH18 ({rule})">18 !</span>' in html
    assert '<span class="b repeat">3K · 18 !</span>Kural dışı' in html


def test_repeat_legend_shown_even_without_violations():
    html = render([], {}, 10, datetime(2026, 11, 3, 10, 0))
    assert "Her joker sezonda bir kez kullanılabilir" in html


def test_purchased_chips_from_chip_history():
    histories = {
        1: [
            {"chipCode": "chip.triplecaptain", "gameweekId": 5, "source": "FREE", "status": "USED"},
            {"chipCode": "chip.triplecaptain", "gameweekId": 9, "source": "PURCHASE", "status": "USED"},
            {"chipCode": "chip.mystery", "gameweekId": 7, "source": "PAID", "status": "USED"},
        ],
        2: [],
    }
    assert purchased_chips(histories) == {1: {"3K": {9}, "chip.mystery": {7}}}


def test_purchased_repeat_gets_red_badge_and_first_counted_use_stays_normal():
    rows = [{"teamId": 1, "teamName": "X", "points": 10, "gameweekPoints": 5, "rank": 1},
            {"teamId": 2, "teamName": "Y", "points": 9, "gameweekPoints": 5, "rank": 2}]
    # X: free MH5, bought MH9 -> red. Y: free MH1 (not counted), bought MH5 -> first counted use, normal.
    chips = {1: {"3K": [5, 9]}, 2: {"3K": [1, 5]}}
    purchased = {1: {"3K": {9}}, 2: {"3K": {5}}}
    html = render(rows, chips, 10, datetime(2026, 11, 3, 10, 0), purchased=purchased)
    buy = "satın alındı, ligde kart satın almak yasak"
    assert f'<span class="b buy" title="Tripleks Kaptan: MH9 ({buy})">3K · 9 ₺</span>' in html
    assert f'<span class="b buy" title="Tripleks Kaptan: MH9 ({buy})">9 ₺</span>' in html
    assert '<span class="b used" title="Tripleks Kaptan: MH5">3K · 5</span>' in html
    assert html.count('class="b buy"') == 2 + 1  # card + table cell + legend sample
    assert '<span class="b buy">3K · 9 ₺</span>Satın alındı (ligde yasak)' in html


def test_render_without_purchase_info_keeps_repeat_badge():
    rows = [{"teamId": 1, "teamName": "X", "points": 10, "gameweekPoints": 5, "rank": 1}]
    html = render(rows, {1: {"3K": [5, 9]}}, 10, datetime(2026, 11, 3, 10, 0))
    assert '<span class="b repeat"' in html and 'class="b buy" title' not in html


def test_chip_of_week_in_progress_is_read_from_score_when_history_has_no_breakdown():
    from krallar.__main__ import update_cache

    class LiveClient:
        def __init__(self):
            self.score_calls = []

        def get_history(self, team_id, gw):
            # during a gameweek history omits teamBreakdown but still has chipUsedAt
            used = "2026-01-01T09:00:00Z" if team_id == 1 else None
            return {"totalPoints": 60, "live": False, "chipUsedAt": used}

        def get_gameweek_score(self, team_id, gw):
            self.score_calls.append((team_id, gw))
            return {"totalPoints": 61, "teamBreakdown": {"chipCode": "chip.quadruplecaptain"}}

    client = LiveClient()
    pending = update_cache(client, {}, [1, 2], 1, final=set())
    assert pending["1"]["1"]["chipCode"] == "chip.quadruplecaptain"
    assert pending["2"]["1"]["chipCode"] is None
    assert client.score_calls == [(1, 1)]                 # only teams that used a chip


class HistoryClient:
    """Serves fixed history responses: {(team, gw): data}."""

    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def get_history(self, team_id, gw):
        self.calls.append((team_id, gw))
        return self.responses.get((team_id, gw))


def test_cache_entry_has_nostradamus_points_and_squad_signature():
    from krallar.__main__ import update_cache
    data = {"totalPoints": 60, "live": False, "nostradamusPoints": 4, "captainPlayerId": 5, "viceCaptainPlayerId": 9,
            "teamBreakdown": {"chipCode": None, "players": [{"playerId": 9, "isStarting": False},
                                                            {"playerId": 5, "isStarting": True}]}}
    cache = {}
    update_cache(HistoryClient({(1, 1): data}), cache, [1], 1, final={1})
    assert cache["1"]["1"] == {"totalPoints": 60, "chipCode": None, "nostradamusPoints": 4,
                               "squad": {"players": [5, 9], "captain": 5, "vice": 9}}


def test_old_final_entry_without_squad_is_refetched_once():
    from krallar.__main__ import update_cache
    data = {"totalPoints": 40, "nostradamusPoints": 3, "teamBreakdown": {"chipCode": None, "players": []}}
    client = HistoryClient({(1, 1): data})
    cache = {"1": {"1": {"totalPoints": 40, "chipCode": None}, "2": None}}
    update_cache(client, cache, [1], 2, final={1, 2})
    assert client.calls == [(1, 1)]                       # entry without squad refetched; None entry kept
    assert cache["1"]["1"]["nostradamusPoints"] == 3
    update_cache(client, cache, [1], 2, final={1, 2})
    assert client.calls == [(1, 1)]                       # only once


def test_final_entry_without_breakdown_keeps_null_squad_and_is_not_refetched():
    from krallar.__main__ import update_cache
    client = HistoryClient({(1, 1): {"totalPoints": 40, "nostradamusPoints": 0}})
    cache = {}
    update_cache(client, cache, [1], 1, final={1})
    assert cache["1"]["1"]["squad"] is None
    update_cache(client, cache, [1], 1, final={1})
    assert client.calls == [(1, 1)]


SQUAD = {"players": [1, 2, 3], "captain": 1, "vice": 2}


def _entry(squad=SQUAD, nostra=0, chip=None):
    return {"totalPoints": 50, "chipCode": chip, "nostradamusPoints": nostra, "squad": squad}


def test_idle_week_needs_same_squad_zero_nostradamus_and_no_chip():
    from krallar.compute import idle_weeks
    weeks = {"1": {"2": _entry(), "3": _entry(), "4": _entry(nostra=2), "5": _entry(chip="chip.triplecaptain")}}
    assert idle_weeks(weeks, {2, 3, 4, 5}) == {1: [3]}


def test_idle_counting_starts_at_gw3_and_skips_unfinished_weeks():
    from krallar.compute import idle_weeks
    weeks = {"1": {"1": _entry(), "2": _entry(), "3": _entry()}}
    assert idle_weeks(weeks, {1, 2}) == {}
    assert idle_weeks(weeks, {1, 2, 3}) == {1: [3]}


def test_changed_captain_or_vice_is_not_idle():
    from krallar.compute import idle_weeks
    for change in ({"captain": 3}, {"vice": 3}):
        weeks = {"1": {"2": _entry(), "3": _entry(squad={**SQUAD, **change})}}
        assert idle_weeks(weeks, {2, 3}) == {}


def test_autosub_only_difference_is_still_idle():
    from krallar.__main__ import update_cache
    from krallar.compute import idle_weeks

    def history(starting):
        players = [{"playerId": 1, "isStarting": True}, {"playerId": 2, "isStarting": starting}]
        return {"totalPoints": 50, "nostradamusPoints": 0, "captainPlayerId": 1, "viceCaptainPlayerId": 2,
                "teamBreakdown": {"chipCode": None, "players": players}}

    cache = {}
    update_cache(HistoryClient({(1, 2): history(False), (1, 3): history(True)}), cache, [1], 3, final={2, 3})
    assert idle_weeks(cache, {2, 3}) == {1: [3]}


def test_late_joiner_and_old_entries_are_not_idle():
    from krallar.compute import idle_weeks
    assert idle_weeks({"1": {"2": None, "3": _entry()}}, {2, 3}) == {}
    old = {"totalPoints": 50, "chipCode": None}
    assert idle_weeks({"1": {"2": old, "3": old}}, {2, 3}) == {}
    assert idle_weeks({"1": {"2": _entry(squad=None), "3": _entry(squad=None)}}, {2, 3}) == {}


def _rows(*names):
    return [{"teamId": i, "teamName": n, "rank": i, "points": 700 - i, "gameweekPoints": 40, "rankChange": None}
            for i, n in enumerate(names, start=1)]


def test_idle_badge_dark_when_last_final_week_is_idle_and_pale_otherwise():
    html = render(_rows("Takım A", "Takım B"), {}, 12, datetime(2026, 11, 29, 10, 0),
                  idle={1: [9, 11, 12], 2: [5]}, last_final_gw=12)
    assert 'class="b idle" title="Boş geçen haftalar: MH9, MH11, MH12"' in html
    assert 'class="b idle past" title="Boş geçen haftalar: MH5"' in html
    assert "Boş geçen: MH9, MH11, MH12" in html


def test_no_idle_badge_without_idle_weeks():
    html = render(_rows("Takım A"), {}, 12, datetime(2026, 11, 29, 10, 0), idle={}, last_final_gw=12)
    assert html.count('class="b idle') == 2               # only the two legend examples, no team badge
    assert "Boş geçen:" not in html
    assert "Başka takımların tahminleri görünmediği" in html


def test_idle_dark_state_uses_last_final_week_while_week_in_progress():
    html = render(_rows("Takım A"), {}, 13, datetime(2026, 11, 29, 10, 0), in_progress=True,
                  idle={1: [12]}, last_final_gw=12)
    assert 'class="b idle" title="Boş geçen haftalar: MH12"' in html


def test_failed_refetch_of_old_entry_keeps_its_points_and_retries_later():
    from krallar.__main__ import update_cache
    client = HistoryClient({})                            # API answers None (404 / status false) this run
    cache = {"1": {"1": {"totalPoints": 40, "chipCode": None}}}
    update_cache(client, cache, [1], 1, final={1})
    assert cache["1"]["1"] == {"totalPoints": 40, "chipCode": None}   # points not erased
    update_cache(client, cache, [1], 1, final={1})
    assert client.calls == [(1, 1), (1, 1)]               # still without squad, so retried next run


def test_squad_signature_reads_captains_from_player_flags_when_ids_missing():
    from krallar.__main__ import _squad_signature
    score = {"teamBreakdown": {"players": [{"playerId": 7, "captain": True, "viceCaptain": False},
                                           {"playerId": 3, "captain": False, "viceCaptain": True}]}}
    assert _squad_signature(score) == {"players": [3, 7], "captain": 7, "vice": 3}


def test_back_in_play_when_live_week_squad_changed_or_predictions_scored():
    from krallar.compute import back_in_play
    before = _entry()
    assert back_in_play(before, {"squad": SQUAD, "nostradamusPoints": 0}) is False
    assert back_in_play(before, {"squad": {**SQUAD, "captain": 3}, "nostradamusPoints": 0}) is True
    assert back_in_play(before, {"squad": SQUAD, "nostradamusPoints": 4}) is True
    assert back_in_play(before, None) is False
    assert back_in_play(before, {"squad": None, "nostradamusPoints": 0}) is False


def test_live_returns_checks_only_teams_idle_in_last_final_week():
    from krallar.__main__ import live_returns

    class ScoreClient:
        def __init__(self):
            self.calls = []

        def get_gameweek_score(self, team_id, gw):
            self.calls.append((team_id, gw))
            players = [{"playerId": 1, "captain": True}, {"playerId": 2, "viceCaptain": True}, {"playerId": 9}]
            return {"nostradamusPoints": 0, "teamBreakdown": {"players": players}}

    weeks = {"1": {"12": _entry()}, "2": {"12": _entry()}, "3": {"12": _entry()}}
    idle = {1: [12], 2: [12], 3: [5]}
    client = ScoreClient()
    assert live_returns(client, weeks, idle, last_final_gw=12, latest_gw=13) == {1, 2}   # player 9 is new
    assert client.calls == [(1, 13), (2, 13)]                                           # team 3 not idle in MH12
    client.calls.clear()
    assert live_returns(client, weeks, idle, last_final_gw=13, latest_gw=13) == set()   # no week in progress
    assert client.calls == []


def test_idle_badge_turns_pale_when_team_is_back_in_live_week():
    html = render(_rows("Takım A"), {}, 13, datetime(2026, 11, 29, 10, 0), in_progress=True,
                  idle={1: [12]}, last_final_gw=12, returned={1})
    assert 'class="b idle past" title="Boş geçen haftalar: MH12"' in html


STATIC = Path(__file__).resolve().parent.parent / "krallar" / "static"


def _png_size(path):
    import struct
    head = path.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", head[16:24])


def test_static_images_have_expected_sizes():
    assert _png_size(STATIC / "og.png") == (1200, 630)
    assert (STATIC / "og.png").stat().st_size < 300_000
    assert _png_size(STATIC / "apple-touch-icon.png") == (180, 180)
    assert _png_size(STATIC / "favicon-32.png") == (32, 32)
    assert (STATIC / "favicon.svg").read_text(encoding="utf-8").startswith("<svg")


def test_head_has_open_graph_and_icons():
    html = render([], {}, 13, datetime(2026, 11, 29, 10, 0))
    assert '<meta property="og:image" content="https://altanpazarli.github.io/krallar/og.png">' in html
    assert '<meta property="og:title" content="Krallar Ligi">' in html
    assert '<meta property="og:description" content="TFF Fantezi Lig">' in html
    assert '<meta property="og:image:width" content="1200">' in html
    assert '<meta name="twitter:card" content="summary_large_image">' in html
    assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in html
    assert '<link rel="icon" href="favicon-32.png" sizes="32x32" type="image/png">' in html
    assert '<link rel="apple-touch-icon" href="apple-touch-icon.png">' in html


def test_copy_static_creates_site_dir_and_copies_images(tmp_path):
    from krallar.__main__ import copy_static
    from krallar.render import STATIC_FILES
    site = tmp_path / "site"
    copy_static(site)
    for name in STATIC_FILES:
        assert (site / name).read_bytes() == (STATIC / name).read_bytes()


def test_top_four_green_bottom_three_red_and_crown_for_leader():
    html = render(_rows(*[f"Takım {c}" for c in "ABCDEFGHIJ"]), {}, 12, datetime(2026, 12, 14, 10, 0))
    table = html.split("<tbody>")[1].split("</tbody>")[0].splitlines()
    cards = html.split('<ol class="cards">')[1].split("</ol>")[0].splitlines()
    rows = [line for line in table if line.startswith("<tr")]
    items = [line for line in cards if line.startswith("<li")]
    for i, (tr, li) in enumerate(zip(rows, items), start=1):
        zone = "top" if i <= 4 else "rel" if i >= 8 else ""
        assert tr.startswith(f'<tr class="{zone}">' if zone else "<tr><td>"), (i, tr)
        assert li.startswith(f'<li class="card {zone}">' if zone else '<li class="card">'), (i, li)
        assert ('aria-label="Lider"' in tr) == (i == 1)
        assert ('aria-label="Lider"' in li) == (i == 1)


def test_small_league_has_no_relegation_zone():
    html = render(_rows("Takım A", "Takım B", "Takım C", "Takım D", "Takım E"), {}, 12, datetime(2026, 12, 14))
    assert 'class="rel"' not in html and "card rel" not in html
