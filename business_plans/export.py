"""Render only reviewed, saved slide content. No model call during export."""

import io
import json
import textwrap

import frappe

from .service import pitch
from .records import revisions


def charts(deck, slide):
    if not slide.chart_metric:
        return []
    return [
        (f"{r['period']} · {r['kind']} ({r['currency']})", r["amount"])
        for r in json.loads(deck.chart_snapshot)
        if r["metric"] == slide.chart_metric
    ]


def layout(deck):
    for i, s in enumerate(deck.slides, 1):
        rows = charts(deck, s)
        lines = [
            line
            for p in (s.body or "").splitlines()
            for line in (textwrap.wrap(p, 36 if rows else 74) or [""])
        ]
        if (
            len(lines) > 10
            or len(s.title) > 52
            or len(deck.brand or "") > 48
            or any(len(k) > 34 for k, v in rows)
        ):
            frappe.throw(
                f"Shorten slide {i} or split it. Use up to 52 title characters, 10 body lines and 48 brand characters."
            )
        yield i, s, lines, rows


def pptx(deck):
    from pptx import Presentation
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE
    from pptx.dml.color import RGBColor
    from pptx.util import Pt

    prs = Presentation()
    prs.slide_width, prs.slide_height = Pt(960), Pt(540)
    for i, s, lines, rows in layout(deck):
        page = prs.slides.add_slide(prs.slide_layouts[6])

        def box(x, y, w, h, text, size, color="162F40", bold=False):
            frame = page.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(h)).text_frame
            frame.margin_left = frame.margin_top = 0
            frame.word_wrap = True
            frame.text = text
            for paragraph in frame.paragraphs:
                paragraph.font.size = Pt(size)
                paragraph.font.name = "Calibri"
                paragraph.font.bold = bold
                paragraph.font.color.rgb = RGBColor.from_string(color)
                paragraph.space_after = Pt(4)

        box(48, 35, 860, 30, deck.brand or "Business Plans", 15, deck.accent[1:], True)
        box(48, 83, 865, 82, s.title, 29 if len(s.title) < 40 else 24, bold=True)
        box(48, 168, 404 if rows else 860, 315, "\n".join(lines), 18)
        box(
            48,
            490,
            860,
            28,
            f"{i:02d}    /    {len(deck.slides):02d}",
            13,
            deck.accent[1:],
        )
        if rows:
            data = CategoryChartData()
            data.categories = [k for k, v in rows]
            data.add_series(s.chart_metric, [v for k, v in rows])
            chart = page.shapes.add_chart(
                XL_CHART_TYPE.BAR_CLUSTERED, Pt(458), Pt(154), Pt(465), Pt(330), data
            ).chart
            chart.has_title = True
            chart.chart_title.text_frame.text = s.chart_metric
            chart.font.size = Pt(11)
            fill = chart.series[0].format.fill
            fill.solid()
            fill.fore_color.rgb = RGBColor.from_string(deck.accent[1:])
            chart.plots[0].has_data_labels = True
        page.notes_slide.notes_text_frame.text = s.notes or ""
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def pdf(deck):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from pathlib import Path

    buf = io.BytesIO()
    canvas = Canvas(buf, pagesize=(960, 540))
    font = "Helvetica"
    path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    if path.exists():
        font = "DejaVuSans"
        pdfmetrics.registerFont(TTFont(font, str(path)))
    for i, s, lines, rows in layout(deck):

        def line(x, y, text, size, width=860, color="#162F40"):
            size = min(
                size, width * size / max(1, pdfmetrics.stringWidth(text, font, size))
            )
            canvas.setFont(font, size)
            canvas.setFillColor(HexColor(color))
            canvas.drawString(x, y, text)

        line(48, 485, deck.brand or "Business Plans", 15, color=deck.accent)
        line(48, 425, s.title, 30)
        for j, text in enumerate(lines):
            line(48, 355 - 28 * j, text, 18, 390 if rows else 860)
        line(48, 36, f"{i:02d}    /    {len(deck.slides):02d}", 13, color=deck.accent)
        if rows:
            line(480, 375, s.chart_metric, 16, 420)
            values = [0] + [v for k, v in rows]
            scale = 185 / (max(values) - min(values) or 1)
            for j, (label, v) in enumerate(rows):
                y = 338 - j * 34
                line(480, y, label, 12, 166)
                canvas.setFillColor(HexColor(deck.accent))
                canvas.rect(
                    655 - min(values) * scale, y - 2, v * scale, 12, fill=1, stroke=0
                )
                line(848, y, f"{v:,.2f}", 11, 80)
        canvas.showPage()
    canvas.save()
    return buf.getvalue()


@frappe.whitelist()
def download(name, kind):
    deck, plan = pitch("Business Pitch Deck", name, False)
    if (
        not deck.reviewed
        or not deck.slides
        or revisions(plan, deck) != (deck.source_revision, deck.forecast_revision)
    ):
        frappe.throw("Refresh sources and review the saved deck before export")
    if kind not in ("pdf", "pptx"):
        frappe.throw("Unsupported file type")
    frappe.local.response.update(
        filename=f"pitch-{deck.name}.{kind}",
        type="download",
        filecontent=(pptx if kind == "pptx" else pdf)(deck),
    )
