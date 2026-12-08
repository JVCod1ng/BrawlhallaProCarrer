"""Engine for Official Brawlhalla Crossovers, Battle Pass Final Skins, and Mythic/Epic Shop Skins (unlocked at Legend Lv. 50)."""

from __future__ import annotations

from datetime import datetime
import sqlite3
from typing import Optional

from app.data.legends import normalize_legend
from app.data.skins import (
    SKIN_UNLOCK_LEGEND_LEVEL,
    SKINS_BY_ID,
    SKINS_CATALOG,
    get_skin_info,
    resolve_player_portrait,
)


def get_player_legend_levels(conn: sqlite3.Connection, player_id: int) -> dict[str, int]:
    """Returns a map of {legend_name: level} for the given player (using player_legend_xp as truth for User)."""
    levels: dict[str, int] = {}
    xp_rows = conn.execute(
        "SELECT legend_name, level FROM player_legend_xp WHERE player_id = ?",
        (player_id,),
    ).fetchall()
    for r in xp_rows:
        ln = normalize_legend(r["legend_name"])
        levels[ln] = max(levels.get(ln, 1), int(r["level"] or 1))

    p_row = conn.execute(
        "SELECT is_user, main_legend, main_legend_level, secondary_legend, secondary_legend_level FROM players WHERE id = ?",
        (player_id,),
    ).fetchone()
    if p_row:
        # For User with existing per-legend XP rows, never let stale players.main_legend_level override fresh picks!
        if int(p_row["is_user"] or 0) == 0 or not xp_rows:
            ml = normalize_legend(p_row["main_legend"])
            levels[ml] = max(levels.get(ml, 1), int(p_row["main_legend_level"] or 1))
            if p_row["secondary_legend"]:
                sl = normalize_legend(p_row["secondary_legend"])
                levels[sl] = max(levels.get(sl, 1), int(p_row["secondary_legend_level"] or 1))
    return levels


def sync_equipped_skin_for_main_legend(conn: sqlite3.Connection, career_id: int, player_id: int) -> Optional[str]:
    """Syncs `players.equipped_skin_id` to match whichever skin is equipped for the player's current `main_legend`."""
    p = conn.execute("SELECT main_legend FROM players WHERE id = ?", (player_id,)).fetchone()
    if not p:
        return None
    main_leg = normalize_legend(p["main_legend"])
    eq = conn.execute(
        """
        SELECT skin_id FROM player_skins
        WHERE career_id = ? AND player_id = ? AND LOWER(legend_name) = LOWER(?) AND is_equipped = 1
        LIMIT 1
        """,
        (career_id, player_id, main_leg),
    ).fetchone()
    skin_id = eq["skin_id"] if eq else None
    conn.execute("UPDATE players SET equipped_skin_id = ? WHERE id = ?", (skin_id, player_id))
    return skin_id


def list_skins_store(
    conn: sqlite3.Connection,
    career_id: int,
    category: Optional[str] = None,
    legend: Optional[str] = None,
    only_unlocked: bool = False,
) -> dict:
    """Lists all official Crossovers, Battle Pass Final Skins, and Mythic/Epic Skins with Lv. 50 unlock & ownership status."""
    career = conn.execute("SELECT id, user_player_id, cash FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    uid = int(career["user_player_id"])
    user = conn.execute(
        "SELECT main_legend, main_legend_level, equipped_skin_id FROM players WHERE id = ?",
        (uid,),
    ).fetchone()
    if not user:
        raise ValueError("Jogador não encontrado")

    cash = round(float(career["cash"] or 0.0), 2)
    main_leg = normalize_legend(user["main_legend"])
    levels = get_player_legend_levels(conn, uid)

    owned_rows = conn.execute(
        "SELECT skin_id, is_equipped FROM player_skins WHERE career_id = ? AND player_id = ?",
        (career_id, uid),
    ).fetchall()
    owned_map = {r["skin_id"]: bool(r["is_equipped"]) for r in owned_rows}

    cat_filter = (category or "").strip().lower()
    leg_filter = normalize_legend(legend).lower() if (legend and legend.strip()) else ""

    items = []
    counts_by_cat = {"all": 0, "metadev": 0, "crossover": 0, "battle_pass": 0, "mythic": 0}
    unlocked_total = 0

    for skin in SKINS_CATALOG:
        cur_lvl = int(levels.get(skin.legend_name, 1))
        is_owned = skin.skin_id in owned_map
        is_equipped = owned_map.get(skin.skin_id, False)
        is_unlocked = (cur_lvl >= skin.required_legend_level) or is_owned

        counts_by_cat["all"] += 1
        if skin.category in counts_by_cat:
            counts_by_cat[skin.category] += 1
        if is_unlocked:
            unlocked_total += 1

        if cat_filter and cat_filter != "all" and skin.category != cat_filter:
            continue
        if leg_filter and skin.legend_name.lower() != leg_filter:
            continue
        if only_unlocked and not is_unlocked:
            continue

        items.append({
            "skin_id": skin.skin_id,
            "name": skin.name,
            "legend_name": skin.legend_name,
            "category": skin.category,
            "origin": skin.origin,
            "price": skin.price,
            "portrait_url": skin.portrait_url,
            "required_legend_level": skin.required_legend_level,
            "current_legend_level": cur_lvl,
            "is_unlocked": is_unlocked,
            "is_owned": is_owned,
            "is_equipped": is_equipped,
            "is_main_legend": skin.legend_name.lower() == main_leg.lower(),
            "can_afford": cash >= skin.price,
        })

    # Prioritize: equipped > owned > unlocked (and main legend first) > highest legend level > alphabetical
    cat_order = {"metadev": 0, "mythic": 1, "crossover": 2, "battle_pass": 3}
    items.sort(
        key=lambda x: (
            0 if x["is_equipped"] else (1 if x["is_owned"] else (2 if x["is_unlocked"] else 3)),
            0 if x["is_main_legend"] else 1,
            -x["current_legend_level"],
            cat_order.get(x["category"], 9),
            x["legend_name"],
            x["name"],
        )
    )

    available_legends = sorted({s.legend_name for s in SKINS_CATALOG})
    unlocked_legends = sorted({ln for ln, lv in levels.items() if lv >= SKIN_UNLOCK_LEGEND_LEVEL})

    return {
        "cash": cash,
        "user_main_legend": main_leg,
        "user_main_legend_level": int(levels.get(main_leg, 1)),
        "user_equipped_skin_id": user["equipped_skin_id"],
        "user_portrait": resolve_player_portrait(main_leg, user["equipped_skin_id"]),
        "unlock_level": SKIN_UNLOCK_LEGEND_LEVEL,
        "total_skins": counts_by_cat["all"],
        "counts_by_category": counts_by_cat,
        "unlocked_skins_count": unlocked_total,
        "owned_count": len(owned_map),
        "unlocked_legends": unlocked_legends,
        "available_legends": available_legends,
        "skins": items,
    }


def buy_skin(conn: sqlite3.Connection, career_id: int, skin_id: str) -> dict:
    """Purchases a Crossover, Battle Pass Final Skin, or Mythic Shop Skin once the Legend reaches Lv. 50."""
    skin = get_skin_info(skin_id)
    if not skin:
        raise ValueError("Skin ou Crossover não encontrado no catálogo.")

    career = conn.execute("SELECT id, user_player_id, cash FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    uid = int(career["user_player_id"])
    user = conn.execute("SELECT main_legend FROM players WHERE id = ?", (uid,)).fetchone()
    if not user:
        raise ValueError("Jogador não encontrado")

    already = conn.execute(
        "SELECT id FROM player_skins WHERE career_id = ? AND player_id = ? AND skin_id = ?",
        (career_id, uid, skin.skin_id),
    ).fetchone()
    if already:
        raise ValueError(f"Você já possui {skin.name}!")

    levels = get_player_legend_levels(conn, uid)
    cur_lvl = int(levels.get(skin.legend_name, 1))
    if cur_lvl < skin.required_legend_level:
        raise ValueError(
            f"Alcance o Nível {skin.required_legend_level} com {skin.legend_name} para desbloquear {skin.name}! "
            f"(Nível atual: {cur_lvl}/{skin.required_legend_level})"
        )

    cash = float(career["cash"] or 0.0)
    if cash < skin.price:
        raise ValueError(
            f"Saldo insuficiente para comprar {skin.name} (custa USD {skin.price:,}, você tem USD {int(cash):,}).".replace(",", ".")
        )

    now = datetime.now().isoformat(timespec="seconds")
    conn.execute("UPDATE careers SET cash = ROUND(cash - ?, 2), updated_at = ? WHERE id = ?", (skin.price, now, career_id))

    # Unequip any previous skin on this legend and equip the newly purchased skin!
    conn.execute(
        "UPDATE player_skins SET is_equipped = 0 WHERE career_id = ? AND player_id = ? AND LOWER(legend_name) = LOWER(?)",
        (career_id, uid, skin.legend_name),
    )
    conn.execute(
        """
        INSERT INTO player_skins (career_id, player_id, skin_id, legend_name, is_equipped, purchased_at)
        VALUES (?, ?, ?, ?, 1, ?)
        """,
        (career_id, uid, skin.skin_id, skin.legend_name, now),
    )

    main_leg = normalize_legend(user["main_legend"])
    equipped_now = False
    if main_leg.lower() == skin.legend_name.lower():
        conn.execute("UPDATE players SET equipped_skin_id = ? WHERE id = ?", (skin.skin_id, uid))
        equipped_now = True

    cat_label = {
        "metadev": "Skin Metadev Exclusiva",
        "crossover": "Crossover",
        "battle_pass": "Skin Lendária de Passe",
        "mythic": "Skin Mítica",
    }.get(skin.category, "Skin")
    return {
        "ok": True,
        "skin_id": skin.skin_id,
        "name": skin.name,
        "legend_name": skin.legend_name,
        "category": skin.category,
        "equipped_on_main": equipped_now,
        "new_cash": round(cash - skin.price, 2),
        "message": (
            f"{cat_label} {skin.name} ({skin.legend_name}) adquirido e equipado com sucesso!"
            if equipped_now
            else f"{cat_label} {skin.name} ({skin.legend_name}) adquirido! Equipado automaticamente sempre que jogar de {skin.legend_name}."
        ),
    }


def equip_skin(conn: sqlite3.Connection, career_id: int, legend_name: str, skin_id: Optional[str]) -> dict:
    """Equips an owned skin for `legend_name` or passes `skin_id=None` to restore the Classic Legend look."""
    career = conn.execute("SELECT id, user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    uid = int(career["user_player_id"])
    user = conn.execute("SELECT main_legend FROM players WHERE id = ?", (uid,)).fetchone()
    if not user:
        raise ValueError("Jogador não encontrado")

    canonical_leg = normalize_legend(legend_name)
    main_leg = normalize_legend(user["main_legend"])

    if not skin_id:
        conn.execute(
            "UPDATE player_skins SET is_equipped = 0 WHERE career_id = ? AND player_id = ? AND LOWER(legend_name) = LOWER(?)",
            (career_id, uid, canonical_leg),
        )
        if main_leg.lower() == canonical_leg.lower():
            conn.execute("UPDATE players SET equipped_skin_id = NULL WHERE id = ?", (uid,))
        return {
            "ok": True,
            "legend_name": canonical_leg,
            "skin_id": None,
            "message": f"Visual clássico de {canonical_leg} restaurado!",
        }

    skin = get_skin_info(skin_id)
    if not skin:
        raise ValueError("Skin não encontrada.")
    if skin.legend_name.lower() != canonical_leg.lower():
        raise ValueError(f"{skin.name} pertence a {skin.legend_name}, não a {canonical_leg}.")

    owned = conn.execute(
        "SELECT id FROM player_skins WHERE career_id = ? AND player_id = ? AND skin_id = ?",
        (career_id, uid, skin.skin_id),
    ).fetchone()
    if not owned:
        raise ValueError(f"Você ainda não possui {skin.name}. Compre na Loja após atingir Nível 50 com {skin.legend_name}!")

    conn.execute(
        "UPDATE player_skins SET is_equipped = 0 WHERE career_id = ? AND player_id = ? AND LOWER(legend_name) = LOWER(?)",
        (career_id, uid, skin.legend_name),
    )
    conn.execute(
        "UPDATE player_skins SET is_equipped = 1 WHERE id = ?",
        (owned["id"],),
    )
    if main_leg.lower() == skin.legend_name.lower():
        conn.execute("UPDATE players SET equipped_skin_id = ? WHERE id = ?", (skin.skin_id, uid))

    return {
        "ok": True,
        "legend_name": skin.legend_name,
        "skin_id": skin.skin_id,
        "name": skin.name,
        "portrait_url": skin.portrait_url,
        "message": f"{skin.name} equipado para {skin.legend_name}!",
    }
