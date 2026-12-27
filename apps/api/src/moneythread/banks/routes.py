from dataclasses import asdict
import datetime as dt
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from moneythread.banks import linking, webhooks
from moneythread.banks.models import BankLink
from moneythread.banks.plaid_client import PlaidError
from moneythread.banks.ports import Cipher, Plaid
from moneythread.banks.webhook_verification import WebhookRejected
from moneythread.config import Settings
from moneythread.deps import get_cipher, get_current_user, get_database, get_plaid, get_settings
from moneythread.meaning.routes import keep_up
from moneythread.platform.database import Database
from moneythread.platform.logs import log
from moneythread.platform.models import User

router = APIRouter(prefix="/api")


def refuse_when_bank_links_locked(settings: Settings = Depends(get_settings)) -> None:
    """Runs before Plaid or the database is reached, so a copy of prod can never remove or add a real bank."""
    if settings.bank_links_locked:
        raise HTTPException(409, "Banks are linked and unlinked on app.moneythread.org; this is a copy of its data.")


class LinkBankRequest(BaseModel):
    public_token: str = Field(min_length=1)
    institution_id: str | None = None
    institution_name: str = Field(min_length=1, max_length=200)


def bank_link_json(bank_link: BankLink) -> dict:
    return {
        "id": str(bank_link.id),
        "institution_name": bank_link.institution_name,
        "last_synced_at": bank_link.last_synced_at.isoformat() if bank_link.last_synced_at else None,
        "plaid_checked_at": bank_link.plaid_checked_at.isoformat() if bank_link.plaid_checked_at else None,
        "logo_url": f"/api/bank-links/{bank_link.id}/logo" if bank_link.has_logo else None,
        "primary_color": bank_link.primary_color,
        "needs_login": bank_link.login_needed_at is not None,
    }


@router.get("/me")
async def me(user: User = Depends(get_current_user), settings: Settings = Depends(get_settings)) -> dict:
    return {"email": user.email, "bank_links_locked": settings.bank_links_locked, "coin": settings.ai_coin_enabled}


@router.post("/link-token", dependencies=[Depends(refuse_when_bank_links_locked)])
async def link_token(user: User = Depends(get_current_user), plaid: Plaid = Depends(get_plaid)) -> dict:
    return {"link_token": await linking.create_link_token(plaid, user)}


@router.post("/bank-links", status_code=201, dependencies=[Depends(refuse_when_bank_links_locked)])
async def link_bank(
    body: LinkBankRequest,
    user: User = Depends(get_current_user),
    plaid: Plaid = Depends(get_plaid),
    cipher: Cipher = Depends(get_cipher),
    database: Database = Depends(get_database),
) -> dict:
    linked = await linking.link_bank(
        plaid,
        cipher,
        database,
        user,
        public_token=body.public_token,
        institution_id=body.institution_id,
        institution_name=body.institution_name,
    )
    return {"bank_link": bank_link_json(linked.bank_link), "sync": asdict(linked.sync)}


@router.post("/bank-links/sync")
async def sync_bank_links(
    user: User = Depends(get_current_user),
    plaid: Plaid = Depends(get_plaid),
    cipher: Cipher = Depends(get_cipher),
    database: Database = Depends(get_database),
) -> dict:
    refreshed = await linking.sync_all(plaid, cipher, database, user)
    not_synced = [{**asdict(bank), "bank_link_id": str(bank.bank_link_id)} for bank in refreshed.not_synced]
    return {**asdict(refreshed.total), "not_synced": not_synced}


@router.post("/bank-links/{bank_link_id}/reconnect-token", dependencies=[Depends(refuse_when_bank_links_locked)])
async def reconnect_token(
    bank_link_id: UUID,
    user: User = Depends(get_current_user),
    plaid: Plaid = Depends(get_plaid),
    cipher: Cipher = Depends(get_cipher),
    database: Database = Depends(get_database),
) -> dict:
    token = await linking.create_reconnect_token(plaid, cipher, database, user, bank_link_id)
    if token is None:
        raise HTTPException(404, "No such bank link")
    return {"link_token": token}


@router.post("/plaid/webhook")
async def plaid_webhook(
    request: Request,
    background: BackgroundTasks,
    plaid: Plaid = Depends(get_plaid),
    cipher: Cipher = Depends(get_cipher),
    database: Database = Depends(get_database),
) -> Response:
    """Plaid's only way in without Cloudflare Access, so nothing happens until its signature checks out.

    Plaid waits 10 seconds for the answer; the sync runs after it (the Worker keeps it alive with waitUntil).
    Plaid retries 5xx answers and gives up on 401.
    """
    try:
        webhook = await webhooks.accept(
            plaid,
            body=await request.body(),
            verification=request.headers.get("plaid-verification"),
            now=dt.datetime.now(dt.UTC),
        )
    except WebhookRejected as error:
        log("plaid_webhook_rejected", level="warning", reason=str(error))
        raise HTTPException(401, "Not a webhook from Plaid") from error
    except PlaidError as error:
        log("plaid_webhook_key_unavailable", level="error", plaid_error=error.code)
        raise HTTPException(503, "Plaid's signing key is unavailable") from error
    background.add_task(webhooks.act, plaid, cipher, database, webhook)
    # The bank's owner isn't known until the sync has looked it up, so every reader's changed rows.
    background.add_task(keep_up, request.scope.get("env"), None)
    return Response(status_code=200)


@router.get("/bank-links/{bank_link_id}/logo")
async def bank_logo(
    bank_link_id: UUID,
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> Response:
    logo = await linking.load_bank_logo(database, user, bank_link_id)
    if logo is None:
        raise HTTPException(404, "No logo for this bank")
    # Private: the logo itself is public, but which banks a person uses isn't.
    return Response(logo, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})


@router.delete("/bank-links/{bank_link_id}", status_code=204, dependencies=[Depends(refuse_when_bank_links_locked)])
async def unlink_bank(
    bank_link_id: UUID,
    user: User = Depends(get_current_user),
    plaid: Plaid = Depends(get_plaid),
    cipher: Cipher = Depends(get_cipher),
    database: Database = Depends(get_database),
) -> Response:
    if not await linking.unlink_bank(plaid, cipher, database, user, bank_link_id):
        raise HTTPException(404, "No such bank link")
    return Response(status_code=204)
