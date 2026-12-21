import base64
import uuid

import requests

from src.assistant.config import (
    IMAGE_GENERATION_PROVIDER,
    IMAGE_GENERATION_API_KEY,
    IMAGE_GENERATION_MODEL,
    GENERATED_IMAGE_DIR,
)


def generate_image(
    prompt: str,
    size: str = "1024x1024",
    quality: str = "medium",
) -> dict:

    if not prompt or not prompt.strip():
        raise ValueError("Image prompt cannot be empty.")

    if len(prompt) > 4000:
        raise ValueError("Image prompt is too long.")

    if IMAGE_GENERATION_PROVIDER.lower() != "openai":
        raise RuntimeError(
            "Image generation is not configured. "
            "Set IMAGE_GENERATION_PROVIDER=openai "
            "and configure IMAGE_GENERATION_API_KEY."
        )

    if not IMAGE_GENERATION_API_KEY:
        raise RuntimeError(
            "Image generation API key is missing."
        )

    model = (
        IMAGE_GENERATION_MODEL
        or "gpt-image-2.5-flare"
    )

    response = requests.post(
        "https://api.openai.com/v1/images/generations",
        headers={
            "Authorization": (
                f"Bearer {IMAGE_GENERATION_API_KEY}"
            ),
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "prompt": prompt.strip(),
            "size": size,
            "quality": quality,
            "n": 1,
            "output_format": "png",
        },
        timeout=240,
    )

    response.raise_for_status()

    result = response.json()

    image_data = result["data"][0].get("b64_json")

    if not image_data:
        raise RuntimeError(
            "Image provider returned no image data."
        )

    image_bytes = base64.b64decode(
        image_data,
        validate=True,
    )

    if not image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        raise RuntimeError(
            "Image provider returned an invalid PNG."
        )

    filename = f"{uuid.uuid4().hex}.png"

    image_path = GENERATED_IMAGE_DIR / filename

    image_path.write_bytes(image_bytes)

    return {
        "success": True,
        "filename": filename,
        "image_url": f"/generated-images/{filename}",
        "model": model,
        "prompt": prompt,
        "message": "Image generated successfully.",
    }