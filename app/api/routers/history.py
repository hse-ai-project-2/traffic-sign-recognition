# история вызовов, статистика и очистка логов

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.api.schemas import (
    DeleteHistoryResponse,
    ErrorResponse,
    HistoryItem,
    HistoryResponse,
    StatsResponse,
)
from app.db.models import User
from app.db.session import get_db
from app.service.history import clear_logs, list_logs
from app.service.stats import get_stats

router = APIRouter(tags=["history"])

_unauthorized: dict[int | str, dict[str, Any]] = {
    status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
}


@router.get("/history", summary="История вызовов /forward", responses=_unauthorized)
def read_history(
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> HistoryResponse:
    total, logs = list_logs(db, limit, offset)
    return HistoryResponse(
        total=total,
        items=[HistoryItem.model_validate(log) for log in logs],
    )


@router.get("/stats", summary="Статистика вызовов", responses=_unauthorized)
def read_stats(
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> StatsResponse:
    return get_stats(db)


@router.delete(
    "/history",
    summary="Очистить историю (только admin)",
    responses={
        **_unauthorized,
        status.HTTP_403_FORBIDDEN: {"model": ErrorResponse},
    },
)
def delete_history(
    _admin: Annotated[User, Depends(require_role("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> DeleteHistoryResponse:
    return DeleteHistoryResponse(deleted_count=clear_logs(db))
