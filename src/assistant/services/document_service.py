import base64
import io
import json
from pathlib import Path

import pandas as pd
import requests

from docx import Document
from pypdf import PdfReader

from src.assistant.config import (
    OLLAMA_URL,
    OLLAMA_VISION_MODEL,
)


SUPPORTED_DOCUMENTS = {
    ".pdf",
    ".docx",
    ".txt",
    ".csv",
    ".xlsx",
    ".xls",
}

SUPPORTED_IMAGES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
}


def extract_pdf(file_path: Path) -> str:
    reader = PdfReader(str(file_path))

    pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        content = page.extract_text() or ""

        if content.strip():
            pages.append(
                f"PAGE {page_number}\n{content}"
            )

    return "\n\n".join(pages)


def extract_docx(file_path: Path) -> str:
    document = Document(str(file_path))

    paragraphs = [
        paragraph.text
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    ]

    table_text = []

    for table in document.tables:
        for row in table.rows:
            table_text.append(
                " | ".join(cell.text for cell in row.cells)
            )

    return "\n".join(paragraphs + table_text)


def extract_text(file_path: Path) -> str:
    extension = file_path.suffix.lower()

    if extension == ".pdf":
        return extract_pdf(file_path)

    if extension == ".docx":
        return extract_docx(file_path)

    if extension == ".txt":
        return file_path.read_text(
            encoding="utf-8",
            errors="replace",
        )

    if extension == ".csv":
        dataframe = pd.read_csv(file_path)
        return dataframe.to_string(index=False)

    if extension in {".xlsx", ".xls"}:
        sheets = pd.read_excel(
            file_path,
            sheet_name=None,
        )

        results = []

        for sheet_name, dataframe in sheets.items():
            results.append(
                f"SHEET: {sheet_name}\n"
                f"{dataframe.to_string(index=False)}"
            )

        return "\n\n".join(results)

    raise ValueError(
        f"Unsupported document format: {extension}"
    )


def analyse_image(file_path: Path) -> str:
    image_data = base64.b64encode(
        file_path.read_bytes()
    ).decode("utf-8")

    response = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": OLLAMA_VISION_MODEL,
            "stream": False,
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "Analyse this uploaded image. "
                        "Describe its visible contents, "
                        "extract readable text, and identify "
                        "any supply-chain information such as "
                        "invoices, shipment documents, purchase "
                        "orders, labels, or product details. "
                        "Do not invent information."
                    ),
                    "images": [image_data],
                }
            ],
        },
        timeout=600,
    )

    response.raise_for_status()

    result = response.json()

    return result.get(
        "message", {}
    ).get("content", "")


def analyse_uploaded_file(file_path: str) -> dict:
    """
    Extract text or analyse an image.

    Returns extracted content and file metadata.
    """

    path = Path(file_path)

    if not path.exists() or not path.is_file():
        raise FileNotFoundError(
            "Uploaded file does not exist."
        )

    extension = path.suffix.lower()

    if extension in SUPPORTED_DOCUMENTS:
        extracted_text = extract_text(path)
        content_type = "document"

    elif extension in SUPPORTED_IMAGES:
        extracted_text = analyse_image(path)
        content_type = "image"

    else:
        raise ValueError(
            f"Unsupported file extension: {extension}"
        )

    return {
        "filename": path.name,
        "file_type": content_type,
        "extension": extension,
        "file_size": path.stat().st_size,
        "extracted_text": extracted_text,
        "processed": True,
    }


def answer_document_question(
    question: str,
    document_text: str,
) -> str:
    """
    Ask Ollama a question using extracted document content.
    """

    if not document_text.strip():
        raise ValueError(
            "The document contains no extractable text."
        )

    prompt = f"""
You are CHAINIQ, a supply-chain document intelligence assistant.

Answer the user's question using only the supplied document.

Rules:
1. Do not invent information.
2. Clearly identify missing information.
3. Extract relevant dates, amounts, quantities, vendors,
   purchase orders and shipment details when available.
4. Distinguish document facts from recommendations.

DOCUMENT CONTENT:
{document_text[:6000]}

USER QUESTION:
{question}
"""

    response = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": "llama3.2:3b",
            "stream": False,
            "messages": [
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
        },
        timeout=600,
    )

    response.raise_for_status()

    result = response.json()

    return result.get(
        "message", {}
    ).get("content", "")
