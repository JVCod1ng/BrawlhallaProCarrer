"""Comprehensive test suite for Pro Brawlhalla Career v4:
- 2026 PR Overall calibration (neeze -> 85, BBBalloonBoy -> 97, Godly/Marckiemoo -> 96, yüz -> 95, IRIS org)
- 45,000+ Official API players (5,000/region) + Real 2v2 Teams fast bulk seeding
- 128 / 256 / 1024 High-Performance Single & Double Elimination Brackets + Bracket Reset
- Ranked 1v1 & Ranked 2v2 queues (NO Map Striking) + 10-match Duo MD10 Reveal + Reset on Partner Switch
- Complete 2v2 Rankings with Tiers, Peak ELO, Winrate, Org Tags & MD10 status
- Native .replay Binary Parser & Tournament 1-2-1 Map Striking
- Verified removal of deprecated Auto-Starter & Print/OCR endpoints
"""

from pathlib import Path
import sys
import time

from fastapi.testclient import TestClient
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app.config as cfg
import app.db.database as db_mod
from app.data.api_sync import load_master_cache
from app.data.legends import get_legend_info, normalize_legend
from app.data.pr_2026 import compute_pr_calibrated_overall, match_pr_profile
from app.data.world_seed import create_new_career
from app.engine.brackets import auto_simulate_cpu_series, generate_bracket, record_game_and_advance
from app.engine.ranks import get_rank_tier_info
from app.main import app as fastapi_app
from app.replay.parser import build_synthetic_replay_bytes, parse_replay_bytes


@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch):
    test_db = tmp_path / "test_career.db"
    monkeypatch.setattr(cfg, "DB_PATH", test_db)
    monkeypatch.setattr(db_mod, "DB_PATH", test_db)
    db_mod.init_db(test_db)
    return test_db


def _accept_week_camp_invites(client: TestClient, cid: int) -> list[int]:
    """Helper: accepts pending mandatory Camp Invites in Inbox and returns launched tournament IDs (1v1 first, 2v2 second)."""
    inbox = client.get(f"/api/careers/{cid}/inbox").json()
    invites = [
        m for m in inbox
        if m["category"] == "tournament_invite" and m["status"] in ("unread", "read")
    ]
    invites.sort(key=lambda m: 0 if m["payload"].get("mode") == "1v1" else 1)
    tids: list[int] = []
    for inv in invites:
        resp = client.post(f"/api/careers/{cid}/inbox/{inv['id']}", json={"action": "accept"})
        assert resp.status_code == 200, resp.text
        tids.append(resp.json()["tournament_id"])
    return tids


def test_five_new_legends_and_ranks_and_2026_pr():
    expected = {
        "Lady Vera": ("Chakram", "Scythe"),
        "Rupture": ("Katars", "Rocket Lance"),
        "Aurus": ("Chakram", "Spear"),
        "Qinghua & Baobao": ("Cannon", "Orb"),
        "Morgwyn": ("Greatsword", "Gauntlets"),
    }
    for name, (w1, w2) in expected.items():
        info = get_legend_info(name)
        assert info.name == name
        assert (info.weapon1, info.weapon2) == (w1, w2)
        assert info.strength + info.dexterity + info.defense + info.speed == 22

    assert normalize_legend("Quinghua & Baobao") == "Qinghua & Baobao"
    assert normalize_legend("ladyvelha") == "Lady Vera"

    assert get_rank_tier_info(1250).tier == "Silver"
    assert get_rank_tier_info(1520).tier == "Gold"
    assert get_rank_tier_info(1800).tier == "Platinum"
    assert get_rank_tier_info(1700).sub_roman == "I"   # Plat 1 = I
    assert get_rank_tier_info(1990).sub_roman == "V"   # Plat 5 = V
    assert get_rank_tier_info(2150).tier == "Diamond"
    assert get_rank_tier_info(2500, wins=120, region_rank=10).tier == "Valhallan"

    # 2026 PR calibration checks (neeze lowered from 90 -> 85, BBBalloonBoy -> 97, Godly -> 96, yüz -> 95)
    assert match_pr_profile("KD | neeze").overall == 85
    assert match_pr_profile("BBBalloonBoy").overall == 97
    assert match_pr_profile("Godly").overall == 96
    assert match_pr_profile("Marckiemoo").overall == 96
    assert match_pr_profile("yüz").overall == 95
    assert match_pr_profile("IRIS | Shira").org == "IRIS"

    ovr_neeze, _, _ = compute_pr_calibrated_overall("KD | neeze", "BRZ", 2480, 2510, 140, 45, 12, "Valhallan")
    assert ovr_neeze == 85
    # Non-PR high ladder grinder stays capped below Tier-1 PR pros
    ovr_grinder, _, _ = compute_pr_calibrated_overall("RandomLadderGuy", "BRZ", 2450, 2480, 120, 60, 15, "Valhallan")
    assert ovr_grinder <= 86


def test_master_cache_and_fast_bulk_seed(isolated_db):
    cache = load_master_cache()
    assert cache is not None, "master_rankings.json deve estar sincronizado!"
    assert cache["total_players"] >= 44500
    assert cache["total_teams_2v2"] >= 2000
    assert len(cache["region_counts"]) == 9
    for reg, cnt in cache["region_counts"].items():
        assert cnt >= 4900, f"Região {reg} teve apenas {cnt} jogadores"

    t0 = time.time()
    with db_mod.get_conn() as conn:
        cid = create_new_career(conn, "SpeedCheck", region="BRZ", main_legend="Aurus", starting_tier="gold", seed=42)
        total_p = conn.execute("SELECT COUNT(*) FROM players WHERE career_id = ?", (cid,)).fetchone()[0]
        total_duos = conn.execute("SELECT COUNT(*) FROM duos WHERE career_id = ? AND is_active = 1", (cid,)).fetchone()[0]
        iris = conn.execute("SELECT id FROM organizations WHERE career_id = ? AND name = 'IRIS'", (cid,)).fetchone()
        neeze = conn.execute(
            "SELECT name, overall FROM players WHERE career_id = ? AND (LOWER(name) = 'neeze' OR LOWER(name) LIKE '%| neeze') ORDER BY overall DESC LIMIT 1",
            (cid,),
        ).fetchone()
    elapsed = time.time() - t0

    assert elapsed < 10.0, f"Bulk seeding de 45k demorou {elapsed:.2f}s"
    assert total_p >= 44500
    assert total_duos >= 2000
    assert iris is not None
    if neeze:
        assert neeze["overall"] == 85


def test_1024_player_bcx_double_elimination_performance_and_integrity(isolated_db):
    """Generates and simulates a full 1024-entry BCX Double Elimination bracket (2,047 series!) in <3 seconds."""
    with db_mod.get_conn() as conn:
        cid = create_new_career(conn, "BcxChamp", region="BRZ", main_legend="Mordex", seed=11, use_master_cache=False)
        base_players = conn.execute(
            "SELECT id, name FROM players WHERE career_id = ? AND is_user = 0", (cid,)
        ).fetchall()
        # Pad up to 1024 dummy entries using existing players for pure bracket stress test
        cur = conn.execute(
            """
            INSERT INTO tournaments (
                career_id, season, week, name, tier, mode, format, region,
                bracket_size, prize_pool, points_pool, best_of_early, best_of_finals
            ) VALUES (?, 1, 22, 'BCX 1024 Stress', 'bcx', '1v1', 'double_elimination', 'GLOBAL', 1024, 150000, 1200, 3, 5)
            """,
            (cid,),
        )
        tid = cur.lastrowid
        conn.executemany(
            "INSERT INTO tournament_entries (tournament_id, seed, player_id, entry_name) VALUES (?, ?, ?, ?)",
            [
                (tid, i + 1, base_players[i % len(base_players)]["id"], f"Entrant_{i + 1}")
                for i in range(1024)
            ],
        )
        rows = conn.execute("SELECT id, seed FROM tournament_entries WHERE tournament_id = ? ORDER BY seed ASC", (tid,)).fetchall()
        entries_by_seed = {r["seed"]: r["id"] for r in rows}

        t0 = time.time()
        generate_bracket(conn, tid, cid, "1v1", "double_elimination", entries_by_seed, best_of_early=3, best_of_finals=5)
        gen_time = time.time() - t0

        series_count = conn.execute("SELECT COUNT(*) FROM series WHERE tournament_id = ?", (tid,)).fetchone()[0]
        # 1024-entry DE = 1023 Winners + 1022 Losers + 1 GF + 1 GFR = 2047 series!
        assert series_count == 2047

        t1 = time.time()
        sim_count = auto_simulate_cpu_series(conn, tid)
        sim_time = time.time() - t1

        t_done = conn.execute("SELECT status, winner_entry_id FROM tournaments WHERE id = ?", (tid,)).fetchone()
        assert t_done["status"] == "completed"
        assert t_done["winner_entry_id"] is not None
        assert sim_count >= 2046
        assert gen_time < 1.5, f"generate_bracket(1024) took {gen_time:.2f}s"
        assert sim_time < 3.0, f"auto_simulate_cpu_series(1024) took {sim_time:.2f}s"


def test_double_elimination_bracket_reset(isolated_db):
    with db_mod.get_conn() as conn:
        cid = create_new_career(conn, "Tester", region="BRZ", main_legend="Mordex", seed=7, use_master_cache=False)
        players = conn.execute(
            "SELECT id, name FROM players WHERE career_id = ? AND is_user = 0 LIMIT 8", (cid,)
        ).fetchall()

        cur = conn.execute(
            """
            INSERT INTO tournaments (
                career_id, season, week, name, tier, mode, format, region,
                bracket_size, prize_pool, points_pool, best_of_early, best_of_finals
            ) VALUES (?, 1, 5, 'Test DE Cup', 'seasonal', '1v1', 'double_elimination', 'BRZ', 8, 10000, 400, 3, 5)
            """,
            (cid,),
        )
        tid = cur.lastrowid
        entries = {}
        for seed, p in enumerate(players, start=1):
            ec = conn.execute(
                "INSERT INTO tournament_entries (tournament_id, seed, player_id, entry_name) VALUES (?, ?, ?, ?)",
                (tid, seed, p["id"], p["name"]),
            )
            entries[seed] = ec.lastrowid

        generate_bracket(conn, tid, cid, "1v1", "double_elimination", entries, best_of_early=3, best_of_finals=5)

        while True:
            ready = conn.execute(
                "SELECT id FROM series WHERE tournament_id = ? AND status = 'ready' AND bracket_section != 'grand_final'",
                (tid,),
            ).fetchall()
            if not ready:
                break
            for r in ready:
                s = conn.execute("SELECT best_of FROM series WHERE id = ?", (r["id"],)).fetchone()
                for _ in range(s["best_of"] // 2 + 1):
                    record_game_and_advance(conn, r["id"], 1, "Small Brawlhalla", 2, 160)

        gf = conn.execute(
            "SELECT * FROM series WHERE tournament_id = ? AND bracket_section = 'grand_final'", (tid,)
        ).fetchone()
        res = {}
        for _ in range(3):
            res = record_game_and_advance(conn, gf["id"], 2, "Demon Island", 1, 210)
        assert res["bracket_reset_triggered"] is True
        assert res["tournament_completed"] is False

        gfr = conn.execute(
            "SELECT * FROM series WHERE tournament_id = ? AND bracket_section = 'grand_final_reset'", (tid,)
        ).fetchone()
        for _ in range(3):
            res = record_game_and_advance(conn, gfr["id"], 2, "Apocalypse", 2, 195)
        assert res["tournament_completed"] is True


def test_native_replay_binary_parser():
    raw = build_synthetic_replay_bytes(
        entities=[
            {"entity_id": 1, "name": "VitorPro", "team": 1, "hero_id": 71, "is_bot": False},
            {"entity_id": 2, "name": "Kyna", "team": 2, "hero_id": 16, "is_bot": True},
        ],
        deaths=[(2, 42000), (1, 88000), (2, 134000), (2, 189000)],
        results={1: 1, 2: 2},
        level_id=11,
        starting_stocks=3,
        end_timestamp_ms=192000,
    )
    parsed = parse_replay_bytes(raw, filename="[9.10] SmallBrawlhalla (2026-11-30).replay")
    assert parsed.partial is False
    assert parsed.map_name == "Small Brawlhalla"
    assert parsed.entities[0].legend_name == "Aurus"
    assert parsed.winner_names == ["VitorPro"]
    assert parsed.winner_stocks_remaining == 2


def test_full_v4_api_ranked_2v2_md10_and_128_open_cup(isolated_db):
    client = TestClient(fastapi_app)

    # 0. Deprecated Auto-Starter and OCR endpoints MUST be gone (404)!
    assert client.get("/api/automation/status").status_code == 404
    assert client.post("/api/replays/ocr/capture", json={}).status_code in (404, 405)

    # 1. Create career
    r = client.post(
        "/api/careers",
        json={
            "player_name": "VitorPro",
            "region": "BRZ",
            "main_legend": "Lady Vera",
            "archetype": "Rushdown",
            "starting_tier": "platinum",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]

    # 2. Initial Duo starts in MD10 (0/10, unranked)
    dash0 = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash0["active_duo"]["md10_completed"] is False
    assert dash0["active_duo"]["md10_games"] == 0
    assert dash0["active_duo"]["rank_info"]["tier"] == "Unranked"

    # 3. Play 10 Ranked 2v2 matches (8 on Day 1 + advance 1 day + 2 on Day 2) -> MD10 completes on match #10!
    for match_idx in range(1, 11):
        if match_idx == 9:
            adv_d = client.post(f"/api/careers/{cid}/advance-day", json={"days": 1})
            assert adv_d.status_code == 200
        rk2 = client.post(f"/api/careers/{cid}/ranked", json={"mode": "2v2", "best_of": 1})
        assert rk2.status_code == 200, rk2.text
        sid = rk2.json()["series_id"]

        brief = client.get(f"/api/careers/{cid}/series/{sid}").json()
        assert brief["is_tournament"] is False
        assert brief["map_strike"] is None  # NO Map Striking in Ranked 2v2!
        assert brief["series"]["mode"] == "2v2"
        assert client.post(f"/api/careers/{cid}/series/{sid}/map-strike", json={"map_name": "Small Brawlhalla"}).status_code == 400

        res = client.post(
            f"/api/careers/{cid}/series/{sid}/record-game",
            json={"winner_side": 1, "map_name": "Small Brawlhalla", "stocks_remaining": 2, "duration_seconds": 150, "source": "replay"},
        ).json()
        assert res["md10_games"] == match_idx
        if match_idx < 10:
            assert res["md10_just_completed"] is False
        else:
            assert res["md10_just_completed"] is True
            assert res["revealed_elo_2v2"] is not None

    # Now duo appears in 2v2 Rankings with official Rank!
    rk_2v2 = client.get(f"/api/careers/{cid}/rankings?sort_by_2v2=elo_2v2&page=1&page_size=50").json()
    assert rk_2v2["total_2v2"] >= 50
    assert rk_2v2["user_duo_status"]["md10_completed"] is True
    assert rk_2v2["user_duo_status"]["rank_2v2"] is not None
    assert rk_2v2["duos_2v2"][0]["rank_info"]["icon_url"].startswith("/assets/")

    # 4. Switching Duo Partner MUST reset MD10 back to 0/10!
    hub = client.get(f"/api/careers/{cid}/duos").json()
    willing = next(c for c in hub["candidates"] if c["likely_accepts"])
    inv = client.post(f"/api/careers/{cid}/duos/invite", json={"target_player_id": willing["id"]}).json()
    assert inv["accepted"] is True
    dash_after_switch = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_after_switch["active_duo"]["md10_completed"] is False
    assert dash_after_switch["active_duo"]["md10_games"] == 0

    # 5. Advance to Week 2 -> Mandatory Camp Invites sent to Inbox -> Accept both -> 128 (1v1) & 256 (2v2)!
    adv = client.post(f"/api/careers/{cid}/advance-week")
    assert adv.status_code == 200
    assert len(adv.json()["tournament_invites_sent"]) == 2
    launched = _accept_week_camp_invites(client, cid)
    assert len(launched) == 2

    # Verify scalable bracket endpoint (my_path, top16, round) for 128-player Open Cup!
    t1_detail = client.get(f"/api/careers/{cid}/tournaments/{launched[0]}?view=top16").json()
    assert t1_detail["tournament"]["bracket_size"] == 128
    assert t1_detail["tournament"]["total_players_count"] == 128
    assert len(t1_detail["rounds_summary"]) == 7  # 128 SE has 7 rounds (R128..Final)
    assert len(t1_detail["series"]) <= 16  # Top 16 view stays lightweight!

    t2_detail = client.get(f"/api/careers/{cid}/tournaments/{launched[1]}?view=my_path").json()
    assert t2_detail["tournament"]["mode"] == "2v2"
    assert t2_detail["tournament"]["bracket_size"] == 128
    assert t2_detail["tournament"]["total_players_count"] == 256
    assert t2_detail["user_entry"] is not None
    assert len(t2_detail["series"]) >= 1

    # Verify 1-2-1 Map Striking works in Tournament match
    camp_sid = t1_detail["user_entry"]["active_series_id"]
    cbrief = client.get(f"/api/careers/{cid}/series/{camp_sid}").json()
    assert cbrief["is_tournament"] is True
    assert cbrief["map_strike"] is not None
    pool = cbrief["map_strike"]["pool"]
    st1 = client.post(f"/api/careers/{cid}/series/{camp_sid}/map-strike", json={"map_name": pool[0]}).json()["map_strike"]
    rem = [m for m in st1["pool"] if m not in st1["banned"]]
    st2 = client.post(f"/api/careers/{cid}/series/{camp_sid}/map-strike", json={"map_name": rem[0]}).json()["map_strike"]
    assert st2["picked_map"] == rem[1]


def test_v5_org_bootcamps_regional_isolation_originals_lock_sweep_2x_and_secret_prodigy(isolated_db):
    client = TestClient(fastapi_app)

    # 1. Create career in BRZ
    r = client.post(
        "/api/careers",
        json={
            "player_name": "BossVitor",
            "region": "BRZ",
            "main_legend": "Scarlet",
            "archetype": "Rushdown",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]

    # Verify (Secret) Player 101304040 is Wizz (Potential 91 & Priya / Scarlet!)
    with db_mod.get_conn() as conn:
        prodigy = conn.execute(
            "SELECT id, name, overall, potential, main_legend, secondary_legend FROM players WHERE career_id = ? AND brawlhalla_id = 101304040",
            (cid,),
        ).fetchone()
        assert prodigy is not None
        assert prodigy["name"] == "Wizz"
        assert prodigy["potential"] == 91
        assert prodigy["main_legend"] == "Priya"
        assert prodigy["secondary_legend"] == "Scarlet"
        prodigy_start_ovr = prodigy["overall"]

        # Give career plenty of earnings to test ORG creation, upgrades, signing, and bootcamps
        conn.execute("UPDATE careers SET cash = 250000, reputation = 95, fanbase = 18000 WHERE id = ?", (cid,))

    # 2. Verify 2x ELO gain on Ranked MD3 2-0 sweep vs normal 2-1 win!
    from app.engine.elo import compute_elo_delta

    rk_md3 = client.post(f"/api/careers/{cid}/ranked", json={"mode": "1v1", "best_of": 3}).json()
    md3_sid = rk_md3["series_id"]
    with db_mod.get_conn() as conn:
        srow = conn.execute("SELECT p1_a_id, p2_a_id FROM series WHERE id = ?", (md3_sid,)).fetchone()
        e1 = conn.execute("SELECT elo_1v1 FROM players WHERE id = ?", (srow["p1_a_id"],)).fetchone()[0]
        e2 = conn.execute("SELECT elo_1v1 FROM players WHERE id = ?", (srow["p2_a_id"],)).fetchone()[0]
        base_gain, _ = compute_elo_delta(e1, e2, k_factor=24.0, dominance_bonus=1.0)

    client.post(f"/api/careers/{cid}/series/{md3_sid}/record-game", json={"winner_side": 1, "map_name": "Small Brawlhalla", "stocks_remaining": 2, "duration_seconds": 150})
    sweep_res = client.post(f"/api/careers/{cid}/series/{md3_sid}/record-game", json={"winner_side": 1, "map_name": "Small Brawlhalla", "stocks_remaining": 2, "duration_seconds": 140}).json()
    assert sweep_res["series_completed"] is True
    assert sweep_res["sweep_2_0_bonus"] is True
    assert sweep_res["elo_delta_user"] == base_gain * 2

    # 3. Verify Revamped Personal Shop Upgrades exist (12 non-conflicting personal items)
    hub = client.get(f"/api/careers/{cid}/hub").json()
    assert len(hub["upgrades"]) == 12
    fiber_rig = next(u for u in hub["upgrades"] if u["code"] == "fiber_routing_rig")
    buy_res = client.post(f"/api/careers/{cid}/upgrades/{fiber_rig['id']}/buy")
    assert buy_res.status_code == 200

    # 4. Found Own ORG (USD 75,000 initial capital) + Upgrade Structure + Test The Originals Transfer Block!
    c_org = client.post(
        f"/api/careers/{cid}/org/create",
        json={"name": "Valhalla Kings", "tag": "VHK", "color_hex": "#ffd700", "region": "BRZ"},
    )
    assert c_org.status_code == 200
    assert c_org.json()["tag"] == "VHK"

    up_res = client.post(f"/api/careers/{cid}/org/upgrade", json={"pillar": "facility"})
    assert up_res.status_code == 200
    assert up_res.json()["new_level"] == 2

    # Attempt to sign a "The Originals" legend MUST be blocked (400)!
    with db_mod.get_conn() as conn:
        orig_p = conn.execute(
            "SELECT id, name FROM players WHERE career_id = ? AND is_retired_legend = 1 LIMIT 1", (cid,)
        ).fetchone()
        brz_fa = conn.execute(
            "SELECT id, name FROM players WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND organization_id IS NULL AND region = 'BRZ' AND overall BETWEEN 70 AND 78 LIMIT 1",
            (cid,),
        ).fetchone()
    assert orig_p is not None and brz_fa is not None

    blocked = client.post(
        f"/api/careers/{cid}/org/sign",
        json={"target_player_id": orig_p["id"], "prize_cut_pct": 15, "weeks_total": 16},
    )
    assert blocked.status_code == 400
    assert "Originals" in blocked.json()["detail"]

    # Sign regular BRZ player -> succeeds -> verify Same-ORG Duo Synergy!
    signed = client.post(
        f"/api/careers/{cid}/org/sign",
        json={"target_player_id": brz_fa["id"], "prize_cut_pct": 15, "weeks_total": 16},
    ).json()
    assert signed["accepted"] is True

    duo_inv = client.post(f"/api/careers/{cid}/duos/invite", json={"target_player_id": brz_fa["id"]}).json()
    assert duo_inv["accepted"] is True
    assert duo_inv["same_org"] is True
    assert duo_inv["starting_chemistry"] >= 76  # +18 same-org bonus!

    dash_org = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_org["user"]["tagged_name"].startswith("VHK |")
    assert dash_org["active_duo"]["same_org"] is True
    assert dash_org["active_duo"]["chemistry_bot_bonus"] >= 4  # high chem +2 + same_org +2!

    # 5. Pay ORG Bootcamp for signed player to EU + Book Solo Bootcamp to US-E -> Advance to Week 2!
    org_trip = client.post(
        f"/api/careers/{cid}/org/bootcamp",
        json={"target_region": "EU", "weeks": 4, "player_id": brz_fa["id"]},
    )
    assert org_trip.status_code == 200
    assert org_trip.json()["sent_count"] == 1

    solo_trip = client.post(f"/api/careers/{cid}/bootcamp", json={"target_region": "US-E", "weeks": 3})
    assert solo_trip.status_code == 200

    adv = client.post(f"/api/careers/{cid}/advance-week")
    assert adv.status_code == 200
    assert len(adv.json()["tournament_invites_sent"]) == 2
    # Attempting to accept the US-E 2v2 Camp while duo partner is in EU MUST be blocked (400)!
    inb_chk = client.get(f"/api/careers/{cid}/inbox").json()
    inv_2v2 = next(m for m in inb_chk if m["category"] == "tournament_invite" and m["payload"].get("mode") == "2v2" and m["status"] in ("unread", "read"))
    blk_2v2 = client.post(f"/api/careers/{cid}/inbox/{inv_2v2['id']}", json={"action": "accept"})
    assert blk_2v2.status_code == 400 and "EU" in blk_2v2.json()["detail"] and "US-E" in blk_2v2.json()["detail"]
    # Bring ORG duo partner to US-E Bootcamp too -> NOW accepting both US-E 1v1 and 2v2 Camps succeeds cleanly!
    org_sync = client.post(
        f"/api/careers/{cid}/org/bootcamp",
        json={"target_region": "US-E", "weeks": 4, "player_id": brz_fa["id"]},
    )
    assert org_sync.status_code == 200
    launched = _accept_week_camp_invites(client, cid)
    assert len(launched) == 2

    # Because user is on Bootcamp in US-E, Week 2 Regional Open Cup MUST be US-E and contain ONLY US-E/bootcamp entrants!
    with db_mod.get_conn() as conn:
        t1 = conn.execute("SELECT id, name, region FROM tournaments WHERE id = ?", (launched[0],)).fetchone()
        t2 = conn.execute("SELECT id, name, region FROM tournaments WHERE id = ?", (launched[1],)).fetchone()
        assert t1["region"] == "US-E"
        assert "US-E" in t1["name"]
        assert t2["region"] == "US-E"

        foreign_1v1 = conn.execute(
            """
            SELECT COUNT(*) FROM tournament_entries te
            JOIN players p ON p.id = te.player_id
            WHERE te.tournament_id = ? AND p.is_user = 0
              AND p.region != 'US-E' AND COALESCE(p.bootcamp_region, '') != 'US-E'
            """,
            (t1["id"],),
        ).fetchone()[0]
        assert foreign_1v1 == 0

        foreign_2v2 = conn.execute(
            """
            SELECT COUNT(*) FROM tournament_entries te
            JOIN duos d ON d.id = te.duo_id
            JOIN players p1 ON p1.id = d.player1_id
            JOIN players p2 ON p2.id = d.player2_id
            WHERE te.tournament_id = ? AND p1.is_user = 0 AND p2.is_user = 0
              AND ((p1.region != 'US-E' AND COALESCE(p1.bootcamp_region, '') != 'US-E')
                OR (p2.region != 'US-E' AND COALESCE(p2.bootcamp_region, '') != 'US-E'))
            """,
            (t2["id"],),
        ).fetchone()[0]
        assert foreign_2v2 == 0

    # Finish Saturday Sábrawldo #1 then advance past Monday Jan 12 so ORG weekly settlement runs!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE series SET status = 'completed' WHERE career_id = ? AND tournament_id IS NOT NULL", (cid,))
        conn.execute("UPDATE tournaments SET status = 'completed' WHERE career_id = ?", (cid,))
    adv_mon = client.post(f"/api/careers/{cid}/advance-day", json={"days": 3})
    assert adv_mon.status_code == 200
    assert adv_mon.json()["mondays_settled"] == 1

    with db_mod.get_conn() as conn:
        # ORG finance logs MUST record Monday weekly settlement with Taxes (12%), Upkeep & Payroll!
        org_logs = conn.execute("SELECT * FROM org_finance_logs WHERE career_id = ? ORDER BY id DESC", (cid,)).fetchall()
        assert any(l["tax_expense"] > 0 and l["upkeep_expense"] > 0 for l in org_logs)

        # Simulate 10 more weeks of _tick_npc_progression to verify player 101304040 rises significantly faster!
        import random as _rnd
        from app.engine.season import _tick_npc_progression

        for wk in range(3, 15):
            _tick_npc_progression(conn, cid, 1, wk, _rnd.Random(wk + 100), "2026-12-01T12:00:00")
        prodigy_after = conn.execute(
            "SELECT overall FROM players WHERE career_id = ? AND brawlhalla_id = 101304040", (cid,)
        ).fetchone()[0]
        assert prodigy_after >= prodigy_start_ovr + 6, f"Prodigy OVR only went {prodigy_start_ovr} -> {prodigy_after}"


def test_strict_live_valhallan_rules_100_wins_top100_and_camp_avatars(isolated_db):
    """Verifies all 3 Valhallan fixes:
    1) Strictly requires 100+ wins (99 wins at #1 stays Diamond; 100 wins becomes Valhallan)
    2) Dropping out of regional Top 100 immediately demotes to Diamond (ignoring stale api_tier='Valhallan')
    3) Earned Valhallan avatar appears in Camps VS screen, Camps bracket cards, Dashboard, Career Select & Global Ranking!
    """
    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "ValTester",
            "region": "BRZ",
            "main_legend": "Mordex",
            "archetype": "Rushdown",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]

    # 1. Put user at #1 BRZ (3200 ELO) with 99 wins -> MUST still be Diamond!
    with db_mod.get_conn() as conn:
        uid = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (cid,)).fetchone()[0]
        conn.execute("UPDATE players SET elo_1v1 = 3200, wins_1v1 = 99 WHERE id = ?", (uid,))

        # Also force a player ranked outside Top 100 BRZ to have stale api_tier='Valhallan', 200 wins, 2050 ELO
        outside_p = conn.execute(
            """
            SELECT id FROM players
            WHERE career_id = ? AND region = 'BRZ' AND is_user = 0
            ORDER BY elo_1v1 DESC LIMIT 1 OFFSET 140
            """,
            (cid,),
        ).fetchone()
        conn.execute(
            "UPDATE players SET api_tier = 'Valhallan', wins_1v1 = 220, elo_1v1 = 2050 WHERE id = ?",
            (outside_p["id"],),
        )

    dash_99 = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_99["user"]["regional_rank_1v1"] == 1
    assert dash_99["user"]["rank_info"]["tier"] == "Diamond"  # 99 wins is NOT Valhallan!

    # Every player returned by tier=Valhallan MUST have >= 100 wins AND be inside Top 100 of their region!
    val_list = client.get(f"/api/careers/{cid}/rankings?region=BRZ&tier=Valhallan&page=1&page_size=100").json()
    assert val_list["total_1v1"] <= 100
    for p in val_list["players_1v1"]:
        assert p["wins_1v1"] >= 100
        assert p["elo_1v1"] >= 2000
        assert p["id"] != outside_p["id"]  # #141 with stale api_tier='Valhallan' MUST NOT appear!
        assert p["id"] != uid              # 99 wins MUST NOT appear!

    # Confirm the dropped #141 player renders as Diamond (NOT Valhallan) in Rankings
    rk_diamond = client.get(f"/api/careers/{cid}/rankings?region=BRZ&tier=Diamond&page=1&page_size=100").json()
    assert all(p["rank_info"]["tier"] == "Diamond" for p in rk_diamond["players_1v1"])

    # 2. Bump user to 100 wins -> IMMEDIATELY Valhallan across Dashboard, Career Select, Global Rankings, AND Camps!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE players SET wins_1v1 = 100 WHERE id = ?", (uid,))

    dash_100 = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_100["user"]["rank_info"]["tier"] == "Valhallan"
    assert dash_100["user"]["rank_info"]["icon_url"].endswith("Valhallan.webp")

    # Career Select card shows Valhallan
    careers_list = client.get("/api/careers").json()
    assert careers_list[0]["rank_info"]["tier"] == "Valhallan"

    # Global Rankings (region=ALL) shows user as Valhallan
    global_rk = client.get(f"/api/careers/{cid}/rankings?search=ValTester").json()
    assert global_rk["players_1v1"][0]["rank_info"]["tier"] == "Valhallan"

    # 3. Advance to Week 2 -> Accept 1v1 Open Cup #1 invite -> User's Valhallan avatar MUST show in BOTH Bracket AND VS Screen!
    adv = client.post(f"/api/careers/{cid}/advance-week").json()
    assert len(adv["tournament_invites_sent"]) == 2
    launched = _accept_week_camp_invites(client, cid)
    t1_id = launched[0]
    bracket = client.get(f"/api/careers/{cid}/tournaments/{t1_id}?view=my_path").json()
    assert bracket["user_entry"]["rank_icon"].endswith("Valhallan.webp")
    camp_sid = bracket["user_entry"]["active_series_id"]

    # VS Screen inside the Camp MUST show Valhallan avatar for the user!
    vs = client.get(f"/api/careers/{cid}/series/{camp_sid}").json()
    u_fighter = next(p for p in (vs["side1"]["players"] + vs["side2"]["players"]) if p["is_user"])
    assert u_fighter["rank_info"]["tier"] == "Valhallan"
    assert u_fighter["rank_info"]["icon_url"].endswith("Valhallan.webp")

    # 4. If user falls to #150 in BRZ (2050 ELO, 100 wins) -> IMMEDIATELY drops back to Diamond everywhere!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE players SET elo_1v1 = 2050 WHERE id = ?", (uid,))
    dash_dropped = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_dropped["user"]["regional_rank_1v1"] > 100
    assert dash_dropped["user"]["rank_info"]["tier"] == "Diamond"
    vs_dropped = client.get(f"/api/careers/{cid}/series/{camp_sid}").json()
    u_dropped = next(p for p in (vs_dropped["side1"]["players"] + vs_dropped["side2"]["players"]) if p["is_user"])
    assert u_dropped["rank_info"]["tier"] == "Diamond"


def test_v6_ranked_md3_count_rematch_2v2_meta_comp_legend_xp_and_optional_camps(isolated_db):
    """Comprehensive v6 test verifying:
    1) Ranked MD3 counts EVERY individual game in wins/losses, weekly counter, and 2v2 MD10!
    2) Dedicated /ranked/overview endpoint & Rematch (AI Challenge Accept/Decline + User Request).
    3) Exact 2v2 Weapon Meta Tier List (S->D), Spear+Blasters vs Scythe+Rocket Lance synergy,
       Exclusive 2v2 Picks, Partner Pick Requests (accept & refuse), and 'Treino de Legends (Comp)'.
    4) Legend XP & small proficiency bonus (<=1.8), Low Stat XP from Ranked, Medium from Camps,
       and slower/harder Weekly Training curve.
    5) Optional Camps via Mandatory Inbox Invites (blocks advance-week until Accepted or Declined!).
    """
    from app.engine.meta_2v2 import (
        WEAPON_2V2_TIER,
        evaluate_comp_synergy,
        legend_proficiency_bonus,
    )

    # 0. Verify exact Weapon 2v2 Meta Tier List matching user's tier list
    assert {w for w, t in WEAPON_2V2_TIER.items() if t == "S"} == {"Blasters", "Sword", "Chakram", "Spear", "Battle Boots"}
    assert {w for w, t in WEAPON_2V2_TIER.items() if t == "A"} == {"Gauntlets", "Hammer", "Bow", "Axe"}
    assert {w for w, t in WEAPON_2V2_TIER.items() if t == "B"} == {"Orb", "Katars"}
    assert {w for w, t in WEAPON_2V2_TIER.items() if t == "C"} == {"Rocket Lance", "Cannon"}
    assert {w for w, t in WEAPON_2V2_TIER.items() if t == "D"} == {"Greatsword", "Scythe"}

    # Spear + Blasters comp (Ada + Hattori) MUST crush Scythe + Rocket Lance / Greatsword comp (Artemis + Magyar)!
    meta_god = evaluate_comp_synergy("Ada", "Hattori")
    anti_syn = evaluate_comp_synergy("Artemis", "Magyar")
    assert meta_god["comp_tier"] in ("S", "S+")
    assert meta_god["meta_score"] >= 88
    assert anti_syn["meta_score"] <= 60
    assert meta_god["meta_score"] - anti_syn["meta_score"] >= 30
    assert 0.0 < legend_proficiency_bonus(20) <= 1.8

    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "V6Pro",
            "region": "BRZ",
            "main_legend": "Mordex",
            "archetype": "All-Rounder",
            "starting_tier": "gold",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]

    # 1. MD3 1v1 (2-1 win) MUST count +2 wins, +1 loss, +3 daily ranked games!
    d0 = client.get(f"/api/careers/{cid}/dashboard").json()
    w0, l0 = d0["user"]["wins_1v1"], d0["user"]["losses_1v1"]
    assert d0["career"]["ranked_matches_limit"] == 20

    rk1 = client.post(f"/api/careers/{cid}/ranked", json={"mode": "1v1", "best_of": 3}).json()
    sid1 = rk1["series_id"]
    client.post(f"/api/careers/{cid}/series/{sid1}/record-game", json={"winner_side": 1, "map_name": "Small Brawlhalla", "stocks_remaining": 1, "duration_seconds": 170})
    client.post(f"/api/careers/{cid}/series/{sid1}/record-game", json={"winner_side": 2, "map_name": "Small Brawlhalla", "stocks_remaining": 1, "duration_seconds": 180})
    g3 = client.post(f"/api/careers/{cid}/series/{sid1}/record-game", json={"winner_side": 1, "map_name": "Small Brawlhalla", "stocks_remaining": 1, "duration_seconds": 190}).json()
    assert g3["series_completed"] is True
    assert g3["legend_xp"]["legend_name"] == "Mordex"
    assert g3["legend_xp"]["xp"] >= 250  # 3 games of Legend XP!
    assert g3["stat_gains"]["xp_added"]  # Low Stat XP awarded from Ranked!
    assert max(g3["stat_gains"]["xp_added"].values()) < 30.0  # Ranked gives LOW stat XP!

    d1 = client.get(f"/api/careers/{cid}/dashboard").json()
    assert d1["user"]["wins_1v1"] == w0 + 2
    assert d1["user"]["losses_1v1"] == l0 + 1
    assert d1["career"]["ranked_matches_this_week"] == 3

    # 2. MD3 2v2 (2-1 win) MUST advance MD10 by +3 games (not just +1!) AND record +2W/+1L on duo!
    rk2 = client.post(f"/api/careers/{cid}/ranked", json={"mode": "2v2", "best_of": 3}).json()
    sid2 = rk2["series_id"]
    client.post(f"/api/careers/{cid}/series/{sid2}/record-game", json={"winner_side": 1, "map_name": "Small Brawlhalla", "stocks_remaining": 2, "duration_seconds": 160})
    client.post(f"/api/careers/{cid}/series/{sid2}/record-game", json={"winner_side": 2, "map_name": "Small Brawlhalla", "stocks_remaining": 1, "duration_seconds": 175})
    g2_3 = client.post(f"/api/careers/{cid}/series/{sid2}/record-game", json={"winner_side": 1, "map_name": "Small Brawlhalla", "stocks_remaining": 1, "duration_seconds": 180}).json()
    assert g2_3["series_completed"] is True
    assert g2_3["md10_games"] == 3
    d2 = client.get(f"/api/careers/{cid}/dashboard").json()
    assert d2["active_duo"]["wins"] == 2
    assert d2["active_duo"]["losses"] == 1
    assert d2["active_duo"]["md10_games"] == 3
    assert d2["career"]["ranked_matches_this_week"] == 6

    # 3. Ranked Rematch: AI Challenge Accept AND Decline + User Request!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE series SET rematch_status = 'ai_pending', rematch_series_id = NULL WHERE id = ?", (sid1,))
    brief_rem = client.get(f"/api/careers/{cid}/series/{sid1}").json()
    assert brief_rem["rematch"]["ai_offered"] is True
    acc_rem = client.post(f"/api/careers/{cid}/series/{sid1}/rematch/respond", json={"accept": True}).json()
    assert acc_rem["accepted"] is True
    rem_sid = acc_rem["rematch_series_id"]
    assert rem_sid is not None
    rem_brief = client.get(f"/api/careers/{cid}/series/{rem_sid}").json()
    assert rem_brief["rematch"]["is_rematch"] is True
    assert "REVANCHE" in rem_brief["series"]["round_label"]
    # Complete the rematch 2-0 and verify ranked overview lists it!
    client.post(f"/api/careers/{cid}/series/{rem_sid}/record-game", json={"winner_side": 1, "map_name": "Small Brawlhalla", "stocks_remaining": 2, "duration_seconds": 140})
    client.post(f"/api/careers/{cid}/series/{rem_sid}/record-game", json={"winner_side": 1, "map_name": "Small Brawlhalla", "stocks_remaining": 2, "duration_seconds": 145})
    overview = client.get(f"/api/careers/{cid}/ranked/overview").json()
    assert overview["career"]["ranked_matches_limit"] == 20
    assert any(r["id"] == rem_sid and r["is_rematch"] == 1 for r in overview["recent_ranked"])
    assert len(overview["legend_xp_list"]) >= 1

    # Advance 1 day so daily ranked counter resets (8/8) before testing rematch request!
    assert client.post(f"/api/careers/{cid}/advance-day", json={"days": 1}).status_code == 200
    # Also test user calling for rematch when status='none'
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE series SET rematch_status = 'none', rematch_series_id = NULL WHERE id = ?", (rem_sid,))
    req_rem = client.post(f"/api/careers/{cid}/series/{rem_sid}/rematch/request")
    assert req_rem.status_code == 200
    assert "accepted" in req_rem.json()

    # 4. Exclusive 2v2 Legend Pick, Partner Pick Request (accept & refuse), and Treino de Legends (Comp)!
    pick_res = client.post(f"/api/careers/{cid}/duos/user-legend", json={"legend_name": "Ada"}).json()
    assert pick_res["user_legend_2v2"] == "Ada"
    # Verify 1v1 main legend stayed Mordex (independent of 2v2 pick!)
    d_check = client.get(f"/api/careers/{cid}/dashboard").json()
    assert d_check["user"]["main_legend"] == "Mordex"
    assert d_check["active_duo"]["user_legend_2v2"] == "Ada"

    # Partner ALWAYS accepts their own main/secondary or high-synergy weapon match; refuses low-chem off-meta Magyar/Artemis
    duo_hub = client.get(f"/api/careers/{cid}/duos").json()
    assert len(duo_hub["weapon_tierlist"]) == 5
    partner_main = duo_hub["active_duo"]["partner"]["main_legend"]
    acc_p = client.post(f"/api/careers/{cid}/duos/request-partner-legend", json={"legend_name": partner_main}).json()
    assert acc_p["accepted"] is True

    # Lower chemistry & pick an unfamiliar Tier-D comp to verify partner CAN refuse deterministically
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE duos SET chemistry = 15 WHERE id = ?", (duo_hub["active_duo"]["id"],))
    client.post(f"/api/careers/{cid}/duos/user-legend", json={"legend_name": "Mordex"})
    ref_p = client.post(f"/api/careers/{cid}/duos/request-partner-legend", json={"legend_name": "Magyar"}).json()
    partner_weaps = {duo_hub["active_duo"]["partner"]["weapon1"], duo_hub["active_duo"]["partner"]["weapon2"]}
    if partner_main != "Magyar" and duo_hub["active_duo"]["partner"]["secondary_legend"] != "Magyar" and not (partner_weaps & {"Greatsword", "Hammer"}):
        assert ref_p["accepted"] is False
    # Restore Ada as user's exclusive 2v2 legend for Comp Training test below
    client.post(f"/api/careers/{cid}/duos/user-legend", json={"legend_name": "Ada"})

    # Train Comp 2v2 ("Treino de Legends (Comp)")
    comp_before = client.get(f"/api/careers/{cid}/duos").json()["active_duo"]["comp"]["comp_synergy"]
    tr_comp = client.post(f"/api/careers/{cid}/duos/train-comp")
    assert tr_comp.status_code == 200
    assert tr_comp.json()["new_comp_synergy"] > comp_before
    assert tr_comp.json()["legend_xp"]["legend_name"] == "Ada"

    # 5. Optional Camps via Mandatory Inbox Invites!
    adv2 = client.post(f"/api/careers/{cid}/advance-week").json()
    assert adv2["current_date"] == "2026-01-10"
    assert len(adv2["tournament_invites_sent"]) == 2

    # Attempting to advance WITHOUT answering invites MUST FAIL with 400!
    blocked_adv = client.post(f"/api/careers/{cid}/advance-day", json={"days": 1})
    assert blocked_adv.status_code == 400
    assert "Aceitar ou Recusar" in blocked_adv.json()["detail"]

    inbox = client.get(f"/api/careers/{cid}/inbox").json()
    inv_1v1 = next(m for m in inbox if m["category"] == "tournament_invite" and m["payload"]["mode"] == "1v1")
    inv_2v2 = next(m for m in inbox if m["category"] == "tournament_invite" and m["payload"]["mode"] == "2v2")

    # DECLINE 1v1 Camp -> runs NPC-only tournament (NO user entry!)
    dec1 = client.post(f"/api/careers/{cid}/inbox/{inv_1v1['id']}", json={"action": "decline"}).json()
    assert dec1["status"] == "declined"
    t1_npc = client.get(f"/api/careers/{cid}/tournaments/{dec1['tournament_id']}").json()
    assert t1_npc["user_entry"] is None
    assert t1_npc["tournament"]["status"] == "completed"

    # Still blocked because 2v2 invite is unanswered!
    assert client.post(f"/api/careers/{cid}/advance-week").status_code == 400

    # ACCEPT 2v2 Camp -> user enrolled -> simulate user's camp match -> earns MEDIUM Stat XP!
    acc2 = client.post(f"/api/careers/{cid}/inbox/{inv_2v2['id']}", json={"action": "accept"}).json()
    assert acc2["status"] == "accepted"
    t2_detail = client.get(f"/api/careers/{cid}/tournaments/{acc2['tournament_id']}?view=my_path").json()
    assert t2_detail["user_entry"] is not None
    camp_sid = t2_detail["user_entry"]["active_series_id"]

    # Record a 2-0 Camp win and verify Medium Stat XP (>25)
    client.post(f"/api/careers/{cid}/series/{camp_sid}/record-game", json={"winner_side": 1, "map_name": "Small Brawlhalla", "stocks_remaining": 2, "duration_seconds": 160})
    camp_res = client.post(f"/api/careers/{cid}/series/{camp_sid}/record-game", json={"winner_side": 1, "map_name": "Small Brawlhalla", "stocks_remaining": 2, "duration_seconds": 155}).json()
    assert camp_res["series_completed"] is True
    assert max(camp_res["stat_gains"]["xp_added"].values()) >= 6.0  # Medium Stat XP from Camp (v0.17 longevity curve)!

    # Test harder weekly training in Week 2 (Mechanics gives fractional XP rather than instant +6 stats!)
    d_pre_tr = client.get(f"/api/careers/{cid}/dashboard").json()
    stat_sum_before = (
        d_pre_tr["user"]["neutral"] + d_pre_tr["user"]["punish"] + d_pre_tr["user"]["edgeguard"]
    )
    tr_mech = client.post(f"/api/careers/{cid}/train", json={"focus": "mechanics"}).json()
    assert "xp_added" in tr_mech["changes"]
    d_post_tr = client.get(f"/api/careers/{cid}/dashboard").json()
    stat_sum_after = (
        d_post_tr["user"]["neutral"] + d_post_tr["user"]["punish"] + d_post_tr["user"]["edgeguard"]
    )
    assert stat_sum_after - stat_sum_before <= 3  # Slower/harder training curve!

    # Finish remaining user matches in 2v2 camp so advance-week to Week 3 succeeds!
    for _ in range(10):
        t2_now = client.get(f"/api/careers/{cid}/tournaments/{acc2['tournament_id']}?view=my_path").json()
        asid = t2_now["user_entry"]["active_series_id"]
        if not asid:
            break
        client.post(f"/api/careers/{cid}/series/{asid}/simulate-all")

    adv3 = client.post(f"/api/careers/{cid}/advance-day", json={"days": 1})
    assert adv3.status_code == 200
    assert adv3.json()["current_date"] == "2026-01-11"


def test_v7_living_world_pr_seeding_earnings_org_economy_and_editions(isolated_db):
    """Comprehensive v7 Senior GameDev suite verifying:
    1) Living World Simulation across Monday weekly ticks + daily micro-ticks
    2) Power Ranking (PR) Engine & Earnings Leaderboard (NO bot_difficulty field!)
    3) Rebalanced ORG Economy (4-player AND 12-player rosters profitable!)
    4) Authentic Brawlhalla Circuit (NO 'Open Cups'!) with cumulative Editions across years & Kung Foot Arena!
    """
    from app.engine.season import get_season_schedule

    # 1. Verify Official 12-Month Calendar & True Cumulative Edition Numbering across 2026 (S1) & 2027 (S2)!
    sched_s1 = get_season_schedule(1, "BRZ")
    sched_s2 = get_season_schedule(2, "BRZ")
    assert len(sched_s1) >= 40
    assert all("Open Cup" not in ev["name"] for ev in sched_s1)
    assert any("Brawltalha #1" in ev["name"] for ev in sched_s1)
    assert any("Brawltalha #4" in ev["name"] for ev in sched_s1)
    assert any("Brawltalha #5" in ev["name"] for ev in sched_s2)
    assert any("Sábrawldo #1" in ev["name"] for ev in sched_s1)
    assert any("Sábrawldo #9" in ev["name"] for ev in sched_s2)
    assert any("Kung Foot" in ev["name"] and ev["variant"] == "kung_foot" for ev in sched_s1)
    assert any("Crew Battle" in ev["name"] and ev["variant"] == "crew_battle" for ev in sched_s1)
    assert any("ORG Invitational #1" in ev["name"] and ev["tier"] == "org_cup" for ev in sched_s1)
    assert any("BCX" in ev["name"] and "2026" in ev["name"] for ev in sched_s1)
    assert any("BCX" in ev["name"] and "2027" in ev["name"] for ev in sched_s2)

    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "V7Director",
            "region": "BRZ",
            "main_legend": "Ada",
            "archetype": "All-Rounder",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]

    # Check 52-week / 365-day career & initial PR + Earnings Leaderboard (NO bot_difficulty!)
    dash0 = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash0["career"]["max_weeks"] == 52
    assert dash0["career"]["current_date"] == "2026-01-05"
    assert dash0["user"]["pr_score_1v1"] > 0

    rk_pr = client.get(f"/api/careers/{cid}/rankings?sort_by=pr_score_1v1&page=1&page_size=25").json()
    assert "bot_difficulty" not in rk_pr["players_1v1"][0]
    assert rk_pr["players_1v1"][0]["pr_score_1v1"] >= rk_pr["players_1v1"][1]["pr_score_1v1"] > 0

    rk_earn = client.get(f"/api/careers/{cid}/rankings?sort_by=earnings&page=1&page_size=25").json()
    assert rk_earn["players_1v1"][0]["earnings"] >= 50000.0
    assert rk_earn["players_1v1"][0]["earnings"] >= rk_earn["players_1v1"][5]["earnings"]

    # 2. Test Rebalanced ORG Economy: 4-player roster AND 12-player Max Roster MUST BE PROFITABLE!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE careers SET cash = 2000000, reputation = 95, fanbase = 18000 WHERE id = ?", (cid,))
    assert client.post(
        f"/api/careers/{cid}/org/create",
        json={"name": "Ranked Beasts", "tag": "RB", "color_hex": "#a855f7", "region": "BRZ"},
    ).status_code == 200
    assert client.post(f"/api/careers/{cid}/org/upgrade", json={"pillar": "facility"}).status_code == 200  # Nv2 (cap 4)
    assert client.post(f"/api/careers/{cid}/org/upgrade", json={"pillar": "coaching"}).status_code == 200  # Nv2

    with db_mod.get_conn() as conn:
        free_pros = conn.execute(
            """
            SELECT id FROM players
            WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0
              AND organization_id IS NULL AND overall BETWEEN 80 AND 90
            ORDER BY overall DESC LIMIT 12
            """,
            (cid,),
        ).fetchall()
    hired_4 = 0
    for fp in free_pros:
        if hired_4 >= 3:
            break
        res_s = client.post(
            f"/api/careers/{cid}/org/sign",
            json={"target_player_id": fp["id"], "prize_cut_pct": 15, "weeks_total": 16},
        ).json()
        if res_s.get("accepted"):
            hired_4 += 1
    assert hired_4 == 3
    org_dash_4 = client.get(f"/api/careers/{cid}/org").json()
    assert org_dash_4["finances"]["merch_revenue"] > 0
    assert org_dash_4["finances"]["projected_net"] > 0, f"4-player ORG still losing money! {org_dash_4['finances']}"

    for pil in ("facility", "facility", "facility", "marketing", "marketing", "marketing", "marketing", "scouting", "scouting"):
        assert client.post(f"/api/careers/{cid}/org/upgrade", json={"pillar": pil}).status_code == 200
    for fp in free_pros[3:]:
        client.post(
            f"/api/careers/{cid}/org/sign",
            json={"target_player_id": fp["id"], "prize_cut_pct": 15, "weeks_total": 16},
        )
    org_dash_12 = client.get(f"/api/careers/{cid}/org").json()
    assert org_dash_12["finances"]["roster_cap"] == 12
    assert org_dash_12["finances"]["roster_count"] >= 8
    assert org_dash_12["finances"]["projected_net"] > 0, f"Large ORG losing money! {org_dash_12['finances']}"

    # 3. Simulate across ~6 Mondays (~42 days) & verify Living World (ELO changes, ORG signings, PR updates!)
    with db_mod.get_conn() as conn:
        top_elo_snap = {
            r["id"]: (r["elo_1v1"], r["wins_1v1"])
            for r in conn.execute(
                "SELECT id, elo_1v1, wins_1v1 FROM players WHERE career_id = ? AND is_user = 0 ORDER BY elo_1v1 DESC LIMIT 60",
                (cid,),
            ).fetchall()
        }

    total_signings = 0
    total_sim_players = 0
    mondays_seen = 0
    while mondays_seen < 6:
        inbox_now = client.get(f"/api/careers/{cid}/inbox").json()
        for m in inbox_now:
            if m["category"] == "tournament_invite" and m["status"] in ("unread", "read"):
                client.post(f"/api/careers/{cid}/inbox/{m['id']}", json={"action": "decline"})
        adv = client.post(f"/api/careers/{cid}/advance-day", json={"days": 7}).json()
        mondays_seen += adv.get("mondays_settled", 0)
        ws = adv.get("world_sim", {})
        total_signings += ws.get("signings", 0)
        total_sim_players += ws.get("players_simulated", 0)

    assert total_sim_players >= 10000
    assert total_signings >= 5

    with db_mod.get_conn() as conn:
        changed_top = 0
        for pid, (old_elo, old_w) in top_elo_snap.items():
            cur = conn.execute("SELECT elo_1v1, wins_1v1 FROM players WHERE id = ?", (pid,)).fetchone()
            if cur["elo_1v1"] != old_elo or cur["wins_1v1"] != old_w:
                changed_top += 1
        assert changed_top >= 45

        # 4. Verify PR-Based Seeding on Spring Championship '26 — 1v1 (2026-04-25)!
        uid = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (cid,)).fetchone()[0]
        conn.execute(
            "UPDATE players SET pr_recent_1v1 = 3500.0, circuit_points_1v1 = 2200, titles_1v1 = 5, elo_1v1 = 1900 WHERE id = ?",
            (uid,),
        )
        conn.execute("UPDATE inbox_messages SET status = 'declined' WHERE career_id = ? AND category = 'tournament_invite'", (cid,))
        conn.execute("UPDATE careers SET career_date = '2026-04-19' WHERE id = ?", (cid,))

    # Cross Monday Apr 20 (recalculates PR!) -> stop on Sat Apr 25 (Spring Championship '26 — 1v1!)
    adv_win = client.post(f"/api/careers/{cid}/advance-day", json={"skip_to_event": True}).json()
    assert adv_win["current_date"] == "2026-04-25"
    assert any("Spring Championship '26" in inv["name"] for inv in adv_win["tournament_invites_sent"])

    tids_win = _accept_week_camp_invites(client, cid)
    t_win = client.get(f"/api/careers/{cid}/tournaments/{tids_win[0]}?view=my_path").json()
    assert t_win["user_entry"]["seed"] == 1  # Dominant PR beats low 1900 ELO!

    # 5. Jump to Eternal Sports Kung Foot Championship 2026 (2026-06-27 — 2v2 ONLY, Kung Foot Arena, NO Map Striking!)
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE series SET status = 'completed' WHERE career_id = ? AND tournament_id IS NOT NULL", (cid,))
        conn.execute("UPDATE tournaments SET status = 'completed' WHERE career_id = ?", (cid,))
        conn.execute("UPDATE careers SET career_date = '2026-06-25' WHERE id = ?", (cid,))
    adv_kf = client.post(f"/api/careers/{cid}/advance-day", json={"skip_to_event": True}).json()
    assert adv_kf["current_date"] == "2026-06-27"
    assert len(adv_kf["tournament_invites_sent"]) == 1
    assert "Kung Foot" in adv_kf["tournament_invites_sent"][0]["name"]
    assert adv_kf["tournament_invites_sent"][0]["mode"] == "2v2"

    kf_tids = _accept_week_camp_invites(client, cid)
    kf_detail = client.get(f"/api/careers/{cid}/tournaments/{kf_tids[0]}?view=my_path").json()
    kf_sid = kf_detail["user_entry"]["active_series_id"]
    kf_brief = client.get(f"/api/careers/{cid}/series/{kf_sid}").json()
    assert kf_brief["map_strike"] is None
    assert kf_brief["room_setup"]["suggested_map"] == "Kung Foot Arena"
    assert kf_brief["room_setup"]["game_mode_variant"] == "kung_foot"


def test_v8_daily_calendar_real_2026_dates_skip_to_event_and_monday_settlement(isolated_db):
    """Comprehensive v8 Daily Calendar & Official 2026 Year-in-a-Glance suite verifying:
    1) Morgwyn official portrait asset (`morgwyn.webp`) + exact real 2026 dates from YiaG & Brawltools API
    2) GET /calendar?year=2026&month=2 returns authentic monthly grid + Winter '26 1v1 (Feb 21) & 2v2 (Feb 28)
    3) POST /advance-day: 1-day step (no Monday settlement on Tuesday), skip_to_event stops on exact Camp date,
       target_date crosses Mondays (settling weekly economy) & stops on Eternal Sports Brawlball (Jan 24, Brawlball Arena!)
    4) Year rollover Dec 30, 2026 -> Jan 2, 2027 increments Season 1 -> 2, resets circuit points, rolls cumulative editions!
    5) Non-destructive legacy save migration (season=3, week=1, current_date='') -> 2028-01-03 Monday!
    """
    from app.engine.calendar import resolve_year_events

    # 1. Verify Morgwyn portrait + exact official 2026 dates
    assert get_legend_info("Morgwyn").portrait_file == "morgwyn.webp"
    evs_2026 = {e["event_key"]: e for e in resolve_year_events(2026, "BRZ")}
    assert evs_2026["sabrawldo_1"]["date"] == "2026-01-10"
    assert evs_2026["brawlball_26"]["date"] == "2026-01-24"
    assert evs_2026["winter_1v1"]["date"] == "2026-02-21"
    assert evs_2026["winter_2v2"]["date"] == "2026-02-28"
    assert evs_2026["triples_26"]["date"] == "2026-03-28"
    assert evs_2026["spring_1v1"]["date"] == "2026-04-25"
    assert evs_2026["spring_2v2"]["date"] == "2026-05-02"
    assert evs_2026["midseason_2v2"]["date"] == "2026-06-12"
    assert evs_2026["midseason_1v1"]["date"] == "2026-06-13"
    assert evs_2026["kungfoot_26"]["date"] == "2026-06-27"
    assert evs_2026["summer_1v1"]["date"] == "2026-07-18"
    assert evs_2026["summer_2v2"]["date"] == "2026-07-25"
    assert evs_2026["crews_26"]["date"] == "2026-08-29"
    assert evs_2026["autumn_1v1"]["date"] == "2026-09-19"
    assert evs_2026["autumn_2v2"]["date"] == "2026-09-26"
    assert evs_2026["bcx_2v2"]["date"] == "2026-11-13"
    assert evs_2026["bcx_1v1"]["date"] == "2026-11-14"

    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "CalendarPro",
            "region": "BRZ",
            "main_legend": "Morgwyn",
            "archetype": "All-Rounder",
            "starting_tier": "platinum",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]

    # 2. Verify GET /calendar for February 2026
    cal_feb = client.get(f"/api/careers/{cid}/calendar?year=2026&month=2").json()
    assert cal_feb["current_date"] == "2026-01-05"
    assert cal_feb["view_month"] == 2
    assert cal_feb["view_month_name"] == "Fevereiro"
    assert len(cal_feb["months_summary"]) == 12
    assert len(cal_feb["days"]) in (35, 42)
    feb21 = next(d for d in cal_feb["days"] if d["date"] == "2026-02-21")
    feb28 = next(d for d in cal_feb["days"] if d["date"] == "2026-02-28")
    assert any("Winter Championship '26 — 1v1" in e["name"] for e in feb21["events"])
    assert any("Winter Championship '26 — 2v2" in e["name"] for e in feb28["events"])

    # 3. Daily training + Advance 1 day (Mon Jan 5 -> Tue Jan 6: 0 Mondays settled, daily training resets!)
    assert client.post(f"/api/careers/{cid}/train", json={"focus": "mechanics"}).status_code == 200
    assert client.post(f"/api/careers/{cid}/train", json={"focus": "rest"}).status_code == 400  # Already trained today!
    d1 = client.post(f"/api/careers/{cid}/advance-day", json={"days": 1}).json()
    assert d1["current_date"] == "2026-01-06"
    assert d1["days_advanced"] == 1
    assert d1["mondays_settled"] == 0
    assert client.post(f"/api/careers/{cid}/train", json={"focus": "vod_review"}).status_code == 200  # Unlocked next day!

    # 4. skip_to_event jumps straight from Tue Jan 6 -> Sat Jan 10 (Sábrawldo #1) and sends 2 invites!
    sk1 = client.post(f"/api/careers/{cid}/advance-day", json={"skip_to_event": True}).json()
    assert sk1["current_date"] == "2026-01-10"
    assert sk1["days_advanced"] == 4
    assert sk1["stopped_reason"] == "tournament_invite"
    assert len(sk1["tournament_invites_sent"]) == 2
    # Decline both invites so we can simulate target_date -> Jan 24 (Eternal Sports Brawlball!)
    for m in client.get(f"/api/careers/{cid}/inbox").json():
        if m["category"] == "tournament_invite" and m["status"] in ("unread", "read"):
            client.post(f"/api/careers/{cid}/inbox/{m['id']}", json={"action": "decline"})

    # 5. target_date="2026-01-24" crosses TWO Mondays (Jan 12 & Jan 19) and lands on Brawlball!
    bb_adv = client.post(f"/api/careers/{cid}/advance-day", json={"target_date": "2026-01-24"}).json()
    assert bb_adv["current_date"] == "2026-01-24"
    assert bb_adv["mondays_settled"] == 2
    assert len(bb_adv["tournament_invites_sent"]) == 1
    assert "Brawlball" in bb_adv["tournament_invites_sent"][0]["name"]

    bb_tids = _accept_week_camp_invites(client, cid)
    bb_detail = client.get(f"/api/careers/{cid}/tournaments/{bb_tids[0]}?view=my_path").json()
    bb_brief = client.get(f"/api/careers/{cid}/series/{bb_detail['user_entry']['active_series_id']}").json()
    assert bb_brief["map_strike"] is None
    assert bb_brief["room_setup"]["suggested_map"] == "Brawlball Arena"
    assert bb_brief["room_setup"]["game_mode_variant"] == "brawlball"

    # 6. Year Rollover: Dec 30, 2026 -> Jan 2, 2027 increments Season 1 -> 2 & resets circuit points!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE series SET status = 'completed' WHERE career_id = ? AND tournament_id IS NOT NULL", (cid,))
        conn.execute("UPDATE tournaments SET status = 'completed' WHERE career_id = ?", (cid,))
        conn.execute("UPDATE players SET circuit_points_1v1 = 950 WHERE career_id = ?", (cid,))
        conn.execute("UPDATE careers SET career_date = '2026-12-30' WHERE id = ?", (cid,))
    roll = client.post(f"/api/careers/{cid}/advance-day", json={"days": 3}).json()
    assert roll["current_date"] == "2027-01-02"
    assert roll["season"] == 2
    assert roll["season_rolled"] is True
    dash_2027 = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_2027["user"]["circuit_points_1v1"] == 0

    # 7. Legacy Save Migration Check (simulating Flappp at Season 3, Week 1 with empty career_date -> 2028-01-03!)
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE careers SET season = 3, week = 1, career_date = '' WHERE id = ?", (cid,))
        db_mod._run_migrations(conn)
        migrated_date = conn.execute("SELECT career_date FROM careers WHERE id = ?", (cid,)).fetchone()[0]
    assert migrated_date == "2028-01-03"


def test_v9_dedup_levels_gold_name_major_badges_brawlchemist_and_org_colors(isolated_db):
    """Comprehensive v9 suite verifying:
    1) Anti-clone & anti-impersonator guards (ZERO cross-server dupes, merged alt-nicks, honest Shira=89 EU-only!)
    2) Real Account/Legend Levels + Lv.100 Golden Name ('nomezinho dourado') for BOTH NPCs AND User!
    3) Historical & live-awarded BCX / Midseason 1v1 & 2v2 Champion Badges!
    4) Dynamic Brawlchemist 2v2 Weapon Meta + Pro Pick adaptation!
    5) Expanded ORG Custom Color picker (create + live PATCH /org/color)!
    """
    from app.data.legends import hero_id_to_legend_name
    from app.data.pr_2026 import match_pr_profile
    from app.data.pro_enrichment import deduplicate_and_enrich_master_data, sanitize_player_name
    from app.engine.meta_2v2 import award_legend_xp, xp_required_for_level

    # 1. Verify exact official Brawlhalla API legend_id mapping (42=Kaya, 63=Tezca, 65=Imugi, 73=Morgwyn)
    assert hero_id_to_legend_name(41) == "Isaiah"
    assert hero_id_to_legend_name(42) == "Kaya"
    assert hero_id_to_legend_name(17) == "Red Raptor"
    assert hero_id_to_legend_name(63) == "Tezca"
    assert hero_id_to_legend_name(65) == "Imugi"
    assert hero_id_to_legend_name(73) == "Morgwyn"

    # 2. Verify strict anti-impersonator & anti-clone profile matching
    assert match_pr_profile("BBBalloonBoy", region="SAF", brawlhalla_id=137569915, rating=1581) is None
    assert match_pr_profile("SNS | Godly", region="SAF", brawlhalla_id=109391806, rating=1778) is None
    assert match_pr_profile("shira", region="BRZ", brawlhalla_id=137998072, rating=2033) is None
    assert match_pr_profile("ACNO", region="MENA", brawlhalla_id=43654346, rating=2359) is None
    assert match_pr_profile("aufrecht melcher", region="BRZ", brawlhalla_id=8851646, rating=2750).canonical_name == "Kyna"
    assert match_pr_profile("agamemnon", region="BRZ", brawlhalla_id=78140092, rating=2620).canonical_name == "V3M_T4NQUIL0"
    shira_eu = match_pr_profile("IRIS | Shira", region="EU", rating=2800)
    assert shira_eu is not None and shira_eu.overall == 89 and shira_eu.region == "EU"

    # 3. Verify deduplicate_and_enrich_master_data collapses cross-server dupes, alt-nicks, smurfs & blank names!
    assert sanitize_player_name("๋", 12345) == "Brawler_12345"
    assert sanitize_player_name("yüz", 5989758) == "yüz"
    mock_players = [
        {"brawlhalla_id": 8851646, "name": "aufrecht melcher", "region": "BRZ", "rating": 2790, "peak_rating": 2800, "wins": 180, "losses": 60, "tier": "Valhallan", "region_rank": 3, "overall": 88, "potential": 90, "main_legend": "Teros"},
        {"brawlhalla_id": 8851646, "name": "aufrecht melcher", "region": "US-E", "rating": 2400, "peak_rating": 2450, "wins": 40, "losses": 20, "tier": "Diamond", "region_rank": 50, "overall": 82, "potential": 85, "main_legend": "Teros"},
        {"brawlhalla_id": None, "name": "Kyna", "region": "BRZ", "rating": 2900, "peak_rating": 2950, "wins": 115, "losses": 24, "tier": "Valhallan", "region_rank": 4, "overall": 94, "potential": 96, "main_legend": "Teros"},
        {"brawlhalla_id": 75425365, "name": "IRIS | Manji", "region": "BRZ", "rating": 2633, "peak_rating": 2700, "wins": 220, "losses": 150, "tier": "Valhallan", "region_rank": 9, "overall": 92, "potential": 92, "main_legend": "Mordex"},
        {"brawlhalla_id": 17136381, "name": "Legion | M4nji", "region": "BRZ", "rating": 2710, "peak_rating": 2760, "wins": 190, "losses": 120, "tier": "Valhallan", "region_rank": 10, "overall": 93, "potential": 93, "main_legend": "Mordex"},
        {"brawlhalla_id": 137569915, "name": "BBBalloonBoy", "region": "SAF", "rating": 1581, "peak_rating": 1632, "wins": 35, "losses": 33, "tier": "Gold 4", "region_rank": 900, "overall": 99, "potential": 99, "main_legend": "Diana"},
        {"brawlhalla_id": 9999991, "name": "๋", "region": "US-E", "rating": 2400, "peak_rating": 2420, "wins": 110, "losses": 80, "tier": "Valhallan", "region_rank": 40, "overall": 82, "potential": 85, "main_legend": "Wu Shang"},
    ]
    mock_teams = [
        {"region": "BRZ", "p1_id": 17136381, "p1_name": "Legion | M4nji", "p2_id": 8851646, "p2_name": "aufrecht melcher", "rating": 2750, "peak_rating": 2800, "wins": 100, "losses": 40, "tier": "Valhallan"},
    ]
    mock_levels = {
        "8851646": {"account_level": 100, "main_legend": "Teros", "main_legend_level": 100, "secondary_legend": "Bödvar", "secondary_legend_level": 100, "lv100_legends": ["Teros", "Bödvar"], "legend_levels": {"Teros": 100, "Ada": 36}},
        "75425365": {"account_level": 100, "main_legend": "Ulgrim", "main_legend_level": 100, "secondary_legend": "Jaeyun", "secondary_legend_level": 100, "lv100_legends": ["Ulgrim", "Jaeyun"], "legend_levels": {"Ulgrim": 100}},
    }
    clean_p, clean_t, st = deduplicate_and_enrich_master_data(mock_players, mock_teams, bt_cache={}, levels_cache=mock_levels)
    bhs = [p["brawlhalla_id"] for p in clean_p if p.get("brawlhalla_id") is not None]
    assert len(bhs) == len(set(bhs))  # ZERO duplicate brawlhalla_id!
    kynas = [p for p in clean_p if p["name"] == "Kyna"]
    assert len(kynas) == 1
    assert kynas[0]["main_legend"] == "Ada" and kynas[0]["main_legend_level"] == 36
    assert kynas[0]["bcx_titles_2v2"] == 1 and kynas[0]["midseason_titles_1v1"] == 1 and kynas[0]["midseason_titles_2v2"] == 2
    manjis = [p for p in clean_p if "m4nji" in p["name"].lower() or "manji" in p["name"].lower()]
    assert len(manjis) == 1 and manjis[0]["brawlhalla_id"] == 75425365
    saf_imp = next(p for p in clean_p if p.get("brawlhalla_id") == 137569915)
    assert saf_imp["overall"] <= 68  # Impersonator strictly demoted!
    blank_fixed = next(p for p in clean_p if p.get("brawlhalla_id") == 9999991)
    assert blank_fixed["name"] == "Brawler_9999991"
    assert clean_t[0]["p1_name"] == "M4nji" and clean_t[0]["p2_name"] == "Kyna"

    # 4. API End-to-End Test: Golden Name Lv.100 (User & NPC), BCX/Midseason Badges, Brawlchemist Meta & ORG Colors!
    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "V9Legend",
            "region": "BRZ",
            "main_legend": "Scarlet",
            "archetype": "All-Rounder",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]

    # Rankings exposes account_level, main_legend_level, is_gold_name & champion_badges!
    rk = client.get(f"/api/careers/{cid}/rankings?sort_by=overall&page=1&page_size=25").json()
    top_row = rk["players_1v1"][0]
    assert "account_level" in top_row and "main_legend_level" in top_row and "is_gold_name" in top_row
    assert "champion_badges" in top_row
    assert any(
        (p["champion_badges"]["bcx_1v1"] + p["champion_badges"]["bcx_2v2"] + p["champion_badges"]["midseason_1v1"] + p["champion_badges"]["midseason_2v2"]) > 0
        for p in rk["players_1v1"]
    )
    # 2v2 Rankings also includes gold name & champion badges on p1 & p2!
    assert "p1_is_gold_name" in rk["duos_2v2"][0] and "p1_champion_badges" in rk["duos_2v2"][0]

    # User levels Scarlet to Lv. 100 -> IMMEDIATELY unlocks Golden Name across Dashboard, Ranked, Rankings & Matchday VS!
    with db_mod.get_conn() as conn:
        uid = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (cid,)).fetchone()[0]
        xp_res = award_legend_xp(conn, cid, uid, "Scarlet", xp_gain=xp_required_for_level(100) + 50, count_game=True, won=True)
        assert xp_res["level"] == 100 and xp_res["is_gold_name"] is True
        # Also simulate winning a BCX 1v1 & Midseason 2v2 badge directly on user
        conn.execute("UPDATE players SET bcx_titles_1v1 = 1, midseason_titles_2v2 = 1 WHERE id = ?", (uid,))

    dash = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash["user"]["is_gold_name"] is True
    assert dash["user"]["main_legend_level"] == 100
    assert dash["user"]["champion_badges"]["bcx_1v1"] == 1
    assert dash["user"]["champion_badges"]["midseason_2v2"] == 1

    # Start Ranked 1v1 match and confirm Matchday VS returns User's Golden Name + Champion Badges!
    sid = client.post(f"/api/careers/{cid}/ranked", json={"mode": "1v1", "best_of": 1}).json()["series_id"]
    brief = client.get(f"/api/careers/{cid}/series/{sid}").json()
    user_fighter = next(p for p in brief["side1"]["players"] + brief["side2"]["players"] if p["is_user"])
    assert user_fighter["is_gold_name"] is True
    assert user_fighter["main_legend_level"] == 100
    assert user_fighter["champion_badges"]["bcx_1v1"] == 1

    # Dynamic Brawlchemist 2v2 Meta sync endpoint + weapons_detail!
    duo_hub = client.get(f"/api/careers/{cid}/duos").json()
    assert len(duo_hub["weapon_tierlist"]) == 5
    assert "weapons_detail" in duo_hub["weapon_tierlist"][0]
    assert len(duo_hub["top_meta_legends"]) >= 5
    sync_meta = client.post(f"/api/careers/{cid}/meta/refresh-brawlchemist")
    assert sync_meta.status_code == 200
    assert sync_meta.json()["ok"] is True
    assert sync_meta.json()["pros_shifted"] >= 1

    # Expanded ORG Colors: create ORG + live PATCH /org/color + invalid hex rejection!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE careers SET cash = 200000 WHERE id = ?", (cid,))
    assert client.post(
        f"/api/careers/{cid}/org/create",
        json={"name": "Valhalla Prime", "tag": "VHP", "color_hex": "#14b8a6", "region": "BRZ"},
    ).status_code == 200
    patch_ok = client.patch(f"/api/careers/{cid}/org/color", json={"color_hex": "#ec4899"})
    assert patch_ok.status_code == 200 and patch_ok.json()["color_hex"] == "#ec4899"
    assert client.patch(f"/api/careers/{cid}/org/color", json={"color_hex": "invalid"}).status_code == 400
    org_after = client.get(f"/api/careers/{cid}/org").json()
    assert org_after["org"]["color_hex"] == "#ec4899"


def test_v10_orgs_increased_recent_mains_and_smurf_filter(isolated_db):
    """
    Verifies EVERY v10 requirement end-to-end:
      1) Anti-Smurf/Bot filter (<Lv.40 in Top 500 like 'i think' excluded; protects high-games vets & verified PR pros).
      2) Recent 2026 Mains applied on master dataset (yüz=Ember, lores=Ada, Kyna=Ada, V3M=Petra, Wess=Priya).
      3) ORGs Increased: Per-player ROI, Live Position Tracking, Camp Enrollment verification & toggle,
         Individual Goals (Camp Top + Monthly ELO), Dynamic Potential growth, Expiring Contract Inbox Email + Renewal,
         Main Change Requests (1v1 & 2v2), ORG Duo Trials ('trial' -> Camp -> 'official'), and Organic Same-ORG Duos!
    """
    from app.data.pro_enrichment import is_suspected_bot_or_smurf
    from app.engine.season import launch_single_tournament
    from app.engine.world_sim import _simulate_same_org_duo_formation
    import json
    import random

    # 1. Anti-Smurf/Bot Filter Unit Assertions
    assert is_suspected_bot_or_smurf(
        "i think", 2421, 55, {"raw_account_level": 6, "total_games": 143}, is_verified_pr=False
    ) is True
    assert is_suspected_bot_or_smurf(
        "XVISmurf8683", 2150, 220, {"raw_account_level": 18, "total_games": 310}, is_verified_pr=False
    ) is True
    # Protect cross-progression veterans with thousands of games!
    assert is_suspected_bot_or_smurf(
        "Ahmet_", 2650, 12, {"raw_account_level": 16, "total_games": 54781}, is_verified_pr=False
    ) is False
    # Protect verified PR pros regardless of alt account level
    assert is_suspected_bot_or_smurf(
        "Kyna", 2800, 4, {"raw_account_level": 20, "total_games": 200}, is_verified_pr=True
    ) is False

    # 2. Verify master_rankings.json has Recent 2026 Mains & 'i think' excluded!
    master_p = json.loads((Path(__file__).resolve().parents[2] / "data" / "master_rankings.json").read_text(encoding="utf-8"))
    by_bh = {p.get("brawlhalla_id"): p for p in master_p["players"]}
    assert 133116115 not in by_bh  # 'i think' Lv.6 smurf excluded!
    assert by_bh[5989758]["main_legend"] == "Ember"   # yüz -> Ember
    assert by_bh[9144432]["main_legend"] == "Ada"     # lores -> Ada
    assert by_bh[8851646]["main_legend"] == "Ada"     # Kyna -> Ada
    assert by_bh[2277541]["main_legend"] == "Priya"   # Wess -> Priya
    assert by_bh[78140092]["main_legend"] == "Petra"  # V3M_T4NQUIL0 -> Petra

    # 3. Full API E2E for ORGs Increased
    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "OrgBossV10",
            "region": "BRZ",
            "main_legend": "Ada",
            "archetype": "All-Rounder",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]

    # Fund career & create ORG + upgrade Facility & Coaching for room/acceptance
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE careers SET cash = 500000 WHERE id = ?", (cid,))
    assert client.post(
        f"/api/careers/{cid}/org/create",
        json={"name": "Apex Valhalla", "tag": "AVH", "color_hex": "#ffd700", "region": "BRZ"},
    ).status_code == 200
    assert client.post(f"/api/careers/{cid}/org/upgrade", json={"pillar": "facility"}).status_code == 200
    assert client.post(f"/api/careers/{cid}/org/upgrade", json={"pillar": "coaching"}).status_code == 200
    assert client.post(f"/api/careers/{cid}/org/upgrade", json={"pillar": "coaching"}).status_code == 200

    # Pick 2 signable BRZ prospects (OVR 76-84) so signing succeeds reliably & Dynamic Potential applies!
    with db_mod.get_conn() as conn:
        org_id = conn.execute("SELECT id FROM organizations WHERE career_id = ? AND is_user_owned = 1", (cid,)).fetchone()[0]
        conn.execute("UPDATE organizations SET prestige = 82 WHERE id = ?", (org_id,))
        prospects = conn.execute(
            """
            SELECT id, name, main_legend, overall, potential, elo_1v1
            FROM players
            WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0
              AND organization_id IS NULL AND region = 'BRZ' AND overall BETWEEN 74 AND 83
            ORDER BY overall DESC LIMIT 2
            """,
            (cid,),
        ).fetchall()
        assert len(prospects) == 2
        p_a, p_b = dict(prospects[0]), dict(prospects[1])

    s1 = client.post(f"/api/careers/{cid}/org/sign", json={"target_player_id": p_a["id"], "prize_cut_pct": 15, "weeks_total": 12}).json()
    s2 = client.post(f"/api/careers/{cid}/org/sign", json={"target_player_id": p_b["id"], "prize_cut_pct": 15, "weeks_total": 12}).json()
    assert s1["accepted"] is True and s2["accepted"] is True

    # Check Dashboard ROI, Live Positions, Camp Enrollment & Next Camp!
    org_dash = client.get(f"/api/careers/{cid}/org").json()
    assert "total_roster_roi" in org_dash and org_dash["total_roster_roi"]["cost"] > 0
    assert org_dash["next_upcoming_camp"] is not None
    ra = next(x for x in org_dash["roster"] if x["id"] == p_a["id"])
    rb = next(x for x in org_dash["roster"] if x["id"] == p_b["id"])
    assert ra["regional_rank_1v1"] >= 1 and ra["global_rank_1v1"] >= 1 and ra["pr_rank_region_1v1"] >= 1
    assert ra["org_cost_paid"] > 0 and ra["camp_auto_enroll"] is True

    # Toggle Camp Enrollment: REST p_a (camp_auto_enroll=False), keep p_b ENROLLED -> run 1v1 Camp!
    tog = client.post(f"/api/careers/{cid}/org/camp-enrollment", json={"target_player_id": p_a["id"], "enrolled": False})
    assert tog.status_code == 200 and tog.json()["camp_auto_enroll"] is False

    with db_mod.get_conn() as conn:
        tid_1v1 = launch_single_tournament(conn, cid, mode="1v1", include_user=False, event_date="2026-01-10")
        entry_pids = {
            r[0]
            for r in conn.execute("SELECT player_id FROM tournament_entries WHERE tournament_id = ?", (tid_1v1,)).fetchall()
        }
        assert p_a["id"] not in entry_pids  # Rested ORG player strictly excluded!
        assert p_b["id"] in entry_pids      # Enrolled ORG player included!
        camp_logs_b = conn.execute(
            "SELECT * FROM org_player_camp_results WHERE career_id = ? AND player_id = ?", (cid, p_b["id"])
        ).fetchall()
        assert len(camp_logs_b) >= 1        # Camp placement & ORG cut tracked!

    # Re-enroll p_a for 2v2 trial below!
    assert client.post(f"/api/careers/{cid}/org/camp-enrollment", json={"target_player_id": p_a["id"], "enrolled": True}).status_code == 200

    # Set Individual Goals (camp_top + monthly_elo) & verify Monthly ELO Goal Achievement + Dynamic Potential!
    g_camp = client.post(f"/api/careers/{cid}/org/goals", json={"target_player_id": p_b["id"], "goal_type": "camp_top", "target_value": 16})
    g_elo = client.post(f"/api/careers/{cid}/org/goals", json={"target_player_id": p_a["id"], "goal_type": "monthly_elo", "target_value": 1500})
    assert g_camp.status_code == 200 and g_elo.status_code == 200

    # Request Main Change (1v1 & 2v2): use p_a's own main / shared weapon legend so acceptance is deterministic!
    with db_mod.get_conn() as conn:
        pa_row = conn.execute("SELECT main_legend, weapon1, weapon2, potential FROM players WHERE id = ?", (p_a["id"],)).fetchone()
        pot_before = int(pa_row["potential"])
        # Also set p_a contract to 3 weeks remaining so Monday settlement fires Expiring Contract Email!
        conn.execute(
            "UPDATE contracts SET weeks_remaining = 3, renewal_alert_sent = 0 WHERE career_id = ? AND player_id = ? AND status = 'active'",
            (cid, p_a["id"]),
        )
    mc1 = client.post(f"/api/careers/{cid}/org/request-main", json={"target_player_id": p_a["id"], "mode": "1v1", "requested_legend": pa_row["main_legend"]}).json()
    assert mc1["accepted"] is True
    mc2 = client.post(f"/api/careers/{cid}/org/request-main", json={"target_player_id": p_a["id"], "mode": "2v2", "requested_legend": pa_row["main_legend"]}).json()
    assert mc2["accepted"] is True

    # Advance to Monday (2026-01-12) so weekly ORG tick runs:
    #   - Evaluates monthly_elo goal -> achieved + Dynamic Potential +1!
    #   - Sends Expiring Contract Email (category = 'org_contract_expiring')!
    #   - Credits per-player weekly merch ROI!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE careers SET career_date = '2026-01-11' WHERE id = ?", (cid,))
    adv_mon = client.post(f"/api/careers/{cid}/advance-day", json={"days": 1})
    assert adv_mon.status_code == 200

    inbox = client.get(f"/api/careers/{cid}/inbox").json()
    exp_msg = next((m for m in inbox if m["category"] == "org_contract_expiring" and m["payload"].get("player_id") == p_a["id"]), None)
    assert exp_msg is not None

    # Renew contract directly from the Inbox email!
    ren_inbox = client.post(f"/api/careers/{cid}/inbox/{exp_msg['id']}", json={"action": "accept"}).json()
    assert ren_inbox["status"] == "accepted" and ren_inbox["new_weeks_remaining"] >= 16

    # Also test direct POST /org/renew endpoint on p_b!
    ren_direct = client.post(f"/api/careers/{cid}/org/renew", json={"target_player_id": p_b["id"], "weeks_total": 12, "prize_cut_pct": 15}).json()
    assert ren_direct["accepted"] is True and ren_direct["new_weeks_remaining"] >= 20

    # Verify Dynamic Potential + Goal Achievement + Weekly Merch ROI on p_a!
    org_dash2 = client.get(f"/api/careers/{cid}/org").json()
    ra2 = next(x for x in org_dash2["roster"] if x["id"] == p_a["id"])
    assert ra2["potential"] >= pot_before + 1
    assert ra2["potential_growth_org"] >= 1
    assert ra2["org_revenue_generated"] > 0
    assert any(g["goal_type"] == "monthly_elo" and g["status"] == "achieved" for g in ra2["goals"])

    # ORG Duo Trial ('EM TESTE' -> MUST stay 'trial' before playing 1 Camp even if ELO target met -> plays 2v2 Camp -> graduates to 'DUO OFICIAL'!)
    tr_res = client.post(
        f"/api/careers/{cid}/org/duo-trials",
        json={"player1_id": p_a["id"], "player2_id": p_b["id"], "goal_type": "elo", "goal_target": 1600},
    ).json()
    assert tr_res["accepted"] is True
    trial_id = tr_res["trial_id"]
    duo_id = tr_res["duo_id"]

    with db_mod.get_conn() as conn:
        d_state = conn.execute("SELECT trial_status FROM duos WHERE id = ?", (duo_id,)).fetchone()
        assert d_state["trial_status"] == "trial"
        # Launch 2v2 Camp -> trial duo prioritized into bracket -> plays 1st Camp -> hits ELO >= 1600 + >=1 Camp -> GRADUATES TO OFFICIAL!
        tid_2v2 = launch_single_tournament(conn, cid, mode="2v2", include_user=False, event_date="2026-01-10")
        assert tid_2v2 is not None
        tr_after = conn.execute("SELECT status, camps_played, best_camp_placement FROM org_duo_trials WHERE id = ?", (trial_id,)).fetchone()
        assert tr_after["camps_played"] >= 1
        assert tr_after["best_camp_placement"] is not None
        assert tr_after["status"] == "official"
        d_after = conn.execute("SELECT trial_status, chemistry FROM duos WHERE id = ?", (duo_id,)).fetchone()
        assert d_after["trial_status"] == "official"
        assert d_after["chemistry"] >= 80

    # Verify organic Same-ORG Duo Formation works in world_sim!
    with db_mod.get_conn() as conn:
        formed = _simulate_same_org_duo_formation(
            conn, cid, season=1, week=3, rng=random.Random(42), now="2026-01-19T12:00:00", event_date="2026-01-19"
        )
        assert formed >= 1


def test_v11_box_score_reset_spam_multi_duo_profiles_titles_friends_and_updater(isolated_db, tmp_path, monkeypatch):
    """
    Verifies all v11 features end-to-end:
      1. Simulated match Box Score (DMG Dealt/Taken + KOs/falls consistent with result & stocks in 1v1 and 2v2, summed across series)
      2. Semi-Annual Ranked Soft Reset (Jun 16 Post-Midseason & Nov 18 Post-BCX): ~60% ELO loss above 1000 + fresh MD10 (1v1 & 2v2)
      3. Raised daily Ranked limit (20) + Spammar Ranked batch simulator returning full match list
      4. Multi-duo Ranked 2v2 with completely separate Team ELOs + real MD10 starting at 1500 + Individual 2v2 ELO strictly shown ONLY post-match!
      5. Player Profiles for User & ALL NPCs, Trophies, Official Titles ONLY from Official Camps (NOT community cups!), and Equip Title
      6. FACEIT-Style Friends System (Online/Offline, +12 chemistry boost, 1-click Play 2v2)
      7. Save-Safe Auto-Updater (WAL-safe backup, semver check, config persistence)
    """
    import app.updater as updater_mod
    from app.engine.profiles import award_official_titles_for_tournament, build_official_title_spec
    from app.updater import is_newer_version

    monkeypatch.setattr(updater_mod, "DB_PATH", isolated_db)
    monkeypatch.setattr(updater_mod, "BACKUPS_DIR", tmp_path / "backups")
    monkeypatch.setattr(updater_mod, "BASE_DIR", tmp_path)

    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "V11Champion",
            "region": "BRZ",
            "main_legend": "Ada",
            "archetype": "Rushdown",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]

    # 1. Verify Individual 2v2 ELO is STRICTLY HIDDEN in dashboard, rankings, and profile!
    dash0 = client.get(f"/api/careers/{cid}/dashboard").json()
    uid = dash0["user"]["id"]
    assert "elo_2v2_individual" not in dash0["user"]
    assert dash0["career"]["ranked_matches_limit"] == 20
    assert dash0["career"]["next_ranked_reset"] is not None

    rk_list = client.get(f"/api/careers/{cid}/rankings", params={"region": "BRZ", "page_size": 10}).json()
    assert len(rk_list["players_1v1"]) >= 5
    for p in rk_list["players_1v1"]:
        assert "elo_2v2_individual" not in p

    # 2. Simulated 1v1 MD3 Box Score: DMG conservation + KOs matching stocks!
    s1_res = client.post(f"/api/careers/{cid}/ranked", json={"mode": "1v1", "best_of": 3}).json()
    sid_1v1 = s1_res["series_id"]
    sim_all = client.post(f"/api/careers/{cid}/series/{sid_1v1}/simulate-all")
    assert sim_all.status_code == 200
    brief1 = client.get(f"/api/careers/{cid}/series/{sid_1v1}").json()
    assert brief1["series"]["status"] == "completed"
    assert len(brief1["games"]) >= 2
    assert len(brief1["series_box_score"]) == 2
    for g in brief1["games"]:
        ps = g["player_stats"]
        assert len(ps) == 2
        # In 1v1, side 1's damage dealt MUST equal side 2's damage taken (and vice versa)!
        p_s1 = next(x for x in ps if x["side"] == 1)
        p_s2 = next(x for x in ps if x["side"] == 2)
        assert round(p_s1["damage_dealt"]) == round(p_s2["damage_taken"])
        assert round(p_s2["damage_dealt"]) == round(p_s1["damage_taken"])
        winner = p_s1 if g["winner_side"] == 1 else p_s2
        loser = p_s2 if g["winner_side"] == 1 else p_s1
        assert winner["kos"] == 3 and loser["falls"] == 3
        assert winner["falls"] == 3 - g["stocks_remaining"]

    # 3. Multi-duo Ranked 2v2 + Separate Team ELOs + Real MD10 from 1500 + Post-Match Individual 2v2 ELO ONLY!
    camp_duo_before = dash0["active_duo"]
    assert camp_duo_before is not None
    camp_partner_id = camp_duo_before["partner"]["id"]
    # Initial starting duo starts real MD10 from 1500!
    assert camp_duo_before["elo_2v2"] == 1500
    assert camp_duo_before["md10_completed"] is False

    # Pick a second partner (NPC in BRZ different from camp_partner_id) and add as Friend + Extra Ranked Partner!
    with db_mod.get_conn() as conn:
        extra_npc = conn.execute(
            """
            SELECT id, name FROM players
            WHERE career_id = ? AND is_user = 0 AND id != ? AND region = 'BRZ' AND overall BETWEEN 65 AND 82
            ORDER BY ABS(overall - 75) ASC LIMIT 1
            """,
            (cid, camp_partner_id),
        ).fetchone()
        assert extra_npc is not None
        extra_pid = extra_npc["id"]

    # Add Friend -> verify in Friends list & Dashboard!
    fr_add = client.post(f"/api/careers/{cid}/friends/add", json={"target_player_id": extra_pid})
    assert fr_add.status_code == 200
    friends_list = client.get(f"/api/careers/{cid}/friends").json()["friends"]
    assert any(f["player_id"] == extra_pid for f in friends_list)

    # Invite friend as EXTRA Ranked 2v2 partner (does NOT overwrite Camp Duo!)
    inv_rk = client.post(
        f"/api/careers/{cid}/duos/invite", json={"target_player_id": extra_pid, "role": "ranked"}
    ).json()
    assert inv_rk["accepted"] is True
    ov_pre = client.get(f"/api/careers/{cid}/ranked/overview").json()["user_2v2_duos"]
    extra_pre = next(d for d in ov_pre if d["partner"]["id"] == extra_pid)
    assert extra_pre["elo_2v2"] == 1500 and extra_pre["md10_games"] == 0 and extra_pre["md10_completed"] is False

    # Start Ranked 2v2 with extra friend -> verify pre-match hides Individual 2v2 ELO, post-match reveals it!
    rk2_res = client.post(
        f"/api/careers/{cid}/ranked", json={"mode": "2v2", "best_of": 1, "partner_id": extra_pid}
    ).json()
    sid_2v2 = rk2_res["series_id"]
    pre_brief = client.get(f"/api/careers/{cid}/series/{sid_2v2}").json()
    assert pre_brief["post_match_2v2_individual"] is None  # Strictly hidden before completion!
    for f_fighter in pre_brief["side1"]["players"] + pre_brief["side2"]["players"]:
        assert "elo_2v2_individual" not in f_fighter

    assert client.post(f"/api/careers/{cid}/series/{sid_2v2}/simulate-all").status_code == 200
    post_brief = client.get(f"/api/careers/{cid}/series/{sid_2v2}").json()
    assert post_brief["series"]["status"] == "completed"
    assert post_brief["post_match_2v2_individual"] is not None
    assert len(post_brief["post_match_2v2_individual"]) == 4  # All 4 players' Individual 2v2 ELO shown post-match!
    assert len(post_brief["series_box_score"]) == 4

    # Verify Camp Duo kept its OWN untouched separate Team ELO (0 games played, still 1500) while extra duo played 1 game!
    ov_duos = client.get(f"/api/careers/{cid}/ranked/overview").json()["user_2v2_duos"]
    assert len(ov_duos) >= 2
    camp_d = next(d for d in ov_duos if d["partner"]["id"] == camp_partner_id)
    extra_d = next(d for d in ov_duos if d["partner"]["id"] == extra_pid)
    assert camp_d["md10_games"] == 0 and camp_d["is_camp_duo"] is True
    assert extra_d["md10_games"] == 1 and extra_d["is_camp_duo"] is False

    # 4. Spammar Ranked: simulates remaining daily limit in 1 call & returns full per-match list!
    spam_res = client.post(f"/api/careers/{cid}/ranked/spam", json={"mode": "1v1"})
    assert spam_res.status_code == 200
    sp = spam_res.json()
    assert sp["games_played"] >= 10
    assert len(sp["matches"]) == sp["games_played"]
    assert sp["total_damage_dealt"] > 0 and sp["total_kos"] >= 0
    # After spamming the full daily limit, remaining daily games MUST be 0!
    ov_after_spam = client.get(f"/api/careers/{cid}/ranked/overview").json()
    assert ov_after_spam["career"]["ranked_matches_this_week"] == 20

    # 5. Semi-Annual Ranked Soft Reset (Jun 16 Post-Midseason): ~60% ELO loss above 1000 + fresh 1v1 & 2v2 MD10!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE players SET elo_1v1 = 2500, wins_1v1 = 120, losses_1v1 = 40 WHERE id = ?", (uid,))
        conn.execute("UPDATE duos SET elo_2v2 = 2400, md10_games = 10, md10_completed = 1 WHERE id = ?", (camp_d["id"],))
        conn.execute("UPDATE careers SET career_date = '2026-06-15', last_ranked_reset_key = NULL WHERE id = ?", (cid,))
    adv_reset = client.post(f"/api/careers/{cid}/advance-day", json={"days": 1})
    assert adv_reset.status_code == 200
    ar_json = adv_reset.json()
    assert ar_json["ranked_reset"] is not None
    # 1000 + (2500 - 1000) * 0.40 = 1600 (~60% loss above 1000!)
    assert ar_json["ranked_reset"]["old_elo_1v1"] == 2500
    assert ar_json["ranked_reset"]["new_elo_1v1"] == 1600
    dash_post_reset = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_post_reset["user"]["elo_1v1"] == 1600
    assert dash_post_reset["user"]["wins_1v1"] == 0 and dash_post_reset["user"]["losses_1v1"] == 0
    assert dash_post_reset["user"]["md10_1v1_completed"] is False
    assert dash_post_reset["user"]["md10_1v1_games"] == 0
    assert dash_post_reset["active_duo"]["md10_completed"] is False
    assert dash_post_reset["active_duo"]["md10_games"] == 0

    # Play 10 Ranked 1v1 games via Spammar -> 1v1 MD10 completes automatically!
    sp_md10 = client.post(f"/api/careers/{cid}/ranked/spam", json={"mode": "1v1", "count": 10}).json()
    assert sp_md10["games_played"] == 10
    assert any(m["md10_just_completed"] for m in sp_md10["matches"])
    dash_md10_done = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_md10_done["user"]["md10_1v1_completed"] is True

    # 6. Official Circuit Titles ONLY from Official Camps (NOT community cups!) + Player Profiles + Equip Title!
    assert build_official_title_spec("Summer Championship 1v1", "seasonal", "1v1", 1, 2026)[0] == "Summer Winner '26"
    assert build_official_title_spec("Summer Championship 1v1", "seasonal", "1v1", 2, 2026)[0] == "Summer Finalist '26"
    assert build_official_title_spec("BCX World Championship", "bcx", "1v1", 1, 2026)[0] == "BCX World Champion '26"
    assert build_official_title_spec("Brawltalha Cup #1", "community_cup", "1v1", 1, 2026) is None  # Community cups NEVER grant Official Titles!

    # Award an Official Summer Winner '26 title to user and verify Profile + Equip!
    with db_mod.get_conn() as conn:
        t_cur = conn.execute(
            """
            INSERT INTO tournaments (career_id, season, week, event_date, name, tier, mode, format, region, prize_pool, points_pool, status)
            VALUES (?, 1, 28, '2026-07-12', 'Summer Championship 1v1', 'seasonal', '1v1', 'double_elimination', 'BRZ', 25000, 1000, 'completed')
            """,
            (cid,),
        )
        t_id_sum = t_cur.lastrowid
        e_cur = conn.execute(
            "INSERT INTO tournament_entries (tournament_id, seed, player_id, entry_name, final_placement, prize_won, points_won) VALUES (?, 1, ?, 'V11Champion', 1, 10000, 1000)",
            (t_id_sum, uid),
        )
        e_id_sum = e_cur.lastrowid
        t_row = conn.execute("SELECT * FROM tournaments WHERE id = ?", (t_id_sum,)).fetchone()
        entries_rows = conn.execute("SELECT * FROM tournament_entries WHERE tournament_id = ?", (t_id_sum,)).fetchall()
        awarded = award_official_titles_for_tournament(
            conn, t_row, entries_rows, {e_id_sum: (uid, None, True)}, "2026-07-12", "2026-07-12T12:00:00"
        )
        assert awarded >= 1

    u_prof = client.get(f"/api/careers/{cid}/players/{uid}/profile").json()
    assert "elo_2v2_individual" not in u_prof["player"]
    assert any(t["title_text"] == "Summer Winner '26" for t in u_prof["official_titles"])
    eq_res = client.post(f"/api/careers/{cid}/profile/equip-title", json={"title_text": "Summer Winner '26"})
    assert eq_res.status_code == 200 and eq_res.json()["equipped_title"] == "Summer Winner '26"

    # NPC Profile (ALL players have a complete profile + actions + hidden individual 2v2 ELO!)
    npc_prof = client.get(f"/api/careers/{cid}/players/{extra_pid}/profile").json()
    assert npc_prof["player"]["is_user"] is False
    assert npc_prof["relationship"]["is_friend"] is True
    assert "elo_2v2_individual" not in npc_prof["player"]

    # 7. Save-Safe Auto-Updater: semver check + WAL-safe backup + config endpoint!
    assert is_newer_version("v0.12.0-alpha", "0.11.0-alpha") is True
    assert is_newer_version("0.11.0", "0.11.0-alpha") is True
    assert is_newer_version("0.11.0-alpha", "0.11.0-alpha") is False
    bk = client.post("/api/updater/backup")
    assert bk.status_code == 200 and bk.json()["backup"]["filename"].endswith(".db")
    up_st = client.get("/api/updater/status").json()
    assert "alpha" in up_st["current_version"]
    assert len(up_st["backups"]) >= 1

    # 8. Manual Report with full DMG/KOs/Falls -> populates Series Box Score!
    assert client.post(f"/api/careers/{cid}/advance-day", json={"days": 1}).status_code == 200
    man_rk = client.post(f"/api/careers/{cid}/ranked", json={"mode": "1v1", "best_of": 1}).json()
    man_sid = man_rk["series_id"]
    rec_man = client.post(
        f"/api/careers/{cid}/series/{man_sid}/record-game",
        json={
            "winner_side": 1,
            "map_name": "Small Brawlhalla",
            "stocks_remaining": 2,
            "duration_seconds": 165,
            "user_damage_dealt": 540,
            "user_damage_taken": 310,
            "user_kos": 3,
            "user_falls": 1,
            "user_suicides": 0,
            "opp_damage_dealt": 310,
            "source": "manual",
        },
    )
    assert rec_man.status_code == 200
    man_brief = client.get(f"/api/careers/{cid}/series/{man_sid}").json()
    assert len(man_brief["series_box_score"]) == 2
    u_box = next(x for x in man_brief["series_box_score"] if x["is_user"])
    assert u_box["damage_dealt"] == 540 and u_box["damage_taken"] == 310 and u_box["kos"] == 3 and u_box["falls"] == 1

    # 9. Secret HackTools endpoint updates OVR, POT, ELO, Cash & Lv.100 Golden Name!
    hk_res = client.post(
        f"/api/careers/{cid}/profile/hacktools",
        json={
            "overall": 97,
            "potential": 99,
            "elo_1v1": 2950,
            "elo_2v2": 2880,
            "wins_1v1": 140,
            "main_legend_level": 100,
            "cash": 999000,
        },
    )
    assert hk_res.status_code == 200
    hk_prof = client.get(f"/api/careers/{cid}/players/{uid}/profile").json()
    assert hk_prof["player"]["overall"] == 97 and hk_prof["player"]["potential"] == 99
    assert hk_prof["player"]["elo_1v1"] == 2950 and hk_prof["player"]["is_gold_name"] is True
    assert hk_prof["career_stats"]["cash"] == 999000

    # 10. Custom player 86845023 -> Kitsune>"< with Potential 84!
    with db_mod.get_conn() as conn:
        kit = conn.execute(
            "SELECT name, potential FROM players WHERE career_id = ? AND brawlhalla_id = 86845023",
            (cid,),
        ).fetchone()
        assert kit is not None and kit["name"] == 'Kitsune>"<' and kit["potential"] == 84


def test_v12_alpha_bugs_3v3_org_pr_mastery_rename_and_duo_interactions(isolated_db):
    """Comprehensive v12 suite testing ALL 4 Alpha Tester Bug Fixes + ALL new v12 features:
    1) Bug 1: Switching duos returns full nested partner.legend_portrait in /duos
    2) Bug 2: Switching Camp Duo updates user_duo_status W-L cleanly (never stuck on old duo!)
    3) Bug 3: Season Soft Reset zeroes User Peak ELO during MD10 and resets NPC Peak ELOs to new split baseline
    4) Bug 4: Low Team ELO (1620) beating 2600+ opponents gains huge Team ELO (+30..+60) even when Individual ELO is 2900!
    5) ORG PR Ranking (/rankings/orgs)
    6) Legend Mastery Ranking (/rankings/mastery) + ALL NPCs earning Legend XP over time!
    7) Full 3v3 Mode: Trio Hub, Ranked 3v3, Spam 3v3, Trios Ranking, 3v3 Padrão & 3v3 Crew Battle Camps!
    8) Rename ORG Member (/org/rename-member) syncing players, duos & trios!
    9) Official Camp Duo Interactions (train_md3 0/3->3/3, angry_camp ONLY if avg OVR >= 90, celebrate_title, request_new_comp, test_new_pick)!
    """
    from app.engine.duo_interactions import (
        maybe_trigger_daily_duo_interaction,
        trigger_post_camp_duo_interaction,
    )
    from app.engine.elo import apply_series_elo
    from app.engine.season import launch_single_tournament

    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "AlphaV12Pro",
            "region": "BRZ",
            "main_legend": "Hattori",
            "archetype": "Speedster",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]
    dash0 = client.get(f"/api/careers/{cid}/dashboard").json()
    uid = dash0["user"]["id"]

    # --- BUG 1 & BUG 2: Switching duos preserves nested partner & switches W-L cleanly ---
    old_duo = dash0["active_duo"]
    assert old_duo is not None
    old_pid = old_duo["partner"]["id"]
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE duos SET wins = 45, losses = 12, elo_2v2 = 2350, md10_completed = 1 WHERE id = ?", (old_duo["id"],))
        cand_row = conn.execute(
            """
            SELECT id, name FROM players
            WHERE career_id = ? AND is_user = 0 AND id != ? AND region = 'BRZ' AND overall BETWEEN 65 AND 80
            ORDER BY ABS(overall - 74) ASC LIMIT 1
            """,
            (cid, old_pid),
        ).fetchone()
        new_pid = cand_row["id"]

    inv_new = client.post(f"/api/careers/{cid}/duos/invite", json={"target_player_id": new_pid, "role": "camp"}).json()
    assert inv_new["accepted"] is True

    duo_hub = client.get(f"/api/careers/{cid}/duos").json()
    assert len(duo_hub["user_duos"]) >= 2
    for ud in duo_hub["user_duos"]:
        assert ud["partner"] is not None
        assert ud["partner"]["legend_portrait"].startswith("/assets/")
    rk_2v2 = client.get(f"/api/careers/{cid}/rankings").json()
    # Bug 2 check: user_duo_status MUST reflect the NEW Camp Duo (0-0), NOT the old duo (45-12)!
    assert rk_2v2["user_duo_status"]["wins"] == 0 and rk_2v2["user_duo_status"]["losses"] == 0

    # --- BUG 4: Low 2v2 Team ELO (1620) vs High Opponents (2650) with User Ind ELO 2900 -> HUGE Team Gain! ---
    with db_mod.get_conn() as conn:
        new_duo_row = conn.execute(
            "SELECT * FROM duos WHERE career_id = ? AND is_camp_duo = 1 AND (player1_id = ? OR player2_id = ?) LIMIT 1",
            (cid, uid, uid),
        ).fetchone()
        conn.execute("UPDATE players SET elo_2v2_individual = 2920 WHERE id = ?", (uid,))
        conn.execute("UPDATE players SET elo_2v2_individual = 2400 WHERE id = ?", (new_pid,))
        conn.execute(
            "UPDATE duos SET elo_2v2 = 1620, peak_elo_2v2 = 1620, md10_games = 10, md10_completed = 1 WHERE id = ?",
            (new_duo_row["id"],),
        )
        opp_duo = conn.execute(
            "SELECT * FROM duos WHERE career_id = ? AND is_active = 1 AND player1_id != ? AND player2_id != ? ORDER BY elo_2v2 DESC LIMIT 1",
            (cid, uid, uid),
        ).fetchone()
        conn.execute("UPDATE duos SET elo_2v2 = 2650 WHERE id = ?", (opp_duo["id"],))
        conn.execute("UPDATE players SET elo_2v2_individual = 2650 WHERE id IN (?, ?)", (opp_duo["player1_id"], opp_duo["player2_id"]))
        sid_test = conn.execute(
            """
            INSERT INTO series (tournament_id, career_id, mode, bracket_section, round_num, match_order, round_label, best_of,
                                p1_a_id, p1_b_id, p2_a_id, p2_b_id, status, involves_user)
            VALUES (NULL, ?, '2v2', 'ranked', 1, 1, 'Ranked 2v2', 1, ?, ?, ?, ?, 'ready', 1)
            """,
            (cid, uid, new_pid, opp_duo["player1_id"], opp_duo["player2_id"]),
        ).lastrowid
        win_res = apply_series_elo(
            conn, cid, sid_test, "2v2", 1, [uid, new_pid], [opp_duo["player1_id"], opp_duo["player2_id"]],
            1, 0, "ranked", 1, 1, best_of=1,
        )
        assert win_res["elo_delta_user"] >= 35, f"Expected big catch-up gain for 1620 beating 2650, got {win_res['elo_delta_user']}"

        # And losing to 2650 at ~1670 Team ELO should barely drop (NOT -19!)
        sid_loss = conn.execute(
            """
            INSERT INTO series (tournament_id, career_id, mode, bracket_section, round_num, match_order, round_label, best_of,
                                p1_a_id, p1_b_id, p2_a_id, p2_b_id, status, involves_user)
            VALUES (NULL, ?, '2v2', 'ranked', 1, 1, 'Ranked 2v2', 1, ?, ?, ?, ?, 'ready', 1)
            """,
            (cid, uid, new_pid, opp_duo["player1_id"], opp_duo["player2_id"]),
        ).lastrowid
        loss_res = apply_series_elo(
            conn, cid, sid_loss, "2v2", 2, [uid, new_pid], [opp_duo["player1_id"], opp_duo["player2_id"]],
            0, 1, "ranked", 1, 1, best_of=1,
        )
        assert loss_res["elo_delta_user"] >= -8, f"Expected tiny loss for 1670 losing to 2650, got {loss_res['elo_delta_user']}"

    # --- BUG 3: Season Soft Reset clears Peak ELO cleanly (0 for user in MD10, reset for NPCs!) ---
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE players SET elo_1v1 = 2900, peak_elo_1v1 = 3012 WHERE id = ?", (uid,))
        conn.execute("UPDATE careers SET career_date = '2026-06-15', last_ranked_reset_key = NULL WHERE id = ?", (cid,))
    adv_rst = client.post(f"/api/careers/{cid}/advance-day", json={"days": 1})
    assert adv_rst.status_code == 200
    assert adv_rst.json()["ranked_reset"] is not None
    dash_rst = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_rst["user"]["peak_elo_1v1"] == 0, "Peak ELO must reset to 0 during MD10 after Split Reset!"
    with db_mod.get_conn() as conn:
        high_npc = conn.execute(
            "SELECT elo_1v1, peak_elo_1v1 FROM players WHERE career_id = ? AND is_user = 0 ORDER BY elo_1v1 DESC LIMIT 1",
            (cid,),
        ).fetchone()
        assert high_npc["peak_elo_1v1"] <= high_npc["elo_1v1"] + 150  # Reset cleanly from ~3000 -> ~1800

    # --- FEATURE 5: ORG PR Ranking (/rankings/orgs) ---
    org_rk = client.get(f"/api/careers/{cid}/rankings/orgs").json()
    assert org_rk["total"] >= 10
    prs = [o["total_pr"] for o in org_rk["orgs"]]
    assert prs == sorted(prs, reverse=True)
    assert len(org_rk["orgs"][0]["top_members"]) >= 1

    # --- FEATURE 6: Legend Mastery Ranking + Global NPC Legend XP growth ---
    mast_all = client.get(f"/api/careers/{cid}/rankings/mastery", params={"page_size": 25}).json()
    assert mast_all["total"] >= 44000
    assert len(mast_all["all_legends"]) >= 60
    assert mast_all["entries"][0]["level"] >= 90
    mast_mordex = client.get(f"/api/careers/{cid}/rankings/mastery", params={"legend": "Mordex"}).json()
    assert all(e["legend_name"] == "Mordex" for e in mast_mordex["entries"])

    with db_mod.get_conn() as conn:
        xp_sum_before = conn.execute(
            "SELECT SUM(COALESCE(main_legend_xp, 0)) FROM players WHERE career_id = ? AND is_user = 0",
            (cid,),
        ).fetchone()[0]
    # Advance 1 Monday (full weekly tick) -> NPCs play Ranked and gain Legend XP globally!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE careers SET career_date = '2026-06-21' WHERE id = ?", (cid,))
    assert client.post(f"/api/careers/{cid}/advance-day", json={"days": 1}).status_code == 200
    with db_mod.get_conn() as conn:
        xp_sum_after = conn.execute(
            "SELECT SUM(COALESCE(main_legend_xp, 0)) FROM players WHERE career_id = ? AND is_user = 0",
            (cid,),
        ).fetchone()[0]
    assert xp_sum_after > xp_sum_before, "NPCs must gain Legend XP as they play!"

    # --- FEATURE 7: Full 3v3 Mode (Trio Hub, Ranked 3v3, Spam 3v3, 3v3 Ranking, 3v3 Padrão & 3v3 Crew Battle!) ---
    thub = client.get(f"/api/careers/{cid}/trios").json()
    assert thub["active_trio"] is not None
    assert len(thub["active_trio"]["partners"]) == 2
    assert client.post(f"/api/careers/{cid}/trios/legend", json={"slot": "user", "legend_name": "Ada"}).status_code == 200
    assert client.post(f"/api/careers/{cid}/trios/train-comp").status_code == 200

    # Ranked 3v3 single match + 6-player Box Score!
    rk3 = client.post(f"/api/careers/{cid}/ranked", json={"mode": "3v3", "best_of": 1})
    assert rk3.status_code == 200
    sid_3v3 = rk3.json()["series_id"]
    b3_pre = client.get(f"/api/careers/{cid}/series/{sid_3v3}").json()
    assert len(b3_pre["side1"]["players"]) == 3 and len(b3_pre["side2"]["players"]) == 3
    assert client.post(f"/api/careers/{cid}/series/{sid_3v3}/simulate-all").status_code == 200
    b3_post = client.get(f"/api/careers/{cid}/series/{sid_3v3}").json()
    assert b3_post["series"]["status"] == "completed"
    assert len(b3_post["series_box_score"]) == 6

    # Spammar Ranked 3v3!
    sp3 = client.post(f"/api/careers/{cid}/ranked/spam", json={"mode": "3v3", "count": 4})
    assert sp3.status_code == 200
    assert sp3.json()["games_played"] == 4 and sp3.json()["mode"] == "3v3"

    # 3v3 Trios Ranking!
    trk = client.get(f"/api/careers/{cid}/rankings/trios").json()
    assert trk["total"] >= 100 and len(trk["trios"][0]["players"]) == 3

    # Launch BOTH 3v3 Padrão (Eternal Sports Triples 3v3) AND 3v3 Crew Battle!
    with db_mod.get_conn() as conn:
        tid_triples = launch_single_tournament(conn, cid, mode="3v3", include_user=True, event_date="2026-03-28", event_key="triples_26")
        tid_crews = launch_single_tournament(conn, cid, mode="3v3", include_user=True, event_date="2026-08-29", event_key="crews_26")
        assert tid_triples is not None and tid_crews is not None
        t_trip = conn.execute("SELECT mode, game_mode_variant FROM tournaments WHERE id = ?", (tid_triples,)).fetchone()
        t_crew = conn.execute("SELECT mode, game_mode_variant FROM tournaments WHERE id = ?", (tid_crews,)).fetchone()
        assert t_trip["mode"] == "3v3" and t_trip["game_mode_variant"] == "triples"
        assert t_crew["mode"] == "3v3" and t_crew["game_mode_variant"] == "crew_battle"
        crew_u_series = conn.execute(
            "SELECT id, p1_a_id, p1_b_id, p1_c_id, p2_a_id, p2_b_id, p2_c_id FROM series WHERE tournament_id = ? AND involves_user = 1 LIMIT 1",
            (tid_crews,),
        ).fetchone()
        assert crew_u_series is not None
        assert all(crew_u_series[c] is not None for c in ("p1_a_id", "p1_b_id", "p1_c_id", "p2_a_id", "p2_b_id", "p2_c_id"))

    # --- FEATURE 8: Rename ORG Member (strip old clan TAG & sync duos/trios!) ---
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE careers SET cash = 250000 WHERE id = ?", (cid,))
        conn.execute("UPDATE players SET name = 'OLDTAG | StrippedPro' WHERE id = ?", (new_pid,))
    assert client.post(
        f"/api/careers/{cid}/org/create",
        json={"name": "Valhalla V12", "tag": "V12", "color_hex": "#38b6ff", "region": "BRZ"},
    ).status_code == 200
    sign_res = client.post(
        f"/api/careers/{cid}/org/sign",
        json={"target_player_id": new_pid, "prize_cut_pct": 15, "weeks_total": 16},
    )
    assert sign_res.status_code == 200
    ren_res = client.patch(
        f"/api/careers/{cid}/org/rename-member",
        json={"target_player_id": new_pid, "new_name": "StrippedPro"},
    )
    assert ren_res.status_code == 200
    assert ren_res.json()["new_name"] == "StrippedPro"
    assert "V12 | StrippedPro" in ren_res.json()["tagged_name"]
    with db_mod.get_conn() as conn:
        d_chk = conn.execute(
            "SELECT team_name FROM duos WHERE career_id = ? AND is_camp_duo = 1 AND (player1_id = ? OR player2_id = ?) LIMIT 1",
            (cid, new_pid, new_pid),
        ).fetchone()
        assert "StrippedPro" in d_chk["team_name"] and "OLDTAG" not in d_chk["team_name"]

    # --- FEATURE 9: Official Camp Duo Interactions (MD3 0/3 -> 3/3, Angry ONLY if avg OVR >= 90, Title, New Comp!) ---
    with db_mod.get_conn() as conn:
        # Reset daily ranked count so we can play 3 games!
        conn.execute("UPDATE careers SET ranked_matches_this_week = 0 WHERE id = ?", (cid,))
        # 9a. Angry camp must NOT trigger when Duo avg OVR < 90!
        conn.execute("UPDATE players SET overall = 82 WHERE id IN (?, ?)", (uid, new_pid))
        no_angry = trigger_post_camp_duo_interaction(conn, cid, "Test Camp", placement=33, iso_date="2026-06-22")
        assert no_angry is None
        # 9b. Angry camp MUST trigger when Duo avg OVR >= 90 and poor placement!
        conn.execute("UPDATE players SET overall = 92 WHERE id IN (?, ?)", (uid, new_pid))
        angry_ev = trigger_post_camp_duo_interaction(conn, cid, "Summer Championship", placement=17, iso_date="2026-06-22")
        assert angry_ev is not None and angry_ev["interaction_type"] == "angry_camp" and angry_ev["mood"] == "angry"
        # 9c. Celebrate Title on #1!
        title_ev = trigger_post_camp_duo_interaction(conn, cid, "BCX 2026", placement=1, iso_date="2026-06-22")
        assert title_ev is not None and title_ev["interaction_type"] == "celebrate_title"
        # 9d. Train MD3 (0/3) -> accept -> play 3 Ranked 2v2 games with Official Camp Duo -> completes 3/3!
        md3_ev = maybe_trigger_daily_duo_interaction(conn, cid, "2026-06-23", force_type="train_md3")
        assert md3_ev is not None and md3_ev["progress_target"] == 3

    resp_md3 = client.post(
        f"/api/careers/{cid}/duos/interactions/{md3_ev['id']}/respond",
        json={"choice": "accept"},
    )
    assert resp_md3.status_code == 200 and resp_md3.json()["status"] == "active"

    # Spam 3 Ranked 2v2 games with Official Camp Duo -> mission advances 0/3 -> 3/3 and completes!
    sp_duo = client.post(f"/api/careers/{cid}/ranked/spam", json={"mode": "2v2", "partner_id": new_pid, "count": 3})
    assert sp_duo.status_code == 200
    inter_after = client.get(f"/api/careers/{cid}/duos/interactions").json()
    done_md3 = next((x for x in inter_after["history"] if x["id"] == md3_ev["id"]), None)
    assert done_md3 is not None and done_md3["status"] == "completed" and done_md3["progress_current"] == 3

    # 9e. Respond to Celebrate Title!
    resp_cel = client.post(
        f"/api/careers/{cid}/duos/interactions/{title_ev['id']}/respond",
        json={"choice": "celebrate"},
    )
    assert resp_cel.status_code == 200 and resp_cel.json()["status"] == "completed"


def test_v13_camps_titles_placements_sync_phases_friend_expiry_and_zattana(isolated_db, tmp_path, monkeypatch):
    """Comprehensive v13 suite verifying EVERY mega camp & secret Zattana requirement:
    1) Official Titles: Seasonals/Midseason Winner (#1) & Finalist (#2..#8); BCX World Champion (#1) & Finalist (#2..#32);
       plus legacy Top 4 / Top 8 -> Finalist migration!
    2) Double Elimination placement exactness (256-entry DE: exact counts 1,1,1,1,2,2,4,4,8,8,16,16,32,32,64,64
       and EVERY Losers match winner strictly places ahead of their defeated opponent!)
    3) Synchronous phase-by-phase bracket progression (never spoiling future phases ahead of user + +1 Phase & Simulate Rest)
    4) Friend 2v2 invites auto-expire / auto-read on advancing to next day!
    5) Secret character Zattana (Brynn, 76 OVR / 79 POT before unlock; Duo unlocks hidden potential mirroring user OVR;
       Custom Gemini-ready chat + life interactions + Girlfriend confession; ORG passive faster energy recovery!)
    """
    from collections import Counter
    import app.engine.relationships as rel_mod
    from app.engine.brackets import compute_series_phase
    from app.engine.profiles import build_official_title_spec, normalize_legacy_official_titles

    monkeypatch.setattr(rel_mod, "DATA_DIR", tmp_path)

    # --- 1. OFFICIAL TITLES RULES ---
    assert build_official_title_spec("BRZ Winter Championship '27", "seasonal", "1v1", 1, 2027)[0] == "Winter Winner '27"
    for pl in (2, 3, 4, 5, 7, 8):
        assert build_official_title_spec("BRZ Winter Championship '27", "seasonal", "1v1", pl, 2027)[0] == "Winter Finalist '27"
    assert build_official_title_spec("BRZ Winter Championship '27", "seasonal", "1v1", 9, 2027) is None

    assert build_official_title_spec("Midseason Championship LAN", "lan", "2v2", 1, 2026)[0] == "Midseason 2v2 Winner '26"
    assert build_official_title_spec("Midseason Championship LAN", "lan", "2v2", 7, 2026)[0] == "Midseason 2v2 Finalist '26"
    assert build_official_title_spec("Midseason Championship LAN", "lan", "2v2", 9, 2026) is None

    assert build_official_title_spec("BCX World Championship 2026", "bcx", "1v1", 1, 2026)[0] == "BCX World Champion '26"
    for pl in (2, 4, 8, 13, 17, 25, 32):
        assert build_official_title_spec("BCX World Championship 2026", "bcx", "1v1", pl, 2026)[0] == "BCX Finalist '26"
    assert build_official_title_spec("BCX World Championship 2026", "bcx", "1v1", 33, 2026) is None
    assert build_official_title_spec("Brawltalha #1", "community", "1v1", 1, 2026) is None

    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "ZatchV13",
            "region": "BRZ",
            "main_legend": "Mordex",
            "archetype": "Rushdown",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]
    uid = client.get(f"/api/careers/{cid}/dashboard").json()["user"]["id"]

    # Legacy title migration check ("Winter Top 4 '27" -> "Winter Finalist '27")
    with db_mod.get_conn() as conn:
        conn.execute(
            """
            INSERT INTO player_titles (career_id, player_id, title_text, tier, tournament_name, mode, placement, year, color_hex)
            VALUES (?, ?, "Winter Top 4 '27", 'seasonal', "BRZ Winter Championship '27", '1v1', 4, 2027, '#c084fc')
            """,
            (cid, uid),
        )
        conn.execute("UPDATE players SET equipped_title = \"Winter Top 4 '27\" WHERE id = ?", (uid,))
        migrated = normalize_legacy_official_titles(conn, cid)
        assert migrated >= 1
        eq_now = conn.execute("SELECT equipped_title FROM players WHERE id = ?", (uid,)).fetchone()[0]
        assert eq_now == "Winter Finalist '27"

    # --- 2. DOUBLE ELIMINATION 256-ENTRY PLACEMENT EXACTNESS ---
    with db_mod.get_conn() as conn:
        npcs = conn.execute(
            "SELECT id, name FROM players WHERE career_id = ? AND is_user = 0 LIMIT 256", (cid,)
        ).fetchall()
        cur = conn.execute(
            """
            INSERT INTO tournaments (
                career_id, season, week, event_date, name, tier, mode, format, region,
                bracket_size, prize_pool, points_pool, best_of_early, best_of_finals
            ) VALUES (?, 1, 8, '2026-02-22', 'BRZ Winter Championship 2026', 'seasonal', '1v1', 'double_elimination', 'BRZ', 256, 22000, 480, 3, 5)
            """,
            (cid,),
        )
        tid_256 = cur.lastrowid
        conn.executemany(
            "INSERT INTO tournament_entries (tournament_id, seed, player_id, entry_name) VALUES (?, ?, ?, ?)",
            [(tid_256, i + 1, npcs[i]["id"], npcs[i]["name"]) for i in range(256)],
        )
        e_rows = conn.execute("SELECT id, seed FROM tournament_entries WHERE tournament_id = ? ORDER BY seed ASC", (tid_256,)).fetchall()
        generate_bracket(conn, tid_256, cid, "1v1", "double_elimination", {x["seed"]: x["id"] for x in e_rows}, 3, 5)
        auto_simulate_cpu_series(conn, tid_256)

        pl_rows = conn.execute("SELECT id, final_placement FROM tournament_entries WHERE tournament_id = ?", (tid_256,)).fetchall()
        pl_by_entry = {x["id"]: x["final_placement"] for x in pl_rows}
        counts = Counter(pl_by_entry.values())
        expected_counts = {
            1: 1, 2: 1, 3: 1, 4: 1, 5: 2, 7: 2, 9: 4, 13: 4,
            17: 8, 25: 8, 33: 16, 49: 16, 65: 32, 97: 32, 129: 64, 193: 64,
        }
        assert dict(counts) == expected_counts, f"Placement distribution mismatch: {dict(counts)}"

        # STRICT INVARIANT: In EVERY completed Losers match, the winner MUST place strictly ahead of the loser!
        losers_matches = conn.execute(
            "SELECT entry1_id, entry2_id, winner_side FROM series WHERE tournament_id = ? AND bracket_section = 'losers' AND status = 'completed'",
            (tid_256,),
        ).fetchall()
        assert len(losers_matches) == 254
        for lm in losers_matches:
            win_e = lm["entry1_id"] if lm["winner_side"] == 1 else lm["entry2_id"]
            lose_e = lm["entry2_id"] if lm["winner_side"] == 1 else lm["entry1_id"]
            assert pl_by_entry[win_e] < pl_by_entry[lose_e], (
                f"Losers winner placed {pl_by_entry[win_e]} behind loser {pl_by_entry[lose_e]}!"
            )

        # Also verify Top 2..8 of this Seasonal got "Winter Finalist '26" and #1 got "Winter Winner '26" (and #9 got none!)
        titles_w26 = conn.execute(
            "SELECT title_text, placement FROM player_titles WHERE career_id = ? AND tournament_name = 'BRZ Winter Championship 2026'",
            (cid,),
        ).fetchall()
        assert len(titles_w26) == 8
        assert sum(1 for x in titles_w26 if x["title_text"] == "Winter Winner '26") == 1
        assert sum(1 for x in titles_w26 if x["title_text"] == "Winter Finalist '26") == 7

    # --- 3. SYNCHRONOUS PHASE-BY-PHASE BRACKET PROGRESSION ---
    with db_mod.get_conn() as conn:
        npcs_15 = conn.execute(
            "SELECT id, name FROM players WHERE career_id = ? AND is_user = 0 LIMIT 15", (cid,)
        ).fetchall()
        cur = conn.execute(
            """
            INSERT INTO tournaments (
                career_id, season, week, event_date, name, tier, mode, format, region,
                bracket_size, prize_pool, points_pool, best_of_early, best_of_finals
            ) VALUES (?, 1, 9, '2026-03-01', 'Sync Phase DE Cup', 'seasonal', '1v1', 'double_elimination', 'BRZ', 16, 10000, 300, 3, 5)
            """,
            (cid,),
        )
        tid_sync = cur.lastrowid
        entries_16 = [(tid_sync, 1, uid, "ZatchV13")] + [(tid_sync, i + 2, npcs_15[i]["id"], npcs_15[i]["name"]) for i in range(15)]
        conn.executemany(
            "INSERT INTO tournament_entries (tournament_id, seed, player_id, entry_name) VALUES (?, ?, ?, ?)",
            entries_16,
        )
        e16 = conn.execute("SELECT id, seed FROM tournament_entries WHERE tournament_id = ? ORDER BY seed ASC", (tid_sync,)).fetchall()
        generate_bracket(conn, tid_sync, cid, "1v1", "double_elimination", {x["seed"]: x["id"] for x in e16}, 3, 5)
        auto_simulate_cpu_series(conn, tid_sync)

    # Phase 1: BEFORE user plays W1, ZERO matches in Phase 2+ should be completed!
    det0 = client.get(f"/api/careers/{cid}/tournaments/{tid_sync}?view=all").json()
    assert det0["phase_progress"]["current_phase"] == 1
    assert det0["user_active_series"] is not None
    assert all(s["status"] == "pending" for s in det0["series"] if s["phase_seq"] >= 2)
    assert all(s["status"] == "ready" for s in det0["series"] if s["phase_seq"] == 1)

    # User WINS W1 (Phase 1) -> Phase 1 completes, Phase 2 (W2 + L1) becomes live, Phase 3+ STILL pending!
    s_w1_id = det0["user_active_series"]["series_id"]
    for _ in range(2):
        client.post(f"/api/careers/{cid}/series/{s_w1_id}/record-game", json={"winner_side": 1, "map_name": "Small Brawlhalla", "stocks_remaining": 2, "duration_seconds": 140})
    det1 = client.get(f"/api/careers/{cid}/tournaments/{tid_sync}?view=all").json()
    assert det1["phase_progress"]["current_phase"] == 2
    assert all(s["status"] == "completed" for s in det1["series"] if s["phase_seq"] == 1)
    assert all(s["status"] == "ready" for s in det1["series"] if s["phase_seq"] == 2)
    assert all(s["status"] == "pending" for s in det1["series"] if s["phase_seq"] >= 3)

    # User LOSES W2 (Phase 2) -> drops to L2 (Phase 3) -> Phase 2 completes, Phase 3 (L2) opens, Phase 4+ STILL pending!
    s_w2_id = det1["user_active_series"]["series_id"]
    for _ in range(2):
        client.post(f"/api/careers/{cid}/series/{s_w2_id}/record-game", json={"winner_side": 2, "map_name": "Small Brawlhalla", "stocks_remaining": 2, "duration_seconds": 150})
    det2 = client.get(f"/api/careers/{cid}/tournaments/{tid_sync}?view=all").json()
    assert det2["phase_progress"]["current_phase"] == 3
    assert all(s["status"] == "completed" for s in det2["series"] if s["phase_seq"] <= 2)
    assert all(s["status"] == "pending" for s in det2["series"] if s["phase_seq"] >= 5)

    # User LOSES L2 (Phase 3) -> ELIMINATED! Tournament PAUSES at Phase 4 for spectator controls!
    s_l2_id = det2["user_active_series"]["series_id"]
    s_l2_brief = client.get(f"/api/careers/{cid}/series/{s_l2_id}").json()
    opp_side = 2 if s_l2_brief["user_side"] == 1 else 1
    for _ in range(2):
        client.post(f"/api/careers/{cid}/series/{s_l2_id}/record-game", json={"winner_side": opp_side, "map_name": "Small Brawlhalla", "stocks_remaining": 2, "duration_seconds": 150})
    det3 = client.get(f"/api/careers/{cid}/tournaments/{tid_sync}?view=all").json()
    assert det3["tournament"]["status"] == "in_progress"
    assert det3["phase_progress"]["can_advance_phase"] is True
    assert det3["phase_progress"]["user_eliminated"] is True
    assert det3["phase_progress"]["current_phase"] == 4

    # Advance +1 Phase -> ONLY Phase 4 completes, tournament still in progress at Phase 5!
    adv_p = client.post(f"/api/careers/{cid}/tournaments/{tid_sync}/advance-phase").json()
    assert adv_p["simulated_series"] > 0 and adv_p["tournament_completed"] is False
    det4 = client.get(f"/api/careers/{cid}/tournaments/{tid_sync}?view=all").json()
    assert det4["phase_progress"]["current_phase"] == 5

    # Simulate Rest -> crowns champion!
    sim_r = client.post(f"/api/careers/{cid}/tournaments/{tid_sync}/simulate-rest").json()
    assert sim_r["tournament_completed"] is True

    # --- 4. FRIEND 2v2 INVITES AUTO-EXPIRE ON NEXT DAY ---
    with db_mod.get_conn() as conn:
        f_npc = conn.execute("SELECT id, name FROM players WHERE career_id = ? AND is_user = 0 AND region = 'BRZ' LIMIT 1", (cid,)).fetchone()
        conn.execute(
            """
            INSERT OR IGNORE INTO friends (career_id, player_id, friendship_level, is_online_today, status_text, online_refreshed_date, wants_2v2_today, added_date)
            VALUES (?, ?, 2, 1, 'Online • Te chamou p/ Ranked 2v2!', '2026-01-05', 1, '2026-01-05')
            """,
            (cid, f_npc["id"]),
        )
        inv_cur = conn.execute(
            """
            INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
            VALUES (?, 1, 1, '2026-01-05', 'friend_2v2_invite', 'Convite 2v2 Antigo', 'Bora 2v2!', '{}', 'unread', '2026-01-05T10:00:00')
            """,
            (cid,),
        )
        old_inv_id = inv_cur.lastrowid

    adv_next = client.post(f"/api/careers/{cid}/advance-day", json={"days": 1})
    assert adv_next.status_code == 200
    with db_mod.get_conn() as conn:
        inv_after = conn.execute("SELECT status FROM inbox_messages WHERE id = ?", (old_inv_id,)).fetchone()
        assert inv_after["status"] == "expired", f"Expected expired friend invite, got {inv_after['status']}"

    # --- 5. SECRET FEATURE: ZATTANA (WU SHANG / CHUN-LI 76/79, GRADUAL DUO POTENTIAL, SLOW AFFINITY, GEMINI CHAT, ORG ENERGY BUFF) ---
    with db_mod.get_conn() as conn:
        z_row = conn.execute(
            "SELECT id, name, main_legend, equipped_skin_id, overall, potential, region FROM players WHERE career_id = ? AND brawlhalla_id = 999000777",
            (cid,),
        ).fetchone()
        assert z_row is not None
        assert z_row["name"] == "Zattana"
        assert z_row["main_legend"] == "Wu Shang"
        assert z_row["equipped_skin_id"] == "chun_li"
        assert z_row["overall"] == 76 and z_row["potential"] == 79
        z_pid = z_row["id"]

        # Boost user to 92 OVR BEFORE forming Duo with Zattana -> Zattana MUST stay at 76/79 while locked!
        conn.execute("UPDATE players SET overall = 92, potential = 96, neutral = 92, punish = 92, edgeguard = 92, mental = 92, teamplay = 92 WHERE id = ?", (uid,))
        conn.execute("UPDATE careers SET cash = 200000 WHERE id = ?", (cid,))

    # BEFORE adding Zattana as a friend: Zattana has ZERO secret_relationship active (normal NPC!)
    z_prof_locked = client.get(f"/api/careers/{cid}/players/{z_pid}/profile").json()
    assert z_prof_locked["player"]["overall"] == 76 and z_prof_locked["player"]["potential"] == 79
    assert z_prof_locked["player"]["legend_portrait"] == "/assets/skins/chun_li.svg"
    assert z_prof_locked["secret_relationship"] is None

    # User initiates Zattana's affinity protocol by adding her as a Friend!
    add_z = client.post(f"/api/careers/{cid}/friends/add", json={"target_player_id": z_pid}).json()
    assert add_z["accepted"] is True
    z_prof_friend = client.get(f"/api/careers/{cid}/players/{z_pid}/profile").json()
    assert z_prof_friend["secret_relationship"] is not None
    assert z_prof_friend["secret_relationship"]["secret_potential_unlocked"] is False

    # Form Duo with Zattana -> UNLOCKS SECRET POTENTIAL GRADUALLY (NOT instant jump to 92!)
    duo_z = client.post(f"/api/careers/{cid}/duos/invite", json={"target_player_id": z_pid, "role": "camp"}).json()
    assert duo_z["accepted"] is True and duo_z["zattana_potential_unlocked"] is True
    z_prof_unlocked = client.get(f"/api/careers/{cid}/players/{z_pid}/profile").json()
    assert 77 <= z_prof_unlocked["player"]["overall"] < 92
    assert z_prof_unlocked["player"]["potential"] >= 81
    assert z_prof_unlocked["secret_relationship"]["secret_potential_unlocked"] is True

    # Chat with Zattana + Slow Affinity (confess MUST be blocked early!)
    chat_res = client.post(f"/api/careers/{cid}/relationships/zattana/chat", json={"message": "Oi Zattana! Adorei jogar 2v2 com a sua Chun-Li!"}).json()
    assert chat_res["ok"] is True and len(chat_res["reply_message"]["content"]) > 10
    date_res = client.post(f"/api/careers/{cid}/relationships/zattana/action", json={"action": "coffee_date"}).json()
    assert date_res["ok"] is True and date_res["relationship"]["can_confess"] is False
    # Early confess MUST fail with 400!
    assert client.post(f"/api/careers/{cid}/relationships/zattana/action", json={"action": "confess"}).status_code == 400

    # Once high affinity (85+) & >= 21 days met are earned -> Pedir em Namoro succeeds!
    with db_mod.get_conn() as conn:
        conn.execute(
            "UPDATE character_relationships SET affinity = 86, first_met_date = '2025-12-01' WHERE career_id = ? AND character_key = 'zattana'",
            (cid,),
        )
    conf_res = client.post(f"/api/careers/{cid}/relationships/zattana/action", json={"action": "confess"}).json()
    assert conf_res["ok"] is True and conf_res["relationship"]["is_dating"] is True
    assert conf_res["relationship"]["relationship_stage"] == "girlfriend"

    # User's own profile now reflects secret Girlfriend!
    u_prof_gf = client.get(f"/api/careers/{cid}/players/{uid}/profile").json()
    assert u_prof_gf["partner_romance"] is not None and u_prof_gf["partner_romance"]["name"] == "Zattana"

    # Recruit Zattana to user's ORG -> Faster Energy Recovery (+12/day extra + 45 on Rest!)
    assert client.post(f"/api/careers/{cid}/org/create", json={"name": "Zattana Club", "tag": "ZTN", "color_hex": "#ec4899", "region": "BRZ"}).status_code == 200
    sign_z = client.post(f"/api/careers/{cid}/org/sign", json={"target_player_id": z_pid, "prize_cut_pct": 15, "weeks_total": 16}).json()
    assert sign_z["accepted"] is True

    dash_z = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_z["career"]["zattana_org_energy_buff"] is True
    assert dash_z["career"]["daily_energy_recovery"] >= 22

    # Drop energy to 50% and advance 1 day -> MUST recover at least +22 energy (50 -> 72+)!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE careers SET energy = 50 WHERE id = ?", (cid,))
    assert client.post(f"/api/careers/{cid}/advance-day", json={"days": 1}).status_code == 200
    dash_after_e = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_after_e["career"]["energy"] >= 72, f"Expected >=72 energy with Zattana ORG buff, got {dash_after_e['career']['energy']}"

    # Gemini Config API (save, deprecated 2.5 auto-upgrades to 3.5-flash-lite, mask hint, clear)
    g_save = client.post("/api/ai/gemini-config", json={"api_key": "AIzaSyTestFakeKey1234", "model": "gemini-2.5-flash"}).json()
    assert g_save["configured"] is True and g_save["key_hint"] == "AIza••••1234"
    assert g_save["model"] == "gemini-3.5-flash-lite"
    g_clear = client.post("/api/ai/gemini-config", json={"api_key": ""}).json()
    assert g_clear["configured"] is False


def test_v14_crossovers_skins_gradual_zattana_and_secret_4nto(isolated_db, tmp_path, monkeypatch):
    """
    Verifies all v0.14.0-alpha features end-to-end:
      1. Official Brawlhalla Crossovers, Battle Pass Final Skins & Mythic/Epic Shop Skins (155 SVGs on disk),
         strictly gated behind Legend Level 50, purchasable, equippable/unequippable, reflected across Dashboard/Profile!
      2. Zattana Rework: Wu Shang + Chun-Li Crossover, friend-gated activation, GRADUAL Hidden Duo Potential growth,
         MUCH slower Affinity (1/day chat cap, 3d hangout cooldown, 7d gift cooldown, 85+/21d confess bar),
         and gradual proactive messages with unread badges (ONLY after befriending)!
      3. Secret 7-Click Easter Egg Protocol on `4nto` (BH ID 2127719): completely hidden before 7 clicks,
         silently ignored on other NPCs, unlocks full Zattana Protocol (Chat, gradual Duo growth, slow Affinity,
         Girlfriend arc, proactive messages, and ORG Energy Recovery Buff) when triggered on `4nto`!
    """
    import app.engine.relationships as rel_mod
    from app.data.skins import SKINS_CATALOG
    from app.engine.relationships import ANTO_BH_ID, maybe_trigger_proactive_messages, progress_secret_duo_growth

    monkeypatch.setattr(rel_mod, "DATA_DIR", tmp_path)

    # 1. Verify EVERY skin in SKINS_CATALOG has its authentic extracted vector SVG on disk!
    skins_dir = Path(__file__).resolve().parents[2] / "frontend" / "public" / "assets" / "skins"
    assert len(SKINS_CATALOG) >= 150
    assert any(s.legend_name == "Morgwyn" for s in SKINS_CATALOG)
    cats = {s.category for s in SKINS_CATALOG}
    assert cats == {"metadev", "crossover", "battle_pass", "mythic"}
    for s in SKINS_CATALOG:
        svg_f = skins_dir / s.portrait_file
        assert svg_f.exists() and svg_f.stat().st_size > 1000, f"Missing/empty SVG for {s.skin_id}"

    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "V14Tester",
            "region": "BRZ",
            "main_legend": "Mordex",
            "archetype": "Rushdown",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]
    dash0 = client.get(f"/api/careers/{cid}/dashboard").json()
    uid = dash0["user"]["id"]

    # Give plenty of cash, keep Mordex at Lv. 20 -> buying Mordex skins MUST fail until Lv. 50!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE careers SET cash = 300000 WHERE id = ?", (cid,))
        conn.execute("UPDATE players SET main_legend_level = 20 WHERE id = ?", (uid,))
        conn.execute("UPDATE player_legend_xp SET level = 20 WHERE player_id = ? AND legend_name = 'Mordex'", (uid,))

    store_locked = client.get(f"/api/careers/{cid}/skins?legend=Mordex").json()
    assert len(store_locked["skins"]) >= 4  # Tai Lung, Daimio, Octavius, Termidex, Ascended Mordex!
    assert all(not s["is_unlocked"] for s in store_locked["skins"])
    assert client.post(f"/api/careers/{cid}/skins/buy", json={"skin_id": "ascended_mordex"}).status_code == 400

    # Reach Lv. 50 on Mordex -> ALL Mordex Crossovers, BP Final & Mythic Skins unlock!
    assert client.post(f"/api/careers/{cid}/profile/hacktools", json={"main_legend_level": 50}).status_code == 200
    store_50 = client.get(f"/api/careers/{cid}/skins?legend=Mordex").json()
    assert all(s["is_unlocked"] for s in store_50["skins"])

    # Buy Ascended Mordex (Mythic) + Tai Lung (Crossover) -> auto-equips & renders on Dashboard & Profile!
    buy_m = client.post(f"/api/careers/{cid}/skins/buy", json={"skin_id": "ascended_mordex"})
    assert buy_m.status_code == 200 and buy_m.json()["equipped_on_main"] is True
    dash_m = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_m["user"]["legend_portrait"] == "/assets/skins/ascended_mordex.svg"
    assert dash_m["user"]["equipped_skin_name"] == "Ascended Mordex"

    # Buy Battle Pass Final Skin (Octavius Mordex) & switch between owned skins + Classic!
    assert client.post(f"/api/careers/{cid}/skins/buy", json={"skin_id": "octavius_mordex"}).status_code == 200
    assert client.post(f"/api/careers/{cid}/skins/buy", json={"skin_id": "tai_lung"}).status_code == 200
    assert client.post(f"/api/careers/{cid}/skins/equip", json={"legend_name": "Mordex", "skin_id": "tai_lung"}).status_code == 200
    prof_tl = client.get(f"/api/careers/{cid}/players/{uid}/profile").json()
    assert prof_tl["player"]["legend_portrait"] == "/assets/skins/tai_lung.svg"
    assert prof_tl["player"]["equipped_skin_name"] == "Tai Lung"

    # Restore Classic Mordex!
    assert client.post(f"/api/careers/{cid}/skins/equip", json={"legend_name": "Mordex", "skin_id": None}).status_code == 200
    prof_cl = client.get(f"/api/careers/{cid}/players/{uid}/profile").json()
    assert prof_cl["player"]["legend_portrait"] == "/assets/legends/mordex.png"

    # 2. Zattana Gradual Growth + Ultra-Slow Affinity + Proactive Messages (strictly after adding as Friend!)
    with db_mod.get_conn() as conn:
        z_pid = conn.execute("SELECT id FROM players WHERE career_id = ? AND brawlhalla_id = 999000777", (cid,)).fetchone()["id"]
        conn.execute("UPDATE players SET overall = 94, potential = 98 WHERE id = ?", (uid,))

    # Before adding Zattana as friend, chat MUST be blocked (400/404)!
    assert client.get(f"/api/careers/{cid}/relationships/zattana").status_code == 404
    assert client.post(f"/api/careers/{cid}/relationships/zattana/chat", json={"message": "Oi!"}).status_code == 400

    # User initiates Zattana's protocol by adding her as Friend!
    assert client.post(f"/api/careers/{cid}/friends/add", json={"target_player_id": z_pid}).json()["accepted"] is True

    # Chat twice on same day -> ONLY +1 affinity on 1st message, +0 on 2nd!
    c1 = client.post(f"/api/careers/{cid}/relationships/zattana/chat", json={"message": "Oi Chun-Li!"}).json()
    c2 = client.post(f"/api/careers/{cid}/relationships/zattana/chat", json={"message": "Tudo bem?"}).json()
    assert c1["affinity_gained"] == 1 and c2["affinity_gained"] == 0

    # Hangout cooldown (3 days) & Gift cooldown (7 days) strictly enforced!
    assert client.post(f"/api/careers/{cid}/relationships/zattana/action", json={"action": "coffee_date"}).status_code == 200
    assert client.post(f"/api/careers/{cid}/relationships/zattana/action", json={"action": "watch_vods"}).status_code == 400
    assert client.post(f"/api/careers/{cid}/relationships/zattana/action", json={"action": "send_gift"}).status_code == 200
    assert client.post(f"/api/careers/{cid}/relationships/zattana/action", json={"action": "send_gift"}).status_code == 400

    # Gradual Duo growth: invite Duo -> +1 OVR initially (77), then playing matches & weekly tick gradually grows her!
    inv_z = client.post(f"/api/careers/{cid}/duos/invite", json={"target_player_id": z_pid, "role": "camp"}).json()
    assert inv_z["accepted"] is True
    ovr_after_invite = client.get(f"/api/careers/{cid}/players/{z_pid}/profile").json()["player"]["overall"]
    assert ovr_after_invite == 77
    with db_mod.get_conn() as conn:
        ev1 = progress_secret_duo_growth(conn, cid, character_key="zattana", trigger="match", games_played=3)
        assert len(ev1) == 1 and ev1[0]["new_overall"] == 78
        ev2 = progress_secret_duo_growth(conn, cid, character_key="zattana", trigger="week")
        assert len(ev2) == 1 and ev2[0]["new_overall"] == 79

        # STRICT AI-ONLY PROACTIVE GATE: without Gemini AI configured/enabled, ZERO automatic non-AI messages are sent!
        conn.execute("UPDATE character_relationships SET relationship_stage = 'friend', last_proactive_date = NULL WHERE career_id = ? AND character_key = 'zattana'", (cid,))
        sent_no_ai = maybe_trigger_proactive_messages(
            conn, cid, "2026-01-20",
            event_context={"type": "tournament", "tournament_name": "BRZ Winter 2026", "placement": 1},
            allow_ai=False,
        )
        assert sent_no_ai == []

        # Verify chat history past 80 messages ALWAYS shows the LATEST messages (not stuck at oldest 80!)
        rel_row = conn.execute(
            "SELECT id FROM character_relationships WHERE career_id = ? AND character_key = 'zattana'", (cid,)
        ).fetchone()
        for idx_m in range(95):
            conn.execute(
                """
                INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, is_read, event_date, created_at)
                VALUES (?, ?, 'npc', ?, 'gemini', 0, '2026-01-21', '2026-01-21T12:00:00')
                """,
                (cid, rel_row["id"], f"Mensagem recente #{idx_m + 1}"),
            )

    prof_unread = client.get(f"/api/careers/{cid}/players/{z_pid}/profile").json()
    assert prof_unread["secret_relationship"]["unread_count"] >= 95
    # Opening chat clears unread count to 0 AND displays the LATEST message (#95), NOT stuck at #80!
    chat_opened = client.get(f"/api/careers/{cid}/relationships/zattana").json()
    assert chat_opened["unread_count"] == 0
    assert chat_opened["messages"][-1]["content"] == "Mensagem recente #95"

    # 3. Secret 7-Click Easter Egg Protocol on `4nto` (BH ID 2127719)!
    with db_mod.get_conn() as conn:
        anto_row = conn.execute(
            "SELECT id, name, overall FROM players WHERE career_id = ? AND brawlhalla_id = ?",
            (cid, ANTO_BH_ID),
        ).fetchone()
        assert anto_row is not None, "4nto must exist in master BRZ roster!"
        anto_pid = anto_row["id"]
        other_npc = conn.execute(
            "SELECT id FROM players WHERE career_id = ? AND is_user = 0 AND id NOT IN (?, ?) LIMIT 1",
            (cid, z_pid, anto_pid),
        ).fetchone()["id"]

    # BEFORE 7 clicks: 4nto has ZERO secret_relationship hint!
    anto_before = client.get(f"/api/careers/{cid}/players/{anto_pid}/profile").json()
    assert anto_before["secret_relationship"] is None
    assert client.get(f"/api/careers/{cid}/relationships/4nto").status_code == 404

    # Clicking 7x on a random NPC silently returns activated=False!
    rand_res = client.post(f"/api/careers/{cid}/relationships/unlock-secret-protocol", json={"player_id": other_npc}).json()
    assert rand_res["activated"] is False

    # Clicking 7x on 4nto secretly activates the ENTIRE Zattana Protocol on her!
    unlock_4nto = client.post(f"/api/careers/{cid}/relationships/unlock-secret-protocol", json={"player_id": anto_pid}).json()
    assert unlock_4nto["activated"] is True and unlock_4nto["newly_activated"] is True
    assert unlock_4nto["character_key"] == "4nto"

    anto_after = client.get(f"/api/careers/{cid}/players/{anto_pid}/profile").json()
    assert anto_after["secret_relationship"] is not None
    assert anto_after["secret_relationship"]["character_key"] == "4nto"
    assert anto_after["secret_relationship"]["can_chat"] is True

    # Chat & Actions work identically on 4nto!
    chat_4 = client.post(f"/api/careers/{cid}/relationships/4nto/chat", json={"message": "Salve 4nto! Seu Imugi é insano!"}).json()
    assert chat_4["ok"] is True and len(chat_4["reply_message"]["content"]) > 10
    date_4 = client.post(f"/api/careers/{cid}/relationships/4nto/action", json={"action": "coffee_date"}).json()
    assert date_4["ok"] is True

    # Signing 4nto to user's ORG grants the SAME Energy Recovery Buff (+12/day)!
    assert client.post(f"/api/careers/{cid}/org/create", json={"name": "Anto Club", "tag": "ANT", "color_hex": "#38bdf8", "region": "BRZ"}).status_code == 200
    with db_mod.get_conn() as conn:
        org_id = conn.execute("SELECT id FROM organizations WHERE career_id = ? AND is_user_owned = 1", (cid,)).fetchone()["id"]
        conn.execute("UPDATE players SET organization_id = ? WHERE id = ?", (org_id, anto_pid))
    dash_4 = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_4["career"]["zattana_org_energy_buff"] is True
    assert dash_4["career"]["daily_energy_recovery"] >= 22


def test_v16_gemini_engine_strict_zattana_4nto_gates_and_friend_2v2_cooldown(isolated_db, tmp_path, monkeypatch):
    """
    Verifies EVERY v0.16.0-alpha requirement end-to-end:
      1. Gemini Engine upgrades: deprecated 2.0/2.5 models auto-upgrade to gemini-3.5-flash-lite,
         clean alternating history strips local/intro/system turns, visible error diagnostics on failure,
         rolling memories persisted & injected into rich character system prompt!
      2. Zattana strict Friend-only gate: NEVER initiates proactive conversations, NEVER shows chat/bond/buff
         or hidden duo potential BEFORE the user explicitly adds her as a Friend!
      3. 4nto 100% airtight 7-click Easter Egg gate: adding her as Friend, forming Duo, signing to ORG,
         advancing 30 days, and running post-camp proactive checks NEVER activates her protocol!
         ONLY the 7-click `unlock-secret-protocol` endpoint activates it!
      4. Friend 2v2 callout cooldown: even with 6+ friends across 28 simulated days, friend 2v2 invites
         respect a >= 4-day cooldown and happen occasionally (never every day!).
    """
    from datetime import date, timedelta
    import random
    import app.engine.relationships as rel_mod
    from app.engine.relationships import (
        ANTO_BH_ID,
        DEFAULT_GEMINI_MODEL,
        ZATTANA_BH_ID,
        _build_character_system_prompt,
        _build_clean_gemini_contents,
        maybe_trigger_proactive_messages,
    )

    monkeypatch.setattr(rel_mod, "DATA_DIR", tmp_path)

    # 1. Gemini history hygiene & deprecated model upgrade
    contents, non_ai = _build_clean_gemini_contents(
        [
            {"sender": "npc", "content": "Oi local intro", "powered_by": "intro"},
            {"sender": "npc", "content": "Canned fallback", "powered_by": "local"},
            {"sender": "user", "content": "Primeira msg", "powered_by": "user"},
            {"sender": "user", "content": "Segunda msg seguida", "powered_by": "user"},
            {"sender": "npc", "content": "Resposta real IA", "powered_by": "gemini"},
            {"sender": "system", "content": "Cafe tomado", "powered_by": "local"},
        ],
        "E ai, bora 2v2?",
    )
    assert contents[0]["role"] == "user"
    assert "Primeira msg" in contents[0]["parts"][0]["text"]
    assert "Segunda msg seguida" in contents[0]["parts"][0]["text"]
    assert contents[1]["role"] == "model" and contents[1]["parts"][0]["text"] == "Resposta real IA"
    assert contents[2]["role"] == "user" and contents[2]["parts"][0]["text"] == "E ai, bora 2v2?"
    assert non_ai == "Cafe tomado"

    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "V16Captain",
            "region": "BRZ",
            "main_legend": "Wu Shang",
            "archetype": "All-Rounder",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]
    uid = client.get(f"/api/careers/{cid}/dashboard").json()["user"]["id"]

    # Deprecated models auto-upgrade cleanly
    saved_cfg = client.post(
        "/api/ai/gemini-config",
        json={"api_key": "AQ.FakeUnitTestKey1234", "model": "gemini-2.0-flash"},
    ).json()
    assert saved_cfg["model"] == DEFAULT_GEMINI_MODEL
    assert any(m["id"] == "gemini-3.5-flash-lite" for m in saved_cfg["available_models"])

    with db_mod.get_conn() as conn:
        z_pid = conn.execute(
            "SELECT id FROM players WHERE career_id = ? AND brawlhalla_id = ?", (cid, ZATTANA_BH_ID)
        ).fetchone()["id"]
        anto_pid = conn.execute(
            "SELECT id FROM players WHERE career_id = ? AND brawlhalla_id = ?", (cid, ANTO_BH_ID)
        ).fetchone()["id"]
        conn.execute("UPDATE players SET overall = 95, potential = 98 WHERE id = ?", (uid,))
        conn.execute("UPDATE careers SET cash = 400000 WHERE id = ?", (cid,))

    # 2. STRICT ZATTANA GATE BEFORE BEFRIENDING
    # - No proactive messages across 30 days or post-camp!
    with db_mod.get_conn() as conn:
        for d_off in range(1, 31):
            iso_d = (date(2026, 1, 5) + timedelta(days=d_off)).isoformat()
            sent = maybe_trigger_proactive_messages(conn, cid, iso_d, rng=random.Random(d_off), allow_ai=False)
            assert sent == [], f"No proactive message allowed before befriending Zattana / 7-clicking 4nto! Got {sent}"
        sent_camp = maybe_trigger_proactive_messages(
            conn, cid, "2026-02-05",
            event_context={"type": "tournament", "tournament_name": "BRZ Winter", "placement": 1},
            allow_ai=False,
        )
        assert sent_camp == []

    # - Forming Duo with Zattana BEFORE adding her as a friend does NOT unlock hidden potential!
    duo_z_pre = client.post(f"/api/careers/{cid}/duos/invite", json={"target_player_id": z_pid, "role": "ranked"}).json()
    assert duo_z_pre["accepted"] is True and duo_z_pre["zattana_potential_unlocked"] is False
    assert client.get(f"/api/careers/{cid}/players/{z_pid}/profile").json()["secret_relationship"] is None
    assert client.get(f"/api/careers/{cid}/dashboard").json()["secret_bonds"] == []

    # 3. 100% AIRTIGHT 4NTO GATE BEFORE 7 CLICKS
    # - Add 4nto as friend, form Duo, put her in user's ORG -> ZERO secret activation!
    assert client.post(f"/api/careers/{cid}/org/create", json={"name": "Gate Check", "tag": "GTC", "color_hex": "#22d3ee", "region": "BRZ"}).status_code == 200
    with db_mod.get_conn() as conn:
        org_id = conn.execute("SELECT id FROM organizations WHERE career_id = ? AND is_user_owned = 1", (cid,)).fetchone()["id"]
        conn.execute("UPDATE players SET organization_id = ? WHERE id = ?", (org_id, anto_pid))
    assert client.post(f"/api/careers/{cid}/friends/add", json={"target_player_id": anto_pid}).json()["accepted"] is True
    duo_4_pre = client.post(f"/api/careers/{cid}/duos/invite", json={"target_player_id": anto_pid, "role": "ranked"}).json()
    assert duo_4_pre["accepted"] is True and duo_4_pre["zattana_potential_unlocked"] is False
    assert client.get(f"/api/careers/{cid}/players/{anto_pid}/profile").json()["secret_relationship"] is None
    assert client.get(f"/api/careers/{cid}/relationships/4nto").status_code == 404
    dash_pre_4 = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_pre_4["career"]["zattana_org_energy_buff"] is False
    assert dash_pre_4["secret_bonds"] == []
    with db_mod.get_conn() as conn:
        assert conn.execute("SELECT COUNT(*) FROM character_relationships WHERE career_id = ? AND character_key = '4nto'", (cid,)).fetchone()[0] == 0

    # NOW add Zattana as Friend -> initiates her protocol AND awakens Duo potential (since already Duo!)
    add_z = client.post(f"/api/careers/{cid}/friends/add", json={"target_player_id": z_pid}).json()
    assert add_z["accepted"] is True
    z_prof_on = client.get(f"/api/careers/{cid}/players/{z_pid}/profile").json()
    assert z_prof_on["secret_relationship"] is not None
    assert z_prof_on["secret_relationship"]["secret_potential_unlocked"] is True

    # Mock Gemini HTTP error -> chat falls back gracefully AND surfaces `ai_error` clearly (never swallowed!)
    def _fake_fail(*args, **kwargs):
        rel_mod._LAST_GEMINI_STATUS["last_error"] = "gemini-3.5-flash-lite: HTTP 403 (PERMISSION_DENIED)"
        return None, None, "gemini-3.5-flash-lite: HTTP 403 (PERMISSION_DENIED)"

    monkeypatch.setattr(rel_mod, "_invoke_gemini_generate", _fake_fail)
    c_fail = client.post(f"/api/careers/{cid}/relationships/zattana/chat", json={"message": "Oi Zattana!"}).json()
    assert c_fail["ok"] is True and c_fail["powered_by"] == "local"
    assert c_fail["ai_error"] is not None and "403" in c_fail["ai_error"]

    # Mock Gemini success -> chat replies as powered_by='gemini' and system prompt includes stored memories!
    def _fake_ok(*args, **kwargs):
        rel_mod._LAST_GEMINI_STATUS["last_error"] = None
        rel_mod._LAST_GEMINI_STATUS["last_model_used"] = "gemini-3.5-flash-lite"
        return "Bora sim! Minha Chun-Li tá afiada hoje.", "gemini-3.5-flash-lite", None

    monkeypatch.setattr(rel_mod, "_invoke_gemini_generate", _fake_ok)
    c_ok = client.post(f"/api/careers/{cid}/relationships/zattana/chat", json={"message": "Bora puxar uma 2v2?"}).json()
    assert c_ok["ok"] is True and c_ok["powered_by"] == "gemini" and c_ok["ai_error"] is None
    assert c_ok["relationship"]["memories_count"] >= 2
    with db_mod.get_conn() as conn:
        z_rel = conn.execute("SELECT * FROM character_relationships WHERE career_id = ? AND character_key = 'zattana'", (cid,)).fetchone()
        sys_p = _build_character_system_prompt(conn, cid, z_rel)
        assert "MEMÓRIAS QUE VOCÊ GUARDA DE VOCÊS" in sys_p
        assert "Chun-Li" in sys_p

    # Test /api/ai/gemini-test endpoint returns clean diagnostic payload
    t_res = client.post("/api/ai/gemini-test", json={}).json()
    assert t_res["ok"] is True and t_res["model"] == "gemini-3.5-flash-lite"

    # 4. FRIEND 2v2 CALLOUT FREQUENCY & 4-DAY COOLDOWN TEST (6+ friends across 28 days)
    with db_mod.get_conn() as conn:
        extra_brz = conn.execute(
            """
            SELECT id FROM players
            WHERE career_id = ? AND is_user = 0 AND region = 'BRZ' AND id NOT IN (?, ?, ?)
            ORDER BY overall ASC LIMIT 6
            """,
            (cid, uid, z_pid, anto_pid),
        ).fetchall()
        for row in extra_brz:
            conn.execute(
                """
                INSERT OR IGNORE INTO friends (
                    career_id, player_id, friendship_level, games_played_together,
                    is_online_today, status_text, online_refreshed_date, wants_2v2_today, added_date
                ) VALUES (?, ?, 3, 2, 1, 'Online • Disponível p/ 2v2', '2026-01-04', 0, '2026-01-04')
                """,
                (cid, row["id"]),
            )
        conn.execute("DELETE FROM inbox_messages WHERE career_id = ? AND category = 'friend_2v2_invite'", (cid,))
        conn.execute("UPDATE careers SET career_date = '2026-01-05' WHERE id = ?", (cid,))

    from app.engine.profiles import refresh_daily_friends_status
    invite_dates: list[str] = []
    with db_mod.get_conn() as conn:
        for d_off in range(1, 29):
            iso_d = (date(2026, 1, 5) + timedelta(days=d_off)).isoformat()
            # Mimic advance_day clearing prior day's unanswered invite
            conn.execute(
                """
                UPDATE friends
                SET wants_2v2_today = 0, invite_dismissed_date = COALESCE(online_refreshed_date, ?)
                WHERE career_id = ? AND wants_2v2_today = 1 AND COALESCE(online_refreshed_date, '') < ?
                """,
                (iso_d, cid, iso_d),
            )
            tr = refresh_daily_friends_status(conn, cid, iso_d, send_inbox_invite=True)
            assert len(tr) <= 1, "At most 1 friend can invite per day!"
            if tr:
                invite_dates.append(iso_d)

    assert len(invite_dates) <= 7, f"Friend 2v2 invites still too frequent across 28 days: {invite_dates}"
    for i in range(1, len(invite_dates)):
        gap = (date.fromisoformat(invite_dates[i]) - date.fromisoformat(invite_dates[i - 1])).days
        assert gap >= 4, f"Friend 2v2 cooldown violated ({gap}d between {invite_dates[i-1]} and {invite_dates[i]})!"


def test_v161_zattana_elo_quotes_invite_and_lv100_pick_swap_fixes(isolated_db, tmp_path, monkeypatch):
    """
    Regression suite for all three v0.16.1-alpha bugfixes:
      1. Zattana no longer freezes at 1940 ELO — participates in daily & weekly ladder ticks and moves dynamically!
      2. Friend nicknames containing double quotes (e.g. `4nto ama Kit>"<`) serialize valid JSON in `friend_2v2_invite`,
         pre-existing corrupted payloads self-heal on DB init and never crash Accept/Decline, AND Dashboard/Inbox sync!
      3. Switching 1v1 main legend after hitting Lv. 100 on a previous legend NEVER leaks Lv. 100 XP onto the new pick
         (neither on the pick card nor after playing a match!).
    """
    import json
    import random
    import app.engine.relationships as rel_mod
    from app.engine.meta_2v2 import award_legend_xp, xp_required_for_level
    from app.engine.profiles import dismiss_friend_invite, refresh_daily_friends_status
    from app.engine.relationships import ANTO_BH_ID, ZATTANA_BH_ID
    from app.engine.world_sim import _simulate_npc_ranked_ladder, simulate_daily_micro_tick

    monkeypatch.setattr(rel_mod, "DATA_DIR", tmp_path)

    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "BugHunter161",
            "region": "BRZ",
            "main_legend": "Wu Shang",
            "archetype": "All-Rounder",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]
    uid = client.get(f"/api/careers/{cid}/dashboard").json()["user"]["id"]

    # --- BUG 1: ZATTANA NO LONGER FROZEN AT 1940 ELO ---
    with db_mod.get_conn() as conn:
        z_before = conn.execute(
            "SELECT id, elo_1v1, wins_1v1, losses_1v1 FROM players WHERE career_id = ? AND brawlhalla_id = ?",
            (cid, ZATTANA_BH_ID),
        ).fetchone()
        assert z_before["elo_1v1"] == 1940
        z_pid = z_before["id"]
        rng = random.Random(2026)
        for _ in range(3):
            _simulate_npc_ranked_ladder(conn, cid, rng)
            simulate_daily_micro_tick(conn, cid, rng)
        z_after = conn.execute(
            "SELECT elo_1v1, wins_1v1, losses_1v1 FROM players WHERE id = ?", (z_pid,)
        ).fetchone()
        assert (z_after["wins_1v1"] + z_after["losses_1v1"]) > (z_before["wins_1v1"] + z_before["losses_1v1"])
        assert z_after["elo_1v1"] != 1940, "Zattana must climb/move off 1940 ELO dynamically!"

    # --- BUG 2: FRIEND NICK WITH DOUBLE QUOTES (`4nto ama Kit>"<`) + SELF-HEAL CORRUPTED INVITE ---
    with db_mod.get_conn() as conn:
        anto = conn.execute(
            "SELECT id FROM players WHERE career_id = ? AND brawlhalla_id = ?", (cid, ANTO_BH_ID)
        ).fetchone()
        anto_pid = anto["id"]
        # Rename friend to include double quotes just like the beta tester did!
        conn.execute('UPDATE players SET name = ? WHERE id = ?', ('4nto ama Kit>"<', anto_pid))
        conn.execute(
            """
            INSERT OR REPLACE INTO friends (
                career_id, player_id, friendship_level, games_played_together,
                is_online_today, status_text, online_refreshed_date, wants_2v2_today, added_date
            ) VALUES (?, ?, 3, 2, 1, 'Online • Disponível p/ 2v2', '2026-01-04', 0, '2026-01-04')
            """,
            (cid, anto_pid),
        )
        # Simulate a legacy corrupted payload_json from pre-v0.16.1
        bad_payload = f'{{"friend_player_id": {anto_pid}, "friend_name": "4nto ama Kit>"<"}}'
        cur = conn.execute(
            """
            INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
            VALUES (?, 1, 1, '2026-01-05', 'friend_2v2_invite', 'Convite de Amigo: 4nto ama Kit>"< quer jogar Ranked 2v2!', 'Bora 2v2!', ?, 'unread', '2026-01-05T10:00:00')
            """,
            (cid, bad_payload),
        )
        bad_msg_id = cur.lastrowid

    # 2a. Even BEFORE migration runs, declining the corrupted invite MUST succeed cleanly (never 500 JSONDecodeError!)
    dec_bad = client.post(f"/api/careers/{cid}/inbox/{bad_msg_id}", json={"action": "decline"})
    assert dec_bad.status_code == 200 and dec_bad.json()["status"] == "declined"

    # 2b. Verify Self-Healing #12 repairs corrupted payloads on init_db!
    with db_mod.get_conn() as conn:
        cur2 = conn.execute(
            """
            INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
            VALUES (?, 1, 1, '2026-01-05', 'friend_2v2_invite', 'Convite 2', 'Bora!', ?, 'unread', '2026-01-05T11:00:00')
            """,
            (cid, bad_payload),
        )
        bad_msg_id2 = cur2.lastrowid
    db_mod.init_db(isolated_db)
    with db_mod.get_conn() as conn:
        repaired = conn.execute("SELECT payload_json FROM inbox_messages WHERE id = ?", (bad_msg_id2,)).fetchone()["payload_json"]
        parsed = json.loads(repaired)
        assert parsed["friend_player_id"] == anto_pid and parsed["friend_name"] == '4nto ama Kit>"<'

    # 2c. Accepting from Inbox succeeds cleanly & clears wants_2v2_today!
    acc_ok = client.post(f"/api/careers/{cid}/inbox/{bad_msg_id2}", json={"action": "accept"})
    assert acc_ok.status_code == 200 and acc_ok.json()["status"] == "accepted"

    # 2d. Newly generated friend_2v2_invite with `"` in name MUST produce 100% valid JSON!
    with db_mod.get_conn() as conn:
        conn.execute("DELETE FROM inbox_messages WHERE career_id = ? AND category = 'friend_2v2_invite'", (cid,))
        conn.execute("UPDATE friends SET online_refreshed_date = '2026-01-04', wants_2v2_today = 0, invite_dismissed_date = NULL WHERE career_id = ?", (cid,))
        # Advance across dates until a fresh invite triggers for our quote-named friend
        triggered_any = False
        for day_n in range(6, 30):
            d_str = f"2026-01-{day_n:02d}"
            tr = refresh_daily_friends_status(conn, cid, d_str, send_inbox_invite=True)
            if tr:
                triggered_any = True
                row_m = conn.execute(
                    "SELECT payload_json FROM inbox_messages WHERE career_id = ? AND category = 'friend_2v2_invite' AND event_date = ?",
                    (cid, d_str),
                ).fetchone()
                assert row_m is not None
                p_obj = json.loads(row_m["payload_json"])
                assert p_obj["friend_player_id"] == anto_pid
                assert p_obj["friend_name"] == '4nto ama Kit>"<'
                # Dismissing from Dashboard ALSO resolves the Inbox message!
                dismiss_friend_invite(conn, cid, anto_pid, inbox_status="declined")
                st_after = conn.execute(
                    "SELECT status FROM inbox_messages WHERE career_id = ? AND category = 'friend_2v2_invite' AND event_date = ?",
                    (cid, d_str),
                ).fetchone()["status"]
                assert st_after == "declined"
                break
        assert triggered_any, "Expected at least 1 invite to trigger within 24 days!"

    # --- BUG 3: SWITCHING PICK AFTER LV. 100 NEVER LEAKS LV. 100 XP ONTO NEW LEGEND ---
    # Level Wu Shang to Lv. 100 first!
    with db_mod.get_conn() as conn:
        xp100 = award_legend_xp(conn, cid, uid, "Wu Shang", xp_gain=xp_required_for_level(100) + 200, count_game=True, won=True)
        assert xp100["level"] == 100

    dash_100 = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_100["user"]["main_legend"] == "Wu Shang"
    assert dash_100["user"]["main_legend_level"] == 100
    assert dash_100["user"]["is_gold_name"] is True

    # Now switch 1v1 main legend to Morgwyn (brand-new unplayed legend!)
    sw = client.patch(f"/api/careers/{cid}/settings", json={"main_legend": "Morgwyn"})
    assert sw.status_code == 200

    # IMMEDIATELY check Dashboard & Ranked Overview: Morgwyn MUST be Lv. 1 (0 XP), NOT Lv. 99/100!
    dash_morg = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_morg["user"]["main_legend"] == "Morgwyn"
    assert dash_morg["user"]["main_legend_level"] == 1
    assert dash_morg["user"]["main_legend_xp"]["level"] == 1
    assert dash_morg["user"]["main_legend_xp"]["xp"] == 0
    assert dash_morg["user"]["is_gold_name"] is False

    # Play 1 single Ranked 1v1 match on Morgwyn -> Morgwyn MUST stay Lv. 1-2 (NEVER jump to Lv. 100!)
    rk_res = client.post(f"/api/careers/{cid}/ranked", json={"mode": "1v1", "best_of": 1}).json()
    sim_res = client.post(f"/api/careers/{cid}/series/{rk_res['series_id']}/simulate-all")
    assert sim_res.status_code == 200

    dash_after_1 = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_after_1["user"]["main_legend"] == "Morgwyn"
    assert dash_after_1["user"]["main_legend_level"] <= 3, f"Morgwyn leaked Lv.100 XP! Got Lv.{dash_after_1['user']['main_legend_level']}"
    assert dash_after_1["user"]["main_legend_xp"]["level"] <= 3
    assert dash_after_1["user"]["is_gold_name"] is False

    # Switch back to Wu Shang -> Wu Shang STILL keeps Lv. 100 & Golden Name!
    assert client.patch(f"/api/careers/{cid}/settings", json={"main_legend": "Wu Shang"}).status_code == 200
    dash_back = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_back["user"]["main_legend_level"] == 100
    assert dash_back["user"]["is_gold_name"] is True


def test_v17_longevity_org_protection_full_sim_strict_region_meta_top5_and_hltv(isolated_db):
    """
    Comprehensive v0.17.0 Longevity Mega-Update suite verifying ALL bugfixes & features:
      1) ORG OVR/POT protection across Ranked Split Reset + DB re-migration + Self-Healing #13 recovery!
      2) Full-Server + OVR>=84 Global simulation recovery (NO high-OVR pros stuck in Gold/Plat post-reset!)
         + live multi-legend XP progression in `top_legends_json`!
      3) Strict Regional Matchmaking (0 gringos in BRZ Ranked 1v1/2v2!) + rolling opponent diversity
         + fast 1v1 Spammar Ranked (allow_live_api=False)!
      4) Out-of-Server partner block (Duo invite, Trio form & Friend 2v2) with exact Bootcamp message!
      5) Harder User OVR progression curve (steep high-OVR diminishing returns + Ranked grind fatigue).
      6) Realistic 2v2 high-ELO math + 3v3 Dead-Queue Compression (>=2200 -> +1..+4; >=2400 -> +1)!
      7) Independent Seasonal Meta Shift + Weapon-Continuity Pro Main Migrations (non-Lv.100 pickup + old main preserved!).
      8) Semi-Annual Top 20 HLTV Awards Ceremony (Top 20 + Breakout + Best 2v2 Duo + /awards API + Profile badges & Top 5 Mains!).
    """
    import json
    import random
    import time
    from app.engine.elo import apply_series_elo
    from app.engine.meta_2v2 import (
        apply_seasonal_meta_shift,
        award_player_stat_xp,
        migrate_pros_to_seasonal_meta,
    )
    from app.engine.season import perform_ranked_split_reset
    from app.engine.world_sim import _simulate_npc_ranked_ladder

    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "V17Longevity",
            "region": "BRZ",
            "main_legend": "Bödvar",
            "archetype": "All-Rounder",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]

    with db_mod.get_conn() as conn:
        uid = int(conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (cid,)).fetchone()[0])
        conn.execute("UPDATE careers SET cash = 350000 WHERE id = ?", (cid,))

        # Verify master database Top-5 Mains seeded onto NPCs!
        sample_npc = conn.execute(
            "SELECT id, name, top_legends_json FROM players WHERE career_id = ? AND is_user = 0 AND region = 'BRZ' ORDER BY overall DESC LIMIT 1",
            (cid,),
        ).fetchone()
        assert sample_npc is not None
        parsed_top5 = json.loads(sample_npc["top_legends_json"] or "[]")
        assert len(parsed_top5) >= 5, f"Expected >=5 legends in top_legends_json, got {parsed_top5}"

    # Profile endpoint exposes full Top 5 Maestria de Lendas with live XP progress bars for NPCs!
    npc_prof = client.get(f"/api/careers/{cid}/players/{sample_npc['id']}/profile").json()
    assert len(npc_prof["legend_mastery"]) >= 5
    assert "progress_pct" in npc_prof["legend_mastery"][0]
    assert "xp" in npc_prof["legend_mastery"][0]

    # --- 1. ORG OVR/POT PROTECTION ACROSS RANKED RESET + RE-MIGRATION + SELF-HEALING #13 ---
    org_res = client.post(
        f"/api/careers/{cid}/org/create",
        json={"name": "Red Bull BRZ", "tag": "RB", "color_hex": "#38b6ff", "region": "BRZ"},
    )
    assert org_res.status_code == 200
    org_id = int(client.get(f"/api/careers/{cid}/org").json()["org"]["id"])

    with db_mod.get_conn() as conn:
        # Sign a BRZ pro (e.g. OVR 87) and evolve him to 95 OVR / 97 POT with +10 dynamic ORG potential growth!
        star = conn.execute(
            "SELECT id, brawlhalla_id, overall, potential FROM players WHERE career_id = ? AND is_user = 0 AND region = 'BRZ' AND overall BETWEEN 84 AND 89 LIMIT 1",
            (cid,),
        ).fetchone()
        star_pid = int(star["id"])
        base_pot = int(star["potential"])
        conn.execute(
            "UPDATE players SET organization_id = ?, overall = 95, potential = 97, neutral = 95, punish = 95, edgeguard = 95, mental = 95, teamplay = 95 WHERE id = ?",
            (org_id, star_pid),
        )
        conn.execute(
            """
            INSERT INTO contracts (
                career_id, player_id, organization_id, weekly_salary, signing_bonus,
                prize_cut_pct, training_bonus_pct, weeks_total, weeks_remaining, status, potential_growth_org
            ) VALUES (?, ?, ?, 1800, 0, 15, 20, 16, 12, 'active', 10)
            """,
            (cid, star_pid, org_id),
        )
        # Trigger a 6-month Ranked Split Reset (drops everyone's ELO below 2000!)
        reset_res = perform_ranked_split_reset(
            conn, cid, "2026-midseason", "Pós-Midseason 2026", "2026-06-16", 1, 24, "2026-06-16T12:00:00"
        )
        assert reset_res["hltv_awards"]["generated"] is True
        assert reset_res["hltv_awards"]["count"] == 20
        assert reset_res["meta_shift"]["migrated_count"] >= 1

    # Re-run init_db migrations right after reset -> ORG player MUST stay 95 OVR / 97 POT (NEVER wiped back to 87!)
    db_mod.init_db(isolated_db)
    with db_mod.get_conn() as conn:
        after_mig = conn.execute("SELECT overall, potential, elo_1v1 FROM players WHERE id = ?", (star_pid,)).fetchone()
        assert after_mig["elo_1v1"] < 2000  # Confirm he was indeed post-reset <2000 ELO!
        assert after_mig["overall"] == 95 and after_mig["potential"] == 97, (
            f"ORG star was wiped after reset+migration! Got {dict(after_mig)}"
        )

        # Also test Self-Healing #13: simulate a legacy save whose ORG star had ALREADY been wiped to base_pot while potential_growth_org=10!
        conn.execute("UPDATE players SET overall = 85, potential = ? WHERE id = ?", (base_pot, star_pid))
    db_mod.init_db(isolated_db)
    with db_mod.get_conn() as conn:
        healed = conn.execute("SELECT overall, potential FROM players WHERE id = ?", (star_pid,)).fetchone()
        assert healed["potential"] >= min(99, base_pot + 10), f"Self-healing #13 failed to restore POT: {dict(healed)}"
        assert healed["overall"] >= 90, f"Self-healing #13 failed to restore OVR: {dict(healed)}"

    # --- 2. FULL-SERVER + OVR>=84 GLOBAL POST-RESET RECOVERY + LIVE TOP-5 XP ---
    with db_mod.get_conn() as conn:
        # Pick a foreign OVR>=86 star (US-E or EU) and a BRZ OVR>=86 star right after split reset (both sitting <1900 ELO!)
        brz_pro = conn.execute(
            "SELECT id, elo_1v1, main_legend_xp FROM players WHERE career_id = ? AND is_user = 0 AND region = 'BRZ' AND overall >= 86 LIMIT 1",
            (cid,),
        ).fetchone()
        foreign_pro = conn.execute(
            "SELECT id, elo_1v1 FROM players WHERE career_id = ? AND is_user = 0 AND region != 'BRZ' AND overall >= 86 LIMIT 1",
            (cid,),
        ).fetchone()
        elo_brz_0 = int(brz_pro["elo_1v1"])
        elo_for_0 = int(foreign_pro["elo_1v1"])
        xp_brz_0 = int(brz_pro["main_legend_xp"] or 0)

        rng = random.Random(2026)
        sim_out = None
        for _ in range(4):
            sim_out = _simulate_npc_ranked_ladder(conn, cid, rng, user_active_region="BRZ")
        assert sim_out["players_simulated"] >= 400  # Full local server + global OVR>=84!

        brz_after = conn.execute("SELECT elo_1v1, main_legend_xp, top_legends_json FROM players WHERE id = ?", (brz_pro["id"],)).fetchone()
        for_after = conn.execute("SELECT elo_1v1 FROM players WHERE id = ?", (foreign_pro["id"],)).fetchone()
        assert int(brz_after["elo_1v1"]) > elo_brz_0 + 180, f"BRZ pro failed to climb post-reset: {elo_brz_0} -> {brz_after['elo_1v1']}"
        assert int(for_after["elo_1v1"]) > elo_for_0 + 150, f"Foreign OVR>=86 pro stuck post-reset: {elo_for_0} -> {for_after['elo_1v1']}"
        assert int(brz_after["main_legend_xp"]) > xp_brz_0

    # --- 3. STRICT REGIONAL MATCHMAKING + OPPONENT DIVERSITY + FAST SPAMMAR RANKED ---
    t0 = time.perf_counter()
    spam_r = client.post(f"/api/careers/{cid}/ranked/spam", json={"mode": "1v1", "count": 10})
    elapsed = time.perf_counter() - t0
    assert spam_r.status_code == 200, spam_r.text
    spam_data = spam_r.json()
    assert spam_data["games_played"] == 10
    assert elapsed < 6.0, f"Spammar Ranked 1v1 too slow ({elapsed:.2f}s — should skip live API calls!)"

    opp_ids = [m["opponent_id"] for m in spam_data["matches"]]
    assert len(set(opp_ids)) >= 7, f"Poor opponent diversity in 10 Ranked 1v1 games: {opp_ids}"
    with db_mod.get_conn() as conn:
        opp_regs = [
            r[0]
            for r in conn.execute(
                f"SELECT region FROM players WHERE id IN ({','.join('?' * len(opp_ids))})",
                opp_ids,
            ).fetchall()
        ]
    assert all(reg == "BRZ" for reg in opp_regs), f"Foreign server leaked into BRZ 1v1 matchmaking! {opp_regs}"

    # --- 4. BLOCK PLAYING WITH OUT-OF-SERVER PARTNERS (DUO, TRIO, FRIEND 2v2) ---
    with db_mod.get_conn() as conn:
        gringo = conn.execute(
            "SELECT id, region FROM players WHERE career_id = ? AND is_user = 0 AND region = 'US-E' ORDER BY overall DESC LIMIT 1",
            (cid,),
        ).fetchone()
        brz_mate = conn.execute(
            "SELECT id FROM players WHERE career_id = ? AND is_user = 0 AND region = 'BRZ' ORDER BY overall ASC LIMIT 1",
            (cid,),
        ).fetchone()
        conn.execute("UPDATE careers SET ranked_matches_this_week = 0 WHERE id = ?", (cid,))

    # 4a. Duo invite blocked with Bootcamp message
    inv_gringo = client.post(f"/api/careers/{cid}/duos/invite", json={"target_player_id": gringo["id"], "role": "camp"}).json()
    assert inv_gringo["accepted"] is False
    assert "US-E" in inv_gringo["reason"] and "Bootcamp" in inv_gringo["reason"]

    # 4b. Trio form blocked with Bootcamp message
    trio_gringo = client.post(
        f"/api/careers/{cid}/trios/form",
        json={"partner1_id": brz_mate["id"], "partner2_id": gringo["id"], "role": "camp"},
    ).json()
    assert trio_gringo["accepted"] is False
    assert "US-E" in trio_gringo["reason"] and "Bootcamp" in trio_gringo["reason"]

    # 4c. Friend play-2v2 blocked with HTTP 400 + Bootcamp message
    play_gringo = client.post(f"/api/careers/{cid}/friends/{gringo['id']}/play-2v2")
    assert play_gringo.status_code == 400
    assert "US-E" in play_gringo.json()["detail"] and "Bootcamp" in play_gringo.json()["detail"]

    # 4d. Profile exposes same_active_server=False for foreign players
    gringo_prof = client.get(f"/api/careers/{cid}/players/{gringo['id']}/profile").json()
    assert gringo_prof["relationship"]["same_active_server"] is False
    assert gringo_prof["relationship"]["player_active_server"] == "US-E"

    # --- 5. HARDER USER OVR PROGRESSION CURVE ---
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE players SET overall = 88, potential = 96, neutral = 88, xp_neutral = 0 WHERE id = ?", (uid,))
        res_xp = award_player_stat_xp(conn, uid, {"neutral": 15.0})
        # At 88 OVR, diminishing = 0.22 -> 15 * 0.22 = 3.3 XP (nowhere near +1 stat per day!)
        assert res_xp["xp_added"]["neutral"] <= 4.0
        assert res_xp["points_gained"].get("neutral", 0) == 0

    # --- 6. 3v3 DEAD-QUEUE COMPRESSION ABOVE 2200 & 2400 ---
    with db_mod.get_conn() as conn:
        u_trio = conn.execute(
            "SELECT * FROM trios WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ? OR player3_id = ?) LIMIT 1",
            (cid, uid, uid, uid),
        ).fetchone()
        opp_trio = conn.execute(
            "SELECT * FROM trios WHERE career_id = ? AND is_active = 1 AND id != ? LIMIT 1",
            (cid, u_trio["id"]),
        ).fetchone()
        # Case A: User trio at 2250 wins vs 2240 -> MUST gain only +1..+4!
        conn.execute("UPDATE trios SET elo_3v3 = 2250, md10_completed = 1, md10_games = 10 WHERE id = ?", (u_trio["id"],))
        conn.execute("UPDATE trios SET elo_3v3 = 2240 WHERE id = ?", (opp_trio["id"],))
        res_2250 = apply_series_elo(
            conn, cid, 999901, "3v3", winner_side=1,
            p1_ids=[u_trio["player1_id"], u_trio["player2_id"], u_trio["player3_id"]],
            p2_ids=[opp_trio["player1_id"], opp_trio["player2_id"], opp_trio["player3_id"]],
            score1=1, score2=0, tier="ranked", season=1, week=24, best_of=1,
        )
        assert 1 <= res_2250["elo_delta_user"] <= 4, f"3v3 at 2250 gained too much: +{res_2250['elo_delta_user']}"

        # Case B: User trio at 2410 wins vs 2350 -> MUST gain strictly +1!
        conn.execute("UPDATE trios SET elo_3v3 = 2410 WHERE id = ?", (u_trio["id"],))
        conn.execute("UPDATE trios SET elo_3v3 = 2350 WHERE id = ?", (opp_trio["id"],))
        res_2410 = apply_series_elo(
            conn, cid, 999902, "3v3", winner_side=1,
            p1_ids=[u_trio["player1_id"], u_trio["player2_id"], u_trio["player3_id"]],
            p2_ids=[opp_trio["player1_id"], opp_trio["player2_id"], opp_trio["player3_id"]],
            score1=1, score2=0, tier="ranked", season=1, week=24, best_of=1,
        )
        assert res_2410["elo_delta_user"] == 1, f"3v3 at 2410 should strictly gain +1, got +{res_2410['elo_delta_user']}"

    # --- 7. WEAPON-CONTINUITY PRO META MIGRATION (NON-LV.100 PICKUP) ---
    with db_mod.get_conn() as conn:
        # Force a controlled Sword=S, Orb=S, Hammer=D meta shift & verify a Bödvar pro migrates cleanly with Sword continuity!
        bodvar_pro = conn.execute(
            "SELECT id FROM players WHERE career_id = ? AND is_user = 0 AND region = 'BRZ' AND organization_id IS NULL LIMIT 1",
            (cid,),
        ).fetchone()
        conn.execute(
            "UPDATE players SET main_legend = 'Bödvar', weapon1 = 'Sword', weapon2 = 'Hammer', overall = 88, main_legend_level = 82, main_legend_xp = 175000, top_legends_json = ? WHERE id = ?",
            (json.dumps([{"legend": "Bödvar", "level": 82, "xp": 175000}]), bodvar_pro["id"]),
        )
        old_t = {"Sword": "A", "Orb": "B", "Hammer": "A", "Spear": "A", "Blasters": "A", "Gauntlets": "B", "Bow": "B", "Axe": "B", "Katars": "B", "Battle Boots": "B", "Chakram": "B", "Cannon": "C", "Rocket Lance": "C", "Scythe": "D", "Greatsword": "D"}
        new_t = {**old_t, "Sword": "S", "Orb": "S", "Hammer": "D"}
        # Run with deterministic seed until our test Bödvar migrates (62% per roll -> 1-2 tries)
        migrated_bodvar = None
        for seed_i in range(15):
            migrate_pros_to_seasonal_meta(conn, cid, old_t, new_t, active_region="BRZ", rng=random.Random(seed_i))
            chk = conn.execute("SELECT main_legend, secondary_legend, weapon1, weapon2, main_legend_level, top_legends_json FROM players WHERE id = ?", (bodvar_pro["id"],)).fetchone()
            if chk["main_legend"] != "Bödvar":
                migrated_bodvar = chk
                break
        assert migrated_bodvar is not None
        assert "Sword" in (migrated_bodvar["weapon1"], migrated_bodvar["weapon2"])  # Weapon continuity kept Sword!
        assert migrated_bodvar["secondary_legend"] == "Bödvar"
        assert migrated_bodvar["main_legend_level"] < 40  # Brand-new meta pick does NOT jump to Lv.100!
        saved_pool = json.loads(migrated_bodvar["top_legends_json"])
        assert any(it["legend"] == "Bödvar" and it["level"] == 82 for it in saved_pool)  # Old main preserved!

    # --- 8. SEMI-ANNUAL TOP 20 HLTV AWARDS API & PLAYER PROFILE BADGES ---
    awards_res = client.get(f"/api/careers/{cid}/awards")
    assert awards_res.status_code == 200
    aw = awards_res.json()
    assert aw["is_live_projection"] is False
    assert aw["selected_split_key"] == "2026-midseason"
    assert len(aw["top20"]) == 20
    assert aw["top20"][0]["rank_num"] == 1 and aw["top20"][0]["rating_score"] >= 1.25
    assert aw["breakout"] is not None
    assert aw["best_duo"] is not None

    # MVP's Player Profile MUST display their permanent HLTV Top 20 Award badge!
    mvp_pid = aw["top20"][0]["player_id"]
    mvp_prof = client.get(f"/api/careers/{cid}/players/{mvp_pid}/profile").json()
    assert len(mvp_prof["hltv_awards"]) >= 1
    assert "#1 MVP" in mvp_prof["hltv_awards"][0]["badge_label"]

    # Live race projection also works on demand!
    live_aw = client.get(f"/api/careers/{cid}/awards?split_key=live").json()
    assert live_aw["is_live_projection"] is True
    assert len(live_aw["top20"]) == 20


def test_v17_phase2_generations_rivalries_shuffle_lan_phases_hall_and_spam10(isolated_db):
    """
    Verifies all v0.17.0-alpha Phase 2 Longevity Systems & QoL end-to-end:
      1. QoL "Spammar 10" (`count=10`) runs exactly 10 matches, leaving 10 daily games for a second mode (e.g. 2v2 MD10).
      2. Annual Generation Cycle: ages players +1, retires veterans to The Originals & Hall of Fame,
         spawns 22 Newgen prodigies (15-17yo, POT 87-96, Free Agents) & supports `newgen_only=true` ranking filter.
      3. Dynamic Rivalries & Permanent H2H: 3 camp meetings crown Official Rivalry, surfaced on Profile,
         `/rivalries`, and Matchday briefing (`is_lan_stage` + `rivalry`).
      4. Post-BCX Roster Shuffle Window: splits NPC duos, forms fresh Superduos, releases Tier 2/3 stars to Free Agency,
         and records permanent Hall of Fame milestone.
      5. Career Phases (Prime / Slump) & LAN Factor: exposed on Dashboard/Profile, Resting & Main Swap snap User out
         of Slump, and `_phase_and_lan_modifier` alters LAN/Prime/Slump power accurately.
      6. Hall of Fame & Career Timeline API (`/hall-of-fame`) with category filtering, legends wall, newgens & rivalries!
    """
    import random
    from app.db import database as db_mod
    from app.engine.longevity import (
        record_rivalry_meeting,
        run_annual_generation_cycle,
        run_post_bcx_roster_shuffle,
    )
    from app.engine.simulator import _phase_and_lan_modifier

    client = TestClient(fastapi_app)

    res = client.post(
        "/api/careers",
        json={
            "player_name": "Kitsune",
            "region": "BRZ",
            "main_legend": "Mordex",
            "secondary_legend": "Wu Shang",
            "archetype": "Aggressive",
            "starting_tier": "diamond",
        },
    )
    assert res.status_code == 200
    cid = res.json()["career_id"]
    dash0 = client.get(f"/api/careers/{cid}/dashboard").json()
    uid = dash0["user"]["id"]
    start_age = dash0["user"]["age"]
    assert 15 <= start_age <= 25
    assert 50 <= dash0["user"]["lan_factor"] <= 99
    assert dash0["user"]["lan_badge"] is not None

    # --- 1. QOL "SPAMMAR 10": 10 games in 1v1 + 10 games in 2v2 MD10 on the SAME day! ---
    sp1 = client.post(f"/api/careers/{cid}/ranked/spam", json={"mode": "1v1", "count": 10})
    assert sp1.status_code == 200, sp1.text
    sp1_d = sp1.json()
    assert sp1_d["games_played"] == 10
    ov1 = client.get(f"/api/careers/{cid}/ranked/overview").json()
    assert ov1["career"]["ranked_matches_this_week"] == 10
    assert ov1["career"]["ranked_matches_limit"] == 20

    # Recruit a BRZ Duo partner and immediately run "Spammar 10" in 2v2 to finish MD10!
    with db_mod.get_conn() as conn:
        partner_row = conn.execute(
            "SELECT id, name FROM players WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND region = 'BRZ' AND overall BETWEEN 76 AND 84 LIMIT 1",
            (cid,),
        ).fetchone()
        conn.execute("UPDATE players SET overall = 90, potential = 95 WHERE id = ?", (uid,))
        conn.execute("UPDATE careers SET cash = 200000 WHERE id = ?", (cid,))
    assert client.post(f"/api/careers/{cid}/duos/invite", json={"target_player_id": partner_row["id"], "role": "camp"}).json()["accepted"] is True

    sp2 = client.post(
        f"/api/careers/{cid}/ranked/spam",
        json={"mode": "2v2", "partner_id": partner_row["id"], "count": 10},
    )
    assert sp2.status_code == 200, sp2.text
    assert sp2.json()["games_played"] == 10
    ov2 = client.get(f"/api/careers/{cid}/ranked/overview").json()
    assert ov2["career"]["ranked_matches_this_week"] == 20
    assert ov2["active_duo"]["md10_completed"] is True

    # --- 2. ANNUAL AGING + SCARCE SECRET REGENS (6M STRONG / 12M MEDIUM & WEAK) + MATCHED RETIREMENTS ---
    from app.engine.longevity import run_split_regen_cycle

    with db_mod.get_conn() as conn:
        # Ensure aging veterans exist at age 29-31 across regions so matched retirements can trigger
        v_rows = conn.execute(
            "SELECT id FROM players WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND id != ? AND overall >= 83 LIMIT 12",
            (cid, partner_row["id"]),
        ).fetchall()
        for vr in v_rows:
            conn.execute("UPDATE players SET age = 30 WHERE id = ?", (vr["id"],))
        gen_out = run_annual_generation_cycle(
            conn, cid, new_year=2027, iso_date="2027-01-01", season=2, week=1, active_region="BRZ", rng=random.Random(42)
        )
        # 6-month Midseason split: ONLY 1 regen per Strong region (US-W, US-E, EU, BRZ) = 4 total, POT 87..95!
        reg_mid = run_split_regen_cycle(
            conn, cid, split_key="2027-midseason", is_full_season_reset=False, iso_date="2027-06-16", season=2, week=25, rng=random.Random(42)
        )
        # 12-month Post-BCX split: Strong (4) + Medium (MENA/SEA max 91) + Weak (AUS/SAF/JPN max 89) = 9 total!
        reg_bcx = run_split_regen_cycle(
            conn, cid, split_key="2027-bcx", is_full_season_reset=True, iso_date="2027-11-18", season=2, week=47, rng=random.Random(43)
        )
    assert gen_out.get("already_ran") is not True
    assert reg_mid["regens_spawned"] == 4
    assert len(reg_mid["retired"]) <= reg_mid["regens_spawned"]
    assert reg_bcx["regens_spawned"] == 9
    assert len(reg_bcx["retired"]) <= reg_bcx["regens_spawned"]

    # Verify regional potential caps & secret discovery ONLY when added as friend!
    with db_mod.get_conn() as conn:
        mid_regs = conn.execute(
            "SELECT id, region, age, potential FROM players WHERE career_id = ? AND is_newgen = 1",
            (cid,),
        ).fetchall()
    assert len(mid_regs) == 13
    for mr in mid_regs:
        assert 15 <= mr["age"] <= 18
        if mr["region"] in ("US-W", "US-E", "EU", "BRZ"):
            assert 87 <= mr["potential"] <= 95
        elif mr["region"] in ("MENA", "SEA"):
            assert 86 <= mr["potential"] <= 91
        else:
            assert 84 <= mr["potential"] <= 89

    # Adding a Regen as friend reveals the secret discovery popup!
    brz_regen = next(mr for mr in mid_regs if mr["region"] == "BRZ")
    add_reg = client.post(f"/api/careers/{cid}/friends/add", json={"target_player_id": brz_regen["id"]}).json()
    assert add_reg["accepted"] is True
    assert add_reg["found_regen"] is True
    assert "Regen" in add_reg["reason"]

    # Check User aged by +1
    dash_aged = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_aged["user"]["age"] == start_age + 1

    # --- 3. DYNAMIC RIVALRIES & PERMANENT H2H ---
    with db_mod.get_conn() as conn:
        rival_row = conn.execute(
            "SELECT id, name FROM players WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND region = 'BRZ' AND id != ? LIMIT 1",
            (cid, partner_row["id"]),
        ).fetchone()
        rid = rival_row["id"]
        record_rivalry_meeting(conn, cid, rid, "1v1", True, True, True, "2027-02-01", 2, 5)
        record_rivalry_meeting(conn, cid, rid, "1v1", False, True, True, "2027-03-01", 2, 9)
        rv_final = record_rivalry_meeting(conn, cid, rid, "1v1", True, True, True, "2027-04-01", 2, 13)
    assert rv_final["is_official"] is True
    assert rv_final["meetings_total"] == 3
    assert rv_final["user_wins"] == 2 and rv_final["opp_wins"] == 1

    rv_api = client.get(f"/api/careers/{cid}/rivalries?only_official=true").json()
    assert len(rv_api["rivalries"]) >= 1
    assert any(r["opponent_id"] == rid and r["is_official"] is True for r in rv_api["rivalries"])

    # Check Profile H2H & User Rivalries list
    rival_prof = client.get(f"/api/careers/{cid}/players/{rid}/profile").json()
    assert rival_prof["rivalry_h2h"] is not None
    assert rival_prof["rivalry_h2h"]["is_official"] is True
    assert rival_prof["rivalry_h2h"]["meetings_total"] == 3 and rival_prof["rivalry_h2h"]["camp_meetings"] == 3
    assert rival_prof["rivalry_h2h"]["user_wins"] == 2 and rival_prof["rivalry_h2h"]["opp_wins"] == 1

    user_prof = client.get(f"/api/careers/{cid}/players/{uid}/profile").json()
    assert any(r["opponent_id"] == rid for r in user_prof["rivalries"])

    # --- 4. POST-BCX ROSTER SHUFFLE WINDOW ---
    with db_mod.get_conn() as conn:
        shuf_out = run_post_bcx_roster_shuffle(
            conn, cid, year=2026, iso_date="2026-11-24", season=1, week=47, active_region="BRZ", rng=random.Random(7)
        )
    assert shuf_out.get("already_ran") is not True
    assert shuf_out["duos_split"] >= 1
    assert len(shuf_out["superduos_formed"]) >= 1
    assert len(shuf_out["freed_agents"]) >= 1

    # --- 5. CAREER PHASES (PRIME / SLUMP) & LAN FACTOR MODIFIERS ---
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE players SET career_phase = 'prime', lan_factor = 96 WHERE id = ?", (uid,))
        p_prime_lan = conn.execute("SELECT * FROM players WHERE id = ?", (uid,)).fetchone()
        mod_prime_lan = _phase_and_lan_modifier(p_prime_lan, is_lan_stage=True)

        conn.execute("UPDATE players SET career_phase = 'slump', lan_factor = 58 WHERE id = ?", (uid,))
        p_slump_lan = conn.execute("SELECT * FROM players WHERE id = ?", (uid,)).fetchone()
        mod_slump_lan = _phase_and_lan_modifier(p_slump_lan, is_lan_stage=True)

        assert mod_prime_lan > 4.0 and mod_slump_lan < -3.0

        # Reset weekly training flag so user can Rest to snap out of Slump!
        conn.execute("UPDATE careers SET training_done_this_week = 0, energy = 70 WHERE id = ?", (cid,))

    rest_res = client.post(f"/api/careers/{cid}/train", json={"focus": "rest"})
    assert rest_res.status_code == 200
    dash_recovered = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_recovered["user"]["career_phase"] == "normal"

    # Also test Main Legend Swap clears Slump!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE players SET career_phase = 'slump', phase_weeks_left = 2 WHERE id = ?", (uid,))
    swap_res = client.patch(f"/api/careers/{cid}/settings", json={"main_legend": "Asuri", "secondary_legend": "Mordex"})
    assert swap_res.status_code == 200
    dash_swapped = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_swapped["user"]["career_phase"] == "normal"

    # --- 6. HALL OF FAME & CAREER TIMELINE API + ORG FOUNDATION MILESTONE ---
    org_res = client.post(
        f"/api/careers/{cid}/org/create",
        json={"name": "Kitsune Legends", "tag": "KIT", "color_hex": "#38bdf8", "region": "BRZ"},
    )
    assert org_res.status_code == 200

    hof = client.get(f"/api/careers/{cid}/hall-of-fame").json()
    assert hof["counts"]["total_events"] >= 3
    assert "newgens_count" not in hof["counts"]  # Regens are strictly secret & hidden!
    assert hof["counts"]["official_rivalries"] >= 1
    years_present = [y["year"] for y in hof["timeline"]]
    assert 2026 in years_present
    assert len(hof.get("newgens", [])) == 0
    assert any(r["opponent_id"] == rid for r in hof["rivalries"])

    # Category filter works cleanly
    hof_um = client.get(f"/api/careers/{cid}/hall-of-fame?category=user_milestone").json()
    assert all(ev["category"] == "user_milestone" for y in hof_um["timeline"] for ev in y["events"])
    assert len(hof_um["timeline"]) >= 1


def test_schema_upgrade_from_pre_v17_save(tmp_path):
    """Regression guard: init_db() MUST upgrade an older pre-v17 DB without `is_newgen`/`lan_factor` cleanly."""
    import sqlite3
    from app.db.database import init_db

    legacy_db = tmp_path / "legacy_pre_v17.db"
    init_db(legacy_db)
    # Strip the v0.17 Phase 2 columns & index from `players` to emulate an existing v0.16 save on disk!
    conn = sqlite3.connect(legacy_db)
    conn.execute("DROP INDEX IF EXISTS idx_players_newgen")
    for col in ("age", "is_newgen", "spawned_year", "career_phase", "phase_weeks_left", "lan_factor"):
        conn.execute(f"ALTER TABLE players DROP COLUMN {col}")
    conn.commit()
    conn.close()

    # Re-running init_db() MUST succeed cleanly without OperationalError: no such column: is_newgen!
    init_db(legacy_db)
    conn = sqlite3.connect(legacy_db)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(players)").fetchall()}
    idxs = {r[1] for r in conn.execute("PRAGMA index_list(players)").fetchall()}
    conn.close()
    assert {"age", "is_newgen", "spawned_year", "career_phase", "phase_weeks_left", "lan_factor"}.issubset(cols)
    assert "idx_players_newgen" in idxs


def test_v17_phase3_worldcup_crew_press_bcx_org_and_creator(isolated_db):
    """
    Comprehensive End-to-End Test for v0.17.0-alpha Phase 3 Mega-Update:
      1. Brawl World Cup (32 Trios: Top 4 x 8 regions) + Survival Crew Battle 3v3 (3x 1v1 stock carryover + lineup reorder)
      2. Post-Tournament Stage Press Conference & Trash Talk (Humble / Confident / Trash Talk heating rivalry)
      3. Authentic BCX Fri (2v2 to Top 4) / Sat (1v1 to Top 8) / Sun (Championship Sunday unlock)
      4. Expanded User ORG Upgrades (6 Pillars up to Nv.8 / 24 Roster Cap + Academy + Media) & Living NPC ORG Economy (Super-ORG buyout + Crisis)
      5. Complete Content Creation Hub (YouTube AdSense, Twitch Views + Donates, Discord Server + Events, Upgrades, Ranked Fan Friend Request, 85+ Pro ORG Application, & 12 Real Streamer Sponsors!)
    """
    import random
    from app.engine.content_creator import (
        maybe_trigger_pro_org_application,
        maybe_trigger_ranked_fan_friend_request,
        settle_monday_creator_income,
    )
    from app.engine.longevity import record_rivalry_meeting
    from app.engine.org_manager import run_living_org_economy
    from app.engine.press_conference import maybe_create_press_conference
    from app.engine.season import advance_day, get_season_schedule, launch_single_tournament

    # Verify custom Brawl World Cup logo asset exists on disk!
    logo_path = Path(__file__).resolve().parents[2] / "frontend" / "public" / "assets" / "camps" / "brawl_world_cup.png"
    assert logo_path.exists() and logo_path.stat().st_size > 10000

    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "WorldChamp",
            "region": "BRZ",
            "main_legend": "Mordex",
            "archetype": "All-Rounder",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]
    dash0 = client.get(f"/api/careers/{cid}/dashboard").json()
    uid = dash0["user"]["id"]

    # --- 1. BRAWL WORLD CUP (32 TRIOS, 8 REGIONS) + SURVIVAL CREW BATTLE 3v3 ---
    sched = get_season_schedule(1, "BRZ")
    bwc_ev = next((e for e in sched if "Brawl World Cup" in e["name"]), None)
    assert bwc_ev is not None
    assert bwc_ev["size_3v3_trios"] == 32
    assert bwc_ev["variant"] == "crew_battle"
    assert bwc_ev["banner_image"] == "/assets/camps/brawl_world_cup.png"

    with db_mod.get_conn() as conn:
        # Give user a BRZ trio & cash so user enters Brawl World Cup directly
        mates = conn.execute(
            "SELECT id, name FROM players WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND region = 'BRZ' ORDER BY overall DESC LIMIT 2",
            (cid,),
        ).fetchall()
        conn.execute("UPDATE players SET overall = 94, potential = 96 WHERE id = ?", (uid,))
        conn.execute("UPDATE careers SET cash = 2500000, fanbase = 12000 WHERE id = ?", (cid,))
        conn.execute(
            """
            INSERT INTO trios (career_id, player1_id, player2_id, player3_id, team_name, region, chemistry, elo_3v3, peak_elo_3v3, md10_games, md10_completed, is_camp_trio, is_active, formed_week)
            VALUES (?, ?, ?, ?, 'BRZ Seleção', 'BRZ', 80, 2350, 2350, 10, 1, 1, 1, 1)
            """,
            (cid, uid, mates[0]["id"], mates[1]["id"]),
        )
        bwc_tid = launch_single_tournament(
            conn, cid, mode="3v3", include_user=True, event_date=bwc_ev["date"], event_key=bwc_ev["event_key"]
        )
        entries_cnt = conn.execute("SELECT COUNT(*) FROM tournament_entries WHERE tournament_id = ?", (bwc_tid,)).fetchone()[0]
        assert entries_cnt == 32
        u_ser = conn.execute(
            "SELECT id FROM series WHERE tournament_id = ? AND involves_user = 1 AND status IN ('ready', 'in_progress') LIMIT 1",
            (bwc_tid,),
        ).fetchone()
        assert u_ser is not None
        crew_sid = u_ser["id"]

    # Fetch Matchday -> crew_state initialized with 3 fighters per side (9 stocks each)
    brief = client.get(f"/api/careers/{cid}/series/{crew_sid}").json()
    cs = brief["crew_state"]
    assert cs is not None and cs["mode"] == "survival_crew_battle"
    assert len(cs["side1"]) == 3 and len(cs["side2"]) == 3
    assert cs["stocks_total_1"] == 9 and cs["stocks_total_2"] == 9
    assert cs["can_reorder"] is True

    # Reorder user's crew lineup before Bout #1!
    user_side = brief["user_side"]
    u_crew = cs["side1"] if user_side == 1 else cs["side2"]
    reversed_ids = [f["player_id"] for f in reversed(u_crew)]
    reord = client.post(f"/api/careers/{cid}/series/{crew_sid}/crew-order", json={"player_ids": reversed_ids})
    assert reord.status_code == 200
    reord_list = reord.json()["crew_state"]["side1" if user_side == 1 else "side2"]
    assert [f["player_id"] for f in reord_list] == reversed_ids

    # Simulate Bout #1 -> 1 fighter eliminated, winner carries exact remaining stocks (1..3) into Bout #2!
    b1 = client.post(f"/api/careers/{cid}/series/{crew_sid}/simulate-game")
    assert b1.status_code == 200, b1.text
    brief_after1 = client.get(f"/api/careers/{cid}/series/{crew_sid}").json()
    cs1 = brief_after1["crew_state"]
    assert cs1["can_reorder"] is False
    assert len(cs1["bouts_log"]) == 1
    assert (cs1["stocks_total_1"] + cs1["stocks_total_2"]) < 18
    # Exactly 1 fighter eliminated across both crews after Bout #1
    elim_cnt = sum(1 for f in cs1["side1"] + cs1["side2"] if f["eliminated"])
    assert elim_cnt == 1

    # Simulate remaining bouts to finish Crew Battle!
    b_all = client.post(f"/api/careers/{cid}/series/{crew_sid}/simulate-all")
    assert b_all.status_code == 200 and b_all.json()["series_completed"] is True
    assert max(b_all.json()["score1"], b_all.json()["score2"]) == 3

    # --- 2. POST-CAMP PRESS CONFERENCE & TRASH TALK ---
    with db_mod.get_conn() as conn:
        riv = conn.execute(
            "SELECT id, name FROM players WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND id NOT IN (?, ?) LIMIT 1",
            (cid, mates[0]["id"], mates[1]["id"]),
        ).fetchone()
        for _ in range(3):
            record_rivalry_meeting(conn, cid, riv["id"], "1v1", True, True, True, "2026-08-15", 1, 33)
        pc_id = maybe_create_press_conference(
            conn, cid, bwc_tid, "Brawl World Cup 2026", "lan", 1, "2026-08-15",
            rival_id=riv["id"], rival_name=riv["name"], trigger_kind="title",
        )
        assert pc_id is not None

    dash_pc = client.get(f"/api/careers/{cid}/dashboard").json()
    assert dash_pc["pending_press_conference"] is not None
    assert dash_pc["pending_press_conference"]["id"] == pc_id
    assert len(dash_pc["pending_press_conference"]["options"]) == 3

    ans_tt = client.post(f"/api/careers/{cid}/press-conferences/{pc_id}/answer", json={"style": "trashtalk"})
    assert ans_tt.status_code == 200
    ans_d = ans_tt.json()
    assert ans_d["fanbase_delta"] >= 500
    assert ans_d["rivalry_heat_delta"] > 0
    # Pending cleared after answer!
    assert client.get(f"/api/careers/{cid}/dashboard").json()["pending_press_conference"] is None

    # --- 3. AUTHENTIC BCX FRI (2v2 TO TOP 4) / SAT (1v1 TO TOP 8) / SUN (CHAMPIONSHIP SUNDAY) ---
    bcx_fri = next((e for e in sched if e.get("event_key") == "bcx_2v2"), None)
    bcx_sat = next((e for e in sched if e.get("event_key") == "bcx_1v1"), None)
    bcx_sun = next((e for e in sched if e.get("event_key") == "bcx_sunday"), None)
    assert bcx_fri is not None and bcx_sat is not None and bcx_sun is not None
    assert bcx_fri["date"] < bcx_sat["date"] < bcx_sun["date"]

    with db_mod.get_conn() as conn:
        # Close BWC tournament so advance_day won't block on it
        conn.execute("UPDATE tournaments SET status = 'completed' WHERE id = ?", (bwc_tid,))
        conn.execute("UPDATE series SET status = 'completed' WHERE tournament_id = ?", (bwc_tid,))
        conn.execute("UPDATE careers SET career_date = ? WHERE id = ?", (bcx_sat["date"], cid))
        bcx_1v1_tid = launch_single_tournament(
            conn, cid, mode="1v1", include_user=False, event_date=bcx_sat["date"], event_key=bcx_sat["event_key"]
        )
        t_bcx = conn.execute("SELECT status, bcx_stage, bcx_unlock_date FROM tournaments WHERE id = ?", (bcx_1v1_tid,)).fetchone()
        assert t_bcx["bcx_stage"] == "day1_locked"
        assert t_bcx["bcx_unlock_date"] == bcx_sun["date"]
        assert t_bcx["status"] == "in_progress"  # Paused cleanly BEFORE Top 8!

    br_bcx = client.get(f"/api/careers/{cid}/tournaments/{bcx_1v1_tid}").json()
    assert br_bcx["phase_progress"]["bcx_finals_locked"] is True

    # Advance 1 day to Sunday -> Championship Sunday auto-unlocks and finishes CPU BCX!
    with db_mod.get_conn() as conn:
        adv_sun = advance_day(conn, cid, days=1)
        assert adv_sun["current_date"] == bcx_sun["date"]
        t_bcx_sun = conn.execute("SELECT status, bcx_stage FROM tournaments WHERE id = ?", (bcx_1v1_tid,)).fetchone()
        assert t_bcx_sun["bcx_stage"] == "finals_unlocked"
        assert t_bcx_sun["status"] == "completed"

    # --- 4. EXPANDED ORG UPGRADES (6 PILLARS, UP TO NV.8 / 24 VAGAS) + LIVING ORG ECONOMY ---
    assert client.post(
        f"/api/careers/{cid}/org/create",
        json={"name": "Galacticos BR", "tag": "GAL", "color_hex": "#ffd700", "region": "BRZ"},
    ).status_code == 200
    # Upgrade facility from Nv.1 -> Nv.8 (24 roster cap!) + academy + media!
    for _ in range(7):
        up_fac = client.post(f"/api/careers/{cid}/org/upgrade", json={"pillar": "facility"})
        assert up_fac.status_code == 200, up_fac.text
    assert client.post(f"/api/careers/{cid}/org/upgrade", json={"pillar": "academy"}).status_code == 200
    assert client.post(f"/api/careers/{cid}/org/upgrade", json={"pillar": "media"}).status_code == 200

    org_dash = client.get(f"/api/careers/{cid}/org").json()
    assert len(org_dash["pillars"]) == 6
    assert org_dash["finances"]["roster_cap"] == 24
    assert any(p["key"] == "academy" and p["level"] == 2 for p in org_dash["pillars"])
    assert any(p["key"] == "media" and p["level"] == 2 for p in org_dash["pillars"])

    # Put an 87+ star in user's ORG & run Living ORG Economy (`super_org` -> buyout offer, then `crisis` -> defunct ORG!)
    with db_mod.get_conn() as conn:
        u_org_id = org_dash["org"]["id"]
        star_p = conn.execute(
            "SELECT id, name FROM players WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND overall >= 85 AND COALESCE(brawlhalla_id, 0) != 999000777 LIMIT 1",
            (cid,),
        ).fetchone()
        conn.execute("UPDATE players SET organization_id = ? WHERE id = ?", (u_org_id, star_p["id"]))
        so_ev = run_living_org_economy(conn, cid, 1, 46, "2026-11-16", rng=random.Random(1), force_event="super_org")
        assert so_ev is not None and so_ev["event"] == "super_org" and so_ev["poach_offer_sent"] is True
        cr_ev = run_living_org_economy(conn, cid, 1, 47, "2026-11-23", rng=random.Random(2), force_event="crisis")
        assert cr_ev is not None and cr_ev["event"] == "crisis" and cr_ev["released_count"] >= 2

    # Accept the Super-ORG buyout offer from Inbox -> star transfers & cash increases!
    inbox_list = client.get(f"/api/careers/{cid}/inbox").json()
    buyout_msg = next((m for m in inbox_list if m["category"] == "super_org_buyout" and m["status"] == "unread"), None)
    assert buyout_msg is not None
    cash_before_sale = client.get(f"/api/careers/{cid}/dashboard").json()["career"]["cash"]
    acc_sale = client.post(f"/api/careers/{cid}/inbox/{buyout_msg['id']}", json={"action": "accept"})
    assert acc_sale.status_code == 200
    assert client.get(f"/api/careers/{cid}/dashboard").json()["career"]["cash"] > cash_before_sale

    # --- 5. FULL CONTENT CREATION HUB + REAL STREAMER SPONSORS + FOLLOWER EVENTS ---
    with db_mod.get_conn() as conn:
        spon_names = {r["name"] for r in conn.execute("SELECT name FROM sponsors WHERE career_id = ?", (cid,)).fetchall()}
    assert {"ExitLag", "Opera GX", "G FUEL", "HyperX", "Elgato", "Red Bull"}.issubset(spon_names)

    cr0 = client.get(f"/api/careers/{cid}/creator").json()
    assert cr0["profile"]["channel_name"]
    assert client.post(f"/api/careers/{cid}/creator/channel-name", json={"channel_name": "WorldChamp TV"}).status_code == 200

    # Monetize YT (set >= 1000 subs) and publish YouTube Video -> earns AdSense!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE creator_profiles SET yt_subs = 2500, yt_monetized = 1 WHERE career_id = ?", (cid,))
        conn.execute("UPDATE careers SET energy = 100 WHERE id = ?", (cid,))
    vid_res = client.post(f"/api/careers/{cid}/creator/video", json={"content_type": "guide", "custom_title": "Guia Mordex Pro"})
    assert vid_res.status_code == 200, vid_res.text
    vd = vid_res.json()
    assert vd["views"] > 0 and vd["subs_gained"] > 0 and vd["adsense_earned"] > 0 and vd["monetized"] is True

    # Run Twitch Live -> earns View Revenue + Donates + Subs!
    st_res = client.post(f"/api/careers/{cid}/creator/stream", json={"stream_type": "sub_games"})
    assert st_res.status_code == 200, st_res.text
    sd = st_res.json()
    assert sd["view_rev_earned"] > 0 and sd["donates_earned"] > 0 and sd["subs_gained"] >= 1

    # Create Discord Server, upgrade it, run a Discord event, and buy a Creator Upgrade!
    dc_c = client.post(f"/api/careers/{cid}/creator/discord", json={"discord_name": "Taverna do Champ"})
    assert dc_c.status_code == 200 and dc_c.json()["created"] is True
    dc_u = client.post(f"/api/careers/{cid}/creator/discord", json={})
    assert dc_u.status_code == 200 and dc_u.json()["level"] == 2
    dc_e = client.post(f"/api/careers/{cid}/creator/discord/event", json={"event_type": "discord_tourney"})
    assert dc_e.status_code == 200 and dc_e.json()["members_gained"] > 0
    cu = client.post(f"/api/careers/{cid}/creator/upgrade", json={"upgrade_key": "editor"})
    assert cu.status_code == 200 and cu.json()["new_level"] == 1

    # Weekly Monday Creator settlement pays passive YT AdSense + Twitch Subs!
    with db_mod.get_conn() as conn:
        mon_pay = settle_monday_creator_income(conn, cid, 1, 48, "2026-11-30", "2026-11-30T10:00:00")
        assert mon_pay > 0

        # Follower Events: Ranked Fan Friend Request + 85+ Pro ORG Application!
        fan_opp = conn.execute(
            "SELECT id FROM players WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND region = 'BRZ' AND id != ? LIMIT 1",
            (cid, riv["id"]),
        ).fetchone()["id"]
        got_fan = False
        for seed_i in range(40):
            if maybe_trigger_ranked_fan_friend_request(conn, cid, [fan_opp], "2026-11-30", 1, 48, rng=random.Random(seed_i)):
                got_fan = True
                break
        assert got_fan is True

        got_app = False
        for seed_i in range(40):
            if maybe_trigger_pro_org_application(conn, cid, "2026-11-30", 1, 48, rng=random.Random(seed_i)):
                got_app = True
                break
        assert got_app is True

    # Accept BOTH Follower Event emails cleanly from Inbox!
    inbox2 = client.get(f"/api/careers/{cid}/inbox").json()
    fan_msg = next(m for m in inbox2 if m["category"] == "fan_friend_request" and m["status"] == "unread")
    app_msg = next(m for m in inbox2 if m["category"] == "org_player_application" and m["status"] == "unread")
    assert client.post(f"/api/careers/{cid}/inbox/{fan_msg['id']}", json={"action": "accept"}).status_code == 200
    assert client.post(f"/api/careers/{cid}/inbox/{app_msg['id']}", json={"action": "accept"}).status_code == 200

    # --- 6. CAMP-EXCLUSIVE RIVALRIES + REBALANCED CREATOR ECONOMY STRESS TEST + COREHALLA CLAN 2481209 ---
    with db_mod.get_conn() as conn:
        # Ranked meetings MUST NEVER create rivalries!
        rk_res = record_rivalry_meeting(conn, cid, fan_opp, "1v1", True, False, False, "2026-11-30", 1, 48)
        assert rk_res.get("skipped_ranked") is True
        assert conn.execute("SELECT 1 FROM rivalries WHERE career_id = ? AND opponent_id = ?", (cid, fan_opp)).fetchone() is None

        # Max-upgrade Content Creator stress test: 20 videos in a row at 100K subs MUST stay realistic (NEVER billions!)
        conn.execute(
            "UPDATE creator_profiles SET yt_subs = 100000, mic_cam_level = 5, editor_level = 5, clips_level = 5, discord_level = 5 WHERE career_id = ?",
            (cid,),
        )
        from app.engine.content_creator import publish_youtube_video, run_twitch_stream
        for i in range(20):
            conn.execute("UPDATE creator_profiles SET videos_today = 0, streams_today = 0 WHERE career_id = ?", (cid,))
            conn.execute("UPDATE careers SET energy = 100 WHERE id = ?", (cid,))
            vr = publish_youtube_video(conn, cid, "challenge", rng=random.Random(100 + i))
            assert vr["views"] <= 1_500_000
            assert vr["adsense_earned"] <= 4500.0
            assert vr["subs_gained"] <= 16_000
        cp_stress = conn.execute("SELECT yt_subs, yt_adsense_total FROM creator_profiles WHERE career_id = ?", (cid,)).fetchone()
        assert 100_000 < cp_stress["yt_subs"] < 400_000, f"Unexpected explosive YT growth: {cp_stress['yt_subs']}"
        sr_stress = run_twitch_stream(conn, cid, "subathon", rng=random.Random(99))
        assert sr_stress["peak_viewers"] <= 18_000 and sr_stress["donates_earned"] <= 2600.0

        # Priority Corehalla Profiles & Ranked Beasts (Clan 2481209) Roster Verification!
        from app.data.ranked_beasts_roster import RANKED_BEASTS_PROFILES
        assert len(RANKED_BEASTS_PROFILES) == 56
        wizz = conn.execute("SELECT name, main_legend, potential, main_legend_level FROM players WHERE career_id = ? AND brawlhalla_id = 101304040", (cid,)).fetchone()
        assert wizz and wizz["name"] == "Wizz" and wizz["main_legend"] == "Priya" and wizz["potential"] == 91
        xar = conn.execute("SELECT name, main_legend, potential FROM players WHERE career_id = ? AND brawlhalla_id = 63238949", (cid,)).fetchone()
        assert xar and xar["name"] == "xarope" and xar["main_legend"] == "Teros"
        kit = conn.execute("SELECT name, main_legend, potential FROM players WHERE career_id = ? AND brawlhalla_id = 86845023", (cid,)).fetchone()
        assert kit and kit["name"] == 'Kitsune>"<' and kit["main_legend"] == "Hattori" and kit["potential"] == 84
        monk = conn.execute("SELECT name, main_legend FROM players WHERE career_id = ? AND brawlhalla_id = 120001151", (cid,)).fetchone()
        assert monk and monk["name"] == "Monk" and monk["main_legend"] == "Rayman"
        tess = conn.execute("SELECT name, main_legend, potential FROM players WHERE career_id = ? AND brawlhalla_id = 2550045", (cid,)).fetchone()
        assert tess and tess["main_legend"] == "Queen Nai" and tess["potential"] == 85
        rb_cnt = conn.execute(
            f"SELECT COUNT(*) FROM players WHERE career_id = ? AND brawlhalla_id IN ({','.join(str(p['brawlhalla_id']) for p in RANKED_BEASTS_PROFILES)})",
            (cid,),
        ).fetchone()[0]
        assert rb_cnt == 56

        # --- 7. CAUENINJA / MICHAEL KAISER DEDUP + CLEAN PERSONAL SHOP + 12 OFFICIAL METADEVS ---
        assert conn.execute("SELECT 1 FROM players WHERE career_id = ? AND brawlhalla_id = 26868453", (cid,)).fetchone() is None
        caue = conn.execute(
            "SELECT name, main_legend, main_legend_level, overall, potential FROM players WHERE career_id = ? AND brawlhalla_id = 120922465",
            (cid,),
        ).fetchone()
        assert caue and "CaueNinja" in caue["name"] and caue["main_legend"] == "Tezca" and caue["main_legend_level"] == 100

    # Personal Shop: exactly 12 non-conflicting items (ZERO ORG/Content duplicates) + LAN prep upgrade works!
    hub_data = client.get(f"/api/careers/{cid}/hub").json()
    up_codes = {u["code"] for u in hub_data["upgrades"]}
    assert len(hub_data["upgrades"]) == 12
    for forbidden in ("stream_studio", "media_documentary_crew", "private_training_center", "international_bootcamp", "luxury_gaming_house", "valhalla_legacy_institute"):
        assert forbidden not in up_codes
    lan_up = next(u for u in hub_data["upgrades"] if u["code"] == "lan_travel_concierge")
    with db_mod.get_conn() as conn:
        lan_before = int(conn.execute("SELECT lan_factor FROM players WHERE id = ?", (uid,)).fetchone()[0] or 75)
        conn.execute("UPDATE careers SET cash = cash + 50000 WHERE id = ?", (cid,))
    assert client.post(f"/api/careers/{cid}/upgrades/{lan_up['id']}/buy").status_code == 200
    with db_mod.get_conn() as conn:
        lan_after = int(conn.execute("SELECT lan_factor FROM players WHERE id = ?", (uid,)).fetchone()[0] or 75)
        assert lan_after == min(99, lan_before + 8)

    # All 12 Official Metadev Skins (BCX 2015–2026) available in Skins Store with real SVGs on disk!
    skins_st = client.get(f"/api/careers/{cid}/skins").json()
    assert skins_st["counts_by_category"]["metadev"] == 12
    assert skins_st["total_skins"] == 167
    metadevs = [s for s in skins_st["skins"] if s["category"] == "metadev"]
    assert len(metadevs) == 12
    skins_dir = Path(__file__).resolve().parent.parent.parent / "frontend" / "public" / "assets" / "skins"
    for md in metadevs:
        fname = md["portrait_url"].split("/")[-1]
        assert (skins_dir / fname).exists(), f"Missing Metadev SVG: {fname}"

    # --- 8. v0.17.1 BUG FIXES: ZERO CROSS-REGION NPC DUOS/TRIOS, STRICT CAMP/FRIEND SERVER LOCK & ANTI-ELO-INFLATION ---
    from app.engine.simulator import _win_probability
    from app.engine.world_sim import _simulate_npc_ranked_ladder, ovr_elo_ceiling
    with db_mod.get_conn() as conn:
        # 8a. ZERO cross-region active NPC duos or trios (even for Global ORGs like KD!)
        bad_duos = conn.execute(
            """
            SELECT COUNT(*) FROM duos d
            JOIN players p1 ON p1.id = d.player1_id
            JOIN players p2 ON p2.id = d.player2_id
            WHERE d.career_id = ? AND d.is_active = 1 AND p1.is_user = 0 AND p2.is_user = 0
              AND p1.region != p2.region
            """,
            (cid,),
        ).fetchone()[0]
        bad_trios = conn.execute(
            """
            SELECT COUNT(*) FROM trios t
            JOIN players p1 ON p1.id = t.player1_id
            JOIN players p2 ON p2.id = t.player2_id
            JOIN players p3 ON p3.id = t.player3_id
            WHERE t.career_id = ? AND t.is_active = 1
              AND p1.is_user = 0 AND p2.is_user = 0 AND p3.is_user = 0
              AND (p1.region != p2.region OR p1.region != p3.region)
            """,
            (cid,),
        ).fetchone()[0]
        assert bad_duos == 0 and bad_trios == 0

        # 8b. Cross-region fan friend request MUST be ignored!
        jpn_opp = conn.execute(
            "SELECT id FROM players WHERE career_id = ? AND is_user = 0 AND region = 'JPN' LIMIT 1",
            (cid,),
        ).fetchone()["id"]
        conn.execute("UPDATE inbox_messages SET status = 'accepted' WHERE career_id = ? AND category = 'fan_friend_request'", (cid,))
        got_foreign_fan = any(
            maybe_trigger_ranked_fan_friend_request(conn, cid, [jpn_opp], "2026-12-01", 1, 49, rng=random.Random(s))
            for s in range(30)
        )
        assert got_foreign_fan is False

        # 8c. Regional 2v2 Camp in JPN MUST BLOCK when user's Camp Duo is in BRZ!
        conn.execute("UPDATE careers SET bootcamp_region = 'JPN', bootcamp_weeks_remaining = 3 WHERE id = ?", (cid,))
        from app.engine.season import assert_user_team_on_server
        c_jpn = conn.execute("SELECT * FROM careers WHERE id = ?", (cid,)).fetchone()
        blocked_camp = False
        try:
            assert_user_team_on_server(conn, c_jpn, "2v2", "JPN")
        except ValueError as exc:
            blocked_camp = "JPN" in str(exc) and "BRZ" in str(exc)
        assert blocked_camp is True, "Regional 2v2 Camp in JPN should block BRZ duo!"
        conn.execute("UPDATE careers SET bootcamp_region = NULL, bootcamp_weeks_remaining = 0 WHERE id = ?", (cid,))

        # 8d. Anti-ELO-Inflation & Fewer NPC Zebras: simulate 12 weeks of BRZ ladder -> realistic >=2400 count & OVR 75-79 capped!
        sim_rng = random.Random(77)
        for _ in range(12):
            _simulate_npc_ranked_ladder(conn, cid, sim_rng, user_active_region="BRZ")
        brz_2400 = conn.execute(
            "SELECT COUNT(*) FROM players WHERE career_id = ? AND is_user = 0 AND region = 'BRZ' AND elo_1v1 >= 2400",
            (cid,),
        ).fetchone()[0]
        assert brz_2400 < 280, f"BRZ >=2400 inflated: {brz_2400} players!"
        max_79 = conn.execute(
            "SELECT MAX(elo_1v1) FROM players WHERE career_id = ? AND is_user = 0 AND region = 'BRZ' AND overall <= 79",
            (cid,),
        ).fetchone()[0]
        assert max_79 <= ovr_elo_ceiling(79)
        # NPC vs NPC skill gap (12 OVR diff) must be strongly punitive (>= 95% win prob per game!)
        assert _win_probability(95.0, 83.0, involves_user=False) >= 0.95


def test_discord_rich_presence_endpoints(isolated_db):
    """Verifies Discord Rich Presence payload builder & API endpoints:
    - Uses ONLY the public Application ID (1579982729850785885)
    - ZERO buttons, ZERO GitHub links, ZERO secret character leaks
    - Clean PT-BR presence updates for Menu, Dashboard, Ranked, Camps, Matchday, etc.
    """
    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "RpcTester",
            "region": "BRZ",
            "main_legend": "Priya",
            "archetype": "Rushdown",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]

    # 1. Menu presence (no career selected)
    m_res = client.post("/api/discord/presence", json={"career_id": None, "tab": "menu"})
    assert m_res.status_code == 200
    assert m_res.json()["details"] == "No Menu Principal"
    assert m_res.json()["state"] == "Escolhendo carreira"

    # 2. Active career tabs
    for tab_name, expected_fragment in [
        ("dashboard", "RpcTester"),
        ("ranked", "Fila Ranked"),
        ("tournaments", "Campeonatos"),
        ("org", "Gerenciando ORG"),
        ("content", "Estúdio de Conteúdo"),
        ("hub", "Pro Shop & Skins"),
        ("duo", "Duo 2v2"),
        ("trio", "Trio 3v3"),
        ("rankings", "Rankings Globais"),
        ("calendar", "Calendário"),
        ("inbox", "Caixa de Entrada"),
        ("profile", "Inspecionando Perfil"),
    ]:
        p_res = client.post("/api/discord/presence", json={"career_id": cid, "tab": tab_name})
        assert p_res.status_code == 200
        body = p_res.json()
        assert expected_fragment in body["details"]
        combined = f"{body['details']} {body['state']}".lower()
        assert "github" not in combined
        assert "zattana" not in combined
        assert "4nto" not in combined

    # 3. Matchday presence (Ranked 1v1 series)
    rk = client.post(f"/api/careers/{cid}/ranked", json={"mode": "1v1", "best_of": 1})
    assert rk.status_code == 200
    sid = rk.json()["series_id"]
    md_res = client.post("/api/discord/presence", json={"career_id": cid, "tab": "matchday", "series_id": sid})
    assert md_res.status_code == 200
    assert "Ranked 1V1" in md_res.json()["details"]

    # 4. Status inspection: public client_id only, ZERO buttons, ZERO GitHub links!
    st = client.get("/api/discord/status")
    assert st.status_code == 200
    st_json = st.json()
    assert st_json["client_id"] == "1579982729850785885"
    assert set(st_json.keys()) == {"enabled", "connected", "client_id", "assets_available", "activity"}
    act = st_json["activity"]
    assert act is not None
    assert "buttons" not in act
    assert "github" not in str(st_json).lower()


def test_v173_elo_calibration_hltv_rating_and_legends_95_ovr(isolated_db):
    """Verifies all v0.17.3 fixes:
    1) High-ELO 1v1 & 2v2 anti-inflation (no free +3 floor at 2900+, no 3150/3300/3500 runaway!)
    2) Individual 2v2 ELO calculated per-player with STRICTLY harsher loss punishment than Team 2v2 ELO!
    3) Real absolute HLTV Rating (not pinned to 1.57/1.50!) AND strictly monotonic non-increasing Top 20 order!
    4) Retirement to Legends / The Originals STRICTLY gated to players who reached 95+ peak OVR!
    5) Retrocompatible self-healing (#19b demotes <95 retired NPCs; #19c repairs inverted legacy Top 20 rows).
    """
    import random
    from app.db import database as db_mod
    from app.engine.awards import generate_semester_hltv_awards
    from app.engine.elo import apply_series_elo, compute_elo_delta
    from app.engine.longevity import run_split_regen_cycle

    client = TestClient(fastapi_app)
    r = client.post(
        "/api/careers",
        json={
            "player_name": "EloHltvTester",
            "region": "BRZ",
            "main_legend": "Mirage",
            "archetype": "Rushdown",
            "starting_tier": "diamond",
        },
    )
    assert r.status_code == 200
    cid = r.json()["career_id"]
    dash = client.get(f"/api/careers/{cid}/dashboard").json()
    uid = dash["user"]["id"]
    duo = dash["active_duo"]
    assert duo is not None
    partner_id = duo["partner"]["id"]

    # --- 1. High-ELO 1v1 dampening (no +3 floor above 2900; harsh losses!) ---
    g_2950, _ = compute_elo_delta(2950, 2650, k_factor=24.0, dominance_bonus=1.0)
    _, l_2950 = compute_elo_delta(2650, 2950, k_factor=24.0, dominance_bonus=1.0)
    assert g_2950 == 1, f"Expected +1 win at 2950 vs 2650, got +{g_2950}"
    assert l_2950 <= -26, f"Expected harsh loss at 2950 vs 2650, got {l_2950}"

    # 84% winrate over 800 high-ELO games MUST stay below 3030 (never 3150+!)
    rng_mc = random.Random(123)
    sim_e = 2400
    sim_peak = 2400
    for _ in range(800):
        opp_e = rng_mc.randint(2550, 2820)
        if rng_mc.random() < 0.84:
            dg, _ = compute_elo_delta(sim_e, opp_e, 24.0, 1.0)
            sim_e += dg
        else:
            _, dl = compute_elo_delta(opp_e, sim_e, 24.0, 1.0)
            sim_e += dl
        sim_peak = max(sim_peak, sim_e)
    assert sim_peak < 3030, f"1v1 ELO inflated too high at 84% WR: peak={sim_peak}"

    # --- 2. 2v2 Team ELO vs Individual 2v2 ELO (harsher defeat punishment on Individual ELO!) ---
    with db_mod.get_conn() as conn:
        opp_duo = conn.execute(
            "SELECT * FROM duos WHERE career_id = ? AND is_active = 1 AND player1_id != ? AND player2_id != ? LIMIT 1",
            (cid, uid, uid),
        ).fetchone()
        assert opp_duo is not None
        conn.execute("UPDATE duos SET elo_2v2 = 2780, peak_elo_2v2 = 2780, md10_games = 10, md10_completed = 1 WHERE id = ?", (duo["id"],))
        conn.execute("UPDATE players SET elo_2v2_individual = 2820, peak_elo_2v2_individual = 2820 WHERE id IN (?, ?)", (uid, partner_id))
        conn.execute("UPDATE duos SET elo_2v2 = 2660 WHERE id = ?", (opp_duo["id"],))
        conn.execute("UPDATE players SET elo_2v2_individual = 2660 WHERE id IN (?, ?)", (opp_duo["player1_id"], opp_duo["player2_id"]))

        # 2a) High-ELO 2v2 win -> small realistic gain (NOT inflating to 3300/3500!)
        sid_w = conn.execute(
            """
            INSERT INTO series (tournament_id, career_id, mode, bracket_section, round_num, match_order, round_label, best_of,
                                p1_a_id, p1_b_id, p2_a_id, p2_b_id, status, involves_user)
            VALUES (NULL, ?, '2v2', 'ranked', 1, 1, 'Ranked 2v2', 1, ?, ?, ?, ?, 'ready', 1)
            """,
            (cid, uid, partner_id, opp_duo["player1_id"], opp_duo["player2_id"]),
        ).lastrowid
        res_w = apply_series_elo(
            conn, cid, sid_w, "2v2", 1, [uid, partner_id], [opp_duo["player1_id"], opp_duo["player2_id"]],
            1, 0, "ranked", 1, 10, best_of=1,
        )
        u_ind_w = next(x for x in res_w["post_match_2v2_individual"] if x["is_user"])
        assert 1 <= res_w["elo_delta_user"] <= 5
        assert 1 <= u_ind_w["delta"] <= 4

        # 2b) High-ELO 2v2 LOSS -> Individual 2v2 ELO MUST lose STRICTLY MORE than Team 2v2 ELO!
        sid_l = conn.execute(
            """
            INSERT INTO series (tournament_id, career_id, mode, bracket_section, round_num, match_order, round_label, best_of,
                                p1_a_id, p1_b_id, p2_a_id, p2_b_id, status, involves_user)
            VALUES (NULL, ?, '2v2', 'ranked', 1, 2, 'Ranked 2v2', 1, ?, ?, ?, ?, 'ready', 1)
            """,
            (cid, uid, partner_id, opp_duo["player1_id"], opp_duo["player2_id"]),
        ).lastrowid
        res_l = apply_series_elo(
            conn, cid, sid_l, "2v2", 2, [uid, partner_id], [opp_duo["player1_id"], opp_duo["player2_id"]],
            0, 1, "ranked", 1, 10, best_of=1,
        )
        u_ind_l = next(x for x in res_l["post_match_2v2_individual"] if x["is_user"])
        assert res_l["elo_delta_user"] <= -18, f"Expected heavy high-ELO 2v2 Team loss, got {res_l['elo_delta_user']}"
        assert u_ind_l["delta"] < res_l["elo_delta_user"], (
            f"Individual 2v2 loss ({u_ind_l['delta']}) MUST be strictly harsher than Team 2v2 loss ({res_l['elo_delta_user']})!"
        )

    # --- 3. Real Absolute HLTV Rating & STRICT Monotonic Ordering (NO fixed 1.57/1.50, NO 1.20 above 1.23!) ---
    live_aw = client.get(f"/api/careers/{cid}/awards?split_key=live").json()
    top20_live = live_aw["top20"]
    assert len(top20_live) == 20
    live_ratings = [x["rating_score"] for x in top20_live]
    assert live_ratings == sorted(live_ratings, reverse=True), f"Live HLTV ratings out of order: {live_ratings}"
    assert top20_live[0]["rating_score"] != 1.57, "Early-split #1 HLTV rating must NOT be hardcoded to 1.57!"

    # Add a dominant BCX victory for user & verify #1 rating rises dynamically & stays strictly sorted!
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE players SET overall = 96, peak_overall = 96, elo_1v1 = 2900, peak_elo_1v1 = 2930, wins_1v1 = 160, losses_1v1 = 25 WHERE id = ?", (uid,))
        t_cur = conn.execute(
            """
            INSERT INTO tournaments (career_id, season, week, event_date, name, tier, mode, format, region, prize_pool, points_pool, status)
            VALUES (?, 1, 46, '2026-11-15', 'BCX World Championship 2026', 'bcx', '1v1', 'double_elimination', 'GLOBAL', 100000, 2000, 'completed')
            """,
            (cid,),
        )
        conn.execute(
            "INSERT INTO tournament_entries (tournament_id, seed, player_id, entry_name, final_placement, prize_won, points_won) VALUES (?, 1, ?, 'EloHltvTester', 1, 50000, 2000)",
            (t_cur.lastrowid, uid),
        )
        gen_aw = generate_semester_hltv_awards(conn, cid, "2026-bcx", "2026-11-18", 1, 47, "2026-11-18T12:00:00")
        assert gen_aw["generated"] is True
    bcx_aw = client.get(f"/api/careers/{cid}/awards?split_key=2026-bcx").json()
    bcx_ratings = [x["rating_score"] for x in bcx_aw["top20"]]
    assert bcx_ratings == sorted(bcx_ratings, reverse=True), f"Finalized HLTV ratings out of order: {bcx_ratings}"
    assert bcx_aw["top20"][0]["rating_score"] > top20_live[0]["rating_score"]

    # --- 4. Legends 95+ OVR Retirement Rule & Retrocompatible Self-Healing ---
    with db_mod.get_conn() as conn:
        # Clear any other aging BRZ vets so our two test subjects are the exact retirement candidates
        conn.execute("UPDATE players SET age = 20 WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0", (cid,))
        low_vet = conn.execute(
            "SELECT id, name FROM players WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND region = 'BRZ' AND id != ? LIMIT 1",
            (cid, partner_id),
        ).fetchone()
        star_vet = conn.execute(
            "SELECT id, name FROM players WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND region = 'US-E' AND id NOT IN (?, ?) LIMIT 1",
            (cid, partner_id, low_vet["id"]),
        ).fetchone()
        # low_vet peaked at 86 OVR (< 95) -> MUST retire normally (is_retired=1, is_retired_legend=0!)
        conn.execute(
            "UPDATE players SET age = 34, overall = 84, peak_overall = 86, organization_id = NULL WHERE id = ?",
            (low_vet["id"],),
        )
        # star_vet peaked at 96 OVR (even though current OVR declined to 90!) -> MUST enter Legends (is_retired=1, is_retired_legend=1!)
        conn.execute(
            "UPDATE players SET age = 34, overall = 90, peak_overall = 96, organization_id = NULL WHERE id = ?",
            (star_vet["id"],),
        )
        # Run split regen cycle deterministically until both retire
        for sd in range(10):
            run_split_regen_cycle(
                conn, cid, split_key=f"2028-test-{sd}", is_full_season_reset=False,
                iso_date="2028-06-16", season=3, week=25, rng=random.Random(sd),
            )
            lv_chk = conn.execute("SELECT is_retired, is_retired_legend, organization_id FROM players WHERE id = ?", (low_vet["id"],)).fetchone()
            sv_chk = conn.execute("SELECT is_retired, is_retired_legend, organization_id FROM players WHERE id = ?", (star_vet["id"],)).fetchone()
            if lv_chk["is_retired"] and sv_chk["is_retired"]:
                break

        assert lv_chk["is_retired"] == 1
        assert lv_chk["is_retired_legend"] == 0, "Veteran with peak OVR 86 (< 95) MUST NOT enter Legends!"
        assert lv_chk["organization_id"] is None

        assert sv_chk["is_retired"] == 1
        assert sv_chk["is_retired_legend"] == 1, "Veteran with peak OVR 96 (>= 95) MUST enter Legends!"

    # Verify Rankings `retired_only=true` (Legends tab) and Hall of Fame `legends_wall` include star_vet and EXCLUDE low_vet!
    rk_leg = client.get(f"/api/careers/{cid}/rankings", params={"retired_only": True, "page_size": 50}).json()
    leg_ids = {p["id"] for p in rk_leg["players_1v1"]}
    assert star_vet["id"] in leg_ids
    assert low_vet["id"] not in leg_ids

    hof = client.get(f"/api/careers/{cid}/hall-of-fame").json()
    wall_ids = {p["id"] for p in hof["legends_wall"]}
    assert star_vet["id"] in wall_ids
    assert low_vet["id"] not in wall_ids

    # Verify Self-Healing #19b (demotes non-95+ legacy retired_legend) & #19c (fixes inverted season_awards)
    with db_mod.get_conn() as conn:
        conn.execute("UPDATE players SET is_retired_legend = 1 WHERE id = ?", (low_vet["id"],))
        # Deliberately invert rank 10 and rank 11 in `2026-bcx`
        conn.execute(
            "UPDATE season_awards SET rating_score = 1.20 WHERE career_id = ? AND split_key = '2026-bcx' AND award_type = 'top20' AND rank_num = 10",
            (cid,),
        )
        conn.execute(
            "UPDATE season_awards SET rating_score = 1.23 WHERE career_id = ? AND split_key = '2026-bcx' AND award_type = 'top20' AND rank_num = 11",
            (cid,),
        )
        db_mod._run_migrations(conn)
        lv_healed = conn.execute("SELECT is_retired, is_retired_legend FROM players WHERE id = ?", (low_vet["id"],)).fetchone()
        assert lv_healed["is_retired"] == 1 and lv_healed["is_retired_legend"] == 0
        fixed_aw = [
            round(float(r["rating_score"]), 2)
            for r in conn.execute(
                "SELECT rating_score FROM season_awards WHERE career_id = ? AND split_key = '2026-bcx' AND award_type = 'top20' ORDER BY rank_num ASC",
                (cid,),
            ).fetchall()
        ]
        assert fixed_aw == sorted(fixed_aw, reverse=True)























def test_v174_failed_to_fetch_port_keepalive_updater_and_watcher_hardening(isolated_db, tmp_path, monkeypatch):
    """
    v0.17.4 'Failed to fetch' hardening:
      1. _pick_free_port() NEVER returns a port already owned by another server (Windows SO_REUSEADDR dual-bind bug)
      2. Replay watcher never raises on an invalid/inaccessible folder (career creation must not die)
      3. Updater .bat uses UTF-8 codepage, WebView2 lock grace delay and robocopy retries (never rmdir _internal blindly)
      4. Unhandled backend exceptions return a JSON 500 (never a dropped socket) and get logged into data/app.log
    """
    import socket
    import sqlite3
    import launcher
    import app.main as main_mod
    from app.replay.watcher import ReplayWatcherManager

    # 1) Occupy a port exactly like uvicorn does (SO_REUSEADDR + listen) and ensure it's skipped
    busy = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    busy.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    busy.bind(("127.0.0.1", 0))
    busy.listen(5)
    busy_port = busy.getsockname()[1]
    try:
        picked = launcher._pick_free_port(busy_port, max_tries=10)
        assert picked != busy_port
        assert busy_port < picked < busy_port + 10
    finally:
        busy.close()

    # 2) Watcher must swallow errors from invalid/blocked folders
    mgr = ReplayWatcherManager()
    st = mgr.start(tmp_path / "pasta_inexistente_ação" / "BrawlhallaReplays")
    assert isinstance(st, dict)
    mgr.stop()

    # 3) Updater script content (static source inspection — no real update is applied in tests)
    updater_src = (Path(__file__).resolve().parent.parent / "app" / "updater.py").read_text(encoding="utf-8")
    assert "chcp 65001" in updater_src
    assert "robocopy" in updater_src
    assert "timeout /t 2 /nobreak" in updater_src
    assert 'rmdir /S /Q "{BASE_DIR}\\\\_internal"' not in updater_src
    assert "time.sleep(2.5)" in updater_src

    # Launcher uses h11 + long keep-alive so WebView2 POSTs never hit a closed idle socket
    launcher_src = (Path(__file__).resolve().parent.parent / "launcher.py").read_text(encoding="utf-8")
    assert launcher_src.count("timeout_keep_alive=65") >= 2
    assert launcher_src.count('http="h11"') >= 2

    # 4) Unhandled exception -> JSON 500 + logged in data/app.log
    monkeypatch.setattr(main_mod, "DATA_DIR", tmp_path)

    @fastapi_app.post("/api/__test_crash_v174")
    def _crash_v174():
        raise RuntimeError("boom v174")

    try:
        client = TestClient(fastapi_app, raise_server_exceptions=False)
        r = client.post("/api/__test_crash_v174")
        assert r.status_code == 500
        assert "boom v174" in r.json()["detail"]
        log_txt = (tmp_path / "app.log").read_text(encoding="utf-8")
        assert "[API 500] POST /api/__test_crash_v174" in log_txt
        assert "RuntimeError: boom v174" in log_txt
    finally:
        fastapi_app.router.routes[:] = [
            rt for rt in fastapi_app.router.routes if getattr(rt, "path", "") != "/api/__test_crash_v174"
        ]
