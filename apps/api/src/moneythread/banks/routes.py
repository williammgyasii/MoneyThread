from dataclasses import asdict
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from moneythread.banks import linking
from moneythread.banks.models import BankLink
from moneythread.banks.ports import Cipher, Plaid
from moneythread.config import Settings
from moneythread.deps import get_cipher, get_current_user, get_database, get_plaid, get_settings
from moneythread.platform.database import Database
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
    }


@router.get("/me")
async def me(user: User = Depends(get_current_user), settings: Settings = Depends(get_settings)) -> dict:
    return {"email": user.email, "bank_links_locked": settings.bank_links_locked}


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
    return asdict(await linking.sync_all(plaid, cipher, database, user))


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
