"""Private beta: invitations, feedback, measured savings, accuracy and onboarding."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DbSession, SettingsDep
from app.core.errors import ErrorResponse
from app.modules.admin.router import Admin
from app.modules.auth.deps import CurrentUser
from app.modules.auth.service import personal_workspace
from app.modules.beta import feedback, invites, metrics, onboarding
from app.modules.beta.schemas import (
    AccuracyOut,
    AdminFeedbackListOut,
    AdminFeedbackOut,
    CreateInviteRequest,
    FeedbackKind,
    FeedbackOut,
    FeedbackRequest,
    FeedbackStatus,
    FeedbackUpdate,
    InviteCreatedOut,
    InviteListOut,
    InviteOut,
    OnboardingOut,
    OnboardingUpdate,
    SavingsOut,
    SignupModeOut,
)

router = APIRouter(tags=["beta"])

ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
}

Days = Annotated[int, Query(ge=1, le=365)]


@router.get("/auth/signup-mode", response_model=SignupModeOut)
async def signup_mode(settings: SettingsDep) -> SignupModeOut:
    """Whether anyone can sign up ("open") or only people with an invitation ("invite")."""
    return SignupModeOut(mode=settings.signup_mode)


# --- feedback (signed-in users) ---------------------------------------------------------


@router.post("/feedback", response_model=FeedbackOut, status_code=201, responses=ERRORS)
async def send_feedback(body: FeedbackRequest, user: CurrentUser, db: DbSession) -> FeedbackOut:
    """Report a bug, suggest something, or rate an optimization result.

    Texts are stored only if sent in `original_text` / `optimized_text`.
    """
    return await feedback.submit(db, user, body)


@router.get("/feedback", response_model=list[FeedbackOut], responses=ERRORS)
async def my_feedback(user: CurrentUser, db: DbSession) -> list[FeedbackOut]:
    """Feedback you have sent, newest first, with its status."""
    return await feedback.mine(db, user)


# --- onboarding -------------------------------------------------------------------------


@router.get("/onboarding", response_model=OnboardingOut, responses=ERRORS)
async def get_onboarding(user: CurrentUser, db: DbSession) -> OnboardingOut:
    """Getting-started steps, each marked done from what the account has actually done."""
    return await onboarding.status(db, user, await personal_workspace(db, user))


@router.put("/onboarding", response_model=OnboardingOut, responses=ERRORS)
async def update_onboarding(
    body: OnboardingUpdate, user: CurrentUser, db: DbSession
) -> OnboardingOut:
    """Hide or show the getting-started checklist."""
    return await onboarding.set_dismissed(
        db, user, await personal_workspace(db, user), body.dismissed
    )


# --- administration ---------------------------------------------------------------------


@router.get("/admin/invites", response_model=InviteListOut, responses=ERRORS)
async def list_invites(_: Admin, db: DbSession) -> InviteListOut:
    """Invitations, newest first (up to 500). Codes are never shown again."""
    return await invites.list_invites(db)


@router.post("/admin/invites", response_model=InviteCreatedOut, status_code=201, responses=ERRORS)
async def create_invite(
    body: CreateInviteRequest, admin: Admin, db: DbSession, settings: SettingsDep
) -> InviteCreatedOut:
    """Create an invitation. The code and sign-up link are returned once.

    Compresso does not send email: share the link yourself.
    """
    return await invites.create(db, admin, body, settings)


@router.delete("/admin/invites/{invite_id}", response_model=InviteOut, responses=ERRORS)
async def revoke_invite(invite_id: uuid.UUID, admin: Admin, db: DbSession) -> InviteOut:
    """Withdraw an invitation. Accounts already created with it are kept."""
    return await invites.revoke(db, admin, invite_id)


@router.get("/admin/feedback", response_model=AdminFeedbackListOut, responses=ERRORS)
async def list_feedback(
    _: Admin,
    db: DbSession,
    status: FeedbackStatus | None = None,
    kind: FeedbackKind | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AdminFeedbackListOut:
    """Feedback from users, newest first, including texts users chose to attach."""
    return await feedback.admin_list(db, status, kind, limit, offset)


@router.patch("/admin/feedback/{feedback_id}", response_model=AdminFeedbackOut, responses=ERRORS)
async def update_feedback(
    feedback_id: uuid.UUID, body: FeedbackUpdate, admin: Admin, db: DbSession
) -> AdminFeedbackOut:
    """Mark feedback as new, reviewed or closed. Audited."""
    return await feedback.admin_update(db, admin, feedback_id, body)


@router.get("/admin/metrics/savings", response_model=SavingsOut, responses=ERRORS)
async def savings(_: Admin, db: DbSession, days: Days = 30) -> SavingsOut:
    """Token savings measured on real optimization requests (counts only, never text)."""
    return await metrics.savings(db, days)


@router.get("/admin/metrics/accuracy", response_model=AccuracyOut, responses=ERRORS)
async def accuracy(_: Admin, db: DbSession, days: Days = 30) -> AccuracyOut:
    """Users' meaning ratings, the rules they flagged, and the labelled-set evaluation."""
    return await metrics.accuracy(db, days)
