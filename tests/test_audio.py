from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

from infra.audio.formats import (
    format_timestamp,
    render_json,
    render_jsonl,
    render_srt,
    render_txt,
    render_vtt,
)
from infra.audio.transcribe import Segment, Transcript, transcribe


def sample_transcript() -> Transcript:
    return Transcript(
        source="demo.mp4",
        language="zh",
        duration=3.5,
        model="small",
        segments=(
            Segment(0.0, 1.5, "第一句"),
            Segment(1.5, 3.5, "第二句"),
        ),
    )


def test_format_timestamp() -> None:
    assert format_timestamp(0) == "00:00:00.000"
    assert format_timestamp(65.1234) == "00:01:05.123"
    assert format_timestamp(3661.5, ",") == "01:01:01,500"


def test_text_and_subtitle_formats() -> None:
    transcript = sample_transcript()

    assert render_txt(transcript) == "第一句\n第二句\n"
    assert render_txt(transcript, timestamps=True).splitlines()[0] == "[00:00:00.000] 第一句"
    assert render_srt(transcript).startswith("1\n00:00:00,000 --> 00:00:01,500\n第一句")
    assert render_vtt(transcript).startswith("WEBVTT\n\n00:00:00.000 --> 00:00:01.500")
    assert json.loads(render_json(transcript))["language"] == "zh"
    assert json.loads(render_jsonl(transcript).splitlines()[0])["text"] == "第一句"


def test_transcribe_with_fake_whisper(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = tmp_path / "input.mp4"
    source.write_bytes(b"media")

    class FakeSegment:
        start = 0.0
        end = 1.25
        text = " 测试文案 "

    class FakeInfo:
        language = "zh"
        duration = 1.25

    class FakeWhisper:
        def transcribe(self, *args, **kwargs):
            return [FakeSegment()], FakeInfo()

    module = importlib.import_module("infra.audio.transcribe")
    monkeypatch.setattr(module, "_load_model", lambda *args: FakeWhisper())
    monkeypatch.setattr(
        module,
        "extract_audio",
        lambda source, target, ffmpeg: target.write_bytes(b"wav"),
    )

    result = transcribe(source, language="zh")

    assert result.language == "zh"
    assert result.duration == 1.25
    assert result.segments == (Segment(0.0, 1.25, "测试文案"),)
    assert result.text == "测试文案"
