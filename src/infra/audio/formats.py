from __future__ import annotations

import json

from .transcribe import Segment, Transcript


def format_timestamp(seconds: float, separator: str = ".") -> str:
    total = max(0, round(seconds * 1000))
    hours, remainder = divmod(total, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02}{separator}{millis:03}"


def render_txt(transcript: Transcript, timestamps: bool = False) -> str:
    if not timestamps:
        return transcript.text + ("\n" if transcript.text else "")
    lines = [
        f"[{format_timestamp(segment.start)}] {segment.text}"
        for segment in transcript.segments
    ]
    return "\n".join(lines) + ("\n" if lines else "")


def _render_srt_segment(index: int, segment: Segment) -> str:
    start = format_timestamp(segment.start, ",")
    end = format_timestamp(segment.end, ",")
    return f"{index}\n{start} --> {end}\n{segment.text}\n"


def render_srt(transcript: Transcript) -> str:
    return "\n".join(
        _render_srt_segment(index, segment)
        for index, segment in enumerate(transcript.segments, start=1)
    )


def render_vtt(transcript: Transcript) -> str:
    blocks = ["WEBVTT"]
    for segment in transcript.segments:
        blocks.append(
            f"{format_timestamp(segment.start)} --> {format_timestamp(segment.end)}\n"
            f"{segment.text}"
        )
    return "\n\n".join(blocks) + "\n"


def render_json(transcript: Transcript) -> str:
    return json.dumps(transcript.to_dict(), ensure_ascii=False, indent=2) + "\n"


def render_jsonl(transcript: Transcript) -> str:
    lines = [
        json.dumps(
            {
                "start": segment.start,
                "end": segment.end,
                "text": segment.text,
                "language": transcript.language,
                "source": transcript.source,
            },
            ensure_ascii=False,
        )
        for segment in transcript.segments
    ]
    return "\n".join(lines) + ("\n" if lines else "")


def render(transcript: Transcript, output_format: str, timestamps: bool = False) -> str:
    if output_format == "txt":
        return render_txt(transcript, timestamps=timestamps)
    if output_format == "srt":
        return render_srt(transcript)
    if output_format == "vtt":
        return render_vtt(transcript)
    if output_format == "json":
        return render_json(transcript)
    if output_format == "jsonl":
        return render_jsonl(transcript)
    raise ValueError(f"unknown output format: {output_format}")
