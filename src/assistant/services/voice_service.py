import re
from typing import Any


DASHBOARD_COMMANDS = (
    "generate dashboard",
    "create dashboard",
    "show dashboard",
    "build dashboard",
    "display dashboard",
)

REPORT_COMMANDS = (
    "generate report",
    "create report",
    "export report",
    "download report",
)

ALERT_COMMANDS = (
    "show alerts",
    "check alerts",
    "show notifications",
)


def normalise_voice_text(transcribed_text: str) -> str:
    """Clean browser speech-recognition output."""

    if not isinstance(transcribed_text, str):
        raise ValueError("Voice input must be text.")

    cleaned = re.sub(
        r"\s+",
        " ",
        transcribed_text
    ).strip()

    if not cleaned:
        raise ValueError("No speech was recognised.")

    return cleaned


def detect_voice_command(transcribed_text: str) -> dict[str, Any]:
    """
    Convert speech-recognition text into a supported
    application command.

    Actual speech recognition runs in the browser.
    """

    message = normalise_voice_text(transcribed_text)
    lowered = message.lower()

    if any(command in lowered for command in DASHBOARD_COMMANDS):
        action = "generate_dashboard"

    elif any(command in lowered for command in REPORT_COMMANDS):
        action = "generate_report"

    elif any(command in lowered for command in ALERT_COMMANDS):
        action = "show_alerts"

    else:
        action = "chat"

    return {
        "original_text": transcribed_text,
        "normalised_text": message,
        "action": action,
        "is_command": action != "chat",
    }


def prepare_voice_response(text: str) -> dict[str, Any]:
    """
    Prepare an assistant response for browser speech synthesis.

    The frontend will use the Web Speech API to speak it.
    """

    if not isinstance(text, str):
        raise ValueError("Response must be text.")

    return {
        "text": text.strip(),
        "speech_ready": bool(text.strip()),
    }