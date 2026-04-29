"""Работа с PostgreSQL: запуск скринера + логирование шорт-листа."""
import logging
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable

import psycopg2
import psycopg2.extras

from .config import DBConfig, ScreenerConfig

log = logging.getLogger(__name__)

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


@contextmanager
def connect(cfg: DBConfig):
    conn = psycopg2.connect(
        host=cfg.host,
        port=cfg.port,
        dbname=cfg.database,
        user=cfg.user,
        password=cfg.password,
        sslmode=cfg.sslmode,
        connect_timeout=15,
    )
    try:
        yield conn
    finally:
        conn.close()


def run_screener(db: DBConfig, screener: ScreenerConfig) -> list[dict]:
    """Выполняет SQL-скринер, возвращает список словарей (по одному на инструмент)."""
    sql_path = SQL_DIR / "shortlist.sql"
    sql_text = sql_path.read_text(encoding="utf-8")

    params = {
        "min_marketcap":  screener.min_marketcap,
        "require_medium": screener.require_medium,
        "require_long":   screener.require_long,
    }

    with connect(db) as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        log.info("Running screener with params=%s", params)
        cur.execute(sql_text, params)
        rows = cur.fetchall()

    log.info("Screener returned %d rows", len(rows))
    return [dict(r) for r in rows]


def run_bonds_screener(db: DBConfig) -> list[dict]:
    """Выполняет SQL-скринер по облигациям, возвращает список словарей."""
    sql_path = SQL_DIR / "bonds_shortlist.sql"
    sql_text = sql_path.read_text(encoding="utf-8")

    with connect(db) as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        log.info("Running bonds screener")
        cur.execute(sql_text)
        rows = cur.fetchall()

    log.info("Bonds screener returned %d rows", len(rows))
    return [dict(r) for r in rows]


def log_shortlist(db: DBConfig, rows: Iterable[dict]) -> int:
    """Пишет шорт-лист в advising_date.shortlist_log (UPSERT по date_info+ticker)."""
    rows = list(rows)
    if not rows:
        return 0

    insert_sql = """
        INSERT INTO advising_date.shortlist_log (
            date_info, ticker, isin, issuer_name, currency, sector, industry, country, market_cap,
            price_close, perf_week, perf_month, perf_quart, perf_half, perf_year,
            short_signal, medium_signal, long_signal,
            short_signal_change_type, medium_signal_change_type, long_signal_change_type
        ) VALUES (
            %(date_info)s, %(ticker)s, %(isin)s, %(issuer_name)s, %(currency)s, %(sector)s,
            %(industry)s, %(country)s, %(market_cap)s,
            %(price_close)s, %(perf_week)s, %(perf_month)s, %(perf_quart)s, %(perf_half)s, %(perf_year)s,
            %(short_signal)s, %(medium_signal)s, %(long_signal)s,
            %(short_signal_change_type)s, %(medium_signal_change_type)s, %(long_signal_change_type)s
        )
        ON CONFLICT (date_info, ticker) DO UPDATE SET
            price_close   = EXCLUDED.price_close,
            short_signal  = EXCLUDED.short_signal,
            medium_signal = EXCLUDED.medium_signal,
            long_signal   = EXCLUDED.long_signal,
            updated_at    = now();
    """
    keys = (
        "date_info ticker isin issuer_name currency sector industry country market_cap "
        "price_close perf_week perf_month perf_quart perf_half perf_year "
        "short_signal medium_signal long_signal "
        "short_signal_change_type medium_signal_change_type long_signal_change_type"
    ).split()
    payload = [{k: r.get(k) for k in keys} for r in rows]

    with connect(db) as conn, conn.cursor() as cur:
        psycopg2.extras.execute_batch(cur, insert_sql, payload, page_size=200)
        conn.commit()
    log.info("Logged %d rows into shortlist_log", len(payload))
    return len(payload)


def log_email_sent(db: DBConfig, *, date_info, recipients, subject, item_count, success, error=None):
    with connect(db) as conn, conn.cursor() as cur:
        cur.execute(
            """INSERT INTO advising_date.email_log
               (date_info, recipients, subject, item_count, success, error_message)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (date_info, recipients, subject, item_count, success, error),
        )
        conn.commit()
