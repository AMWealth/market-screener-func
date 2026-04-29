"""Daily market screener — Timer-trigger Azure Function.

Запускается по расписанию: запускает SQL-скринер, логирует шорт-лист,
формирует Excel и рассылает аналитикам.
"""
import logging
from datetime import date, datetime, timezone

import azure.functions as func

from shared import config, db, mailer
from shared.excel_builder import render_shortlist_with_bonds


def main(timer: func.TimerRequest) -> None:
    log = logging.getLogger("MarketScreenerDaily")
    log.setLevel(logging.INFO)

    started_at = datetime.now(timezone.utc)
    log.info("Screener run started at %s (past_due=%s)", started_at.isoformat(), timer.past_due)

    db_cfg       = config.load_db()
    smtp_cfg     = config.load_smtp()
    screener_cfg = config.load_screener()

    # 1) выполняем SQL-скринеры
    rows       = db.run_screener(db_cfg, screener_cfg)
    bond_rows  = db.run_bonds_screener(db_cfg)

    # дата отчёта = max(date_info) из результатов; fallback — сегодня (UTC)
    all_dates = [r["date_info"] for r in rows] + [r["date_info"] for r in bond_rows]
    report_date: date = max(all_dates, default=started_at.date())

    # 2) лог результатов акций в advising_date.shortlist_log
    if rows:
        db.log_shortlist(db_cfg, rows)

    # 3) Excel с двумя листами: Акции + Облигации
    xlsx_bytes = render_shortlist_with_bonds(rows, bond_rows, report_date)
    filename = f"shortlist_{report_date.isoformat()}.xlsx"

    # 4) email
    subject = (
        f"Market Screener — шорт-лист на {report_date.isoformat()} "
        f"({len(rows)} акций, {len(bond_rows)} облиг.)"
    )
    body_text = (
        f"Доброе утро.\n\n"
        f"Во вложении ежедневный шорт-лист на {report_date.isoformat()}.\n"
        f"Акций в выборке: {len(rows)}. Облигаций: {len(bond_rows)}.\n"
        f"Жёлтым выделены строки, у которых сигнал изменился со вчерашнего дня.\n\n"
        f"--\n"
        f"Market Screener (автосообщение)"
    )
    body_html = (
        f"<p>Доброе утро.</p>"
        f"<p>Во вложении ежедневный шорт-лист на <b>{report_date.isoformat()}</b>.<br>"
        f"Акций: <b>{len(rows)}</b> &nbsp;|&nbsp; Облигаций: <b>{len(bond_rows)}</b>.<br>"
        f"Жёлтым выделены строки, у которых сигнал изменился со вчерашнего дня.</p>"
        f"<p style='color:#888;font-size:12px'>Market Screener (автосообщение)</p>"
    )

    success = True
    err = None
    try:
        mailer.send_with_attachment(
            smtp_cfg,
            subject=subject,
            body_text=body_text,
            body_html=body_html,
            attachment_bytes=xlsx_bytes,
            attachment_name=filename,
        )
    except Exception as e:
        success = False
        err = repr(e)
        log.exception("Email sending failed")
        # не давим исключение — лог рассылки всё равно нужен,
        # после этого пробрасываем дальше, чтобы Functions runtime пометил запуск failed
        raise
    finally:
        try:
            db.log_email_sent(
                db_cfg,
                date_info=report_date,
                recipients=smtp_cfg.recipients,
                subject=subject,
                item_count=len(rows),
                success=success,
                error=err,
            )
        except Exception:
            log.exception("Failed to write email_log")

    log.info(
        "Screener run finished. equities=%d, bonds=%d, recipients=%d",
        len(rows), len(bond_rows), len(smtp_cfg.recipients),
    )
