# статистика по истории вызовов

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import DurationStats, ImageStats, StatsResponse
from app.db.models import PredictionLog


def get_stats(db: Session) -> StatsResponse:
    rows = db.execute(
        select(
            PredictionLog.status_code,
            PredictionLog.duration_ms,
            PredictionLog.image_bytes,
            PredictionLog.image_width,
            PredictionLog.image_height,
        )
    ).all()
    # время и размеры будем считать только для удачных запросов, для ошибок они неполные
    ok = [row for row in rows if row.status_code == 200]

    stats = StatsResponse(
        total_requests=len(rows),
        successful_requests=len(ok),
        failed_requests=len(rows) - len(ok),
        duration_ms=None,
        image=None,
    )
    if not ok:
        return stats

    durations = [row.duration_ms for row in ok]
    # квантили будем считать тут, а не в sql, дабы не зависеть от бд
    stats.duration_ms = DurationStats(
        mean=float(np.mean(durations)),
        p50=float(np.percentile(durations, 50)),
        p95=float(np.percentile(durations, 95)),
        p99=float(np.percentile(durations, 99)),
    )

    widths = [row.image_width for row in ok if row.image_width is not None]
    heights = [row.image_height for row in ok if row.image_height is not None]
    if widths and heights:
        stats.image = ImageStats(
            mean_bytes=float(np.mean([row.image_bytes for row in ok])),
            mean_width=float(np.mean(widths)),
            mean_height=float(np.mean(heights)),
        )
    return stats
