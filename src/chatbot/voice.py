import io
from faster_whisper import WhisperModel

_model = None


def transcribe(audio_bytes):
    global _model

    if _model is None:
        _model = WhisperModel(
            "base.en",
            device="cpu",
            compute_type="int8"
        )

    segments, _ = _model.transcribe(
        io.BytesIO(audio_bytes),
        language="en",
        beam_size=1,
        initial_prompt="Vendor 18, order 14, purchase order, ETA."
    )

    return " ".join(
        segment.text.strip() for segment in segments
    ).strip()