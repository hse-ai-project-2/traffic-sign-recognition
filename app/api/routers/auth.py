# вход по логину и паролю

from typing import Annotated, cast

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.api.schemas import ErrorResponse, TokenResponse
from app.core.config import Settings, get_settings
from app.core.security import Role, create_access_token
from app.db.session import get_db
from app.service.users import authenticate_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/token",
    summary="Получить токен по логину и паролю",
    responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse}},
)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenResponse:
    user = authenticate_user(db, form.username, form.password)
    if user is None:
        # не сообщаем где именно проблема, в логине или пароле
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token(user.username, cast(Role, user.role), settings)
    return TokenResponse(access_token=token)
