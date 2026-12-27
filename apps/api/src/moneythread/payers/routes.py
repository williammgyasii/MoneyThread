from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from moneythread.deps import get_current_user, get_database
from moneythread.payers.models import PayerAnswer, Suggestion
from moneythread.payers.suggesting import answer, forget, load_answers, load_suggestions
from moneythread.platform.database import Database
from moneythread.platform.models import User

router = APIRouter(prefix="/api")


@router.get("/payers")
async def get_payers(user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    """The payers to ask him about ("are these the same payer?"), and what he said about the others."""
    suggestions = await load_suggestions(database, user)
    answers = await load_answers(database, user)
    return {"suggestions": [suggestion_json(s) for s in suggestions], "answers": [answer_json(a) for a in answers]}


class PayerSame(BaseModel):
    same: bool


# `:path`, since a bank's text can hold a "/".
@router.put("/payers/{payer_key:path}", status_code=204)
async def put_payer(
    payer_key: str, body: PayerSame, user: User = Depends(get_current_user), database: Database = Depends(get_database)
) -> Response:
    """His answer: yes shows every row and stream of the payer by its name; no keeps their names. Never asked again."""
    if not await answer(database, user, payer_key, body.same):
        raise HTTPException(status_code=404, detail="No such payer.")
    return Response(status_code=204)


@router.delete("/payers/{payer_key:path}", status_code=204)
async def delete_payer(payer_key: str, user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> Response:
    """Undo: the names show as before and he is asked again."""
    if not await forget(database, user, payer_key):
        raise HTTPException(status_code=404, detail="No answer for that payer.")
    return Response(status_code=204)


def suggestion_json(suggestion: Suggestion) -> dict:
    return {"payer_key": suggestion.payer_key, "names": list(suggestion.names)}


def answer_json(payer_answer: PayerAnswer) -> dict:
    return {"payer_key": payer_answer.payer_key, "names": list(payer_answer.names), "same": payer_answer.same}
