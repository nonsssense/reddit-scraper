from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import mm
from config.logger import logger
from datetime import datetime

log = logger('get_posts')



SIGNAL_COLORS = {
    'high':   colors.HexColor('#1a7340'),
    'medium': colors.HexColor('#b35c00'),
    'low':    colors.HexColor('#888888'),
}

class PDFservice:
    def __init__(self, cluster_data, output_path):
        self.output_path = output_path
        self.cluster_data = cluster_data
    def build_pdf(self):
        story = []
        log("Building PDF report...")

        doc = SimpleDocTemplate(
            self.output_path,
            pagesize=A4,
            rightMargin=20 * mm,
            leftMargin=20 * mm,
            topMargin=20 * mm,
            bottomMargin=20 * mm,
        )

        styles = getSampleStyleSheet()

        style_cover_title = ParagraphStyle(
            "CoverTitle",
            fontSize=28, leading=34, spaceAfter=8,
            textColor=colors.HexColor("#1a1a2e"), fontName="Helvetica-Bold"
        )

        style_cover_sub = ParagraphStyle(
            "CoverSub",
            fontSize=13, leading=18, spaceAfter=4,
            textColor=colors.HexColor("#555555"), fontName="Helvetica"
        )

        style_cluster_title = ParagraphStyle(
            "ClusterTitle",
            fontSize=18, leading=22, spaceBefore=6, spaceAfter=4,
            textColor=colors.HexColor("#1a1a2e"), fontName="Helvetica-Bold"
        )

        style_problem_title = ParagraphStyle(
            "ProblemTitle",
            fontSize=13, leading=17, spaceBefore=10, spaceAfter=3,
            textColor=colors.HexColor("#1a1a2e"), fontName="Helvetica-Bold"
        )

        style_label = ParagraphStyle(
            "Label",
            fontSize=9, leading=12, spaceAfter=1,
            textColor=colors.HexColor("#888888"), fontName="Helvetica-Bold"
        )

        style_body = ParagraphStyle(
            "Body",
            fontSize=10, leading=14, spaceAfter=6,
            textColor=colors.HexColor("#222222"), fontName="Helvetica"
        )

        style_signal = ParagraphStyle(
            "Signal",
            fontSize=9, leading=12, spaceAfter=8,
            fontName="Helvetica-Bold"
        )

        style_metrics = ParagraphStyle(
            "Metrics",
            fontSize=9, leading=13, spaceAfter=6,
            textColor=colors.HexColor("#555555"), fontName="Helvetica"
        )

        cluster_ids = [p["cluster_id"] for p in self.cluster_data if p.get("cluster_id")]

        story.append(Spacer(1, 60 * mm))
        story.append(Paragraph("Reddit Pain Point Analysis", style_cover_title))
        story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", style_cover_sub))
        story.append(Paragraph(f"Clusters analysed: {', '.join(str(c) for c in cluster_ids)}", style_cover_sub))
        story.append(PageBreak())

        for payload in self.cluster_data:
            cluster_id = payload['cluster_id']

            if not payload:
                log(f"Cluster {cluster_id}: no data → skipping")
                continue

            problems = payload.get("problems", [])
            log(f"Cluster {cluster_id}: {len(problems)} problems in PDF source")

            story.append(Paragraph(f"Cluster {cluster_id}", style_cluster_title))
            story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#1a1a2e"), spaceAfter=8))
            story.append(Paragraph(f"{len(problems)} identified problem(s)", style_cover_sub))
            story.append(Spacer(1, 4 * mm))

            for idx, p in enumerate(problems, 1):
                signal = str(p.get("signal_strength", "medium")).lower()
                sig_color = SIGNAL_COLORS.get(signal, colors.grey)

                story.append(Paragraph(f"{idx}. {p.get('title', '')}", style_problem_title))
                story.append(Paragraph(
                    f'<font color="{sig_color.hexval()}">● {signal.upper()} SIGNAL</font>',
                    style_signal
                ))

                m = p.get("signal_metrics", {}) if isinstance(p.get("signal_metrics"), dict) else {}
                metrics_text = (
                    f"Batch mentions: {m.get('batch_mentions', '—')}  |  "
                    f"Total mentions: {m.get('problem_mentions', '—')}  |  "
                    f"Unique docs: {m.get('unique_documents', '—')}"
                )
                story.append(Paragraph(metrics_text, style_metrics))

                fields = [
                    ("Description", "description"),
                    ("Context", "context"),
                    ("Who Is Affected", "who_is_affected"),
                    ("Current Solutions", "current_solutions"),
                    ("Why Solutions Fail", "why_solutions_fail"),
                    ("Evidence Summary", "evidence_summary"),
                ]

                for label, key in fields:
                    val = p.get(key)
                    if val:
                        story.append(Paragraph(label, style_label))
                        story.append(Paragraph(str(val), style_body))

                story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#dddddd"), spaceAfter=4))

            story.append(PageBreak())

        doc.build(story)
        log(f"PDF saved: {self.output_path}")