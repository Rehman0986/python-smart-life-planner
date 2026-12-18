"""PDF report generation with reportlab.

A PDF is created ONLY for a confirmed trip plan or a confirmed monthly budget. Every page carries the
developer footer (name, GitHub username, e-mail) and a "Page X of Y" number. Existing reports are never overwritten.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from models.budget import Budget
from models.trip import TripPlan
from services.report_generator import (BudgetNotConfirmedError, BudgetReport, PlanNotConfirmedError, ReportError,
                                       ReportGenerator, ReportRecord, TripReport)
from utils.calculations import format_pkr
from utils.data_manager import DeveloperInfo, StorageError, unique_path
from utils.validators import ValidationError, validate_developer_info

NAVY = colors.HexColor("#1f3a5f")
LIGHT = colors.HexColor("#eef3f9")
GREEN = colors.HexColor("#1b7a3d")
RED = colors.HexColor("#b3261e")
GREY = colors.HexColor("#555555")

DISCLAIMER = ("All trip costs are estimates for planning purposes only. They are not guaranteed market prices "
              "and may change with season, demand and availability.")


class PDFGenerationError(ReportError):
    """The PDF could not be created."""


class PDFReportGenerator(ReportGenerator):
    """Extends ReportGenerator: the same report data, drawn as a professional PDF."""

    def __init__(self, developer, reports_dir, clock: Callable[[], datetime] = datetime.now,
                 id_factory: Optional[Callable[[], str]] = None):
        super().__init__(clock, id_factory)
        try:
            info = validate_developer_info(developer._asdict() if isinstance(developer, DeveloperInfo) else developer)
        except ValidationError as error:
            raise ReportError(f"Developer information is missing or invalid: {error}") from None
        self._developer = DeveloperInfo(**info)
        self._reports_dir = Path(reports_dir)
        self._styles = self._build_styles()

    @property
    def developer(self) -> DeveloperInfo:
        return self._developer

    @property
    def footer_text(self) -> str:
        d = self._developer
        return f"Developed by {d.developer_name} | GitHub: @{d.github_username} | Email: {d.email}"

    # ---------------------------------------------------------------- public API
    def generate_trip_pdf(self, plan) -> ReportRecord:
        """Create the PDF of a CONFIRMED trip plan."""
        if not isinstance(plan, TripPlan):
            raise ReportError("A trip plan is required to create a trip report.")
        if not plan.is_confirmed:
            raise PlanNotConfirmedError("Confirm the trip plan before generating the final PDF report.")
        report = self.trip_report(plan)
        story = self._trip_story(report)
        return self._write(report.report_id, "trip", f"Pakistan Trip Plan: {report.destination}", story)

    def generate_budget_pdf(self, budget) -> ReportRecord:
        """Create the PDF of a CONFIRMED monthly budget."""
        if not isinstance(budget, Budget):
            raise ReportError("A budget is required to create a monthly report.")
        if not budget.is_confirmed:
            raise BudgetNotConfirmedError("Confirm the monthly budget before generating the final PDF report.")
        report = self.budget_report(budget)
        story = self._budget_story(report)
        return self._write(report.report_id, "budget", f"Monthly Financial Report: {report.month}", story)

    # ---------------------------------------------------------------- writing
    def _write(self, report_id: str, kind: str, title: str, story: list) -> ReportRecord:
        try:
            self._reports_dir.mkdir(parents=True, exist_ok=True)      # create the reports folder if it is missing
        except OSError as error:
            raise StorageError(f"Could not create the reports folder: {error}") from error
        path = unique_path(self._reports_dir, f"{kind}_report_{report_id}.pdf")   # never overwrite
        document = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                                     topMargin=1.8 * cm, bottomMargin=2.6 * cm, title=title,
                                     author=self._developer.developer_name, subject="Smart Life Planner")
        try:
            document.build(story, canvasmaker=self._canvas_class(report_id))
        except Exception as error:                                      # any drawing/IO failure
            if path.exists():
                try:
                    os.remove(path)
                except OSError:
                    pass
            raise PDFGenerationError(f"The PDF could not be created: {error}") from error
        return ReportRecord(report_id, kind, title, path.name, self._clock().isoformat(timespec="seconds"))

    def _canvas_class(self, report_id: str):
        """A canvas that draws the developer footer and 'Page X of Y' on every page."""
        footer, tagline = self.footer_text, f"Smart Life Planner | Report ID: {report_id}"

        class FooterCanvas(canvas.Canvas):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self._saved_pages = []

            def showPage(self):
                self._saved_pages.append(dict(self.__dict__))
                self._startPage()

            def save(self):
                total = len(self._saved_pages)
                for state in self._saved_pages:
                    self.__dict__.update(state)
                    self._draw_footer(total)
                    super().showPage()
                super().save()

            def _draw_footer(self, total):
                width, _ = A4
                self.setStrokeColor(NAVY)
                self.setLineWidth(0.6)
                self.line(2 * cm, 1.9 * cm, width - 2 * cm, 1.9 * cm)
                self.setFillColor(GREY)
                self.setFont("Helvetica", 8)
                self.drawString(2 * cm, 1.45 * cm, footer)
                self.drawString(2 * cm, 1.0 * cm, tagline)
                self.drawRightString(width - 2 * cm, 1.0 * cm, f"Page {self._pageNumber} of {total}")

        return FooterCanvas

    # ---------------------------------------------------------------- styles and small helpers
    @staticmethod
    def _build_styles() -> dict:
        base = getSampleStyleSheet()
        return {
            "brand": ParagraphStyle("brand", parent=base["Title"], fontSize=22, textColor=NAVY, alignment=0, spaceAfter=2),
            "title": ParagraphStyle("title", parent=base["Heading1"], fontSize=15, textColor=GREY, spaceAfter=8),
            "heading": ParagraphStyle("heading", parent=base["Heading2"], fontSize=12, textColor=NAVY, spaceBefore=12, spaceAfter=4),
            "body": ParagraphStyle("body", parent=base["BodyText"], fontSize=9.5, leading=13),
            "small": ParagraphStyle("small", parent=base["BodyText"], fontSize=8, leading=10, textColor=GREY),
            "cell": ParagraphStyle("cell", parent=base["BodyText"], fontSize=9, leading=11),
            "cell_bold": ParagraphStyle("cell_bold", parent=base["BodyText"], fontSize=9, leading=11, fontName="Helvetica-Bold"),
        }

    def _p(self, text, style="cell") -> Paragraph:
        return Paragraph(escape(str(text)), self._styles[style])

    def _header(self, title: str) -> list:
        return [Paragraph("Smart Life Planner", self._styles["brand"]), Paragraph(escape(title), self._styles["title"])]

    def _info_table(self, rows: list) -> Table:
        data = [[self._p(label, "cell_bold"), self._p(value)] for label, value in rows]
        table = Table(data, colWidths=[5 * cm, 12 * cm])
        table.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, -1), LIGHT), ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
                                   ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 4),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        return table

    @staticmethod
    def _money_table(data: list, widths: list, bold_rows=(), repeat_header=True) -> Table:
        table = Table(data, colWidths=widths, repeatRows=1 if repeat_header else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                 ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                 ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT])]
        if repeat_header:
            style += [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                      ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
        for row in bold_rows:
            style += [("FONTNAME", (0, row), (-1, row), "Helvetica-Bold"), ("BACKGROUND", (0, row), (-1, row), colors.HexColor("#dbe6f3"))]
        table.setStyle(TableStyle(style))
        return table

    # ---------------------------------------------------------------- trip report content
    def _trip_story(self, r: TripReport) -> list:
        story = self._header("Pakistan Trip Plan")
        story.append(self._info_table([
            ("Report ID", r.report_id), ("Generated on", r.generated_at), ("Trip plan ID", r.plan_id or "Not confirmed")]))
        story += [Paragraph("Trip details", self._styles["heading"]), self._info_table([
            ("Destination", f"{r.destination} ({r.region})"), ("Departure city", r.departure_city),
            ("Travellers", r.travellers), ("Days", r.days), ("Nights", r.nights),
            ("Travel category", r.travel_category), ("Transportation", r.transport_mode),
            ("Accommodation", f"{r.accommodation_type} ({r.rooms} room(s))")])]

        data = [["Cost item", "Amount"]] + [[self._p(label), format_pkr(amount)] for label, amount in r.breakdown_rows]
        data += [["Subtotal", format_pkr(r.subtotal)], ["Total estimated cost", format_pkr(r.total_cost)],
                 ["Cost per person", format_pkr(r.cost_per_person)], ["Available budget", format_pkr(r.budget)],
                 [r.difference_label, format_pkr(r.difference)]]
        first_total = len(r.breakdown_rows) + 1
        table = self._money_table(data, [12 * cm, 5 * cm], bold_rows=(first_total + 1, first_total + 4))
        table.setStyle(TableStyle([("ALIGN", (1, 0), (1, -1), "RIGHT")]))
        story += [Paragraph("Cost breakdown (PKR)", self._styles["heading"]), table, Spacer(1, 8)]

        colour = RED if r.status == "Over Budget" else GREEN
        status_style = ParagraphStyle("status", parent=self._styles["body"], textColor=colour, fontName="Helvetica-Bold", fontSize=11)
        story.append(Paragraph(f"Final feasibility status: {escape(r.status)}", status_style))

        story.append(Paragraph("Day-wise itinerary", self._styles["heading"]))
        for line in r.itinerary:
            story += [Paragraph(escape(line), self._styles["body"]), Spacer(1, 4)]
        story += [Spacer(1, 6), Paragraph(DISCLAIMER, self._styles["small"])]
        return story

    # ---------------------------------------------------------------- budget report content
    def _budget_story(self, r: BudgetReport) -> list:
        story = self._header("Monthly Financial Report")
        story.append(self._info_table([
            ("Report ID", r.report_id), ("Report date", r.generated_at), ("Budget month", r.month),
            ("Budget type", r.budget_type), ("Total available amount", format_pkr(r.total_available))]))

        data = [["Category", "Planned", "Actual", "Difference", "Status"]]
        for row in r.rows:
            status = "Overspent" if row.actual > row.planned else "OK"
            data.append([self._p(row.category), format_pkr(row.planned), format_pkr(row.actual),
                         format_pkr(row.difference), status])
        data.append(["Total", format_pkr(r.total_planned), format_pkr(r.total_actual),
                     format_pkr(r.total_planned - r.total_actual), ""])
        table = self._money_table(data, [5.2 * cm, 3.2 * cm, 3.2 * cm, 3.2 * cm, 2.2 * cm], bold_rows=(len(data) - 1,))
        table.setStyle(TableStyle([("ALIGN", (1, 0), (3, -1), "RIGHT")]))
        story += [Paragraph("Category-wise planned vs actual (PKR)", self._styles["heading"]), table]

        summary = [["Summary", "Amount"],
                   ["Total planned expenses", format_pkr(r.total_planned)],
                   ["Total actual expenses", format_pkr(r.total_actual)],
                   ["Remaining balance", format_pkr(r.remaining_balance)],
                   ["Savings", format_pkr(r.savings)],
                   ["Savings percentage", f"{r.savings_percentage}%"],
                   ["Unallocated amount", format_pkr(r.unallocated)],
                   ["Recorded in savings categories", format_pkr(r.savings_contributions)]]
        summary_table = self._money_table(summary, [11 * cm, 6 * cm])
        summary_table.setStyle(TableStyle([("ALIGN", (1, 0), (1, -1), "RIGHT")]))
        story += [Paragraph("Financial summary", self._styles["heading"]), summary_table]

        story.append(Paragraph("Overspending", self._styles["heading"]))
        if r.overspent:
            for status in r.overspent:
                story.append(Paragraph(f"{escape(status.category)}: overspent by {format_pkr(-status.difference)}", self._styles["body"]))
        else:
            story.append(Paragraph("No category is overspent.", self._styles["body"]))
        if r.overall_overspent:
            story.append(Paragraph("Overall overspending: total spending is more than the available amount.", self._styles["body"]))

        story.append(Paragraph("Recorded expenses", self._styles["heading"]))
        if r.expenses:
            rows = [["ID", "Date", "Category", "Description", "Amount"]]
            for expense_id, expense_date, category, description, amount in r.expenses:
                rows.append([expense_id, expense_date, self._p(category), self._p(description), format_pkr(amount)])
            expenses_table = self._money_table(rows, [1.5 * cm, 2.4 * cm, 4 * cm, 5.5 * cm, 3.6 * cm])
            expenses_table.setStyle(TableStyle([("ALIGN", (4, 0), (4, -1), "RIGHT")]))
            story.append(expenses_table)
        else:
            story.append(Paragraph("No expenses were recorded for this month.", self._styles["body"]))
        return story
