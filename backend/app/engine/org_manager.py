"""
Own Esports Organization Management, Recurring Finances (Structure + Payroll + Taxes),
and International Bootcamp / Travel System (Solo & ORG Roster).
"""

from datetime import date, datetime, timedelta
import json
import random
import sqlite3
from typing import Optional

from app.data.legends import get_legend_info, legend_portrait_url, normalize_legend
from app.data.skins import resolve_player_portrait
from app.engine.calendar import get_next_upcoming_events, parse_iso_date
from app.engine.elo import recalculate_player_overall
from app.engine.ranks import format_tagged_name

ALL_REGIONS = ["BRZ", "US-E", "US-W", "EU", "MENA", "SAF", "SEA", "AUS", "JPN"]

ORG_FOUNDATION_COST = 75000.0
DEFAULT_TAX_RATE_PCT = 12

# 6 Upgradeable Structure Pillars: 4 Core Pillars (Levels 1..8, up to 24 pros!) + 2 Late-Game Pillars (Levels 1..5)!
STRUCTURE_PILLARS: dict[str, dict] = {
    "facility": {
        "col": "facility_level",
        "max_level": 8,
        "label": "Sede & Campus Global",
        "desc": "Expande o limite do elenco (até 24 pros!), recupera energia e melhora sinergia dos duos da ORG.",
        "roster_caps": {1: 2, 2: 4, 3: 6, 4: 8, 5: 12, 6: 16, 7: 20, 8: 24},
        "upgrade_costs": {
            2: 20000.0, 3: 45000.0, 4: 85000.0, 5: 150000.0,
            6: 260000.0, 7: 420000.0, 8: 680000.0,
        },
        "weekly_upkeep": {
            1: 450.0, 2: 950.0, 3: 1700.0, 4: 2600.0, 5: 3800.0,
            6: 5400.0, 7: 7200.0, 8: 9500.0,
        },
    },
    "coaching": {
        "col": "coaching_level",
        "max_level": 8,
        "label": "Staff Técnico & Analytics",
        "desc": "Acelera a evolução semanal de OVR do elenco inteiro e aumenta seu bônus de treino (até +64%).",
        "training_bonus": {1: 8, 2: 16, 3: 24, 4: 32, 5: 40, 6: 48, 7: 56, 8: 64},
        "upgrade_costs": {
            2: 18000.0, 3: 40000.0, 4: 75000.0, 5: 135000.0,
            6: 225000.0, 7: 360000.0, 8: 560000.0,
        },
        "weekly_upkeep": {
            1: 380.0, 2: 800.0, 3: 1450.0, 4: 2250.0, 5: 3300.0,
            6: 4600.0, 7: 6200.0, 8: 8200.0,
        },
    },
    "marketing": {
        "col": "marketing_level",
        "max_level": 8,
        "label": "Marketing & Patrocinadores da ORG",
        "desc": "Gera receita semanal recorrente de patrocinadores corporativos + merchandising escalável para grandes elencos!",
        "sponsor_base": {
            1: 2800.0, 2: 5800.0, 3: 9800.0, 4: 14500.0, 5: 20500.0,
            6: 28000.0, 7: 36500.0, 8: 47000.0,
        },
        "upgrade_costs": {
            2: 18000.0, 3: 42000.0, 4: 80000.0, 5: 145000.0,
            6: 240000.0, 7: 390000.0, 8: 620000.0,
        },
        "weekly_upkeep": {
            1: 350.0, 2: 750.0, 3: 1300.0, 4: 2000.0, 5: 2900.0,
            6: 4100.0, 7: 5600.0, 8: 7400.0,
        },
    },
    "scouting": {
        "col": "scouting_level",
        "max_level": 8,
        "label": "Scouting & Logística Internacional",
        "desc": "Reduz custos de viagens/bootcamps (até 60%) e aumenta interesse de superestrelas globais ao negociar.",
        "travel_discount_pct": {1: 0, 2: 10, 3: 20, 4: 30, 5: 40, 6: 48, 7: 54, 8: 60},
        "upgrade_costs": {
            2: 15000.0, 3: 35000.0, 4: 68000.0, 5: 120000.0,
            6: 200000.0, 7: 320000.0, 8: 500000.0,
        },
        "weekly_upkeep": {
            1: 300.0, 2: 650.0, 3: 1150.0, 4: 1800.0, 5: 2600.0,
            6: 3600.0, 7: 4900.0, 8: 6400.0,
        },
    },
    "academy": {
        "col": "academy_level",
        "max_level": 5,
        "label": "Academia de Base & Youth Hub",
        "desc": "Acelera a evolução de talentos jovens (<= 20 anos) do elenco e atrai mais pedidos de pros 85+ querendo entrar na sua ORG!",
        "youth_bonus_pct": {1: 0, 2: 20, 3: 40, 4: 65, 5: 90},
        "upgrade_costs": {2: 32000.0, 3: 75000.0, 4: 150000.0, 5: 280000.0},
        "weekly_upkeep": {1: 200.0, 2: 600.0, 3: 1200.0, 4: 2100.0, 5: 3400.0},
    },
    "media": {
        "col": "media_level",
        "max_level": 5,
        "label": "Estúdio de Mídia & Creator House",
        "desc": "Multiplica o Merch da ORG (+12%/nv) E dá bônus massivo de views, AdSense e Donates no seu canal de Criação de Conteúdo!",
        "creator_mult": {1: 1.0, 2: 1.18, 3: 1.38, 4: 1.62, 5: 1.90},
        "upgrade_costs": {2: 35000.0, 3: 82000.0, 4: 165000.0, 5: 310000.0},
        "weekly_upkeep": {1: 220.0, 2: 650.0, 3: 1300.0, 4: 2250.0, 5: 3600.0},
    },
}

# Travel cost multiplier by region pair (longer intercontinental flights cost slightly more)
REGION_GROUP = {
    "BRZ": "AM", "US-E": "AM", "US-W": "AM",
    "EU": "EMEA", "MENA": "EMEA", "SAF": "EMEA",
    "SEA": "APAC", "AUS": "APAC", "JPN": "APAC",
}


def compute_bootcamp_cost(
    origin_region: str,
    target_region: str,
    weeks: int,
    scouting_level: int = 1,
    is_org_player: bool = False,
) -> float:
    base_per_week = 950.0 if is_org_player else 1200.0
    flight_fee = 850.0 if REGION_GROUP.get(origin_region) == REGION_GROUP.get(target_region) else 1600.0
    raw = flight_fee + (base_per_week * weeks)
    disc_pct = STRUCTURE_PILLARS["scouting"]["travel_discount_pct"].get(max(1, min(8, scouting_level)), 0)
    return round(raw * (1.0 - disc_pct / 100.0), 0)


def estimate_player_contract_terms(overall: int, potential: int) -> dict:
    """Computes balanced weekly salary & signing bonus scalable from 2 to 24 ORG roster players!"""
    if overall >= 95:
        weekly = 2200.0
    elif overall >= 92:
        weekly = 1650.0
    elif overall >= 89:
        weekly = 1200.0
    elif overall >= 85:
        weekly = 850.0
    elif overall >= 80:
        weekly = 550.0
    elif overall >= 75:
        weekly = 360.0
    else:
        weekly = 220.0
    pot_bump = min(240.0, max(0.0, (potential - overall) * 14.0))
    weekly = round(weekly + pot_bump, 0)
    signing_bonus = round(weekly * 1.5, 0)
    return {"weekly_salary": weekly, "signing_bonus": signing_bonus}


def get_user_org_row(conn: sqlite3.Connection, career_id: int) -> Optional[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM organizations WHERE career_id = ? AND is_user_owned = 1 LIMIT 1",
        (career_id,),
    ).fetchone()


def compute_org_weekly_finances(conn: sqlite3.Connection, career: sqlite3.Row, org: sqlite3.Row) -> dict:
    """
    Calculates projected/actual weekly ORG recurring cashflow:
      - Corporate Sponsors (scales with Marketing Lv 1..8, Prestige, Fanbase & Upgrades)
      - Merchandising & Mídia do Elenco (scales per signed pro + founder fanbase + Marketing Lv + Creator House Lv!)
      - vs. Balanced Payroll + Structure Upkeep + 12% Corporate Taxes over gross revenue!
    """
    org_keys = org.keys() if hasattr(org, "keys") else []
    fac = max(1, min(8, int(org["facility_level"] or 1)))
    coa = max(1, min(8, int(org["coaching_level"] or 1)))
    mkt = max(1, min(8, int(org["marketing_level"] or 1)))
    sct = max(1, min(8, int(org["scouting_level"] or 1)))
    aca = max(1, min(5, int(org["academy_level"] or 1))) if "academy_level" in org_keys else 1
    med = max(1, min(5, int(org["media_level"] or 1))) if "media_level" in org_keys else 1
    tax_pct = int(org["tax_rate_pct"] or DEFAULT_TAX_RATE_PCT)

    upkeep = (
        STRUCTURE_PILLARS["facility"]["weekly_upkeep"][fac]
        + STRUCTURE_PILLARS["coaching"]["weekly_upkeep"][coa]
        + STRUCTURE_PILLARS["marketing"]["weekly_upkeep"][mkt]
        + STRUCTURE_PILLARS["scouting"]["weekly_upkeep"][sct]
        + STRUCTURE_PILLARS["academy"]["weekly_upkeep"][aca]
        + STRUCTURE_PILLARS["media"]["weekly_upkeep"][med]
    )

    npc_contracts = conn.execute(
        """
        SELECT ct.weekly_salary, p.overall
        FROM contracts ct
        JOIN players p ON p.id = ct.player_id
        WHERE ct.career_id = ? AND ct.organization_id = ? AND ct.status = 'active' AND p.is_user = 0
        """,
        (career["id"], org["id"]),
    ).fetchall()
    payroll = sum(float(r["weekly_salary"]) for r in npc_contracts)
    roster_count = len(npc_contracts) + 1  # + founder

    has_legacy = conn.execute(
        "SELECT 1 FROM upgrades WHERE career_id = ? AND code = 'valhalla_legacy_institute' AND purchased = 1",
        (career["id"],),
    ).fetchone()
    legacy_mult = 1.25 if has_legacy else 1.0
    media_merch_mult = 1.0 + (med - 1) * 0.12

    # 1. Corporate Sponsors Revenue
    base_sp = STRUCTURE_PILLARS["marketing"]["sponsor_base"][mkt]
    prestige_mult = 0.85 + (int(org["prestige"]) / 100.0) * 0.65
    fan_mult = 1.0 + min(1.25, (int(career["fanbase"]) / 22000.0))
    sponsor_rev = round(base_sp * prestige_mult * fan_mult * legacy_mult, 2)

    # 2. Merchandising, Jerseys & Content/Media Revenue from Founder + EVERY Signed Pro!
    mkt_merch_mult = 0.85 + mkt * 0.25
    founder_merch = (480.0 + min(3200.0, int(career["fanbase"]) * 0.06)) * mkt_merch_mult
    roster_merch = sum(
        (340.0 + max(0, int(r["overall"]) - 68) * 34.0) * mkt_merch_mult
        for r in npc_contracts
    )
    merch_rev = round((founder_merch + roster_merch) * legacy_mult * media_merch_mult, 2)

    gross_rev = round(sponsor_rev + merch_rev, 2)
    # 3. Corporate Taxes (12% over gross operating revenue — predictable and scales fairly!)
    taxes = round(gross_rev * (tax_pct / 100.0), 2)
    total_exp = round(payroll + upkeep + taxes, 2)
    net = round(gross_rev - total_exp, 2)

    return {
        "sponsor_revenue": sponsor_rev,
        "merch_revenue": merch_rev,
        "gross_revenue": gross_rev,
        "salary_expense": round(payroll, 2),
        "upkeep_expense": round(upkeep, 2),
        "tax_expense": taxes,
        "tax_rate_pct": tax_pct,
        "total_expense": total_exp,
        "projected_net": net,
        "roster_count": roster_count,
        "roster_cap": STRUCTURE_PILLARS["facility"]["roster_caps"][fac],
    }


def create_user_org(
    conn: sqlite3.Connection,
    career_id: int,
    name: str,
    tag: str,
    color_hex: str = "#ffd700",
    region: Optional[str] = None,
) -> dict:
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")

    existing = get_user_org_row(conn, career_id)
    if existing:
        raise ValueError(f"Você já fundou a organização '{existing['name']}'!")

    clean_name = name.strip()
    clean_tag = tag.strip().upper()
    if len(clean_name) < 3 or len(clean_name) > 28:
        raise ValueError("O nome da ORG deve ter entre 3 e 28 caracteres.")
    if len(clean_tag) < 2 or len(clean_tag) > 5:
        raise ValueError("A TAG da ORG deve ter entre 2 e 5 caracteres (ex: VTX, BRZ, GOD).")

    dup = conn.execute(
        "SELECT 1 FROM organizations WHERE career_id = ? AND LOWER(name) = LOWER(?)",
        (career_id, clean_name),
    ).fetchone()
    if dup:
        raise ValueError(f"Já existe uma organização chamada '{clean_name}' no circuito.")

    if career["cash"] < ORG_FOUNDATION_COST:
        raise ValueError(
            f"Saldo insuficiente! Fundar sua própria ORG custa USD {ORG_FOUNDATION_COST:,.0f} "
            f"(você tem USD {career['cash']:,.0f})."
        )

    hq_region = region if region in ALL_REGIONS else career["region"]
    user_id = career["user_player_id"]
    now = datetime.now().isoformat(timespec="seconds")

    # End any previous external contract cleanly as founder moves to own ORG
    conn.execute(
        "UPDATE contracts SET status = 'terminated' WHERE career_id = ? AND player_id = ? AND status = 'active'",
        (career_id, user_id),
    )

    cur = conn.execute(
        """
        INSERT INTO organizations (
            career_id, name, tag, tier, region, prestige, weekly_salary_base,
            training_bonus_pct, prize_cut_pct, color_hex, is_originals,
            is_user_owned, facility_level, coaching_level, marketing_level, scouting_level, tax_rate_pct
        ) VALUES (?, ?, ?, 2, ?, 65, 800.0, 8, 15, ?, 0, 1, 1, 1, 1, 1, ?)
        """,
        (career_id, clean_name, clean_tag, hq_region, color_hex or "#ffd700", DEFAULT_TAX_RATE_PCT),
    )
    org_id = cur.lastrowid

    conn.execute("UPDATE players SET organization_id = ? WHERE id = ?", (org_id, user_id))
    conn.execute(
        """
        UPDATE careers
        SET cash = ROUND(cash - ?, 2), reputation = MIN(100, reputation + 12),
            fanbase = fanbase + 1500, updated_at = ?
        WHERE id = ?
        """,
        (ORG_FOUNDATION_COST, now, career_id),
    )

    conn.execute(
        """
        INSERT INTO org_finance_logs (
            career_id, organization_id, season, week,
            sponsor_revenue, prize_cut_revenue, salary_expense, upkeep_expense, tax_expense, travel_expense,
            net_cashflow, note, created_at
        ) VALUES (?, ?, ?, ?, 0, 0, 0, ?, 0, 0, ?, ?, ?)
        """,
        (
            career_id, org_id, career["season"], career["week"],
            ORG_FOUNDATION_COST, -ORG_FOUNDATION_COST,
            f"Fundação da {clean_name} [{clean_tag}] (Capital Inicial)",
            now,
        ),
    )

    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, headline, summary, tag, created_at)
        VALUES (?, ?, ?, ?, ?, 'ORG', ?)
        """,
        (
            career_id, career["season"], career["week"],
            f"NOVA POTÊNCIA! {clean_name} [{clean_tag}] nasce no cenário de Brawlhalla!",
            f"Com investimento inicial de USD {ORG_FOUNDATION_COST:,.0f}, a nova organização entra forte no mercado de pro players.",
            now,
        ),
    )

    try:
        from app.engine.longevity import record_hall_of_fame_milestone
        ev_date = career["current_date"] or f"{2025 + int(career['season'] or 1)}-01-05"
        ev_year = int(str(ev_date)[:4]) if str(ev_date)[:4].isdigit() else (2025 + int(career["season"] or 1))
        user_row = conn.execute("SELECT name FROM players WHERE id = ?", (user_id,)).fetchone()
        record_hall_of_fame_milestone(
            conn,
            career_id,
            year=ev_year,
            event_date=ev_date,
            category="user_milestone",
            title=f"Fundação da {clean_name} [{clean_tag}]",
            subtitle=f"{user_row['name'] if user_row else 'Jogador'} fundou sua própria organização oficial no servidor {hq_region}.",
            player_id=user_id,
            player_name=user_row["name"] if user_row else None,
            region=hq_region,
            dedup_key=f"org_founded_{org_id}",
            now=now,
        )
    except Exception:
        pass

    return {"organization_id": org_id, "name": clean_name, "tag": clean_tag}


def update_org_color(conn: sqlite3.Connection, career_id: int, color_hex: str) -> dict:
    """Updates the official brand color of the user's own ORG (any valid #RRGGBB hex)."""
    import re
    org = get_user_org_row(conn, career_id)
    if not org:
        raise ValueError("Você ainda não fundou sua própria organização.")
    cleaned = (color_hex or "").strip()
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", cleaned):
        raise ValueError("Cor inválida! Use um código hexadecimal #RRGGBB (ex: #ffd700).")
    conn.execute("UPDATE organizations SET color_hex = ? WHERE id = ?", (cleaned.lower(), org["id"]))
    return {"organization_id": org["id"], "color_hex": cleaned.lower()}


def upgrade_org_structure(conn: sqlite3.Connection, career_id: int, pillar: str) -> dict:
    if pillar not in STRUCTURE_PILLARS:
        raise ValueError(f"Pilar de estrutura inválido: {pillar}")
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    org = get_user_org_row(conn, career_id)
    if not org:
        raise ValueError("Você ainda não fundou sua própria organização.")

    cfg = STRUCTURE_PILLARS[pillar]
    col = cfg["col"]
    max_lvl = int(cfg.get("max_level", 5))
    curr_lvl = int(org[col] or 1) if col in org.keys() else 1
    if curr_lvl >= max_lvl:
        raise ValueError(f"{cfg['label']} já está no nível máximo (Nv. {max_lvl})!")

    next_lvl = curr_lvl + 1
    cost = cfg["upgrade_costs"][next_lvl]
    if career["cash"] < cost:
        raise ValueError(f"Saldo insuficiente! Upgrade para Nv.{next_lvl} custa USD {cost:,.0f}.")

    now = datetime.now().isoformat(timespec="seconds")
    conn.execute("UPDATE careers SET cash = ROUND(cash - ?, 2), updated_at = ? WHERE id = ?", (cost, now, career_id))

    new_prestige = min(99, int(org["prestige"]) + (6 if pillar in ("marketing", "media") else 4))
    new_tier = 1 if new_prestige >= 85 else 2
    coach_lvl = min(8, next_lvl if pillar == "coaching" else int(org["coaching_level"] or 1))
    new_train_bonus = STRUCTURE_PILLARS["coaching"]["training_bonus"][coach_lvl]

    conn.execute(
        f"UPDATE organizations SET {col} = ?, prestige = ?, tier = ?, training_bonus_pct = ? WHERE id = ?",
        (next_lvl, new_prestige, new_tier, new_train_bonus, org["id"]),
    )
    conn.execute(
        """
        INSERT INTO org_finance_logs (
            career_id, organization_id, season, week,
            upkeep_expense, net_cashflow, note, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            career_id, org["id"], career["season"], career["week"],
            cost, -cost, f"Upgrade de Estrutura: {cfg['label']} Nv.{next_lvl}", now,
        ),
    )
    return {
        "pillar": pillar,
        "label": cfg["label"],
        "new_level": next_lvl,
        "cost": cost,
        "new_prestige": new_prestige,
    }


def sign_player_to_user_org(
    conn: sqlite3.Connection,
    career_id: int,
    target_player_id: int,
    prize_cut_pct: int = 15,
    weeks_total: int = 16,
) -> dict:
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    org = get_user_org_row(conn, career_id)
    if not org:
        raise ValueError("Funde sua própria ORG primeiro para contratar jogadores!")

    target = conn.execute(
        """
        SELECT p.*, o.name AS curr_org_name, o.is_originals AS curr_is_originals
        FROM players p
        LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE p.id = ? AND p.career_id = ? AND p.is_user = 0
        """,
        (target_player_id, career_id),
    ).fetchone()
    if not target:
        raise ValueError("Jogador não encontrado.")

    # HARD LOCK: The Originals NEVER transfer to another ORG!
    if target["is_retired_legend"] or target["curr_is_originals"]:
        raise ValueError(
            f"{target['name']} pertence à The Originals e é intransferível — as lendas permanecem fiéis ao legado!"
        )
    if "is_retired" in target.keys() and target["is_retired"]:
        raise ValueError(f"{target['name']} já se aposentou do cenário competitivo.")

    if target["organization_id"] == org["id"]:
        raise ValueError(f"{target['name']} já faz parte do elenco da {org['name']}!")

    fac = int(org["facility_level"] or 1)
    cap = STRUCTURE_PILLARS["facility"]["roster_caps"][fac]
    current_npcs = conn.execute(
        "SELECT COUNT(*) FROM players WHERE career_id = ? AND organization_id = ? AND is_user = 0",
        (career_id, org["id"]),
    ).fetchone()[0]
    if current_npcs + 1 >= cap:
        raise ValueError(
            f"Limite de elenco atingido ({current_npcs + 1}/{cap} contando você). Evolua 'Sede & Gaming House' para abrir mais vagas!"
        )

    terms = estimate_player_contract_terms(int(target["overall"]), int(target["potential"]))
    signing_bonus = terms["signing_bonus"]
    weekly_salary = terms["weekly_salary"]
    buyout = round(weekly_salary * 3.0, 0) if target["organization_id"] else 0.0
    total_upfront = signing_bonus + buyout

    if career["cash"] < total_upfront:
        raise ValueError(
            f"Saldo insuficiente! Luvas{ ' + Multa rescisória' if buyout else '' }: USD {total_upfront:,.0f}."
        )

    cut = max(10, min(25, int(prize_cut_pct)))
    wks = max(8, min(24, int(weeks_total)))

    # Acceptance check: ORG prestige + Scouting level vs target OVR & prize cut
    from app.engine.relationships import is_player_zattana
    is_zattana = is_player_zattana(conn, career_id, target["id"])
    sct = int(org["scouting_level"] or 1)
    interest = (
        55
        + (int(org["prestige"]) - int(target["overall"])) * 1.4
        + sct * 6
        + (10 if target["organization_id"] is None else -6)
        + (35 if is_zattana else 0)
        - (cut - 15) * 1.5
    )
    if interest < 38:
        return {
            "accepted": False,
            "reason": (
                f"{target['name']} ({target['overall']} OVR) recusou a proposta da {org['name']}. "
                f"Aumente o Prestígio/Scouting da ORG ou reduza o corte de premiação ({cut}%)."
            ),
        }

    now = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        "UPDATE contracts SET status = 'terminated' WHERE career_id = ? AND player_id = ? AND status = 'active'",
        (career_id, target["id"]),
    )
    conn.execute(
        """
        INSERT INTO contracts (
            career_id, player_id, organization_id, weekly_salary, signing_bonus,
            prize_cut_pct, training_bonus_pct, weeks_total, weeks_remaining, goal_description, status,
            org_revenue_generated, org_cost_paid, camp_auto_enroll, renewal_alert_sent, potential_growth_org
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', 0.0, ?, 1, 0, 0)
        """,
        (
            career_id, target["id"], org["id"], weekly_salary, signing_bonus,
            cut, org["training_bonus_pct"], wks, wks,
            f"Representar {org['name']} em Camps 1v1 e 2v2",
            total_upfront,
        ),
    )
    conn.execute("UPDATE players SET organization_id = ? WHERE id = ?", (org["id"], target["id"]))
    conn.execute(
        "UPDATE careers SET cash = ROUND(cash - ?, 2), updated_at = ? WHERE id = ?",
        (total_upfront, now, career_id),
    )
    conn.execute(
        """
        INSERT INTO org_finance_logs (
            career_id, organization_id, season, week, event_date,
            salary_expense, net_cashflow, note, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            career_id, org["id"], career["season"], career["week"], career["career_date"],
            total_upfront, -total_upfront,
            f"Contratação: {target['name']} (Luvas{' + Multa' if buyout else ''})",
            now,
        ),
    )
    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'SIGNING', ?)
        """,
        (
            career_id, career["season"], career["week"], career["career_date"],
            f"MERCADO: {org['name']} contrata {target['name']} ({target['overall']} OVR)!",
            f"Contrato de {wks} semanas (USD {weekly_salary:,.0f}/sem • Corte de premiação {cut}%). Sinergia de ORG ativada para duplas!",
            now,
        ),
    )
    return {
        "accepted": True,
        "player_name": target["name"],
        "weekly_salary": weekly_salary,
        "upfront_paid": total_upfront,
        "reason": f"{target['name']} assinou com a {org['name']} [{org['tag']}] por {wks} semanas!",
    }


def release_org_player(conn: sqlite3.Connection, career_id: int, target_player_id: int) -> dict:
    org = get_user_org_row(conn, career_id)
    if not org:
        raise ValueError("Você não possui uma organização.")
    p = conn.execute(
        "SELECT id, name, is_user, organization_id FROM players WHERE id = ? AND career_id = ?",
        (target_player_id, career_id),
    ).fetchone()
    if not p or p["organization_id"] != org["id"]:
        raise ValueError("Jogador não pertence ao elenco da sua ORG.")
    if p["is_user"]:
        raise ValueError("Você é o fundador da organização e não pode se dispensar.")

    conn.execute(
        "UPDATE contracts SET status = 'terminated' WHERE career_id = ? AND player_id = ? AND status = 'active'",
        (career_id, p["id"]),
    )
    conn.execute(
        "UPDATE players SET organization_id = NULL, bootcamp_region = NULL, bootcamp_weeks_remaining = 0 WHERE id = ?",
        (p["id"],),
    )
    conn.execute(
        "UPDATE org_player_goals SET status = 'failed' WHERE career_id = ? AND player_id = ? AND status = 'active'",
        (career_id, p["id"]),
    )
    conn.execute(
        "UPDATE org_duo_trials SET status = 'failed' WHERE career_id = ? AND (player1_id = ? OR player2_id = ?) AND status = 'trial'",
        (career_id, p["id"], p["id"]),
    )
    return {"released": p["name"]}


def renew_org_player_contract(
    conn: sqlite3.Connection,
    career_id: int,
    target_player_id: int,
    weeks_total: int = 16,
    prize_cut_pct: int = 15,
) -> dict:
    """Renews an existing ORG member's contract, resetting expiration alerts and paying renewal signing bonus."""
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    org = get_user_org_row(conn, career_id)
    if not org:
        raise ValueError("Você ainda não fundou sua própria organização.")

    row = conn.execute(
        """
        SELECT p.*, ct.id AS contract_id, ct.weeks_remaining, ct.weekly_salary AS old_salary
        FROM players p
        JOIN contracts ct ON ct.player_id = p.id AND ct.organization_id = ? AND ct.status = 'active'
        WHERE p.id = ? AND p.career_id = ? AND p.is_user = 0
        """,
        (org["id"], target_player_id, career_id),
    ).fetchone()
    if not row:
        raise ValueError("Jogador não possui contrato ativo na sua ORG.")

    wks = max(8, min(28, int(weeks_total)))
    cut = max(10, min(25, int(prize_cut_pct)))
    terms = estimate_player_contract_terms(int(row["overall"]), int(row["potential"]))
    new_salary = terms["weekly_salary"]
    renewal_bonus = round(new_salary * 1.2, 0)

    if career["cash"] < renewal_bonus:
        raise ValueError(f"Saldo insuficiente! Luvas de renovação custam USD {renewal_bonus:,.0f}.")

    sct = int(org["scouting_level"] or 1)
    willingness = 68 + (int(org["prestige"]) - int(row["overall"])) * 1.1 + sct * 5 - (cut - 15) * 2.0
    if willingness < 32:
        return {
            "accepted": False,
            "reason": f"{row['name']} recusou renovar com corte de {cut}%. Tente reduzir o corte de premiação ou elevar o Prestígio da ORG!",
        }

    now = datetime.now().isoformat(timespec="seconds")
    new_rem = int(row["weeks_remaining"] or 0) + wks
    conn.execute(
        """
        UPDATE contracts
        SET weekly_salary = ?, prize_cut_pct = ?, weeks_total = weeks_total + ?,
            weeks_remaining = ?, renewal_alert_sent = 0,
            org_cost_paid = ROUND(org_cost_paid + ?, 2)
        WHERE id = ?
        """,
        (new_salary, cut, wks, new_rem, renewal_bonus, row["contract_id"]),
    )
    conn.execute(
        "UPDATE careers SET cash = ROUND(cash - ?, 2), updated_at = ? WHERE id = ?",
        (renewal_bonus, now, career_id),
    )
    conn.execute("UPDATE players SET form = MIN(99, form + 4) WHERE id = ?", (row["id"],))
    # Mark any expiring contract inbox alerts for this player as resolved
    conn.execute(
        """
        UPDATE inbox_messages
        SET status = 'accepted'
        WHERE career_id = ? AND category = 'org_contract_expiring' AND status IN ('unread', 'read')
          AND payload_json LIKE ?
        """,
        (career_id, f'%"player_id": {row["id"]}%'),
    )
    conn.execute(
        """
        INSERT INTO org_finance_logs (
            career_id, organization_id, season, week, event_date,
            salary_expense, net_cashflow, note, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            career_id, org["id"], career["season"], career["week"], career["career_date"],
            renewal_bonus, -renewal_bonus,
            f"Renovação de contrato: {row['name']} (+{wks} sem • USD {new_salary:,.0f}/sem)",
            now,
        ),
    )
    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'RENOVAÇÃO', ?)
        """,
        (
            career_id, career["season"], career["week"], career["career_date"],
            f"RENOVAÇÃO: {org['name']} estende contrato de {row['name']} (+{wks} semanas)!",
            f"Novo vínculo ativo por {new_rem} semanas (USD {new_salary:,.0f}/sem • Corte {cut}%).",
            now,
        ),
    )
    return {
        "accepted": True,
        "player_name": row["name"],
        "new_weeks_remaining": new_rem,
        "weekly_salary": new_salary,
        "renewal_bonus": renewal_bonus,
        "reason": f"{row['name']} renovou com a {org['name']}! Agora restam {new_rem} semanas (USD {new_salary:,.0f}/sem).",
    }


def set_org_player_goal(
    conn: sqlite3.Connection,
    career_id: int,
    target_player_id: int,
    goal_type: str,
    target_value: int,
) -> dict:
    """Sets an individual performance goal (Camp Top X or Monthly ELO target) for an ORG roster member."""
    if goal_type not in ("camp_top", "monthly_elo"):
        raise ValueError("Tipo de meta inválido. Use 'camp_top' ou 'monthly_elo'.")
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    org = get_user_org_row(conn, career_id)
    if not org:
        raise ValueError("Você precisa fundar sua própria ORG primeiro.")
    p = conn.execute(
        "SELECT id, name, elo_1v1, organization_id, is_user FROM players WHERE id = ? AND career_id = ?",
        (target_player_id, career_id),
    ).fetchone()
    if not p or p["organization_id"] != org["id"]:
        raise ValueError("Jogador não pertence ao elenco da sua ORG.")

    curr_d = parse_iso_date(career["career_date"], career["season"], career["week"])
    if goal_type == "camp_top":
        tgt = max(1, min(64, int(target_value)))
        deadline = (curr_d + timedelta(days=35)).isoformat()
        progress = 0
    else:
        tgt = max(1400, min(3400, int(target_value)))
        deadline = (curr_d + timedelta(days=30)).isoformat()
        progress = int(p["elo_1v1"])

    now = datetime.now().isoformat(timespec="seconds")
    # Supersede existing active goal of same type for cleanliness
    conn.execute(
        """
        DELETE FROM org_player_goals
        WHERE career_id = ? AND organization_id = ? AND player_id = ? AND goal_type = ? AND status = 'active'
        """,
        (career_id, org["id"], p["id"], goal_type),
    )
    cur = conn.execute(
        """
        INSERT INTO org_player_goals (
            career_id, organization_id, player_id, goal_type, target_value,
            deadline_date, status, progress_value, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?)
        """,
        (career_id, org["id"], p["id"], goal_type, tgt, deadline, progress, now),
    )
    lbl = f"Top {tgt} em Camp" if goal_type == "camp_top" else f"ELO {tgt} até {deadline}"
    return {
        "goal_id": cur.lastrowid,
        "player_name": p["name"],
        "goal_type": goal_type,
        "target_value": tgt,
        "deadline_date": deadline,
        "message": f"Meta definida para {p['name']}: {lbl}!",
    }


def toggle_org_player_camp_enrollment(
    conn: sqlite3.Connection,
    career_id: int,
    target_player_id: int,
    enrolled: bool,
) -> dict:
    """Toggles whether a signed ORG member is enrolled in eligible upcoming Camps."""
    org = get_user_org_row(conn, career_id)
    if not org:
        raise ValueError("Você precisa fundar sua própria ORG primeiro.")
    ct = conn.execute(
        """
        SELECT ct.id, p.name FROM contracts ct
        JOIN players p ON p.id = ct.player_id
        WHERE ct.career_id = ? AND ct.organization_id = ? AND ct.player_id = ? AND ct.status = 'active'
        LIMIT 1
        """,
        (career_id, org["id"], target_player_id),
    ).fetchone()
    if not ct:
        raise ValueError("Contrato ativo não encontrado para este membro na sua ORG.")
    val = 1 if enrolled else 0
    conn.execute("UPDATE contracts SET camp_auto_enroll = ? WHERE id = ?", (val, ct["id"]))
    return {
        "player_id": target_player_id,
        "player_name": ct["name"],
        "camp_auto_enroll": bool(val),
        "message": (
            f"{ct['name']} está INSCRITO para disputar os próximos Camps elegíveis!"
            if val
            else f"{ct['name']} foi POUPADO (não inscrito) nos próximos Camps."
        ),
    }


def request_org_player_main_change(
    conn: sqlite3.Connection,
    career_id: int,
    target_player_id: int,
    mode: str,
    requested_legend: str,
) -> dict:
    """Asks a signed ORG player to swap their 1v1 Main Legend OR 2v2 Pick (can accept or refuse realistically!)."""
    if mode not in ("1v1", "2v2"):
        raise ValueError("Modo inválido. Use '1v1' ou '2v2'.")
    org = get_user_org_row(conn, career_id)
    if not org:
        raise ValueError("Você precisa fundar sua própria ORG primeiro.")
    p = conn.execute(
        "SELECT * FROM players WHERE id = ? AND career_id = ? AND organization_id = ? AND is_user = 0",
        (target_player_id, career_id, org["id"]),
    ).fetchone()
    if not p:
        raise ValueError("Jogador contratado não encontrado no elenco da sua ORG.")

    req_leg = normalize_legend(requested_legend)
    req_info = get_legend_info(req_leg)

    # Evaluate acceptance: weapon familiarity + ORG coaching/prestige + 2v2 meta score vs superstar ego
    p_weapons = {p["weapon1"], p["weapon2"]}
    sec_info = get_legend_info(p["secondary_legend"])
    p_weapons.update([sec_info.weapon1, sec_info.weapon2])
    shared_w = len(p_weapons & {req_info.weapon1, req_info.weapon2})

    from app.engine.meta_2v2 import TIER_BASE_SCORE, get_career_weapon_tiers
    wt, _, _ = get_career_weapon_tiers(conn, career_id)
    meta_avg = (TIER_BASE_SCORE.get(wt.get(req_info.weapon1, "B"), 70) + TIER_BASE_SCORE.get(wt.get(req_info.weapon2, "B"), 70)) / 2.0

    coa = int(org["coaching_level"] or 1)
    score = (
        34
        + shared_w * 24
        + coa * 7
        + (int(org["prestige"]) - 60) * 0.4
        + ((meta_avg - 68) * 0.6 if mode == "2v2" else 0.0)
        - max(0, int(p["overall"]) - 88) * 1.8
    )
    if req_leg in (p["main_legend"], p["secondary_legend"]):
        score = 100

    if score < 50:
        return {
            "accepted": False,
            "mode": mode,
            "requested_legend": req_leg,
            "reason": (
                f"{p['name']} recusou trocar seu main de {mode.upper()} para {req_leg} ({req_info.weapon1}/{req_info.weapon2}). "
                f"Ele prefere lendas com {p['weapon1']}/{p['weapon2']} ou precisa de Staff Técnico mais alto (atual Nv.{coa})."
            ),
        }

    if mode == "1v1":
        new_mlv = int(p["main_legend_level"] or 25) if req_leg == p["main_legend"] else max(22, min(78, int(p["main_legend_level"] or 40) - 10))
        conn.execute(
            """
            UPDATE players
            SET secondary_legend = CASE WHEN main_legend != ? THEN main_legend ELSE secondary_legend END,
                main_legend = ?, weapon1 = ?, weapon2 = ?, main_legend_level = ?, stats_enriched = 1
            WHERE id = ?
            """,
            (req_leg, req_leg, req_info.weapon1, req_info.weapon2, new_mlv, p["id"]),
        )
    else:
        # Update all active 2v2 duos of this player + set secondary_legend so 2v2 pick sticks!
        conn.execute(
            "UPDATE duos SET p1_legend_2v2 = ? WHERE career_id = ? AND player1_id = ? AND is_active = 1",
            (req_leg, career_id, p["id"]),
        )
        conn.execute(
            "UPDATE duos SET p2_legend_2v2 = ? WHERE career_id = ? AND player2_id = ? AND is_active = 1",
            (req_leg, career_id, p["id"]),
        )
        conn.execute("UPDATE players SET secondary_legend = ? WHERE id = ?", (req_leg, p["id"]))

    return {
        "accepted": True,
        "mode": mode,
        "requested_legend": req_leg,
        "reason": f"{p['name']} aceitou a orientação da ORG e passou a jogar de {req_leg} ({req_info.weapon1}/{req_info.weapon2}) no {mode.upper()}!",
    }


def request_org_duo_trial(
    conn: sqlite3.Connection,
    career_id: int,
    player1_id: int,
    player2_id: int,
    goal_type: str = "camp_top",
    goal_target: int = 8,
) -> dict:
    """
    Orders 2 members of the user's ORG to form a Duo in TRIAL STATUS ('EM TESTE'):
      - They play Ranked 2v2 together AND must play at least 1 Camp together.
      - Once camps_played >= 1 AND they hit `goal_target` (Top X in Camp OR ELO 2v2 >= target),
        they automatically graduate into an OFFICIAL ORG DUO (+12 Chemistry & News celebration)!
    """
    if player1_id == player2_id:
        raise ValueError("Selecione dois jogadores diferentes do elenco da ORG.")
    if goal_type not in ("camp_top", "elo"):
        raise ValueError("Tipo de meta inválido. Use 'camp_top' ou 'elo'.")

    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    org = get_user_org_row(conn, career_id)
    if not org:
        raise ValueError("Você precisa fundar sua própria ORG primeiro.")

    p1 = conn.execute(
        "SELECT * FROM players WHERE id = ? AND career_id = ? AND organization_id = ?",
        (player1_id, career_id, org["id"]),
    ).fetchone()
    p2 = conn.execute(
        "SELECT * FROM players WHERE id = ? AND career_id = ? AND organization_id = ?",
        (player2_id, career_id, org["id"]),
    ).fetchone()
    if not p1 or not p2:
        raise ValueError("Ambos os jogadores precisam fazer parte do elenco ativo da sua ORG.")

    # Check if there is already an active trial involving either player
    existing_t = conn.execute(
        """
        SELECT id FROM org_duo_trials
        WHERE career_id = ? AND organization_id = ? AND status = 'trial'
          AND (player1_id IN (?, ?) OR player2_id IN (?, ?))
        LIMIT 1
        """,
        (career_id, org["id"], p1["id"], p2["id"], p1["id"], p2["id"]),
    ).fetchone()
    if existing_t:
        raise ValueError("Um dos jogadores já está em uma Dupla em Teste ativa! Finalize ou cancele o teste atual primeiro.")

    # Validate region / bootcamp compatibility
    r1 = p1["bootcamp_region"] or p1["region"]
    r2 = p2["bootcamp_region"] or p2["region"]
    if r1 != r2:
        return {
            "accepted": False,
            "reason": f"{p1['name']} ({r1}) e {p2['name']} ({r2}) estão em servidores diferentes! Envie um deles via Bootcamp para o mesmo servidor antes de iniciar o teste de dupla.",
        }

    # Realistic acceptance check (huge OVR gap can cause hesitation unless ORG prestige is strong)
    ovr_gap = abs(int(p1["overall"]) - int(p2["overall"]))
    accept_score = 72 + int(org["prestige"]) * 0.25 - max(0, ovr_gap - 12) * 3.0
    if accept_score < 42:
        return {
            "accepted": False,
            "reason": f"Diferença de OVR muito alta ({p1['overall']} vs {p2['overall']}) — os jogadores hesitaram em testar essa dupla agora. Evolua o OVR do prospecto primeiro!",
        }

    now = datetime.now().isoformat(timespec="seconds")
    tgt = max(1, min(32, int(goal_target))) if goal_type == "camp_top" else max(1600, min(3300, int(goal_target)))
    involves_user = bool(p1["is_user"] or p2["is_user"])

    # If user is in this trial, deactivate user's previous active duo (MD10 rule if switching partner)
    if involves_user:
        uid = career["user_player_id"]
        conn.execute(
            "UPDATE duos SET is_active = 0 WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?) AND NOT ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))",
            (career_id, uid, uid, p1["id"], p2["id"], p2["id"], p1["id"]),
        )

    # Create or reactivate the duo row with trial_status = 'trial'
    duo_row = conn.execute(
        """
        SELECT * FROM duos
        WHERE career_id = ? AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
        LIMIT 1
        """,
        (career_id, p1["id"], p2["id"], p2["id"], p1["id"]),
    ).fetchone()
    avg_elo = round((int(p1["elo_2v2"] or p1["elo_1v1"]) + int(p2["elo_2v2"] or p2["elo_1v1"])) / 2)
    team_name = f"{p1['name']} & {p2['name']}"
    if duo_row:
        duo_id = duo_row["id"]
        conn.execute(
            "UPDATE duos SET is_active = 1, trial_status = 'trial', region = ?, chemistry = MAX(chemistry, 68), team_name = ? WHERE id = ?",
            (r1, team_name, duo_id),
        )
    else:
        cur_d = conn.execute(
            """
            INSERT INTO duos (
                career_id, player1_id, player2_id, team_name, region,
                chemistry, elo_2v2, peak_elo_2v2, md10_games, md10_completed,
                wins, losses, trial_status, is_active, formed_week
            ) VALUES (?, ?, ?, ?, ?, 70, ?, ?, ?, ?, 0, 0, 'trial', 1, ?)
            """,
            (
                career_id, p1["id"], p2["id"], team_name, r1,
                avg_elo, avg_elo,
                0 if involves_user else 10,
                0 if involves_user else 1,
                career["week"],
            ),
        )
        duo_id = cur_d.lastrowid

    cur_t = conn.execute(
        """
        INSERT INTO org_duo_trials (
            career_id, organization_id, duo_id, player1_id, player2_id,
            status, goal_type, goal_target, camps_played, ranked_games_played,
            start_date, created_at
        ) VALUES (?, ?, ?, ?, ?, 'trial', ?, ?, 0, 0, ?, ?)
        """,
        (career_id, org["id"], duo_id, p1["id"], p2["id"], goal_type, tgt, career["career_date"], now),
    )
    goal_desc = f"Top {tgt} em Camp 2v2" if goal_type == "camp_top" else f"ELO {tgt} na 2v2 + 1 Camp juntos"
    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'ORG DUO', ?)
        """,
        (
            career_id, career["season"], career["week"], career["career_date"],
            f"TESTE DE DUPLA ({org['tag']}): {p1['name']} & {p2['name']} entram em período de testes!",
            f"A {org['name']} montou a dupla em status EM TESTE. Meta para oficialização: {goal_desc}.",
            now,
        ),
    )
    return {
        "accepted": True,
        "trial_id": cur_t.lastrowid,
        "duo_id": duo_id,
        "team_name": team_name,
        "goal_desc": goal_desc,
        "reason": f"Dupla EM TESTE formada: {team_name}! Meta: {goal_desc} (mínimo 1 Camp juntos).",
    }


def cancel_org_duo_trial(conn: sqlite3.Connection, career_id: int, trial_id: int) -> dict:
    org = get_user_org_row(conn, career_id)
    if not org:
        raise ValueError("Você não possui uma organização.")
    tr = conn.execute(
        "SELECT * FROM org_duo_trials WHERE id = ? AND career_id = ? AND organization_id = ?",
        (trial_id, career_id, org["id"]),
    ).fetchone()
    if not tr:
        raise ValueError("Teste de dupla não encontrado.")
    career = conn.execute("SELECT career_date FROM careers WHERE id = ?", (career_id,)).fetchone()
    conn.execute(
        "UPDATE org_duo_trials SET status = 'failed', resolved_date = ? WHERE id = ?",
        (career["career_date"] if career else None, trial_id),
    )
    conn.execute("UPDATE duos SET trial_status = 'none' WHERE id = ?", (tr["duo_id"],))
    return {"cancelled": trial_id}


def _evaluate_org_duo_trial_graduation(
    conn: sqlite3.Connection,
    career_id: int,
    trial_id: int,
    season: int,
    week: int,
    event_date: Optional[str],
    now: str,
) -> Optional[str]:
    """Checks whether an active ORG Duo Trial has met its goal (+ >=1 Camp together) to become Official!"""
    tr = conn.execute(
        """
        SELECT t.*, d.elo_2v2, d.team_name, o.name AS org_name, o.tag AS org_tag
        FROM org_duo_trials t
        JOIN duos d ON d.id = t.duo_id
        JOIN organizations o ON o.id = t.organization_id
        WHERE t.id = ? AND t.status = 'trial'
        """,
        (trial_id,),
    ).fetchone()
    if not tr:
        return None

    camps_played = int(tr["camps_played"] or 0)
    best_pl = tr["best_camp_placement"]
    goal_met = False
    if camps_played >= 1:
        if tr["goal_type"] == "camp_top" and best_pl is not None and int(best_pl) <= int(tr["goal_target"]):
            goal_met = True
        elif tr["goal_type"] == "elo" and int(tr["elo_2v2"] or 0) >= int(tr["goal_target"]):
            goal_met = True

    if goal_met:
        conn.execute(
            "UPDATE org_duo_trials SET status = 'official', resolved_date = ? WHERE id = ?",
            (event_date, trial_id),
        )
        conn.execute(
            "UPDATE duos SET trial_status = 'official', chemistry = MIN(100, chemistry + 12) WHERE id = ?",
            (tr["duo_id"],),
        )
        conn.execute(
            "UPDATE players SET form = MIN(99, form + 6) WHERE id IN (?, ?)",
            (tr["player1_id"], tr["player2_id"]),
        )
        conn.execute(
            "UPDATE organizations SET prestige = MIN(99, prestige + 3) WHERE id = ?",
            (tr["organization_id"],),
        )
        goal_txt = f"Top {tr['goal_target']} em Camp (alcançaram #{best_pl})" if tr["goal_type"] == "camp_top" else f"ELO {tr['goal_target']} (atingiram {tr['elo_2v2']})"
        conn.execute(
            """
            INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'DUO OFICIAL', ?)
            """,
            (
                career_id, season, week, event_date,
                f"DUO OFICIAL DA {tr['org_name']}! {tr['team_name']} aprovados nos testes!",
                f"A dupla cumpriu a meta ({goal_txt}) após {camps_played} Camp(s) juntos e ganhou +12 Química permanente!",
                now,
            ),
        )
        conn.execute(
            """
            INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
            VALUES (?, ?, ?, ?, 'org_report', ?, ?, '{}', 'unread', ?)
            """,
            (
                career_id, season, week, event_date,
                f"Duo Oficializada: {tr['team_name']} ({tr['org_tag']})!",
                f"Parabéns! {tr['team_name']} bateram a meta do período de testes ({goal_txt}) e agora são uma DUPLA OFICIAL da {tr['org_name']} (+12 Química e +3 Prestígio)!",
                now,
            ),
        )
        return "official"

    if camps_played >= 3:
        conn.execute(
            "UPDATE org_duo_trials SET status = 'failed', resolved_date = ? WHERE id = ?",
            (event_date, trial_id),
        )
        conn.execute("UPDATE duos SET trial_status = 'none' WHERE id = ?", (tr["duo_id"],))
        conn.execute(
            """
            INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
            VALUES (?, ?, ?, ?, 'org_report', ?, ?, '{}', 'unread', ?)
            """,
            (
                career_id, season, week, event_date,
                f"Teste de Dupla Encerrado: {tr['team_name']}",
                f"Após 3 Camps juntos sem atingir a meta estipulada, o teste de {tr['team_name']} foi encerrado. Você pode testar outra combinação na aba ORG!",
                now,
            ),
        )
        return "failed"
    return None


def record_org_camp_results_from_tournament(
    conn: sqlite3.Connection,
    t_row: sqlite3.Row,
    entries: list[sqlite3.Row],
    entry_map: dict,
    org_roster_cuts: dict[int, int],
    now: str,
) -> None:
    """
    Called from brackets._finalize_tournament():
      - Records EVERY user-ORG player's placement & ORG revenue cut into `org_player_camp_results`
      - Credits `contracts.org_revenue_generated` per player (accurate per-player ROI!)
      - Evaluates active `camp_top` goals (unlocking Dynamic Potential +1 on success!)
      - Advances & evaluates any active `org_duo_trials` that played in this 2v2 tournament!
    """
    career_id = t_row["career_id"]
    org = get_user_org_row(conn, career_id)
    if not org:
        return

    org_pids = {
        r[0]
        for r in conn.execute(
            "SELECT id FROM players WHERE career_id = ? AND organization_id = ?",
            (career_id, org["id"]),
        ).fetchall()
    }
    if not org_pids:
        return

    ev_dt = t_row["event_date"] or conn.execute("SELECT career_date FROM careers WHERE id = ?", (career_id,)).fetchone()[0]
    from app.engine.brackets import PRIZE_SPLITS

    def _split(pl_val: int) -> float:
        if pl_val in PRIZE_SPLITS:
            return PRIZE_SPLITS[pl_val]
        for k in sorted(PRIZE_SPLITS.keys()):
            if pl_val <= k:
                return PRIZE_SPLITS[k]
        return 0.0

    active_trials_by_duo = {
        r["duo_id"]: r["id"]
        for r in conn.execute(
            "SELECT id, duo_id FROM org_duo_trials WHERE career_id = ? AND organization_id = ? AND status = 'trial'",
            (career_id, org["id"]),
        ).fetchall()
    }

    for e in entries:
        pl = int(e["final_placement"] or 129)
        emap_val = entry_map.get(e["id"], (None, None, None, False))
        pids = [x for x in emap_val[:-1] if x is not None]
        prize_total = round(float(t_row["prize_pool"] or 0.0) * _split(pl), 2) if pl <= 17 else 0.0
        per_p = round(prize_total / max(1, len(pids)), 2)

        for pid in pids:
            if pid not in org_pids:
                continue
            cut_pct = org_roster_cuts.get(pid, 0)
            cut_val = round(per_p * (cut_pct / 100.0), 2) if cut_pct else 0.0
            conn.execute(
                """
                INSERT INTO org_player_camp_results (
                    career_id, organization_id, player_id, tournament_name, mode, region,
                    event_date, placement, prize_gross, org_cut_earned, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    career_id, org["id"], pid, t_row["name"], t_row["mode"], t_row["region"],
                    ev_dt, pl, per_p, cut_val, now,
                ),
            )
            if cut_val > 0:
                conn.execute(
                    """
                    UPDATE contracts
                    SET org_revenue_generated = ROUND(org_revenue_generated + ?, 2)
                    WHERE career_id = ? AND organization_id = ? AND player_id = ? AND status = 'active'
                    """,
                    (cut_val, career_id, org["id"], pid),
                )

            # Evaluate active camp_top goals for this player!
            goals = conn.execute(
                """
                SELECT * FROM org_player_goals
                WHERE career_id = ? AND organization_id = ? AND player_id = ? AND goal_type = 'camp_top' AND status = 'active'
                """,
                (career_id, org["id"], pid),
            ).fetchall()
            for g in goals:
                best_prog = pl if (g["progress_value"] == 0 or pl < g["progress_value"]) else g["progress_value"]
                if pl <= int(g["target_value"]):
                    conn.execute(
                        "UPDATE org_player_goals SET status = 'achieved', progress_value = ?, resolved_at = ? WHERE id = ?",
                        (best_prog, ev_dt, g["id"]),
                    )
                    # Dynamic potential reward for crushing an ORG Camp goal!
                    p_info = conn.execute("SELECT name, potential, is_user FROM players WHERE id = ?", (pid,)).fetchone()
                    if p_info and not p_info["is_user"] and int(p_info["potential"]) < 97:
                        conn.execute("UPDATE players SET potential = MIN(97, potential + 1), form = MIN(99, form + 6) WHERE id = ?", (pid,))
                        conn.execute(
                            "UPDATE contracts SET potential_growth_org = potential_growth_org + 1 WHERE career_id = ? AND organization_id = ? AND player_id = ? AND status = 'active'",
                            (career_id, org["id"], pid),
                        )
                    conn.execute("UPDATE organizations SET prestige = MIN(99, prestige + 2) WHERE id = ?", (org["id"],))
                else:
                    conn.execute("UPDATE org_player_goals SET progress_value = ? WHERE id = ?", (best_prog, g["id"]))

        # Evaluate ORG Duo Trial if this entry is a trial duo!
        if t_row["mode"] == "2v2" and e["duo_id"] and e["duo_id"] in active_trials_by_duo:
            tid_trial = active_trials_by_duo[e["duo_id"]]
            conn.execute(
                """
                UPDATE org_duo_trials
                SET camps_played = camps_played + 1,
                    best_camp_placement = CASE WHEN best_camp_placement IS NULL OR ? < best_camp_placement THEN ? ELSE best_camp_placement END
                WHERE id = ?
                """,
                (pl, pl, tid_trial),
            )
            _evaluate_org_duo_trial_graduation(conn, career_id, tid_trial, t_row["season"], t_row["week"], ev_dt, now)


def book_user_bootcamp(
    conn: sqlite3.Connection,
    career_id: int,
    target_region: str,
    weeks: int = 4,
) -> dict:
    """Pays for an international Bootcamp trip so the user can compete in another region's Regional Camps!"""
    if target_region not in ALL_REGIONS:
        raise ValueError(f"Região inválida: {target_region}")
    wks = max(2, min(8, int(weeks)))
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    if target_region == career["region"]:
        raise ValueError("Você já compete nessa região! Escolha outra região para fazer Bootcamp internacional.")

    org = get_user_org_row(conn, career_id)
    sct = int(org["scouting_level"] or 1) if org else 1
    cost = compute_bootcamp_cost(career["region"], target_region, wks, scouting_level=sct, is_org_player=False)
    if career["cash"] < cost:
        raise ValueError(f"Saldo insuficiente! Bootcamp de {wks} semanas em {target_region} custa USD {cost:,.0f}.")

    now = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        """
        UPDATE careers
        SET cash = ROUND(cash - ?, 2),
            bootcamp_region = ?,
            bootcamp_weeks_remaining = ?,
            fanbase = fanbase + 200,
            updated_at = ?
        WHERE id = ?
        """,
        (cost, target_region, wks, now, career_id),
    )
    conn.execute(
        "UPDATE players SET bootcamp_region = ?, bootcamp_weeks_remaining = ? WHERE id = ?",
        (target_region, wks, career["user_player_id"]),
    )
    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'BOOTCAMP', ?)
        """,
        (
            career_id, career["season"], career["week"], career["career_date"],
            f"BOOTCAMP INTERNACIONAL: Você embarcou para o servidor {target_region} ({wks} semanas)!",
            f"Durante as próximas {wks} semanas, você disputará os Camps Comunitários e Seasonals de {target_region} com +20% de bônus de treino!",
            now,
        ),
    )
    return {"bootcamp_region": target_region, "weeks": wks, "cost": cost}


def cancel_user_bootcamp(conn: sqlite3.Connection, career_id: int) -> dict:
    career = conn.execute("SELECT user_player_id, region FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    conn.execute(
        "UPDATE careers SET bootcamp_region = NULL, bootcamp_weeks_remaining = 0 WHERE id = ?",
        (career_id,),
    )
    conn.execute(
        "UPDATE players SET bootcamp_region = NULL, bootcamp_weeks_remaining = 0 WHERE id = ?",
        (career["user_player_id"],),
    )
    return {"returned_to": career["region"]}


def book_org_players_bootcamp(
    conn: sqlite3.Connection,
    career_id: int,
    target_region: str,
    weeks: int = 4,
    player_id: Optional[int] = None,
) -> dict:
    """Pays international Bootcamp travel for 1 signed ORG player or the ENTIRE ORG NPC roster!"""
    if target_region not in ALL_REGIONS:
        raise ValueError(f"Região inválida: {target_region}")
    wks = max(2, min(8, int(weeks)))
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    org = get_user_org_row(conn, career_id)
    if not org:
        raise ValueError("Você precisa ter uma ORG própria para patrocinar viagens do elenco!")

    if player_id is not None:
        targets = conn.execute(
            "SELECT id, name, region FROM players WHERE id = ? AND career_id = ? AND organization_id = ? AND is_user = 0",
            (player_id, career_id, org["id"]),
        ).fetchall()
    else:
        targets = conn.execute(
            "SELECT id, name, region FROM players WHERE career_id = ? AND organization_id = ? AND is_user = 0",
            (career_id, org["id"]),
        ).fetchall()

    if not targets:
        raise ValueError("Nenhum jogador contratado elegível encontrado no elenco da ORG.")

    sct = int(org["scouting_level"] or 1)
    per_player_costs = [
        (p["id"], compute_bootcamp_cost(p["region"], target_region, wks, scouting_level=sct, is_org_player=True))
        for p in targets
    ]
    total_cost = sum(c for _, c in per_player_costs)
    if career["cash"] < total_cost:
        raise ValueError(
            f"Saldo insuficiente! Enviar {len(targets)} jogador(es) para {target_region} ({wks} sem) custa USD {total_cost:,.0f}."
        )

    now = datetime.now().isoformat(timespec="seconds")
    conn.executemany(
        "UPDATE players SET bootcamp_region = ?, bootcamp_weeks_remaining = ? WHERE id = ?",
        [(target_region, wks, p["id"]) for p in targets],
    )
    conn.executemany(
        """
        UPDATE contracts
        SET org_cost_paid = ROUND(org_cost_paid + ?, 2)
        WHERE career_id = ? AND organization_id = ? AND player_id = ? AND status = 'active'
        """,
        [(cost_p, career_id, org["id"], pid_p) for pid_p, cost_p in per_player_costs],
    )
    conn.execute("UPDATE careers SET cash = ROUND(cash - ?, 2), updated_at = ? WHERE id = ?", (total_cost, now, career_id))

    names_str = ", ".join(p["name"] for p in targets[:4]) + ("..." if len(targets) > 4 else "")
    conn.execute(
        """
        INSERT INTO org_finance_logs (
            career_id, organization_id, season, week, event_date,
            travel_expense, net_cashflow, note, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            career_id, org["id"], career["season"], career["week"], career["career_date"],
            total_cost, -total_cost,
            f"Bootcamp ORG em {target_region} ({wks} sem): {names_str}",
            now,
        ),
    )
    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'BOOTCAMP', ?)
        """,
        (
            career_id, career["season"], career["week"], career["career_date"],
            f"VIAGEM DA {org['name']}: {names_str} em Bootcamp em {target_region}!",
            f"A organização financiou {wks} semanas de competição internacional em {target_region} (USD {total_cost:,.0f}).",
            now,
        ),
    )
    return {"sent_count": len(targets), "target_region": target_region, "weeks": wks, "cost": total_cost}


def get_user_org_dashboard(
    conn: sqlite3.Connection,
    career_id: int,
    recruit_region: Optional[str] = None,
    recruit_search: Optional[str] = None,
) -> dict:
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    org = get_user_org_row(conn, career_id)

    # Bootcamp prices for solo travel
    sct = int(org["scouting_level"] or 1) if org else 1
    solo_bootcamp_options = [
        {
            "region": r,
            "cost_3w": compute_bootcamp_cost(career["region"], r, 3, scouting_level=sct, is_org_player=False),
            "cost_5w": compute_bootcamp_cost(career["region"], r, 5, scouting_level=sct, is_org_player=False),
            "org_cost_4w_per_player": compute_bootcamp_cost(career["region"], r, 4, scouting_level=sct, is_org_player=True),
        }
        for r in ALL_REGIONS
        if r != career["region"]
    ]

    if not org:
        return {
            "has_org": False,
            "foundation_cost": ORG_FOUNDATION_COST,
            "cash": career["cash"],
            "user_bootcamp": {
                "region": career["bootcamp_region"],
                "weeks_remaining": int(career["bootcamp_weeks_remaining"] or 0),
                "home_region": career["region"],
            },
            "bootcamp_options": solo_bootcamp_options,
            "structure_preview": STRUCTURE_PILLARS,
            "org": None,
            "finances": None,
            "roster": [],
            "finance_logs": [],
            "recruit_candidates": [],
        }

    finances = compute_org_weekly_finances(conn, career, org)
    active_user_region = (
        career["bootcamp_region"]
        if (career["bootcamp_region"] and (career["bootcamp_weeks_remaining"] or 0) > 0)
        else career["region"]
    )
    upcoming_camps = get_next_upcoming_events(career["career_date"] or "2026-01-05", active_user_region, limit=3)
    next_camp = upcoming_camps[0] if upcoming_camps else None

    roster_rows = conn.execute(
        """
        SELECT p.*, ct.id AS contract_id, ct.weekly_salary, ct.prize_cut_pct,
               ct.weeks_remaining AS contract_weeks,
               COALESCE(ct.org_revenue_generated, 0.0) AS org_revenue_generated,
               COALESCE(ct.org_cost_paid, 0.0) AS org_cost_paid,
               COALESCE(ct.camp_auto_enroll, 1) AS camp_auto_enroll,
               COALESCE(ct.potential_growth_org, 0) AS potential_growth_org
        FROM players p
        LEFT JOIN contracts ct ON ct.player_id = p.id AND ct.organization_id = ? AND ct.status = 'active'
        WHERE p.career_id = ? AND p.organization_id = ?
        ORDER BY p.is_user DESC, p.overall DESC
        """,
        (org["id"], career_id, org["id"]),
    ).fetchall()

    # Load all goals & recent camp results for the ORG in 2 fast indexed queries
    goals_rows = conn.execute(
        """
        SELECT * FROM org_player_goals
        WHERE career_id = ? AND organization_id = ?
        ORDER BY CASE status WHEN 'active' THEN 0 WHEN 'achieved' THEN 1 ELSE 2 END, id DESC
        """,
        (career_id, org["id"]),
    ).fetchall()
    goals_by_pid: dict[int, list[dict]] = {}
    for gr in goals_rows:
        goals_by_pid.setdefault(int(gr["player_id"]), []).append(dict(gr))

    camp_res_rows = conn.execute(
        """
        SELECT * FROM org_player_camp_results
        WHERE career_id = ? AND organization_id = ?
        ORDER BY id DESC LIMIT 120
        """,
        (career_id, org["id"]),
    ).fetchall()
    camps_by_pid: dict[int, list[dict]] = {}
    for cr in camp_res_rows:
        lst = camps_by_pid.setdefault(int(cr["player_id"]), [])
        if len(lst) < 5:
            lst.append(dict(cr))

    from app.engine.meta_2v2 import build_player_prestige_fields
    mkt = max(1, min(5, int(org["marketing_level"] or 1)))
    mkt_merch_mult = 0.85 + mkt * 0.27
    roster = []
    total_roster_rev = 0.0
    total_roster_cost = 0.0

    for r in roster_rows:
        pid = int(r["id"])
        d = dict(r)
        d["legend_portrait"] = resolve_player_portrait(r["main_legend"], r["equipped_skin_id"])
        d["tagged_name"] = format_tagged_name(r["name"], org["name"], org["tag"])
        d.update(build_player_prestige_fields(conn, r))

        # Live position tracking (Regional Rank, Global Rank, PR Rank in Region)
        d["regional_rank_1v1"] = conn.execute(
            "SELECT COUNT(*) + 1 FROM players WHERE career_id = ? AND region = ? AND elo_1v1 > ?",
            (career_id, r["region"], r["elo_1v1"]),
        ).fetchone()[0]
        d["global_rank_1v1"] = conn.execute(
            "SELECT COUNT(*) + 1 FROM players WHERE career_id = ? AND elo_1v1 > ?",
            (career_id, r["elo_1v1"]),
        ).fetchone()[0]
        d["pr_rank_region_1v1"] = conn.execute(
            "SELECT COUNT(*) + 1 FROM players WHERE career_id = ? AND region = ? AND pr_score_1v1 > ?",
            (career_id, r["region"], float(r["pr_score_1v1"] or 0.0)),
        ).fetchone()[0]

        # Active 2v2 duo & 2v2 legend pick
        duo_r = conn.execute(
            """
            SELECT d.id, d.player1_id, d.player2_id, d.elo_2v2, d.chemistry, d.trial_status,
                   d.p1_legend_2v2, d.p2_legend_2v2,
                   p1.name AS p1_name, p2.name AS p2_name,
                   p1.organization_id AS p1_org, p2.organization_id AS p2_org
            FROM duos d
            JOIN players p1 ON p1.id = d.player1_id
            JOIN players p2 ON p2.id = d.player2_id
            WHERE d.career_id = ? AND d.is_active = 1 AND (d.player1_id = ? OR d.player2_id = ?)
            ORDER BY CASE WHEN d.trial_status = 'trial' THEN 0 WHEN d.trial_status = 'official' THEN 1 WHEN p1.organization_id = p2.organization_id THEN 2 ELSE 3 END,
                     d.elo_2v2 DESC
            LIMIT 1
            """,
            (career_id, pid, pid),
        ).fetchone()
        if duo_r:
            is_p1 = int(duo_r["player1_id"]) == pid
            d["active_2v2_legend"] = (duo_r["p1_legend_2v2"] if is_p1 else duo_r["p2_legend_2v2"]) or r["main_legend"]
            d["active_duo_partner"] = duo_r["p2_name"] if is_p1 else duo_r["p1_name"]
            d["active_duo_same_org"] = bool(duo_r["p1_org"] == duo_r["p2_org"] and duo_r["p1_org"] == org["id"])
            d["active_duo_trial_status"] = duo_r["trial_status"] or "none"
            d["active_duo_elo"] = int(duo_r["elo_2v2"] or 0)
        else:
            d["active_2v2_legend"] = r["secondary_legend"] or r["main_legend"]
            d["active_duo_partner"] = None
            d["active_duo_same_org"] = False
            d["active_duo_trial_status"] = "none"
            d["active_duo_elo"] = int(r["elo_2v2"] or 0)

        # Player ROI ("Ganho sobre Jogador")
        rev_gen = round(float(r["org_revenue_generated"] or 0.0), 2)
        cost_pd = round(float(r["org_cost_paid"] or 0.0), 2)
        est_weekly_merch = round((340.0 + max(0, int(r["overall"]) - 68) * 34.0) * mkt_merch_mult, 2) if not r["is_user"] else 0.0
        d["org_revenue_generated"] = rev_gen
        d["org_cost_paid"] = cost_pd
        d["org_net_profit"] = round(rev_gen - cost_pd, 2)
        d["est_weekly_merch"] = est_weekly_merch
        if not r["is_user"]:
            total_roster_rev += rev_gen
            total_roster_cost += cost_pd

        # Camp Enrollment Verification for Next Upcoming Camp!
        enrolled = bool(int(r["camp_auto_enroll"])) if r["camp_auto_enroll"] is not None else True
        eff_reg = r["bootcamp_region"] if (r["bootcamp_region"] and (r["bootcamp_weeks_remaining"] or 0) > 0) else r["region"]
        if r["is_user"]:
            camp_status = f"Fundador ({eff_reg})"
            camp_ready = True
        elif not enrolled:
            camp_status = "Poupado (Não Inscrito)"
            camp_ready = False
        elif next_camp and next_camp.get("scope") == "global":
            camp_status = f"Inscrito • {next_camp['name'][:22]}"
            camp_ready = True
        elif eff_reg == active_user_region:
            camp_status = f"Inscrito ({eff_reg} • Mesmo Camp)"
            camp_ready = True
        else:
            camp_status = f"Inscrito ({eff_reg} • Camp Exterior)"
            camp_ready = True

        d["camp_auto_enroll"] = enrolled
        d["camp_eligibility_label"] = camp_status
        d["camp_ready"] = camp_ready
        d["contract_expiring_soon"] = bool(not r["is_user"] and r["contract_weeks"] is not None and int(r["contract_weeks"]) <= 3)
        d["potential_growth_org"] = int(r["potential_growth_org"] or 0)
        d["goals"] = goals_by_pid.get(pid, [])[:4]
        d["recent_camp_results"] = camps_by_pid.get(pid, [])
        roster.append(d)

    # Load ORG Duo Trials & All Same-ORG Duos
    trial_rows = conn.execute(
        """
        SELECT t.*, d.team_name, d.elo_2v2, d.chemistry, d.wins AS duo_wins, d.losses AS duo_losses,
               p1.name AS p1_name, p1.overall AS p1_ovr, p1.main_legend AS p1_main,
               p2.name AS p2_name, p2.overall AS p2_ovr, p2.main_legend AS p2_main,
               d.p1_legend_2v2, d.p2_legend_2v2
        FROM org_duo_trials t
        JOIN duos d ON d.id = t.duo_id
        JOIN players p1 ON p1.id = t.player1_id
        JOIN players p2 ON p2.id = t.player2_id
        WHERE t.career_id = ? AND t.organization_id = ?
        ORDER BY CASE t.status WHEN 'trial' THEN 0 WHEN 'official' THEN 1 ELSE 2 END, t.id DESC
        LIMIT 12
        """,
        (career_id, org["id"]),
    ).fetchall()
    duo_trials = []
    for tr in trial_rows:
        td = dict(tr)
        l1 = tr["p1_legend_2v2"] or tr["p1_main"]
        l2 = tr["p2_legend_2v2"] or tr["p2_main"]
        td["p1_legend_2v2"] = l1
        td["p2_legend_2v2"] = l2
        td["p1_portrait"] = legend_portrait_url(l1)
        td["p2_portrait"] = legend_portrait_url(l2)
        duo_trials.append(td)

    org_duos = [
        dict(r)
        for r in conn.execute(
            """
            SELECT d.id, d.team_name, d.region, d.elo_2v2, d.chemistry, d.wins, d.losses, d.trial_status,
                   p1.name AS p1_name, p2.name AS p2_name
            FROM duos d
            JOIN players p1 ON p1.id = d.player1_id
            JOIN players p2 ON p2.id = d.player2_id
            WHERE d.career_id = ? AND d.is_active = 1
              AND p1.organization_id = ? AND p2.organization_id = ?
            ORDER BY d.elo_2v2 DESC
            """,
            (career_id, org["id"], org["id"]),
        ).fetchall()
    ]

    pillars_out = []
    for key, cfg in STRUCTURE_PILLARS.items():
        col = cfg["col"]
        lvl = int(org[col] or 1) if col in org.keys() else 1
        max_lvl = int(cfg.get("max_level", 5))
        pillars_out.append(
            {
                "key": key,
                "label": cfg["label"],
                "desc": cfg["desc"],
                "level": lvl,
                "max_level": max_lvl,
                "current_upkeep": cfg["weekly_upkeep"][lvl],
                "next_cost": cfg["upgrade_costs"].get(lvl + 1),
                "next_upkeep": cfg["weekly_upkeep"].get(lvl + 1),
            }
        )

    logs = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM org_finance_logs WHERE career_id = ? AND organization_id = ? ORDER BY id DESC LIMIT 16",
            (career_id, org["id"]),
        ).fetchall()
    ]

    # Recruitable candidates (explicitly shows The Originals as locked/untransferable if searched!)
    clauses = ["p.career_id = ?", "p.is_user = 0", "(p.organization_id IS NULL OR p.organization_id != ?)"]
    params: list = [career_id, org["id"]]
    if recruit_region and recruit_region != "ALL":
        clauses.append("p.region = ?")
        params.append(recruit_region)
    if recruit_search and recruit_search.strip():
        like = f"%{recruit_search.strip().lower()}%"
        clauses.append("(LOWER(p.name) LIKE ? OR LOWER(p.main_legend) LIKE ?)")
        params.extend([like, like])

    cand_rows = conn.execute(
        f"""
        SELECT p.*, o.name AS org_name, o.is_originals AS org_is_originals
        FROM players p
        LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE {' AND '.join(clauses)}
        ORDER BY p.overall DESC, p.elo_1v1 DESC
        LIMIT 40
        """,
        params,
    ).fetchall()

    candidates = []
    for r in cand_rows:
        terms = estimate_player_contract_terms(int(r["overall"]), int(r["potential"]))
        buyout = round(terms["weekly_salary"] * 3.0, 0) if r["organization_id"] else 0.0
        locked = bool(r["is_retired_legend"] or r["org_is_originals"])
        d = dict(r)
        d["legend_portrait"] = resolve_player_portrait(r["main_legend"], r["equipped_skin_id"])
        d["tagged_name"] = format_tagged_name(r["name"], r["org_name"])
        d["weekly_salary"] = terms["weekly_salary"]
        d["signing_bonus"] = terms["signing_bonus"]
        d["buyout"] = buyout
        d["total_upfront"] = terms["signing_bonus"] + buyout
        d["locked_originals"] = locked
        d.update(build_player_prestige_fields(conn, r))
        candidates.append(d)

    return {
        "has_org": True,
        "foundation_cost": ORG_FOUNDATION_COST,
        "cash": career["cash"],
        "user_bootcamp": {
            "region": career["bootcamp_region"],
            "weeks_remaining": int(career["bootcamp_weeks_remaining"] or 0),
            "home_region": career["region"],
        },
        "bootcamp_options": solo_bootcamp_options,
        "org": dict(org),
        "pillars": pillars_out,
        "finances": finances,
        "total_roster_roi": {
            "revenue": round(total_roster_rev, 2),
            "cost": round(total_roster_cost, 2),
            "net": round(total_roster_rev - total_roster_cost, 2),
        },
        "next_upcoming_camp": next_camp,
        "roster": roster,
        "duo_trials": duo_trials,
        "org_duos": org_duos,
        "finance_logs": logs,
        "recruit_candidates": candidates,
    }


def settle_org_away_camp_earnings(
    conn: sqlite3.Connection,
    career_id: int,
    season: int,
    week: int,
    event_date: Optional[str],
    camp_prize: float,
    user_active_region: str,
    rng: random.Random,
    now: str,
    camp_name: str = "Campeonato Regional",
) -> float:
    """
    Credits ORG prize cuts when ENROLLED signed ORG players compete in Regional Camps in OTHER regions,
    logs every placement into org_player_camp_results, updates player ROI, evaluates camp_top goals,
    and tracks away-region ORG Duo Trials!
    """
    org = get_user_org_row(conn, career_id)
    if not org:
        return 0.0
    signed_npcs = conn.execute(
        """
        SELECT p.*, ct.id AS contract_id, ct.prize_cut_pct, COALESCE(ct.camp_auto_enroll, 1) AS camp_auto_enroll
        FROM players p
        JOIN contracts ct ON ct.player_id = p.id AND ct.organization_id = ? AND ct.status = 'active'
        WHERE p.career_id = ? AND p.is_user = 0
        """,
        (org["id"], career_id),
    ).fetchall()

    ev_dt = event_date or conn.execute("SELECT career_date FROM careers WHERE id = ?", (career_id,)).fetchone()[0]
    away_prize_cut = 0.0
    for npc in signed_npcs:
        if not int(npc["camp_auto_enroll"]):
            continue  # Rested / not enrolled by ORG owner!
        npc_comp_region = npc["bootcamp_region"] or npc["region"]
        if not npc_comp_region or npc_comp_region == user_active_region:
            continue
        roll = rng.random() + (npc["overall"] - 80) * 0.028
        if roll >= 0.94:
            pl, share = 1, 0.36
        elif roll >= 0.85:
            pl, share = 2, 0.20
        elif roll >= 0.74:
            pl, share = 3, 0.13
        elif roll >= 0.56:
            pl, share = 5, 0.055
        elif roll >= 0.38:
            pl, share = 9, 0.025
        else:
            pl, share = 17, 0.0

        gross_prize = round(max(camp_prize, 4500.0) * share, 2)
        cut_val = round(gross_prize * (int(npc["prize_cut_pct"]) / 100.0), 2) if gross_prize > 0 else 0.0
        away_prize_cut += cut_val

        # Log placement for position & ROI tracking!
        conn.execute(
            """
            INSERT INTO org_player_camp_results (
                career_id, organization_id, player_id, tournament_name, mode, region,
                event_date, placement, prize_gross, org_cut_earned, created_at
            ) VALUES (?, ?, ?, ?, '1v1', ?, ?, ?, ?, ?, ?)
            """,
            (career_id, org["id"], npc["id"], f"{camp_name} ({npc_comp_region})", npc_comp_region, ev_dt, pl, gross_prize, cut_val, now),
        )
        if gross_prize > 0:
            conn.execute(
                "UPDATE players SET earnings = earnings + ?, titles_1v1 = titles_1v1 + ? WHERE id = ?",
                (gross_prize, 1 if pl == 1 else 0, npc["id"]),
            )
            conn.execute(
                "UPDATE contracts SET org_revenue_generated = ROUND(org_revenue_generated + ?, 2) WHERE id = ?",
                (cut_val, npc["contract_id"]),
            )
            if pl <= 3:
                trip_lbl = "Em bootcamp pago" if npc["bootcamp_region"] else "Representando"
                conn.execute(
                    """
                    INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'BOOTCAMP', ?)
                    """,
                    (
                        career_id, season, week, ev_dt,
                        f"{org['tag']} | {npc['name']} brilha em {npc_comp_region} ({pl}º lugar)!",
                        f"{trip_lbl} pela {org['name']}, conquistou USD {gross_prize:,.0f} (+USD {cut_val:,.0f} para o caixa da ORG)!",
                        now,
                    ),
                )

        # Evaluate camp_top goal for away camp!
        away_goals = conn.execute(
            "SELECT * FROM org_player_goals WHERE career_id = ? AND organization_id = ? AND player_id = ? AND goal_type = 'camp_top' AND status = 'active'",
            (career_id, org["id"], npc["id"]),
        ).fetchall()
        for g in away_goals:
            best_p = pl if (g["progress_value"] == 0 or pl < g["progress_value"]) else g["progress_value"]
            if pl <= int(g["target_value"]):
                conn.execute("UPDATE org_player_goals SET status = 'achieved', progress_value = ?, resolved_at = ? WHERE id = ?", (best_p, ev_dt, g["id"]))
                if int(npc["potential"]) < 97:
                    conn.execute("UPDATE players SET potential = MIN(97, potential + 1), form = MIN(99, form + 5) WHERE id = ?", (npc["id"],))
                    conn.execute("UPDATE contracts SET potential_growth_org = potential_growth_org + 1 WHERE id = ?", (npc["contract_id"],))
            else:
                conn.execute("UPDATE org_player_goals SET progress_value = ? WHERE id = ?", (best_p, g["id"]))

    # Also evaluate away-region ORG Duo Trials (when both trial partners are in another region!)
    away_trials = conn.execute(
        """
        SELECT t.*, p1.overall AS o1, p2.overall AS o2,
               COALESCE(p1.bootcamp_region, p1.region) AS r1,
               COALESCE(p2.bootcamp_region, p2.region) AS r2,
               d.chemistry
        FROM org_duo_trials t
        JOIN duos d ON d.id = t.duo_id
        JOIN players p1 ON p1.id = t.player1_id
        JOIN players p2 ON p2.id = t.player2_id
        WHERE t.career_id = ? AND t.organization_id = ? AND t.status = 'trial'
          AND p1.is_user = 0 AND p2.is_user = 0
        """,
        (career_id, org["id"]),
    ).fetchall()
    for tr in away_trials:
        if tr["r1"] != tr["r2"] or tr["r1"] == user_active_region:
            continue
        avg_o = (int(tr["o1"]) + int(tr["o2"])) / 2.0
        d_roll = rng.random() + (avg_o - 80) * 0.025 + (int(tr["chemistry"] or 70) - 65) * 0.005
        d_pl = 1 if d_roll >= 0.94 else (2 if d_roll >= 0.85 else (3 if d_roll >= 0.74 else (5 if d_roll >= 0.56 else (9 if d_roll >= 0.36 else 17))))
        conn.execute(
            """
            UPDATE org_duo_trials
            SET camps_played = camps_played + 1,
                best_camp_placement = CASE WHEN best_camp_placement IS NULL OR ? < best_camp_placement THEN ? ELSE best_camp_placement END
            WHERE id = ?
            """,
            (d_pl, d_pl, tr["id"]),
        )
        _evaluate_org_duo_trial_graduation(conn, career_id, tr["id"], season, week, ev_dt, now)

    if away_prize_cut > 0:
        away_prize_cut = round(away_prize_cut, 2)
        conn.execute("UPDATE careers SET cash = ROUND(cash + ?, 2) WHERE id = ?", (away_prize_cut, career_id))
        conn.execute(
            """
            INSERT INTO org_finance_logs (
                career_id, organization_id, season, week, event_date,
                prize_cut_revenue, net_cashflow, note, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                career_id, org["id"], season, week, ev_dt,
                away_prize_cut, away_prize_cut,
                f"Corte de premiação (Bootcamp/Exterior em {ev_dt or f'T{season}S{week}'})",
                now,
            ),
        )
    return away_prize_cut


def settle_org_and_bootcamps_for_week(
    conn: sqlite3.Connection,
    career_id: int,
    season: int,
    week: int,
    is_regional_camp_week: bool,
    camp_tier: Optional[str],
    camp_prize_1v1: float,
    user_active_region: str,
    rng: random.Random,
    now: str,
    event_date: Optional[str] = None,
) -> dict:
    """
    Runs every Monday inside advance_day():
      1. Decrements active bootcamp counters for user & NPCs (returning home when 0).
      2. If user owns an ORG:
         - Settles Sponsor + Merch Income vs Payroll + Structure Upkeep + 12% Taxes
         - Tracks per-player weekly ROI (merch generated vs salary paid)
         - Evolves ORG players + triggers Dynamic Potential growth (especially for low-OVR prospects!)
         - Evaluates Monthly ELO Goals & dispatches Expiring Contract Inbox E-mails (<= 3 weeks left!)
         - Simulates Ranked 2v2 sessions for active ORG Duo Trials & checks graduation!
    """
    # 1. Tick down user bootcamp
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    eff_date = event_date or career["career_date"]
    if career["bootcamp_region"] and (career["bootcamp_weeks_remaining"] or 0) > 0:
        rem = int(career["bootcamp_weeks_remaining"]) - 1
        if rem <= 0:
            conn.execute(
                "UPDATE careers SET bootcamp_region = NULL, bootcamp_weeks_remaining = 0 WHERE id = ?",
                (career_id,),
            )
            conn.execute(
                "UPDATE players SET bootcamp_region = NULL, bootcamp_weeks_remaining = 0 WHERE id = ?",
                (career["user_player_id"],),
            )
            conn.execute(
                """
                INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
                VALUES (?, ?, ?, ?, ?, 'Você retornou para sua região natal após concluir o bootcamp internacional.', 'BOOTCAMP', ?)
                """,
                (career_id, season, week, eff_date, f"Bootcamp em {career['bootcamp_region']} concluído!", now),
            )
        else:
            conn.execute("UPDATE careers SET bootcamp_weeks_remaining = ? WHERE id = ?", (rem, career_id))
            conn.execute("UPDATE players SET bootcamp_weeks_remaining = ? WHERE id = ?", (rem, career["user_player_id"]))

    # Tick down NPC bootcamps
    conn.execute(
        """
        UPDATE players
        SET bootcamp_weeks_remaining = CASE WHEN bootcamp_weeks_remaining > 1 THEN bootcamp_weeks_remaining - 1 ELSE 0 END,
            bootcamp_region = CASE WHEN bootcamp_weeks_remaining > 1 THEN bootcamp_region ELSE NULL END
        WHERE career_id = ? AND is_user = 0 AND bootcamp_weeks_remaining > 0
        """,
        (career_id,),
    )

    org = get_user_org_row(conn, career_id)
    if not org:
        return {"org_net": 0.0}

    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    fin = compute_org_weekly_finances(conn, career, org)
    coa = int(org["coaching_level"] or 1)
    fac = int(org["facility_level"] or 1)
    mkt = int(org["marketing_level"] or 1)
    mkt_merch_mult = 0.85 + mkt * 0.27
    has_legacy = conn.execute(
        "SELECT 1 FROM upgrades WHERE career_id = ? AND code = 'valhalla_legacy_institute' AND purchased = 1",
        (career_id,),
    ).fetchone()
    legacy_mult = 1.25 if has_legacy else 1.0

    # Tick down signed NPC contracts, track per-player ROI, Dynamic Potential & Expiring Alerts!
    signed_npcs = conn.execute(
        """
        SELECT p.*, ct.id AS contract_id, ct.weeks_remaining, ct.weekly_salary,
               ct.prize_cut_pct, COALESCE(ct.renewal_alert_sent, 0) AS renewal_alert_sent
        FROM players p
        JOIN contracts ct ON ct.player_id = p.id AND ct.organization_id = ? AND ct.status = 'active'
        WHERE p.career_id = ? AND p.is_user = 0
        """,
        (org["id"], career_id),
    ).fetchall()

    away_prize_cut = 0.0
    for npc in signed_npcs:
        # Credit per-player weekly merch/media revenue & record weekly salary cost for exact Player ROI!
        p_merch = round((340.0 + max(0, int(npc["overall"]) - 68) * 34.0) * mkt_merch_mult * legacy_mult, 2)
        p_sal = float(npc["weekly_salary"] or 0.0)
        conn.execute(
            """
            UPDATE contracts
            SET org_revenue_generated = ROUND(org_revenue_generated + ?, 2),
                org_cost_paid = ROUND(org_cost_paid + ?, 2)
            WHERE id = ?
            """,
            (p_merch, p_sal, npc["contract_id"]),
        )

        # DYNAMIC POTENTIAL for ORG Members (especially prospects with low OVR < 86!)
        cur_ovr = int(npc["overall"])
        cur_pot = int(npc["potential"])
        cur_form = int(npc["form"] or 75)
        is_low_ovr_prospect = cur_ovr < 86
        dyn_pot_cap = 95 if is_low_ovr_prospect else 97
        if cur_pot < dyn_pot_cap:
            base_pot_prob = (0.16 if is_low_ovr_prospect else 0.05) + coa * 0.045 + fac * 0.025 + (0.08 if cur_form >= 82 else 0.0) + (0.08 if npc["bootcamp_region"] else 0.0)
            if rng.random() < min(0.60, base_pot_prob):
                pot_bump = rng.choice([1, 2, 2]) if (is_low_ovr_prospect and coa >= 3) else 1
                new_pot = min(dyn_pot_cap, cur_pot + pot_bump)
                actual_bump = new_pot - cur_pot
                if actual_bump > 0:
                    cur_pot = new_pot
                    conn.execute("UPDATE players SET potential = ? WHERE id = ?", (new_pot, npc["id"]))
                    conn.execute(
                        "UPDATE contracts SET potential_growth_org = potential_growth_org + ? WHERE id = ?",
                        (actual_bump, npc["contract_id"]),
                    )
                    if actual_bump >= 2 or new_pot in (82, 86, 90, 93, 95):
                        conn.execute(
                            """
                            INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
                            VALUES (?, ?, ?, ?, ?, ?, 'POTENCIAL', ?)
                            """,
                            (
                                career_id, season, week, eff_date,
                                f"POTENCIAL EM ALTA ({org['tag']}): {npc['name']} eleva teto para {new_pot} POT!",
                                f"Sob o Staff Técnico Nv.{coa} da {org['name']}, o talento evoluiu seu potencial dinâmico (+{actual_bump} POT)!",
                                now,
                            ),
                        )

        # Coaching + Bootcamp OVR growth
        growth_chance = min(0.88, 0.28 + coa * 0.12 + (0.20 if npc["bootcamp_region"] else 0.0) + (0.10 if is_low_ovr_prospect else 0.0))
        if cur_ovr < cur_pot and rng.random() < growth_chance:
            attr = rng.choice(["neutral", "punish", "edgeguard", "mental", "teamplay"])
            bump = 2 if (coa >= 4 or npc["bootcamp_region"] or (is_low_ovr_prospect and cur_pot - cur_ovr >= 6)) else 1
            conn.execute(f"UPDATE players SET {attr} = MIN(99, {attr} + ?) WHERE id = ?", (bump, npc["id"]))
            recalculate_player_overall(conn, npc["id"])

        # Evaluate active Monthly ELO goals for this player!
        elo_goals = conn.execute(
            "SELECT * FROM org_player_goals WHERE career_id = ? AND organization_id = ? AND player_id = ? AND goal_type = 'monthly_elo' AND status = 'active'",
            (career_id, org["id"], npc["id"]),
        ).fetchall()
        for eg in elo_goals:
            cur_elo = int(npc["elo_1v1"])
            if cur_elo >= int(eg["target_value"]):
                conn.execute(
                    "UPDATE org_player_goals SET status = 'achieved', progress_value = ?, resolved_at = ? WHERE id = ?",
                    (cur_elo, eff_date, eg["id"]),
                )
                conn.execute("UPDATE players SET potential = MIN(97, potential + 1), form = MIN(99, form + 6) WHERE id = ?", (npc["id"],))
                conn.execute("UPDATE contracts SET potential_growth_org = potential_growth_org + 1 WHERE id = ?", (npc["contract_id"],))
                conn.execute("UPDATE organizations SET prestige = MIN(99, prestige + 2) WHERE id = ?", (org["id"],))
                conn.execute(
                    """
                    INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'META ORG', ?)
                    """,
                    (
                        career_id, season, week, eff_date,
                        f"META BATIDA ({org['tag']}): {npc['name']} alcançou {cur_elo} ELO!",
                        f"O jogador cumpriu a meta mensal da {org['name']} ({eg['target_value']} ELO) e desbloqueou +1 Potencial Dinâmico!",
                        now,
                    ),
                )
            elif eff_date and eg["deadline_date"] and eff_date > eg["deadline_date"]:
                conn.execute(
                    "UPDATE org_player_goals SET status = 'failed', progress_value = ?, resolved_at = ? WHERE id = ?",
                    (cur_elo, eff_date, eg["id"]),
                )
                conn.execute("UPDATE players SET form = MAX(45, form - 4) WHERE id = ?", (npc["id"],))
            else:
                conn.execute("UPDATE org_player_goals SET progress_value = ? WHERE id = ?", (cur_elo, eg["id"]))

        # Contract countdown + Expiring Contract Inbox Email Alert (<= 3 weeks remaining)!
        rem_c = int(npc["weeks_remaining"]) - 1
        if rem_c <= 0:
            conn.execute("UPDATE contracts SET weeks_remaining = 0, status = 'expired' WHERE id = ?", (npc["contract_id"],))
            conn.execute("UPDATE players SET organization_id = NULL WHERE id = ?", (npc["id"],))
            conn.execute(
                """
                INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
                VALUES (?, ?, ?, ?, 'org_report', ?, ?, '{}', 'unread', ?)
                """,
                (
                    career_id, season, week, eff_date,
                    f"Contrato Expirado: {npc['name']} deixou a {org['name']}",
                    f"O vínculo de {npc['name']} ({npc['overall']} OVR) chegou ao fim sem renovação e o jogador voltou à Free Agency.",
                    now,
                ),
            )
        else:
            conn.execute("UPDATE contracts SET weeks_remaining = ? WHERE id = ?", (rem_c, npc["contract_id"]))
            if rem_c <= 3 and not int(npc["renewal_alert_sent"]):
                terms_ren = estimate_player_contract_terms(int(npc["overall"]), int(npc["potential"]))
                payload_ren = {
                    "player_id": int(npc["id"]),
                    "player_name": npc["name"],
                    "overall": int(npc["overall"]),
                    "weeks_remaining": rem_c,
                    "suggested_salary": terms_ren["weekly_salary"],
                    "renewal_bonus": round(terms_ren["weekly_salary"] * 1.2, 0),
                    "weeks_total": 16,
                    "prize_cut_pct": int(npc["prize_cut_pct"] or 15),
                }
                conn.execute(
                    """
                    INSERT INTO inbox_messages (
                        career_id, season, week, event_date, category, title, body, payload_json, status, expires_week, created_at
                    ) VALUES (?, ?, ?, ?, 'org_contract_expiring', ?, ?, ?, 'unread', ?, ?)
                    """,
                    (
                        career_id, season, week, eff_date,
                        f"Contrato Expirando ({rem_c} sem): {npc['name']} — {org['name']}",
                        (
                            f"Atenção, Fundador! O contrato de {npc['name']} ({npc['overall']} OVR • {npc['main_legend']}) "
                            f"expira em {rem_c} semana(s)! Aceite aqui para renovar imediatamente por +16 semanas "
                            f"(USD {terms_ren['weekly_salary']:,.0f}/sem • Luvas USD {round(terms_ren['weekly_salary'] * 1.2):,.0f}) "
                            f"ou negocie diretamente na aba Minha ORG."
                        ),
                        json.dumps(payload_ren),
                        week + rem_c,
                        now,
                    ),
                )
                conn.execute("UPDATE contracts SET renewal_alert_sent = 1 WHERE id = ?", (npc["contract_id"],))

    # Simulate weekly Ranked 2v2 grinding for ALL active ORG Duo Trials (NPC+NPC) & check graduation!
    active_trials = conn.execute(
        """
        SELECT t.id, t.duo_id, d.elo_2v2, d.peak_elo_2v2, d.wins, d.losses, d.chemistry,
               p1.overall AS o1, p2.overall AS o2, p1.is_user AS u1, p2.is_user AS u2
        FROM org_duo_trials t
        JOIN duos d ON d.id = t.duo_id
        JOIN players p1 ON p1.id = t.player1_id
        JOIN players p2 ON p2.id = t.player2_id
        WHERE t.career_id = ? AND t.organization_id = ? AND t.status = 'trial'
        """,
        (career_id, org["id"]),
    ).fetchall()
    for tr in active_trials:
        if not (tr["u1"] or tr["u2"]):
            games = rng.randint(5, 11)
            avg_o = (int(tr["o1"]) + int(tr["o2"])) / 2.0
            chem = int(tr["chemistry"] or 70)
            elo = int(tr["elo_2v2"] or 2000)
            target_e = 1070.0 + avg_o * 17.6 + (chem - 60) * 2.4
            wp = max(0.30, min(0.82, 0.52 + ((target_e - elo) / 280.0) * 0.25 + rng.gauss(0.0, 0.10)))
            w_add = sum(1 for _ in range(games) if rng.random() < wp)
            l_add = games - w_add
            new_elo = max(1200, min(3350, elo + round((w_add - l_add) * 13.0 + rng.uniform(-4.0, 4.0))))
            new_chem = min(100, chem + (2 if w_add >= l_add else 1))
            conn.execute(
                "UPDATE duos SET elo_2v2 = ?, peak_elo_2v2 = MAX(peak_elo_2v2, ?), wins = wins + ?, losses = losses + ?, chemistry = ? WHERE id = ?",
                (new_elo, new_elo, w_add, l_add, new_chem, tr["duo_id"]),
            )
            conn.execute(
                "UPDATE org_duo_trials SET ranked_games_played = ranked_games_played + ? WHERE id = ?",
                (games, tr["id"]),
            )
        _evaluate_org_duo_trial_graduation(conn, career_id, tr["id"], season, week, eff_date, now)

    net = round(
        fin["sponsor_revenue"]
        + fin["merch_revenue"]
        + away_prize_cut
        - fin["salary_expense"]
        - fin["upkeep_expense"]
        - fin["tax_expense"],
        2,
    )
    conn.execute("UPDATE careers SET cash = ROUND(cash + ?, 2) WHERE id = ?", (net, career_id))

    conn.execute(
        """
        INSERT INTO org_finance_logs (
            career_id, organization_id, season, week, event_date,
            sponsor_revenue, merch_revenue, prize_cut_revenue, salary_expense, upkeep_expense, tax_expense, travel_expense,
            net_cashflow, note, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
        """,
        (
            career_id, org["id"], season, week, eff_date,
            fin["sponsor_revenue"], fin["merch_revenue"], round(away_prize_cut, 2),
            fin["salary_expense"], fin["upkeep_expense"], fin["tax_expense"],
            net,
            f"Fechamento Semanal ({eff_date or f'T{season}S{week}'}) • Sponsors + Merch • Trib {fin['tax_rate_pct']}%",
            now,
        ),
    )

    return {"org_net": net, "away_prize_cut": round(away_prize_cut, 2), **fin}


def rename_org_member(
    conn: sqlite3.Connection,
    career_id: int,
    target_player_id: int,
    new_name: str,
) -> dict:
    """
    Allows the ORG owner to rename any member of their own ORG (e.g., stripping an old guild TAG like 'OLD | Nick').
    Automatically syncs active 2v2 Duos and 3v3 Trios team_name!
    """
    org = get_user_org_row(conn, career_id)
    if not org:
        raise ValueError("Você precisa ser dono de uma ORG para renomear jogadores do elenco.")
    clean = " ".join((new_name or "").strip().split())
    if len(clean) < 2 or len(clean) > 32:
        raise ValueError("O novo nick precisa ter entre 2 e 32 caracteres.")

    player = conn.execute(
        "SELECT id, name, is_user, organization_id FROM players WHERE id = ? AND career_id = ?",
        (target_player_id, career_id),
    ).fetchone()
    if not player:
        raise ValueError("Jogador não encontrado.")
    if player["organization_id"] != org["id"]:
        raise ValueError("Você só pode alterar o nick de jogadores que fazem parte da sua ORG.")

    old_name = player["name"]
    conn.execute("UPDATE players SET name = ? WHERE id = ?", (clean, target_player_id))
    if player["is_user"]:
        conn.execute("UPDATE careers SET player_name = ? WHERE id = ?", (clean, career_id))

    # Sync team_name on all duos containing this player
    duos = conn.execute(
        """
        SELECT d.id, p1.name AS n1, p2.name AS n2
        FROM duos d
        JOIN players p1 ON p1.id = d.player1_id
        JOIN players p2 ON p2.id = d.player2_id
        WHERE d.career_id = ? AND (d.player1_id = ? OR d.player2_id = ?)
        """,
        (career_id, target_player_id, target_player_id),
    ).fetchall()
    for d in duos:
        conn.execute("UPDATE duos SET team_name = ? WHERE id = ?", (f"{d['n1']} & {d['n2']}", d["id"]))

    # Sync team_name on all trios containing this player
    trios = conn.execute(
        """
        SELECT t.id, p1.name AS n1, p2.name AS n2, p3.name AS n3
        FROM trios t
        JOIN players p1 ON p1.id = t.player1_id
        JOIN players p2 ON p2.id = t.player2_id
        JOIN players p3 ON p3.id = t.player3_id
        WHERE t.career_id = ? AND (t.player1_id = ? OR t.player2_id = ? OR t.player3_id = ?)
        """,
        (career_id, target_player_id, target_player_id, target_player_id),
    ).fetchall()
    for t in trios:
        conn.execute("UPDATE trios SET team_name = ? WHERE id = ?", (f"{t['n1']} / {t['n2']} / {t['n3']}", t["id"]))

    return {
        "player_id": target_player_id,
        "old_name": old_name,
        "new_name": clean,
        "tagged_name": format_tagged_name(clean, org["name"], org["tag"]),
    }


def run_living_org_economy(
    conn: sqlite3.Connection,
    career_id: int,
    season: int,
    week: int,
    iso_date: str,
    active_region: str = "BRZ",
    rng: Optional[random.Random] = None,
    now: Optional[str] = None,
    force_event: Optional[str] = None,  # "super_org" | "crisis" | None
) -> Optional[dict]:
    """
    Living NPC Organization Economy (fires ~every 8-10 weeks):
      - `super_org`: An NPC ORG receives massive investor funding -> becomes a Tier-1 Super-ORG,
        signs 1-2 Free Agent stars, and may send an aggressive cash Buyout offer trying to poach
        a star from the user's own ORG!
      - `crisis`: A struggling NPC ORG enters financial crisis / shuts down its Brawlhalla division,
        releasing its entire roster straight into Free Agency!
    """
    rng = rng or random.Random()
    ts = now or datetime.now().isoformat(timespec="seconds")
    c_row = conn.execute("SELECT last_org_economy_date FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not force_event and c_row and c_row["last_org_economy_date"]:
        try:
            d_last = parse_iso_date(c_row["last_org_economy_date"])
            d_now = parse_iso_date(iso_date)
            if (d_now - d_last).days < 56:
                return None
        except Exception:
            pass
    if not force_event and rng.random() > 0.35:
        return None

    event_kind = force_event or rng.choice(["super_org", "crisis"])
    yr = int(str(iso_date)[:4]) if str(iso_date)[:4].isdigit() else (2025 + max(1, int(season or 1)))

    if event_kind == "super_org":
        cand_org = conn.execute(
            """
            SELECT * FROM organizations
            WHERE career_id = ? AND is_user_owned = 0 AND is_originals = 0
              AND COALESCE(is_defunct, 0) = 0 AND COALESCE(is_super_org, 0) = 0
            ORDER BY CASE WHEN tier >= 2 THEN 0 ELSE 1 END, RANDOM()
            LIMIT 1
            """,
            (career_id,),
        ).fetchone()
        if not cand_org:
            return None

        conn.execute(
            """
            UPDATE organizations
            SET tier = 1, prestige = MAX(prestige, 93), weekly_salary_base = MAX(weekly_salary_base, 2400.0),
                training_bonus_pct = MAX(training_bonus_pct, 28), is_super_org = 1
            WHERE id = ?
            """,
            (cand_org["id"],),
        )
        # Sign 1-2 top Free Agents to create a galactic superteam!
        fas = conn.execute(
            """
            SELECT id, name, overall FROM players
            WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND COALESCE(is_retired, 0) = 0 AND organization_id IS NULL
              AND overall >= 83
            ORDER BY overall DESC, RANDOM()
            LIMIT 2
            """,
            (career_id,),
        ).fetchall()
        signed_names = []
        for fa in fas:
            conn.execute("UPDATE players SET organization_id = ? WHERE id = ?", (cand_org["id"], fa["id"]))
            signed_names.append(f"{fa['name']} ({fa['overall']} OVR)")

        conn.execute("UPDATE careers SET last_org_economy_date = ? WHERE id = ?", (iso_date, career_id))
        signed_txt = (", ".join(signed_names)) if signed_names else "reforços internacionais"
        conn.execute(
            """
            INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'ORG', ?)
            """,
            (
                career_id, season, week, iso_date,
                f"🚀 NOVA SUPER-ORG! {cand_org['name']} recebe aporte milionário e monta supertime!",
                f"Promovida ao Tier 1 com investidores globais, a {cand_org['name']} já anunciou {signed_txt} e promete agitar o mercado!",
                ts,
            ),
        )
        try:
            from app.engine.longevity import record_hall_of_fame_milestone
            record_hall_of_fame_milestone(
                conn, career_id, year=yr, event_date=iso_date, category="roster_shuffle",
                title=f"Super-ORG: {cand_org['name']} recebe aporte milionário!",
                subtitle=f"Subiu ao Tier 1 e contratou {signed_txt}, elevando o nível do mercado de transferências.",
                region=cand_org["region"], dedup_key=f"superorg_{cand_org['id']}_{yr}", now=ts,
            )
        except Exception:
            pass

        # Attempt to poach a star from the user's own ORG via a high-value cash Buyout offer!
        poach_sent = False
        user_org = get_user_org_row(conn, career_id)
        if user_org:
            has_pending_poach = conn.execute(
                "SELECT 1 FROM inbox_messages WHERE career_id = ? AND category = 'super_org_buyout' AND status IN ('unread', 'read') LIMIT 1",
                (career_id,),
            ).fetchone()
            if not has_pending_poach:
                target_star = conn.execute(
                    """
                    SELECT id, name, overall, potential, region FROM players
                    WHERE career_id = ? AND organization_id = ? AND is_user = 0
                      AND COALESCE(brawlhalla_id, 0) != 999000777
                      AND overall >= 84
                    ORDER BY overall DESC, RANDOM()
                    LIMIT 1
                    """,
                    (career_id, user_org["id"]),
                ).fetchone()
                if target_star:
                    buyout_usd = round(18000.0 + max(0, int(target_star["overall"]) - 82) * 5500.0, 0)
                    payload = {
                        "player_id": int(target_star["id"]),
                        "player_name": target_star["name"],
                        "overall": int(target_star["overall"]),
                        "buyer_org_id": int(cand_org["id"]),
                        "buyer_org_name": cand_org["name"],
                        "buyout_usd": buyout_usd,
                    }
                    conn.execute(
                        """
                        INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
                        VALUES (?, ?, ?, ?, 'super_org_buyout', ?, ?, ?, 'unread', ?)
                        """,
                        (
                            career_id, season, week, iso_date,
                            f"💰 Super-ORG {cand_org['name']} quer comprar {target_star['name']} ({target_star['overall']} OVR)!",
                            (
                                f"A recém-turbinada Super-ORG {cand_org['name']} enviou uma proposta oficial de compra definitiva "
                                f"de USD {buyout_usd:,.0f} à vista para tirar {target_star['name']} da {user_org['name']}! "
                                f"Você pode Aceitar e embolsar a multa milionária OU Recusar para segurar seu craque (+3 Prestígio)."
                            ),
                            json.dumps(payload, ensure_ascii=False), ts,
                        ),
                    )
                    poach_sent = True

        return {
            "event": "super_org",
            "org_name": cand_org["name"],
            "signed": signed_names,
            "poach_offer_sent": poach_sent,
        }

    # `crisis`: Financial Crisis / Division Shutdown of an NPC ORG!
    crisis_org = conn.execute(
        """
        SELECT o.*, COUNT(p.id) AS roster_cnt
        FROM organizations o
        JOIN players p ON p.organization_id = o.id AND p.is_user = 0 AND p.is_retired_legend = 0
        WHERE o.career_id = ? AND o.is_user_owned = 0 AND o.is_originals = 0 AND COALESCE(o.is_defunct, 0) = 0
        GROUP BY o.id
        HAVING roster_cnt >= 2
        ORDER BY o.tier DESC, RANDOM()
        LIMIT 1
        """,
        (career_id,),
    ).fetchone()
    if not crisis_org:
        return None

    released = conn.execute(
        "SELECT id, name, overall, region FROM players WHERE career_id = ? AND organization_id = ? AND is_user = 0",
        (career_id, crisis_org["id"]),
    ).fetchall()
    conn.execute(
        "UPDATE players SET organization_id = NULL WHERE career_id = ? AND organization_id = ? AND is_user = 0",
        (career_id, crisis_org["id"]),
    )
    conn.execute(
        "UPDATE contracts SET status = 'terminated' WHERE career_id = ? AND organization_id = ? AND status = 'active'",
        (career_id, crisis_org["id"]),
    )
    conn.execute(
        "UPDATE organizations SET is_defunct = 1, tier = 3, prestige = 25, is_super_org = 0 WHERE id = ?",
        (crisis_org["id"],),
    )
    conn.execute("UPDATE careers SET last_org_economy_date = ? WHERE id = ?", (iso_date, career_id))

    rel_names = [f"{r['name']} ({r['overall']} OVR)" for r in sorted(released, key=lambda x: x["overall"], reverse=True)]
    rel_txt = ", ".join(rel_names[:5])
    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'CRISE', ?)
        """,
        (
            career_id, season, week, iso_date,
            f"📉 CRISE NO CENÁRIO: {crisis_org['name']} encerra divisão de Brawlhalla e libera todo o elenco!",
            f"{len(released)} pro players viraram Free Agents imediatos sem multa: {rel_txt}.",
            ts,
        ),
    )
    conn.execute(
        """
        INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
        VALUES (?, ?, ?, ?, 'news', ?, ?, '{}', 'unread', ?)
        """,
        (
            career_id, season, week, iso_date,
            f"📉 Crise na {crisis_org['name']} — {len(released)} Pros livres no mercado!",
            f"A {crisis_org['name']} fechou as portas no Brawlhalla por crise financeira e liberou todo o seu elenco como Free Agents (sem multa de transferência): {rel_txt}. Aproveite a aba ORG!",
            ts,
        ),
    )
    return {
        "event": "crisis",
        "org_name": crisis_org["name"],
        "released_count": len(released),
        "released": rel_names,
    }
