# тест миграций alembic: вверх, вниз и опять вверх

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

ROOT = Path(__file__).resolve().parents[1]


def table_names(url: str) -> set[str]:
    engine = create_engine(url)
    names = set(inspect(engine).get_table_names())
    engine.dispose()
    return names


def test_alembic_cycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    url = f"sqlite:///{tmp_path / 'alembic_cycle.db'}"
    # env.py берет адрес из DATABASE_URL, чтобы не трогать рабочую бд
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "alembic"))

    command.upgrade(config, "head")
    assert {"users", "prediction_logs"} <= table_names(url)

    command.downgrade(config, "base")
    assert not {"users", "prediction_logs"} & table_names(url)

    command.upgrade(config, "head")
    assert {"users", "prediction_logs"} <= table_names(url)
