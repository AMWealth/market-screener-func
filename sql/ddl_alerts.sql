-- =============================================================================
-- Лог шорт-листа и статусы обработки сигналов (Модуль A — контроль)
-- =============================================================================
-- Запускается один раз при первичном развёртывании.

CREATE SCHEMA IF NOT EXISTS advising_date;

-- Реестр сигналов: один сигнал = одна запись на (date_info, ticker)
CREATE TABLE IF NOT EXISTS advising_date.shortlist_log (
    id                          BIGSERIAL PRIMARY KEY,
    date_info                   DATE        NOT NULL,
    ticker                      TEXT        NOT NULL,
    isin                        TEXT,
    issuer_name                 TEXT,
    currency                    TEXT,
    sector                      TEXT,
    industry                    TEXT,
    country                     TEXT,
    market_cap                  NUMERIC,

    price_close                 NUMERIC,
    perf_week                   NUMERIC,
    perf_month                  NUMERIC,
    perf_quart                  NUMERIC,
    perf_half                   NUMERIC,
    perf_year                   NUMERIC,

    short_signal                INT,
    medium_signal               INT,
    long_signal                 INT,
    short_signal_change_type    TEXT,
    medium_signal_change_type   TEXT,
    long_signal_change_type     TEXT,

    -- статусы обработки (Модуль A.2.3)
    status                      TEXT        NOT NULL DEFAULT 'received',
        -- received | under_review | accepted | rejected
    processed_by                TEXT,
    processed_at                TIMESTAMPTZ,
    rejection_reason            TEXT,
    comment                     TEXT,

    created_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT shortlist_log_unique_per_day UNIQUE (date_info, ticker)
);

CREATE INDEX IF NOT EXISTS idx_shortlist_log_date    ON advising_date.shortlist_log (date_info DESC);
CREATE INDEX IF NOT EXISTS idx_shortlist_log_ticker  ON advising_date.shortlist_log (ticker);
CREATE INDEX IF NOT EXISTS idx_shortlist_log_status  ON advising_date.shortlist_log (status);

-- Лог рассылок (кому и когда отправили шорт-лист — Модуль A.2.2)
CREATE TABLE IF NOT EXISTS advising_date.email_log (
    id              BIGSERIAL PRIMARY KEY,
    sent_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    date_info       DATE        NOT NULL,
    recipients      TEXT[]      NOT NULL,
    subject         TEXT,
    item_count      INT,
    success         BOOLEAN     NOT NULL,
    error_message   TEXT
);

-- Лог сгенерированных карточек рекомендаций (Модуль B.3.2)
CREATE TABLE IF NOT EXISTS advising_date.recommendation_log (
    id                  BIGSERIAL PRIMARY KEY,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by          TEXT,
    ticker              TEXT        NOT NULL,
    isin                TEXT,
    issuer_name         TEXT,
    price_at_reco       NUMERIC,
    target_price        NUMERIC,
    upside_pct          NUMERIC,
    horizon             TEXT,
    action              TEXT,            -- Buy / Strong Buy / Hold ...
    thesis              TEXT,
    risks               TEXT,
    output_format       TEXT,            -- pptx | pdf | both
    output_path         TEXT,            -- где лежит файл (Blob URL)
    status              TEXT NOT NULL DEFAULT 'sent'
        -- sent | executed | in_target_range | closed
);

CREATE INDEX IF NOT EXISTS idx_reco_ticker ON advising_date.recommendation_log (ticker);
CREATE INDEX IF NOT EXISTS idx_reco_status ON advising_date.recommendation_log (status);
