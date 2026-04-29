-- =============================================================================
-- Market Screener: ежедневный шорт-лист по облигациям
-- =============================================================================
-- Таблицы:
--   advising_date.tab_info_bond       — справочник облигаций (уточни название если другое)
--   advising_date.tab_isin_match      — ISIN ↔ ticker
--   advising_date.tab_history_data    — цены и перформанс по тикеру
--   advising_date.tab_bond_signals    — сигналы по облигациям (по ISIN)
-- =============================================================================

WITH latest_date AS (
    SELECT MAX(date_info) AS max_date_info
    FROM advising_date.tab_history_data
)
SELECT
    ld.max_date_info                    AS date_info,
    a.isin,
    m.ticker,
    a.issuer_name,
    a.currency,
    a.sector,
    a.country,
    a.maturity_date,
    a.coupon,

    h.price_close,
    h.perf_week,
    h.perf_month,
    h.perf_quart,
    h.perf_half,
    h.perf_year,

    b.signal,
    b.signal_short,
    b.signal_medium,
    b.signal_long,
    b.ytm,
    b.spread,
    b.modified_duration,
    b.rating

FROM advising_date.tab_info_bond a
CROSS JOIN latest_date ld
LEFT JOIN advising_date.tab_isin_match m
    ON m.isin = a.isin
LEFT JOIN advising_date.tab_history_data h
    ON m.ticker = h.ticker
    AND h.date_info = (SELECT MAX(h2.date_info) FROM advising_date.tab_history_data h2)
LEFT JOIN advising_date.tab_bond_signals b
    ON a.isin = b.isin

WHERE b.isin IS NOT NULL

ORDER BY a.issuer_name;
