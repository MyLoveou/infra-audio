from __future__ import annotations

import subprocess
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .errors import AudioError

AUDIO_EXTENSIONS = {
    ".aac",
    ".flac",
    ".m4a",
    ".mp3",
    ".ogg",
    ".opus",
    ".wav",
    ".wma",
}
VIDEO_EXTENSIONS = {
    ".3gp",
    ".avi",
    ".flv",
    ".m4v",
    ".mkv",
    ".mov",
    ".mp4",
    ".mpeg",
    ".mpg",
    ".ts",
    ".webm",
}


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class Transcript:
    source: str
    language: str
    duration: float
    model: str
    segments: tuple[Segment, ...]

    @property
    def text(self) -> str:
        return "\n".join(segment.text for segment in self.segments if segment.text)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["segments"] = [asdict(segment) for segment in self.segments]
        data["text"] = self.text
        return data


def extract_audio(
    source: Path,
    target: Path,
    ffmpeg: str = "ffmpeg",
) -> None:
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(source),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        str(target),
    ]
    try:
        result = subprocess.run(command, check=False, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise AudioError(f"ffmpeg not found: {ffmpeg}") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise AudioError(f"ffmpeg failed with exit code {result.returncode}: {detail}")


def _load_model(
    model: str,
    device: str,
    compute_type: str,
    model_dir: Path | None,
):
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise AudioError(
            "faster-whisper is not installed; run: pip install faster-whisper"
        ) from exc

    resolved_device = "cpu" if device == "auto" else device
    kwargs: dict[str, Any] = {"device": resolved_device}
    if compute_type not in ("", "auto", "default"):
        kwargs["compute_type"] = compute_type
    if model_dir:
        kwargs["download_root"] = str(model_dir)
    return WhisperModel(model, **kwargs)


def transcribe(
    source: Path,
    model: str = "small",
    language: str | None = None,
    device: str = "auto",
    compute_type: str = "auto",
    model_dir: Path | None = None,
    ffmpeg: str = "ffmpeg",
    vad_filter: bool = True,
    beam_size: int = 5,
) -> Transcript:
    if not source.is_file():
        raise AudioError(f"input file not found: {source}")
    if beam_size < 1:
        raise AudioError("beam_size must be >= 1")

    whisper = _load_model(model, device, compute_type, model_dir)
    with tempfile.TemporaryDirectory(prefix="infra-audio-") as temporary:
        wav = Path(temporary) / "audio.wav"
        extract_audio(source, wav, ffmpeg=ffmpeg)
        try:
            raw_segments, info = whisper.transcribe(
                str(wav),
                language=language,
                vad_filter=vad_filter,
                beam_size=beam_size,
            )
            segments = tuple(
                Segment(float(item.start), float(item.end), item.text.strip())
                for item in raw_segments
            )
        except Exception as exc:
            raise AudioError(f"transcription failed: {exc}") from exc

    duration = float(getattr(info, "duration", 0.0) or 0.0)
    if not duration and segments:
        duration = segments[-1].end
    return Transcript(
        source=str(source),
        language=str(getattr(info, "language", language or "") or ""),
        duration=duration,
        model=model,
        segments=segments,
    )
