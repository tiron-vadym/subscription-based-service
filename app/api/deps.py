import secrets

from fastapi import Depends, Header, Request, Response
from sqlalchemy.orm import Session

from app import crud
from app.core.config import settings
from app.db import get_session


def _generate_demo_user_id() -> int:
    return secrets.randbelow(900000) + 100000


def get_demo_user_id(
    request: Request,
    response: Response,
    x_user_id: int | None = Header(default=None),
    session: Session = Depends(get_session),
) -> int:
    if x_user_id is not None:
        crud.ensure_user(session, user_id=x_user_id)
        return x_user_id

    cookie_name = settings.DEMO_SESSION_COOKIE
    raw_cookie = request.cookies.get(cookie_name)

    if raw_cookie and raw_cookie.isdigit():
        user_id = int(raw_cookie)
        crud.ensure_user(session, user_id=user_id)
        return user_id

    user_id = _generate_demo_user_id()
    crud.ensure_user(session, user_id=user_id)
    response.set_cookie(key=cookie_name, value=str(user_id), httponly=False, samesite="lax")
    return user_id
