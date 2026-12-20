import uuid
import json
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from io import BytesIO
from app.database import get_db
from app.models import User, Project, DetectedParameters, AnalysisResult
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/api/projects", tags=["export"])


@router.get("/{project_id}/export/json")
async def export_json(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = await _get_owned_project_full(project_id, current_user.id, db)
    params = project.detected_parameters
    results = project.analysis_results

    report = {
        "project": {
            "id": str(project.id),
            "name": project.name,
            "source_filename": project.source_filename,
            "file_type": project.file_type,
            "file_size_bytes": project.file_size_bytes,
            "known_center_freq_hz": project.known_center_freq,
            "known_sample_rate_sps": project.known_sample_rate,
            "notes": project.notes,
            "created_at": project.created_at.isoformat(),
        },
        "detected_parameters": {
            "sample_rate_estimate": params.sample_rate_estimate,
            "modulation_type": params.modulation_type,
            "modulation_confidence": params.modulation_confidence,
            "fec_type": params.fec_type,
            "fec_confidence": params.fec_confidence,
            "interleaving_type": params.interleaving_type,
            "interleaving_confidence": params.interleaving_confidence,
            "snr_db": params.snr_db,
            "center_freq_estimate_hz": params.center_freq_estimate,
            "signal_bandwidth_hz": params.signal_bandwidth,
            "symbol_rate_baud": params.symbol_rate,
        } if params else None,
        "analysis_results": [
            {
                "stage": r.stage,
                "result_data": r.result_data,
                "artifact_path": r.artifact_path,
                "created_at": r.created_at.isoformat(),
            }
            for r in results
        ],
    }

    json_bytes = json.dumps(report, indent=2).encode("utf-8")
    return StreamingResponse(
        BytesIO(json_bytes),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="iqwave_report_{project_id}.json"'},
    )


@router.get("/{project_id}/export/pdf")
async def export_pdf(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = await _get_owned_project_full(project_id, current_user.id, db)
    params = project.detected_parameters

    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        from reportlab.lib import colors

        buf = BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4)
        styles = getSampleStyleSheet()
        story = []

        story.append(Paragraph(f"IQ_Wave Analysis Report", styles["Title"]))
        story.append(Paragraph(f"Project: {project.name}", styles["Heading2"]))
        story.append(Spacer(1, 12))

        meta_data = [
            ["Field", "Value"],
            ["File", project.source_filename],
            ["Type", project.file_type.upper()],
            ["Size", f"{project.file_size_bytes:,} bytes" if project.file_size_bytes else "—"],
            ["Center Freq", f"{project.known_center_freq:,.0f} Hz" if project.known_center_freq else "Unknown"],
            ["Sample Rate", f"{project.known_sample_rate:,.0f} S/s" if project.known_sample_rate else "Unknown"],
        ]
        t = Table(meta_data)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B0E14")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ]))
        story.append(t)
        story.append(Spacer(1, 16))

        if params:
            story.append(Paragraph("Detected Parameters", styles["Heading2"]))
            param_data = [
                ["Parameter", "Value", "Confidence"],
                ["Sample Rate", f"{params.sample_rate_estimate:,.0f} S/s" if params.sample_rate_estimate else "—", "—"],
                ["Modulation", params.modulation_type or "—", f"{params.modulation_confidence*100:.0f}%" if params.modulation_confidence else "—"],
                ["FEC Scheme", params.fec_type or "—", f"{params.fec_confidence*100:.0f}%" if params.fec_confidence else "—"],
                ["Interleaving", params.interleaving_type or "—", f"{params.interleaving_confidence*100:.0f}%" if params.interleaving_confidence else "—"],
                ["SNR", f"{params.snr_db:.1f} dB" if params.snr_db else "—", "—"],
                ["Bandwidth", f"{params.signal_bandwidth:,.0f} Hz" if params.signal_bandwidth else "—", "—"],
                ["Symbol Rate", f"{params.symbol_rate:,.0f} Baud" if params.symbol_rate else "—", "—"],
            ]
            pt = Table(param_data)
            pt.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#151A24")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ]))
            story.append(pt)

        doc.build(story)
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="iqwave_report_{project_id}.pdf"'},
        )
    except ImportError:
        raise HTTPException(status_code=500, detail="reportlab not installed")


@router.get("/{project_id}/export/bits")
async def export_bits(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _get_owned_project_full(project_id, current_user.id, db)
    result = await db.execute(
        select(AnalysisResult).where(
            AnalysisResult.project_id == project_id,
            AnalysisResult.stage.in_(["fec", "demod"]),
        ).order_by(AnalysisResult.created_at.desc())
    )
    ar = result.scalar_one_or_none()
    if not ar or not ar.result_data or "bits" not in ar.result_data:
        raise HTTPException(status_code=404, detail="No decoded bitstream available")

    bits_str = ar.result_data["bits"]
    return StreamingResponse(
        BytesIO(bits_str.encode()),
        media_type="text/plain",
        headers={"Content-Disposition": f'attachment; filename="iqwave_bits_{project_id}.txt"'},
    )


async def _get_owned_project_full(project_id: uuid.UUID, user_id: uuid.UUID, db: AsyncSession):
    result = await db.execute(
        select(Project)
        .where(Project.id == project_id, Project.user_id == user_id)
        .options(
            selectinload(Project.detected_parameters),
            selectinload(Project.analysis_results),
        )
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project
