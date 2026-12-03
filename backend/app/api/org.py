"""Own Esports ORG Management & International Bootcamp Travel API."""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.db.database import get_conn
from app.engine.org_manager import (
    book_org_players_bootcamp,
    book_user_bootcamp,
    cancel_org_duo_trial,
    cancel_user_bootcamp,
    create_user_org,
    get_user_org_dashboard,
    release_org_player,
    rename_org_member,
    renew_org_player_contract,
    request_org_duo_trial,
    request_org_player_main_change,
    set_org_player_goal,
    sign_player_to_user_org,
    toggle_org_player_camp_enrollment,
    update_org_color,
    upgrade_org_structure,
)

router = APIRouter(prefix="/api/careers/{career_id}", tags=["org"])


class CreateOrgRequest(BaseModel):
    name: str = Field(..., min_length=3, max_length=28)
    tag: str = Field(..., min_length=2, max_length=5)
    color_hex: str = Field(default="#ffd700")
    region: Optional[str] = None


class UpdateOrgColorRequest(BaseModel):
    color_hex: str = Field(..., min_length=7, max_length=7)


class UpgradeStructureRequest(BaseModel):
    pillar: str  # facility | coaching | marketing | scouting


class SignPlayerRequest(BaseModel):
    target_player_id: int
    prize_cut_pct: int = Field(default=15, ge=10, le=25)
    weeks_total: int = Field(default=16, ge=8, le=24)


class ReleasePlayerRequest(BaseModel):
    target_player_id: int


class BootcampRequest(BaseModel):
    target_region: str
    weeks: int = Field(default=4, ge=2, le=8)
    player_id: Optional[int] = None


class RenewPlayerRequest(BaseModel):
    target_player_id: int
    weeks_total: int = Field(default=16, ge=8, le=24)
    prize_cut_pct: int = Field(default=15, ge=10, le=25)


class PlayerGoalRequest(BaseModel):
    target_player_id: int
    goal_type: str  # camp_top | monthly_elo
    target_value: int


class CampEnrollmentRequest(BaseModel):
    target_player_id: int
    enrolled: bool


class MainChangeRequest(BaseModel):
    target_player_id: int
    mode: str = Field(default="1v1")  # 1v1 | 2v2
    requested_legend: str


class DuoTrialRequest(BaseModel):
    player1_id: int
    player2_id: int
    goal_type: str = Field(default="camp_top")  # camp_top | elo
    goal_target: int = Field(default=8)


class RenameMemberRequest(BaseModel):
    target_player_id: int
    new_name: str = Field(..., min_length=2, max_length=32)


@router.get("/org")
def get_org_dashboard(
    career_id: int,
    recruit_region: Optional[str] = Query(default=None),
    recruit_search: Optional[str] = Query(default=None),
) -> dict:
    with get_conn() as conn:
        c = conn.execute("SELECT id FROM careers WHERE id = ?", (career_id,)).fetchone()
        if not c:
            raise HTTPException(status_code=404, detail="Carreira não encontrada")
        res = get_user_org_dashboard(conn, career_id, recruit_region=recruit_region, recruit_search=recruit_search)
        from app.engine.relationships import get_zattana_energy_bonus
        res["zattana_energy_buff"] = get_zattana_energy_bonus(conn, career_id)
        return res


@router.post("/org/create")
def create_org_endpoint(career_id: int, req: CreateOrgRequest) -> dict:
    with get_conn() as conn:
        try:
            res = create_user_org(conn, career_id, req.name, req.tag, req.color_hex, req.region)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.patch("/org/color")
def update_org_color_endpoint(career_id: int, req: UpdateOrgColorRequest) -> dict:
    with get_conn() as conn:
        try:
            res = update_org_color(conn, career_id, req.color_hex)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.post("/org/upgrade")
def upgrade_org_endpoint(career_id: int, req: UpgradeStructureRequest) -> dict:
    with get_conn() as conn:
        try:
            res = upgrade_org_structure(conn, career_id, req.pillar)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.post("/org/sign")
def sign_org_player_endpoint(career_id: int, req: SignPlayerRequest) -> dict:
    with get_conn() as conn:
        try:
            res = sign_player_to_user_org(conn, career_id, req.target_player_id, req.prize_cut_pct, req.weeks_total)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return res


@router.post("/org/release")
def release_org_player_endpoint(career_id: int, req: ReleasePlayerRequest) -> dict:
    with get_conn() as conn:
        try:
            res = release_org_player(conn, career_id, req.target_player_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.post("/org/bootcamp")
def org_bootcamp_endpoint(career_id: int, req: BootcampRequest) -> dict:
    with get_conn() as conn:
        try:
            res = book_org_players_bootcamp(conn, career_id, req.target_region, req.weeks, req.player_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.post("/bootcamp")
def user_bootcamp_endpoint(career_id: int, req: BootcampRequest) -> dict:
    with get_conn() as conn:
        try:
            res = book_user_bootcamp(conn, career_id, req.target_region, req.weeks)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.delete("/bootcamp")
def cancel_user_bootcamp_endpoint(career_id: int) -> dict:
    with get_conn() as conn:
        try:
            res = cancel_user_bootcamp(conn, career_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.post("/org/renew")
def renew_org_player_endpoint(career_id: int, req: RenewPlayerRequest) -> dict:
    with get_conn() as conn:
        try:
            res = renew_org_player_contract(conn, career_id, req.target_player_id, req.weeks_total, req.prize_cut_pct)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return res


@router.post("/org/goals")
def set_org_goal_endpoint(career_id: int, req: PlayerGoalRequest) -> dict:
    with get_conn() as conn:
        try:
            res = set_org_player_goal(conn, career_id, req.target_player_id, req.goal_type, req.target_value)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.post("/org/camp-enrollment")
def camp_enrollment_endpoint(career_id: int, req: CampEnrollmentRequest) -> dict:
    with get_conn() as conn:
        try:
            res = toggle_org_player_camp_enrollment(conn, career_id, req.target_player_id, req.enrolled)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.post("/org/request-main")
def request_main_change_endpoint(career_id: int, req: MainChangeRequest) -> dict:
    with get_conn() as conn:
        try:
            res = request_org_player_main_change(conn, career_id, req.target_player_id, req.mode, req.requested_legend)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return res


@router.post("/org/duo-trials")
def request_duo_trial_endpoint(career_id: int, req: DuoTrialRequest) -> dict:
    with get_conn() as conn:
        try:
            res = request_org_duo_trial(conn, career_id, req.player1_id, req.player2_id, req.goal_type, req.goal_target)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return res


@router.delete("/org/duo-trials/{trial_id}")
def cancel_duo_trial_endpoint(career_id: int, trial_id: int) -> dict:
    with get_conn() as conn:
        try:
            res = cancel_org_duo_trial(conn, career_id, trial_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.patch("/org/rename-member")
def rename_org_member_endpoint(career_id: int, req: RenameMemberRequest) -> dict:
    """Renames an ORG roster member (ideal to clean old clan tags after signing!)."""
    with get_conn() as conn:
        try:
            res = rename_org_member(conn, career_id, req.target_player_id, req.new_name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}
