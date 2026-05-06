from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import crud
from app.db import get_session
from app.schemas import TierRead

router = APIRouter()


@router.get("/", response_model=list[TierRead])
def list_tiers(session: Session = Depends(get_session)):
    tiers = sorted(crud.list_tiers(session), key=lambda t: t.id)
    return [TierRead.model_validate(t) for t in tiers]
