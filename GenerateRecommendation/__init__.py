"""HTTP-эндпоинт генерации карточки рекомендации.

POST /api/recommendations
Headers:
    x-functions-key: <function key>
    Content-Type: application/json
Body (JSON):
    {
      "ticker": "AAPL",
      "isin": "US0378331005",
      "issuer_name": "Apple Inc.",
      "currency": "USD",
      "sector": "Technology",
      "price_at_reco": 175.50,
      "target_price": 210.00,
      "horizon": "12 месяцев",
      "action": "Buy",
      "thesis": "...",
      "risks": "...",
      "report_date": "2026-04-29",  // optional, default = today
      "created_by": "ivan.petrov"   // optional, для лога
    }

Возвращает:
    application/vnd.openxmlformats-officedocument.presentationml.presentation
"""
import json
import logging
from datetime import date, datetime, timezone

import azure.functions as func

from shared import config
from shared.db import connect
from shared.recommendation_builder import RecommendationData, render_pptx


REQUIRED_FIELDS = (
    "ticker", "issuer_name", "currency",
    "price_at_reco", "target_price", "horizon",
    "action", "thesis", "risks",
)


def _bad(msg: str, code: int = 400) -> func.HttpResponse:
    return func.HttpResponse(
        json.dumps({"error": msg}, ensure_ascii=False),
        status_code=code,
        mimetype="application/json",
    )


def _log_recommendation(db_cfg, *, data: RecommendationData, output_path: str | None, created_by: str | None) -> None:
    with connect(db_cfg) as conn, conn.cursor() as cur:
        cur.execute(
            """INSERT INTO advising_date.recommendation_log
               (created_by, ticker, isin, issuer_name, price_at_reco, target_price, upside_pct,
                horizon, action, thesis, risks, output_format, output_path)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                created_by, data.ticker, data.isin, data.issuer_name,
                data.price_at_reco, data.target_price, data.upside_pct,
                data.horizon, data.action, data.thesis, data.risks,
                "pptx", output_path,
            ),
        )
        conn.commit()


def main(req: func.HttpRequest) -> func.HttpResponse:
    log = logging.getLogger("GenerateRecommendation")

    try:
        payload = req.get_json()
    except ValueError:
        return _bad("Invalid JSON body")

    missing = [f for f in REQUIRED_FIELDS if f not in payload]
    if missing:
        return _bad(f"Missing required fields: {', '.join(missing)}")

    try:
        report_date = (
            date.fromisoformat(payload["report_date"])
            if payload.get("report_date")
            else datetime.now(timezone.utc).date()
        )
    except ValueError:
        return _bad("`report_date` must be ISO date (YYYY-MM-DD)")

    try:
        data = RecommendationData(
            ticker=payload["ticker"],
            isin=payload.get("isin"),
            issuer_name=payload["issuer_name"],
            currency=payload["currency"],
            sector=payload.get("sector"),
            price_at_reco=float(payload["price_at_reco"]),
            target_price=float(payload["target_price"]),
            horizon=payload["horizon"],
            action=payload["action"],
            thesis=payload["thesis"],
            risks=payload["risks"],
            report_date=report_date,
        )
    except (TypeError, ValueError) as e:
        return _bad(f"Invalid field value: {e}")

    created_by = payload.get("created_by")
    base_name  = f"reco_{data.ticker}_{report_date.isoformat()}"

    try:
        pptx_bytes = render_pptx(data)
    except FileNotFoundError as e:
        log.exception("Template missing")
        return _bad(str(e), code=500)
    except Exception:
        log.exception("PPTX render failed")
        return _bad("Failed to render PPTX", code=500)

    try:
        _log_recommendation(db_cfg=config.load_db(), data=data, output_path=None, created_by=created_by)
    except Exception:
        log.exception("recommendation_log insert failed (non-fatal)")

    return func.HttpResponse(
        body=pptx_bytes,
        status_code=200,
        mimetype="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers={"Content-Disposition": f'attachment; filename="{base_name}.pptx"'},
    )
