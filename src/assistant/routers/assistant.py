import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    HTTPException,
    UploadFile,
    File,
    Form,
)
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import text

from src.database.db import get_engine

from src.assistant.config import (
    ALLOWED_UPLOAD_EXTENSIONS,
    MAX_UPLOAD_SIZE_BYTES,
    DOCUMENT_DIR,
    IMAGE_DIR,
    REPORT_DIR,
    GENERATED_IMAGE_DIR,
)

from src.assistant.services.document_service import (
    analyse_uploaded_file,
    answer_document_question,
)

from src.assistant.services.dashboard_service import (
    generate_dashboard,
)

from src.assistant.services.voice_service import (
    detect_voice_command,
)

from src.assistant.services.image_service import (
    generate_image,
)

from src.assistant.services.report_service import (
    generate_report,
)

from src.assistant.services.alert_service import (
    create_alert_table,
    scan_supply_chain_alerts,
    get_alerts,
    configure_alert_settings,
    get_alert_settings,
    send_pending_alert_email,
)

from src.assistant.services.audit_service import (
    create_audit_table,
    log_activity,
    get_activity_logs,
)


router = APIRouter(
    prefix="/assistant",
    tags=["CHAINIQ AI Assistant"],
)


def database_rows(sql, params=None):
    with get_engine().connect() as conn:
        return [
            dict(row)
            for row in conn.execute(
                text(sql),
                params or {},
            ).mappings().all()
        ]


def verify_conversation(conversation_id):
    result = database_rows(
        """
        SELECT conversation_id
        FROM ai_conversations
        WHERE conversation_id = :id
        """,
        {"id": conversation_id},
    )

    if not result:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )


# --------------------------------------------------
# INITIALISE ASSISTANT TABLES
# --------------------------------------------------

@router.post("/initialise")
def initialise_assistant():
    try:
        create_audit_table()
        create_alert_table()

        return {
            "success": True,
            "message": "AI Assistant tables initialised.",
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# --------------------------------------------------
# FILE UPLOAD AND ANALYSIS
# --------------------------------------------------

@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    conversation_id: int | None = Form(None),
):

    if conversation_id is not None:
        verify_conversation(conversation_id)

    original_name = Path(
        file.filename or "uploaded_file"
    ).name

    extension = Path(original_name).suffix.lower()

    if extension not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file format: {extension}",
        )

    content = await file.read(
        MAX_UPLOAD_SIZE_BYTES + 1
    )

    if len(content) > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Uploaded file exceeds the size limit.",
        )

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty.",
        )

    file_id = uuid.uuid4().hex

    if extension in {".png", ".jpg", ".jpeg", ".webp"}:
        storage_dir = IMAGE_DIR
    else:
        storage_dir = DOCUMENT_DIR

    stored_name = f"{file_id}{extension}"
    file_path = storage_dir / stored_name

    try:
        file_path.write_bytes(content)

        extracted = analyse_uploaded_file(
            str(file_path)
        )

        if isinstance(extracted, dict):
            extracted_text = str(
                extracted.get("text", extracted)
            )
        else:
            extracted_text = str(extracted)

        with get_engine().begin() as conn:
            result = conn.execute(
                text("""
                    INSERT INTO ai_uploaded_files (
                        conversation_id,
                        original_filename,
                        stored_filename,
                        mime_type,
                        file_size,
                        extracted_text,
                        analysis_status
                    )
                    VALUES (
                        :conversation_id,
                        :original_filename,
                        :stored_filename,
                        :mime_type,
                        :file_size,
                        :extracted_text,
                        :status
                    )
                """),
                {
                    "conversation_id": conversation_id,
                    "original_filename": original_name,
                    "stored_filename": stored_name,
                    "mime_type": file.content_type or "application/octet-stream",
                    "file_size": len(content),
                    "extracted_text": extracted_text,
                    "status": "completed",
                },
            )

            database_file_id = result.lastrowid

        log_activity(
            action_type="file_upload",
            description=f"Uploaded {original_name}",
        )

        return {
            "success": True,
            "file_id": database_file_id,
            "filename": original_name,
            "size": len(content),
            "analysis_status": "completed",
            "extracted_text": extracted_text[:12000],
            "message": "File uploaded and analysed.",
        }

    except HTTPException:
        raise

    except Exception as exc:
        if file_path.exists():
            file_path.unlink()

        raise HTTPException(
            status_code=500,
            detail=f"File analysis failed: {str(exc)}",
        )


# --------------------------------------------------
# ASK QUESTIONS ABOUT UPLOADED FILES
# --------------------------------------------------

class FileQuestionIn(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        max_length=4000,
    )


@router.post("/files/{file_id}/ask")
def ask_file_question(
    file_id: int,
    body: FileQuestionIn,
):

    records = database_rows(
        """
        SELECT original_filename, extracted_text
        FROM ai_uploaded_files
        WHERE file_id = :id
        """,
        {"id": file_id},
    )

    if not records:
        raise HTTPException(
            status_code=404,
            detail="Uploaded file not found.",
        )

    document = records[0]

    try:
        answer = answer_document_question(
            body.question,
            document["extracted_text"] or "",
        )

        log_activity(
            action_type="document_question",
            description=f"Question asked about {document['original_filename']}",
        )

        return {
            "file_id": file_id,
            "filename": document["original_filename"],
            "question": body.question,
            "answer": answer,
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# --------------------------------------------------
# LIST UPLOADED FILES
# --------------------------------------------------

@router.get("/files")
def list_uploaded_files(
    conversation_id: int | None = None,
):

    if conversation_id is not None:
        verify_conversation(conversation_id)

    if conversation_id is None:
        records = database_rows("""
            SELECT file_id, original_filename, mime_type,
                   file_size, analysis_status, created_at
            FROM ai_uploaded_files
            ORDER BY created_at DESC
            LIMIT 100
        """)
    else:
        records = database_rows(
            """
            SELECT file_id, original_filename, mime_type,
                   file_size, analysis_status, created_at
            FROM ai_uploaded_files
            WHERE conversation_id = :id
            ORDER BY created_at DESC
            """,
            {"id": conversation_id},
        )

    return {"files": records}


# --------------------------------------------------
# DYNAMIC DASHBOARD GENERATION
# --------------------------------------------------

class DashboardRequest(BaseModel):
    request: str = Field(
        ...,
        min_length=2,
        max_length=1000,
    )


@router.post("/dashboard")
def create_dashboard(body: DashboardRequest):

    try:
        dashboard = generate_dashboard(
            body.request
        )

        log_activity(
            action_type="dashboard_generated",
            description=body.request,
        )

        return {
            "success": True,
            "type": "dashboard",
            "dashboard": dashboard,
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Dashboard generation failed: {str(exc)}",
        )


# --------------------------------------------------
# VOICE COMMAND PROCESSING
# --------------------------------------------------

class VoiceCommandIn(BaseModel):
    transcript: str = Field(
        ...,
        min_length=1,
        max_length=4000,
    )


@router.post("/voice/command")
def process_voice_command(body: VoiceCommandIn):

    try:
        result = detect_voice_command(
            body.transcript
        )

        log_activity(
            action_type="voice_command",
            description=body.transcript,
        )

        return result

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )


# --------------------------------------------------
# AI IMAGE GENERATION
# --------------------------------------------------

class ImageGenerationIn(BaseModel):
    prompt: str = Field(
        ...,
        min_length=3,
        max_length=4000,
    )

    size: str = "1024x1024"

    quality: str = "medium"


@router.post("/images/generate")
def create_generated_image(body: ImageGenerationIn):

    if body.size not in {
        "1024x1024",
        "1024x1536",
        "1536x1024",
    }:
        raise HTTPException(
            status_code=422,
            detail="Unsupported image size.",
        )

    try:
        result = generate_image(
            prompt=body.prompt,
            size=body.size,
            quality=body.quality,
        )

        log_activity(
            action_type="image_generated",
            description=body.prompt,
        )

        return result

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        )


# --------------------------------------------------
# IMAGE AND REPORT DOWNLOADS
# --------------------------------------------------

@router.get("/reports/{filename}")
def download_report(filename: str):

    if Path(filename).name != filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename.",
        )

    path = REPORT_DIR / filename

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Report not found.",
        )

    return FileResponse(
        path,
        filename=filename,
    )


@router.get("/images/{filename}")
def download_generated_image(filename: str):

    if Path(filename).name != filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename.",
        )

    path = GENERATED_IMAGE_DIR / filename

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Generated image not found.",
        )

    return FileResponse(
        path,
        media_type="image/png",
        filename=filename,
    )


# --------------------------------------------------
# REPORT GENERATION
# --------------------------------------------------

class ReportRequest(BaseModel):
    title: str = Field(
        default="Supply Chain Intelligence Report",
        max_length=200,
    )

    dashboard_type: str = "overview"

    output_format: str = "pdf"

    recommendations: list[str] = Field(
        default_factory=list,
    )


@router.post("/reports")
def create_report(body: ReportRequest):

    try:
        dashboard = generate_dashboard(
            body.dashboard_type
        )

        report = generate_report(
            title=body.title,
            data=dashboard,
            output_format=body.output_format,
            recommendations=body.recommendations,
        )

        log_activity(
            action_type="report_generated",
            description=f"{body.title} ({body.output_format})",
        )

        return report

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Report generation failed: {str(exc)}",
        )


# --------------------------------------------------
# AUTOMATIC SUPPLY CHAIN ALERTS
# --------------------------------------------------

@router.get("/alerts")
def list_alerts(limit: int = 100):

    try:
        return {
            "alerts": get_alerts(limit),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


@router.post("/alerts/scan")
def scan_alerts():

    try:
        result = scan_supply_chain_alerts()

        log_activity(
            action_type="alert_scan",
            description=f"Created {result['created_count']} alerts",
        )

        return result

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


class AlertSettingsIn(BaseModel):
    enabled: bool = False

    recipient_email: str = ""


@router.get("/alerts/settings")
def read_alert_settings():

    return get_alert_settings()


@router.post("/alerts/settings")
def update_alert_settings(body: AlertSettingsIn):

    try:
        result = configure_alert_settings(
            enabled=body.enabled,
            recipient_email=body.recipient_email,
        )

        log_activity(
            action_type="alert_settings_updated",
            description=f"Automatic alerts enabled: {body.enabled}",
        )

        return result

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )


@router.post("/alerts/send-pending")
def send_alert_email():

    try:
        return send_pending_alert_email()

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        )


# --------------------------------------------------
# AUDIT AND ACTIVITY HISTORY
# --------------------------------------------------

@router.get("/activity")
def assistant_activity(limit: int = 100):

    try:
        return {
            "activities": get_activity_logs(limit),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )