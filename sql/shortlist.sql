-- =============================================================================
-- Market Screener: ежедневный шорт-лист
-- =============================================================================
-- Логика:
--   1. history_with_changes — для каждой строки добавляем сигналы предыдущего
--      торгового дня по тикеру через LAG OVER (PARTITION BY ticker ORDER BY date_info).
--   2. latest_date — максимальная дата в истории.
--   3. Финальный SELECT — только строки за последнюю дату, фильтруются по
--      сигналам и капитализации, возвращают флаги изменения сигналов.
--
-- Параметры (подставляются psycopg2 как named-параметры %(name)s):
--   %(min_marketcap)s   — минимальная капитализация в USD (default 1_000_000_000)
--   %(require_medium)s  — требовать medium_signal = 1 (bool)
--   %(require_long)s    — требовать long_signal = 1 (bool)
-- =============================================================================

WITH history_with_changes AS (
    SELECT
        h.*,
        LAG(h.short_signal)  OVER (PARTITION BY h.ticker ORDER BY h.date_info) AS prev_short_signal,
        LAG(h.medium_signal) OVER (PARTITION BY h.ticker ORDER BY h.date_info) AS prev_medium_signal,
        LAG(h.long_signal)   OVER (PARTITION BY h.ticker ORDER BY h.date_info) AS prev_long_signal
    FROM advising_date.tab_history_data h
),
latest_date AS (
    SELECT MAX(date_info) AS max_date_info
    FROM advising_date.tab_history_data
)
SELECT
    h.date_info,
    e.ticker,
    m.isin,
    m.name                            AS issuer_name,
    e.currency,
    e.country_sector,
    e.sector,
    e.industry,
    e.marketcup                       AS market_cap,
    e.country,
    e.dividend,
    e.dividend_yield,

    h.price_close,
    h.perf_week,
    h.perf_month,
    h.perf_quart,
    h.perf_half,
    h.perf_year,

    h.short_signal,
    h.medium_signal,
    h.long_signal,

    h.prev_short_signal,
    h.prev_medium_signal,
    h.prev_long_signal,

    -- бинарные флаги "сигнал изменился со вчера"
    (h.prev_short_signal  IS DISTINCT FROM h.short_signal)::int  AS short_signal_changed,
    (h.prev_medium_signal IS DISTINCT FROM h.medium_signal)::int AS medium_signal_changed,
    (h.prev_long_signal   IS DISTINCT FROM h.long_signal)::int   AS long_signal_changed,

    -- человекочитаемое описание перехода ("0 → 1", "-1 → 1" и т.д.)
    CASE WHEN h.prev_short_signal IS DISTINCT FROM h.short_signal
         THEN COALESCE(h.prev_short_signal::text, 'NULL') || ' → ' || h.short_signal::text
    END AS short_signal_change_type,

    CASE WHEN h.prev_medium_signal IS DISTINCT FROM h.medium_signal
         THEN COALESCE(h.prev_medium_signal::text, 'NULL') || ' → ' || h.medium_signal::text
    END AS medium_signal_change_type,

    CASE WHEN h.prev_long_signal IS DISTINCT FROM h.long_signal
         THEN COALESCE(h.prev_long_signal::text, 'NULL') || ' → ' || h.long_signal::text
    END AS long_signal_change_type

FROM advising_date.tab_info_stock e
LEFT JOIN advising_date.tab_isin_match m
    ON e.ticker = m.ticker
INNER JOIN history_with_changes h
    ON e.ticker = h.ticker
CROSS JOIN latest_date ld

WHERE h.date_info = ld.max_date_info
  AND (NOT %(require_medium)s OR h.medium_signal = 1)
  AND (NOT %(require_long)s   OR h.long_signal   = 1)
  AND e.marketcup >= %(min_marketcap)s

ORDER BY e.marketcup DESC NULLS LAST;
