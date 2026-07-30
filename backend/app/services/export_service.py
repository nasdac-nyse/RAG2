import csv
import io
from typing import Any

from app.models.schemas import ComparisonAgentOutput, FeaturePresence


class ExportService:
    def export_csv(self, comparison: ComparisonAgentOutput) -> str:
        output = io.StringIO()
        vendor_names = self._get_vendor_names(comparison)

        writer = csv.writer(output)
        header = ["Feature", "Category"] + vendor_names
        writer.writerow(header)

        for row in comparison.comparison_table:
            cells = [row.feature, row.category or ""]
            for vendor in vendor_names:
                presence = row.vendor_presence.get(vendor, FeaturePresence.NOT_FOUND)
                cells.append("Supported" if presence == FeaturePresence.SUPPORTED else "Not Found")
            writer.writerow(cells)

        writer.writerow([])
        writer.writerow(["Executive Summary"])
        writer.writerow([comparison.executive_summary])

        return output.getvalue()

    def export_excel(self, comparison: ComparisonAgentOutput) -> bytes:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill

        wb = Workbook()

        ws = wb.active
        ws.title = "Comparison"
        vendor_names = self._get_vendor_names(comparison)

        header = ["Feature", "Category"] + vendor_names
        ws.append(header)
        for cell in ws[1]:
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")

        for row in comparison.comparison_table:
            cells = [row.feature, row.category or ""]
            for vendor in vendor_names:
                presence = row.vendor_presence.get(vendor, FeaturePresence.NOT_FOUND)
                cells.append("✔" if presence == FeaturePresence.SUPPORTED else "✖")
            ws.append(cells)

        ws2 = wb.create_sheet("Evidence")
        ws2.append(["Feature", "Vendor", "Quote", "Document", "Page", "Section", "URL", "Confidence"])
        for ev in comparison.evidence_table:
            ws2.append([
                ev.feature_name, ev.vendor, ev.supporting_quote,
                ev.source_document, ev.page_number or "", ev.section or "",
                ev.url or "", ev.confidence,
            ])

        ws3 = wb.create_sheet("Statistics")
        stats = comparison.statistics
        ws3.append(["Metric", "Value"])
        ws3.append(["Total Features", stats.total_features])
        ws3.append(["Common Features", len(stats.common_features)])
        for vendor, count in stats.unique_features.items():
            ws3.append([f"Unique Features ({vendor})", count])
        for vendor, cov in stats.vendor_coverage.items():
            ws3.append([f"Coverage ({vendor})", f"{cov:.1%}"])

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    def export_markdown(self, comparison: ComparisonAgentOutput) -> str:
        vendor_names = self._get_vendor_names(comparison)
        lines = [
            "# Feature Comparison Battle Card",
            "",
            "## Executive Summary",
            comparison.executive_summary,
            "",
            "## Feature Comparison Table",
            "",
        ]

        header = "| Feature | " + " | ".join(vendor_names) + " |"
        sep = "|---|" + "|".join(["---"] * len(vendor_names)) + "|"
        lines.extend([header, sep])

        for row in comparison.comparison_table:
            cells = [row.feature]
            for vendor in vendor_names:
                presence = row.vendor_presence.get(vendor, FeaturePresence.NOT_FOUND)
                cells.append("✔" if presence == FeaturePresence.SUPPORTED else "✖")
            lines.append("| " + " | ".join(cells) + " |")

        lines.extend(["", "## Evidence Table", ""])
        lines.append("| Feature | Vendor | Quote | Source | Page |")
        lines.append("|---|---|---|---|---|")
        for ev in comparison.evidence_table:
            quote = ev.supporting_quote[:100] + "..." if len(ev.supporting_quote) > 100 else ev.supporting_quote
            lines.append(
                f"| {ev.feature_name} | {ev.vendor} | {quote} | {ev.source_document} | {ev.page_number or 'N/A'} |"
            )

        lines.extend(["", "## Statistics", ""])
        stats = comparison.statistics
        lines.append(f"- Total Features: {stats.total_features}")
        lines.append(f"- Common Features: {len(stats.common_features)}")
        for vendor, count in stats.unique_features.items():
            lines.append(f"- Unique to {vendor}: {count}")

        return "\n".join(lines)

    def export_pdf(self, comparison: ComparisonAgentOutput) -> bytes:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter, landscape
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=landscape(letter))
        styles = getSampleStyleSheet()
        elements: list[Any] = []

        elements.append(Paragraph("Feature Comparison Battle Card", styles["Title"]))
        elements.append(Spacer(1, 12))
        elements.append(Paragraph(comparison.executive_summary, styles["Normal"]))
        elements.append(Spacer(1, 20))

        vendor_names = self._get_vendor_names(comparison)
        table_data = [["Feature"] + vendor_names]
        for row in comparison.comparison_table:
            cells = [row.feature]
            for vendor in vendor_names:
                presence = row.vendor_presence.get(vendor, FeaturePresence.NOT_FOUND)
                cells.append("Yes" if presence == FeaturePresence.SUPPORTED else "No")
            table_data.append(cells)

        t = Table(table_data)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4472C4")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ]))
        elements.append(t)

        doc.build(elements)
        return buf.getvalue()

    def _get_vendor_names(self, comparison: ComparisonAgentOutput) -> list[str]:
        if comparison.vendor_summaries:
            return [vs.vendor_name for vs in comparison.vendor_summaries]
        names: set[str] = set()
        for row in comparison.comparison_table:
            names.update(row.vendor_presence.keys())
        return sorted(names)
