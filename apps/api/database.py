from __future__ import annotations

import os

from dotenv import load_dotenv
import pymysql
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://root@localhost:3306/matrimonial_app",
)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    pass


def ensure_database_exists() -> None:
    url = make_url(DATABASE_URL)
    database_name = url.database
    if not database_name:
        return

    try:
        bootstrap_conn = pymysql.connect(
            host=url.host or "localhost",
            port=url.port or 3306,
            user=url.username,
            password=url.password,
            charset="utf8mb4",
            autocommit=True,
            connect_timeout=5,
            read_timeout=5,
            write_timeout=5,
        )
    except Exception as exc:
        raise RuntimeError(
            "Unable to connect to MySQL with DATABASE_URL. Check server, username, and password."
        ) from exc
    try:
        with bootstrap_conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{database_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        bootstrap_conn.close()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
