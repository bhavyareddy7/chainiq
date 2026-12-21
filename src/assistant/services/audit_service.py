from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import text

from src.database.db import get_engine


def create_audit_table():
    """Create the audit log table if it does not exist."""

    sql = """
    CREATE TABLE IF NOT EXISTS ai_audit_logs (
        audit_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        user_id VARCHAR(100) DEFAULT NULL,
        conversation_id BIGINT DEFAULT NULL,
        action_type VARCHAR(100) NOT NULL,
        description TEXT,
        resource_type VARCHAR(100) DEFAULT NULL,
        resource_id VARCHAR(150) DEFAULT NULL,
        status VARCHAR(30) DEFAULT 'success',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_audit_action (action_type),
        INDEX idx_audit_created (created_at),
        INDEX idx_audit_conversation (conversation_id)
    )
    """

    with get_engine().begin() as conn:
        conn.execute(text(sql))


def log_activity(
    action_type: str,
    description: str,
    user_id: Optional[str] = None,
    conversation_id: Optional[int] = None,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    status: str = "success",
):
    """Save an application activity to MySQL."""

    try:
        with get_engine().begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO ai_audit_logs (
                        user_id,
                        conversation_id,
                        action_type,
                        description,
                        resource_type,
                        resource_id,
                        status
                    )
                    VALUES (
                        :user_id,
                        :conversation_id,
                        :action_type,
                        :description,
                        :resource_type,
                        :resource_id,
                        :status
                    )
                """),
                {
                    "user_id": user_id,
                    "conversation_id": conversation_id,
                    "action_type": action_type,
                    "description": description,
                    "resource_type": resource_type,
                    "resource_id": resource_id,
                    "status": status,
                },
            )

    except Exception:
        # Audit failures must not crash the main application.
        # The error can be logged by the application logger.
        return False

    return True


def get_activity_logs(limit: int = 100):
    """Retrieve recent audit activities."""

    limit = max(1, min(limit, 500))

    with get_engine().connect() as conn:
        result = conn.execute(
            text("""
                SELECT
                    audit_id,
                    user_id,
                    conversation_id,
                    action_type,
                    description,
                    resource_type,
                    resource_id,
                    status,
                    created_at
                FROM ai_audit_logs
                ORDER BY audit_id DESC
                LIMIT :limit
            """),
            {"limit": limit},
        )

        return [
            dict(row._mapping)
            for row in result
        ]