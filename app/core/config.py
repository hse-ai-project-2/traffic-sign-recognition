# настройки берем из переменных окружения и .env

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_NAME = "Traffic Sign Recognition"
APP_VERSION = "0.1.0"
APP_DESCRIPTION = "Поиск и распознавание дорожных знаков на изображении."


class DatabaseSettings(BaseSettings):
    # пишем отдельно, чтоб миграциям не нужны были пароли и секрет
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # в docker адрес postgres приходит из файла compose.yaml
    # sqlite у нас остается только для запуска без docker
    database_url: str = "sqlite:///./data/app.db"


class Settings(DatabaseSettings):
    # секретов по умолчанию нет, без них не стартуем
    jwt_secret_key: SecretStr = Field(min_length=32)
    admin_password: SecretStr = Field(min_length=8)
    user_password: SecretStr = Field(min_length=8)

    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(default=30, gt=0)
    max_upload_mb: int = Field(default=10, gt=0)


@lru_cache
def get_settings() -> Settings:
    # читаем один раз и дальше берем из кэша
    return Settings()
