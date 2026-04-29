"""Генерация дефолтной заглушки шаблона recommendation_template.pptx.

Запускается один раз вручную при первичном развёртывании, если корпоративного
шаблона ещё нет. Когда корпоративный шаблон появится — заменить файл по тому же
пути, оставив имена плейсхолдеров неизменными.

Имена плейсхолдеров (используются в render_recommendation):
    {{ticker}}, {{isin}}, {{issuer_name}}, {{currency}}, {{sector}},
    {{price_at_reco}}, {{target_price}}, {{upside_pct}}, {{horizon}},
    {{action}}, {{thesis}}, {{risks}}, {{report_date}}
"""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

NAVY  = RGBColor(0x1E, 0x27, 0x61)
ICE   = RGBColor(0xCA, 0xDC, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GREY  = RGBColor(0x66, 0x66, 0x66)
DARK  = RGBColor(0x21, 0x21, 0x21)


def _set_text(shape, text, *, font_size=14, bold=False, color=DARK, name="Calibri"):
    tf = shape.text_frame
    tf.word_wrap = True
    tf.text = text
    for para in tf.paragraphs:
        for run in para.runs:
            run.font.name = name
            run.font.size = Pt(font_size)
            run.font.bold = bold
            run.font.color.rgb = color


def build_template(out_path: Path) -> None:
    prs = Presentation()
    prs.slide_width  = Inches(13.333)
    prs.slide_height = Inches(7.5)

    blank = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank)

    # фон верхней полосы
    band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(1.4))
    band.fill.solid(); band.fill.fore_color.rgb = NAVY
    band.line.fill.background()

    # заголовок: эмитент
    title = slide.shapes.add_textbox(Inches(0.5), Inches(0.25), Inches(10), Inches(0.7))
    _set_text(title, "{{issuer_name}}", font_size=28, bold=True, color=WHITE)

    # под-заголовок: ticker / ISIN / sector
    sub = slide.shapes.add_textbox(Inches(0.5), Inches(0.85), Inches(10), Inches(0.4))
    _set_text(sub, "{{ticker}}  •  ISIN {{isin}}  •  {{sector}}", font_size=12, color=ICE)

    # дата справа
    date_box = slide.shapes.add_textbox(Inches(11.3), Inches(0.4), Inches(1.8), Inches(0.4))
    _set_text(date_box, "{{report_date}}", font_size=11, color=ICE)

    # action-бейдж
    badge = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(1.7), Inches(2.3), Inches(0.6))
    badge.fill.solid(); badge.fill.fore_color.rgb = NAVY
    badge.line.fill.background()
    _set_text(badge, "{{action}}", font_size=14, bold=True, color=WHITE)

    # ключевые цифры (3 callout-блока)
    y = Inches(2.5)
    for i, (label, ph) in enumerate([
        ("Цена входа",   "{{price_at_reco}} {{currency}}"),
        ("Целевая цена", "{{target_price}} {{currency}}"),
        ("Апсайд",       "{{upside_pct}}"),
    ]):
        x = Inches(0.5 + i * 4.2)
        card = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, Inches(4.0), Inches(1.2))
        card.fill.solid(); card.fill.fore_color.rgb = ICE
        card.line.fill.background()

        lbl = slide.shapes.add_textbox(x, y + Inches(0.1), Inches(4.0), Inches(0.3))
        _set_text(lbl, label, font_size=10, color=GREY)

        val = slide.shapes.add_textbox(x, y + Inches(0.4), Inches(4.0), Inches(0.7))
        _set_text(val, ph, font_size=22, bold=True, color=NAVY)

    # инвестиционный тезис
    th_lbl = slide.shapes.add_textbox(Inches(0.5), Inches(3.95), Inches(7.0), Inches(0.3))
    _set_text(th_lbl, "ИНВЕСТИЦИОННЫЙ ТЕЗИС", font_size=10, bold=True, color=NAVY)
    th = slide.shapes.add_textbox(Inches(0.5), Inches(4.25), Inches(7.0), Inches(2.6))
    _set_text(th, "{{thesis}}", font_size=12, color=DARK)

    # риски
    rk_lbl = slide.shapes.add_textbox(Inches(7.8), Inches(3.95), Inches(5.0), Inches(0.3))
    _set_text(rk_lbl, "КЛЮЧЕВЫЕ РИСКИ", font_size=10, bold=True, color=NAVY)
    rk = slide.shapes.add_textbox(Inches(7.8), Inches(4.25), Inches(5.0), Inches(2.6))
    _set_text(rk, "{{risks}}", font_size=12, color=DARK)

    # горизонт инвестирования
    hz = slide.shapes.add_textbox(Inches(0.5), Inches(7.0), Inches(12.0), Inches(0.3))
    _set_text(hz, "Горизонт инвестирования: {{horizon}}", font_size=10, color=GREY)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(out_path)


if __name__ == "__main__":
    target = Path(__file__).resolve().parent.parent / "templates" / "recommendation_template.pptx"
    build_template(target)
    print(f"Template created: {target}")
