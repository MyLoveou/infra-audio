# myloveou-infra-audio

从音频 / 视频提取文案。使用 `ffmpeg` 提取 16 kHz 单声道音频，再调用 `faster-whisper` 转写。

## 安装

基础包：

```powershell
.\install-infra.ps1 -Feature audio -Version v0.2.0
```

或源码安装：

```bash
pip install -e packages/infra-audio
pip install faster-whisper
```

`faster-whisper` 是可选依赖；不安装时只能使用 `doctor` 和 dry-run。

## 环境检查

```bash
infra-audio doctor
infra-audio doctor --strict
```

需要：

- `ffmpeg`
- `faster-whisper`

模型会在首次转写时由 faster-whisper 下载，可用 `--model-dir` 固定缓存目录。

## 单文件

```bash
infra-audio transcribe \
  --input video.mp4 \
  --output video.txt
```

输出 SRT：

```bash
infra-audio transcribe \
  --input video.mp4 \
  --output video.srt \
  --format srt
```

输出 JSON（包含 segments、语言、时长）：

```bash
infra-audio transcribe \
  --input audio.mp3 \
  --output audio.json \
  --format json
```

带时间戳的 TXT：

```bash
infra-audio transcribe \
  --input video.mp4 \
  --output video.txt \
  --timestamps
```

直接输出到 stdout：

```bash
infra-audio transcribe --input audio.mp3 --output -
```

## 批量

```bash
infra-audio batch \
  --input ./media \
  --output ./transcripts \
  --recursive \
  --format srt
```

输出文件名保持相对目录结构：

```text
media/a.mp4       → transcripts/a.srt
media/sub/b.mp4   → transcripts/sub/b.srt
```

## 参数

| 参数 | 说明 |
|---|---|
| `--model` | Whisper 模型，默认 `small` |
| `--language` | 语言代码，默认自动检测 |
| `--device` | `auto` / `cpu` / `cuda` |
| `--compute-type` | `auto` / `int8` / `float16` 等 |
| `--model-dir` | 模型缓存目录 |
| `--ffmpeg` | ffmpeg 可执行文件 |
| `--no-vad` | 关闭语音活动检测 |
| `--beam-size` | 解码 beam size，默认 5 |
| `--format` | `txt` / `srt` / `vtt` / `json` / `jsonl` |
| `--timestamps` | TXT 中包含时间戳 |
| `--force` | 覆盖已有输出 |
| `--dry-run` | 只显示计划 |

## 输出格式

- `txt`：纯文案，每段一行
- `srt`：标准字幕
- `vtt`：WebVTT
- `json`：完整元数据 + segments
- `jsonl`：每个 segment 一行 JSON

## 依赖边界

- 基础包只依赖 Python 标准库。
- `ffmpeg` 由系统提供。
- `faster-whisper` 通过 `[whisper]` extra 或手动安装。
- 不把模型权重打进 wheel。
- 首次使用会自动下载模型，耗时和磁盘占用取决于模型大小。
