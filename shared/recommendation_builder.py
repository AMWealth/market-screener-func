"""Рендер карточки рекомендации в PPTX.

Подмена плейсхолдеров в .pptx работает на уровне runs текста: это сохраняет
форматирование шаблона (шрифт, цвет, размер). Если плейсхолдер разбит между
несколькими runs (что Word/PowerPoint часто делает), мы склеиваем runs в
параграфе, заменяем, а излишние runs очищаем.
"""
import io
import logging
import re
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from pptx import Presentation

log = logging.getLogger(__name__)

PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")

TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "templates" / "recommendation_template.pptx"


@dataclass
class RecommendationData:
    ticker: str
    isin: str | None
    issuer_name: str
    currency: str
    sector: str | None
    price_at_reco: float
    target_price: float
    horizon: str
    action: str
    thesis: str
    risks: str
    report_date: date

    @property
    def upside_pct(self) -> float:
        if not self.price_at_reco:
            return 0.0
        return (self.target_price - self.price_at_reco) / self.price_at_reco * 100

    def to_context(self) -> dict[str, str]:
        d = asdict(self)
        d["upside_pct"]    = f"{self.upside_pct:+.1f}%"
        d["price_at_reco"] = f"{self.price_at_reco:,.2f}".replace(",", " ")
        d["target_price"]  = f"{self.target_price:,.2f}".replace(",", " ")
        d["report_date"]   = self.report_date.strftime("%d.%m.%Y")
        d["isin"]          = self.isin or "—"
        d["sector"]        = self.sector or "—"
        return {k: ("" if v is None else str(v)) for k, v in d.items()}


def _replace_in_paragraph(paragraph, ctx: dict[str, str]) -> None:
    """Склеивает все runs параграфа, делает подмену, кладёт результат в первый run."""
    if not paragraph.runs:
        return
    full = "".join(run.text for run in paragraph.runs)
    if "{{" not in full:
        return

    def sub(m: re.Match) -> str:
        return ctx.get(m.group(1), m.group(0))

    new_text = PLACEHOLDER_RE.sub(sub, full)
    if new_text == full:
        return

    # сохраняем форматирование первого run, остальные очищаем
    paragraph.runs[0].text = new_text
    for r in paragraph.runs[1:]:
        r.text = ""


def _walk_shapes(shapes, ctx):
    for shape in shapes:
        if shape.has_text_frame:
            for paragraph in shape.text_frame.paragraphs:
                _replace_in_paragraph(paragraph, ctx)
        # таблицы
        if shape.has_table:
            for row in shape.table.rows:
                for cell in row.cells:
                    for paragraph in cell.text_frame.paragraphs:
                        _replace_in_paragraph(paragraph, ctx)
        # группы
        if shape.shape_type == 6:  # MSO_SHAPE_TYPE.GROUP
            _walk_shapes(shape.shapes, ctx)


def render_pptx(data: RecommendationData, template_path: Path | None = None) -> bytes:
    template_path = template_path or TEMPLATE_PATH
    if not template_path.exists():
        raise FileNotFoundError(
            f"Template not found: {template_path}. "
            f"Run shared/build_default_template.py to generate the stub, "
            f"or place a corporate template at this path."
        )

    prs = Presentation(str(template_path))
    ctx = data.to_context()

    for slide in prs.slides:
        _walk_shapes(slide.shapes, ctx)

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


