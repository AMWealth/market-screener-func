"""Рендер Excel-файла со шорт-листом для рассылки аналитикам."""
import io
from datetime import date
from typing import Iterable

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

# Цвета
HEADER_FILL  = PatternFill("solid", start_color="1E2761")     # navy
CHANGED_FILL = PatternFill("solid", start_color="FFF2A8")     # мягко-жёлтый — подсветка изменившихся сигналов
POSITIVE     = Font(name="Arial", color="0E8345")
NEGATIVE     = Font(name="Arial", color="B23B3B")
THIN         = Side(style="thin", color="D9D9D9")
BORDER       = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

# Колонки в порядке вывода: (ключ_в_строке, заголовок, ширина, формат)
COLUMNS = [
    ("date_info",    "Дата",              12, "yyyy-mm-dd"),
    ("ticker",       "Ticker",            10, None),
    ("isin",         "ISIN",              14, None),
    ("issuer_name",  "Эмитент",           34, None),
    ("currency",     "Валюта",             8, None),
    ("sector",       "Сектор",            22, None),
    ("country",      "Страна",            14, None),
    ("market_cap",   "Кап-я ($)",         16, '#,##0'),
    ("price_close",  "Цена",              12, "#,##0.00"),
    ("perf_week",    "1W %",               9, "0.00%"),
    ("perf_month",   "1M %",               9, "0.00%"),
    ("perf_quart",   "3M %",               9, "0.00%"),
    ("perf_half",    "6M %",               9, "0.00%"),
    ("perf_year",    "1Y %",               9, "0.00%"),
    ("short_signal", "Short",              7, None),
    ("medium_signal","Medium",             8, None),
    ("long_signal",  "Long",               7, None),
    ("short_signal_change_type",  "Δ Short",  12, None),
    ("medium_signal_change_type", "Δ Medium", 12, None),
    ("long_signal_change_type",   "Δ Long",   12, None),
]

# Сопоставление "колонка с change_type" → "какую колонку сигнала подсвечивать"
HIGHLIGHT_MAP = {
    "short_signal_change_type":  "short_signal",
    "medium_signal_change_type": "medium_signal",
    "long_signal_change_type":   "long_signal",
}


def _is_pct(key: str) -> bool:
    return key.startswith("perf_")


BOND_COLUMNS = [
    ("date_info",         "Дата",           12, "yyyy-mm-dd"),
    ("isin",              "ISIN",            14, None),
    ("ticker",            "Ticker",          10, None),
    ("issuer_name",       "Эмитент",         34, None),
    ("currency",          "Валюта",           8, None),
    ("sector",            "Сектор",          22, None),
    ("country",           "Страна",          14, None),
    ("maturity_date",     "Погашение",       12, "yyyy-mm-dd"),
    ("coupon",            "Купон %",         10, "0.00%"),
    ("price_close",       "Цена",            12, "#,##0.00"),
    ("perf_week",         "1W %",             9, "0.00%"),
    ("perf_month",        "1M %",             9, "0.00%"),
    ("perf_quart",        "3M %",             9, "0.00%"),
    ("perf_half",         "6M %",             9, "0.00%"),
    ("perf_year",         "1Y %",             9, "0.00%"),
    ("ytm",               "YTM %",           10, "0.00%"),
    ("spread",            "Спред, bp",       12, "#,##0"),
    ("modified_duration", "Дюрация",         10, "0.00"),
    ("rating",            "Рейтинг",         10, None),
    ("signal",            "Сигнал",          10, None),
    ("signal_short",      "Short",            7, None),
    ("signal_medium",     "Medium",           8, None),
    ("signal_long",       "Long",             7, None),
]


def _write_sheet(ws, rows: list[dict], report_date: date, title: str, count_label: str, columns: list) -> None:
    """Записывает заголовок и данные в переданный worksheet."""
    ws["A1"] = f"{title} — {report_date.isoformat()}"
    ws["A1"].font = Font(name="Arial", size=14, bold=True, color="1E2761")
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(columns))

    ws["A2"] = f"{count_label}: {len(rows)}"
    ws["A2"].font = Font(name="Arial", size=10, italic=True, color="666666")
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(columns))

    header_row = 4
    for col_idx, (_, hdr, width, _fmt) in enumerate(columns, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=hdr)
        cell.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    ws.row_dimensions[header_row].height = 28
    ws.freeze_panes = ws.cell(row=header_row + 1, column=4)

    for r_idx, row in enumerate(rows, start=header_row + 1):
        for col_idx, (key, _title, _w, fmt) in enumerate(columns, start=1):
            value = row.get(key)
            cell = ws.cell(row=r_idx, column=col_idx, value=value)
            cell.font = Font(name="Arial", size=10)
            cell.border = BORDER
            if fmt:
                cell.number_format = fmt
            if _is_pct(key) and isinstance(value, (int, float)):
                cell.font = POSITIVE if value > 0 else (NEGATIVE if value < 0 else cell.font)
            if isinstance(value, (int, float)) or (fmt and "%" in fmt) or fmt == "yyyy-mm-dd":
                cell.alignment = Alignment(horizontal="right")
            else:
                cell.alignment = Alignment(horizontal="left")

    last_col = get_column_letter(len(columns))
    ws.auto_filter.ref = f"A{header_row}:{last_col}{header_row + len(rows)}"


def render_shortlist(rows: Iterable[dict], report_date: date) -> bytes:
    """Возвращает bytes .xlsx только с листом акций (обратная совместимость)."""
    rows = list(rows)
    wb = Workbook()
    ws = wb.active
    ws.title = "Акции"

    # Данные с подсветкой изменившихся сигналов
    ws["A1"] = f"Market Screener — шорт-лист на {report_date.isoformat()}"
    ws["A1"].font = Font(name="Arial", size=14, bold=True, color="1E2761")
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(COLUMNS))
    ws["A2"] = f"Инструментов: {len(rows)}"
    ws["A2"].font = Font(name="Arial", size=10, italic=True, color="666666")
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(COLUMNS))

    header_row = 4
    for col_idx, (_, title, width, _fmt) in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=title)
        cell.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
        ws.column_dimensions[get_column_letter(col_idx)].width = width
    ws.row_dimensions[header_row].height = 28
    ws.freeze_panes = ws.cell(row=header_row + 1, column=4)

    for r_idx, row in enumerate(rows, start=header_row + 1):
        cols_to_highlight = {
            HIGHLIGHT_MAP[k] for k in HIGHLIGHT_MAP if row.get(k)
        }
        for col_idx, (key, _title, _w, fmt) in enumerate(COLUMNS, start=1):
            value = row.get(key)
            cell = ws.cell(row=r_idx, column=col_idx, value=value)
            cell.font = Font(name="Arial", size=10)
            cell.border = BORDER
            if fmt:
                cell.number_format = fmt
            if _is_pct(key) and isinstance(value, (int, float)):
                cell.font = POSITIVE if value > 0 else (NEGATIVE if value < 0 else cell.font)
            if key in cols_to_highlight or (key in HIGHLIGHT_MAP and row.get(key)):
                cell.fill = CHANGED_FILL
            if isinstance(value, (int, float)) or (fmt and "%" in fmt) or fmt == "yyyy-mm-dd":
                cell.alignment = Alignment(horizontal="right")
            else:
                cell.alignment = Alignment(horizontal="left")

    last_col = get_column_letter(len(COLUMNS))
    ws.auto_filter.ref = f"A{header_row}:{last_col}{header_row + len(rows)}"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def render_shortlist_with_bonds(
    equity_rows: Iterable[dict],
    bond_rows: Iterable[dict],
    report_date: date,
) -> bytes:
    """Возвращает bytes .xlsx с двумя листами: Акции и Облигации."""
    equity_rows = list(equity_rows)
    bond_rows   = list(bond_rows)

    wb = Workbook()

    ws_eq = wb.active
    ws_eq.title = "Акции"
    _write_sheet(ws_eq, equity_rows, report_date, "Market Screener — Акции", "Инструментов", COLUMNS)

    ws_bd = wb.create_sheet(title="Облигации")
    _write_sheet(ws_bd, bond_rows, report_date, "Market Screener — Облигации", "Облигаций", BOND_COLUMNS)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
