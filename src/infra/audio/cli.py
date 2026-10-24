from __future__ import annotations

import argparse
import importlib.util
import shutil
import sys
from pathlib import Path

from .errors import AudioError
from .formats import render
from .transcribe import AUDIO_EXTENSIONS, VIDEO_EXTENSIONS, Transcript, transcribe

FORMATS = ("txt", "srt", "vtt", "json", "jsonl")
MEDIA_EXTENSIONS = AUDIO_EXTENSIONS | VIDEO_EXTENSIONS


def _positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be >= 1")
    return number


def _add_transcribe_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--model", default="small", help="Whisper model, default small")
    parser.add_argument("--language", default=None, help="language code, default auto")
    parser.add_argument("--device", default="auto", help="auto, cpu, or cuda")
    parser.add_argument("--compute-type", default="auto", help="auto, int8, float16, ...")
    parser.add_argument("--model-dir", type=Path, help="Whisper model cache directory")
    parser.add_argument("--ffmpeg", default="ffmpeg", help="ffmpeg executable")
    parser.add_argument("--no-vad", action="store_true", help="disable voice activity detection")
    parser.add_argument("--beam-size", type=_positive_int, default=5)
    parser.add_argument("--format", choices=FORMATS, default="txt")
    parser.add_argument("--timestamps", action="store_true", help="include timestamps in txt")
    parser.add_argument("--force", action="store_true", help="overwrite existing output")
    parser.add_argument("--dry-run", action="store_true", help="print the plan only")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="infra-audio",
        description="Extract transcripts from audio and video with ffmpeg and faster-whisper.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    doctor = sub.add_parser("doctor", help="check ffmpeg and faster-whisper")
    doctor.add_argument("--strict", action="store_true", help="return non-zero when unavailable")

    one = sub.add_parser("transcribe", help="transcribe one audio or video file")
    one.add_argument("--input", required=True, type=Path)
    one.add_argument("--output", type=Path, help="output file, directory, or - for stdout")
    _add_transcribe_args(one)

    batch = sub.add_parser("batch", help="transcribe a directory")
    batch.add_argument("--input", required=True, type=Path)
    batch.add_argument("--output", required=True, type=Path)
    batch.add_argument("--recursive", action="store_true")
    _add_transcribe_args(batch)
    return parser


def _doctor(strict: bool) -> int:
    ffmpeg = shutil.which("ffmpeg")
    whisper = bool(importlib.util.find_spec("faster_whisper"))
    print(f"ffmpeg: {ffmpeg or 'unavailable'}")
    print(f"faster-whisper: {'available' if whisper else 'unavailable'}")
    if strict and (not ffmpeg or not whisper):
        return 1
    return 0


def _language(value: str | None) -> str | None:
    if not value or value.lower() == "auto":
        return None
    return value


def _transcribe_options(args: argparse.Namespace) -> dict:
    return {
        "model": args.model,
        "language": _language(args.language),
        "device": args.device,
        "compute_type": args.compute_type,
        "model_dir": args.model_dir,
        "ffmpeg": args.ffmpeg,
        "vad_filter": not args.no_vad,
        "beam_size": args.beam_size,
    }


def _output_path(source: Path, output: Path | None, output_format: str) -> Path | None:
    if output is None:
        return source.with_suffix(f".{output_format}")
    if output == Path("-"):
        return None
    if output.is_dir() or not output.suffix:
        output.mkdir(parents=True, exist_ok=True)
        return output / f"{source.stem}.{output_format}"
    return output


def _write_output(transcript: Transcript, output: Path | None, args: argparse.Namespace) -> None:
    text = render(transcript, args.format, timestamps=args.timestamps)
    if output is None:
        print(text, end="")
        return
    if output.exists() and not args.force:
        raise AudioError(f"output exists; use --force to overwrite: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8", newline="\n")
    print(
        f"[audio] {transcript.source} -> {output} "
        f"language={transcript.language or 'auto'} segments={len(transcript.segments)}"
    )


def _transcribe_one(args: argparse.Namespace) -> int:
    output = _output_path(args.input, args.output, args.format)
    if args.dry_run:
        print(f"input={args.input}")
        print(f"output={output or '<stdout>'}")
        print(f"format={args.format} model={args.model} language={args.language or 'auto'}")
        return 0
    transcript = transcribe(args.input, **_transcribe_options(args))
    _write_output(transcript, output, args)
    return 0


def _iter_media(root: Path, recursive: bool) -> list[Path]:
    iterator = root.rglob("*") if recursive else root.glob("*")
    return sorted(
        path
        for path in iterator
        if path.is_file() and path.suffix.lower() in MEDIA_EXTENSIONS
    )


def _batch(args: argparse.Namespace) -> int:
    if not args.input.is_dir():
        raise AudioError(f"input directory not found: {args.input}")
    args.output.mkdir(parents=True, exist_ok=True)
    files = _iter_media(args.input, args.recursive)
    if not files:
        raise AudioError(f"no supported audio/video found in {args.input}")

    failures = 0
    for source in files:
        relative = source.relative_to(args.input)
        output = args.output / relative.with_suffix(f".{args.format}")
        if args.dry_run:
            print(f"{source} -> {output}")
            continue
        try:
            transcript = transcribe(source, **_transcribe_options(args))
            _write_output(transcript, output, args)
        except (AudioError, RuntimeError) as exc:
            failures += 1
            print(f"[audio] failed {source}: {exc}", file=sys.stderr)
    print(f"[audio] done: {len(files) - failures} succeeded, {failures} failed")
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "doctor":
            return _doctor(args.strict)
        if args.command == "transcribe":
            return _transcribe_one(args)
        return _batch(args)
    except (AudioError, RuntimeError, ValueError) as exc:
        print(f"[audio] error: {exc}", file=sys.stderr)
        return 1
