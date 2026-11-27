"""Generate a concise ReportLab PDF assessment summary for GET /sessions/{id}/summary.pdf."""

from __future__ import annotations

import io
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


def render_session_summary_pdf(session_record: Any, athlete: Any) -> bytes:
    """Create a pseudonymized, non-diagnostic PDF summary of a CMJ session."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 22 * mm

    c.setFont("Helvetica-Bold", 15)
    c.drawString(20 * mm, y, "AthleteLens AI — Session Assessment Summary")
    y -= 8 * mm

    c.setFont("Helvetica", 10)
    c.drawString(20 * mm, y, f"Pseudonym ID: {athlete.pseudonym_id}   |   Sport: {athlete.sport}   |   Age Category: {athlete.age_category}")
    y -= 6 * mm
    c.drawString(20 * mm, y, f"Session ID: {session_record.id}   |   Protocol: {session_record.protocol_version}")
    y -= 6 * mm
    c.drawString(20 * mm, y, f"Recorded At: {session_record.recorded_at.isoformat()}   |   Quality Status: {session_record.quality_status or 'pending'}")
    y -= 10 * mm

    c.setFont("Helvetica-Bold", 12)
    c.drawString(20 * mm, y, "Measured Metrics (2D Side-View Pilot)")
    y -= 7 * mm
    c.setFont("Helvetica", 10)
    for m in session_record.metrics:
        val_txt = f"{m.value:.2f} {m.units}" if m.value is not None else "withheld"
        unc_txt = f" (+/- {m.uncertainty:.2f} {m.units})" if m.uncertainty is not None else ""
        frames_txt = f" | evidence frames: {m.evidence_frames}" if m.evidence_frames else ""
        c.drawString(24 * mm, y, f"- {m.metric_id}: {val_txt}{unc_txt} [{m.quality_status}]{frames_txt}")
        y -= 6 * mm

    y -= 5 * mm
    c.setFont("Helvetica-Bold", 12)
    c.drawString(20 * mm, y, "Review Flags & Evidence")
    y -= 7 * mm
    c.setFont("Helvetica", 10)
    if not session_record.flags:
        c.drawString(24 * mm, y, "- No review flags generated for this session.")
        y -= 6 * mm
    else:
        for fl in session_record.flags:
            c.drawString(
                24 * mm,
                y,
                f"- {fl.rubric_id} v{fl.rubric_version}: {fl.result} (status: {fl.status}) | frames: {fl.evidence_frames}",
            )
            y -= 6 * mm

    y -= 10 * mm
    c.setFont("Helvetica-Oblique", 9)
    c.drawString(
        20 * mm,
        y,
        "Limitations: Single-camera 2D pose measurements are not 3D lab biomechanics or medical/injury advice.",
    )
    y -= 5 * mm
    c.drawString(
        20 * mm,
        y,
        "Coaches retain sole authority over interpretation, intervention, and training decisions.",
    )

    c.showPage()
    c.save()
    return buf.getvalue()
