from dataclasses import asdict
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from moneythread.adapters.database import Database
from moneythread.domain import User
from moneythread.config import Settings
from moneythread.routes.deps import (
    get_cipher,
    get_current_user,
    get_database,
    get_plaid,
    get_settings,
    refuse_when_bank_links_locked,
)
from moneythread.routes.serialize import bank_link_json
from moneythread.services import linking
from moneythread.services.ports import Cipher, Plaid

router = APIRouter(prefix="/api")


class LinkBankRequest(BaseModel):
    public_token: str = Field(min_length=1)
    institution_id: str | None = None
    institution_name: str = Field(min_length=1, max_length=200)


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
