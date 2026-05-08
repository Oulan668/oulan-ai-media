"""transcribe.py — Whisper 语音转录模块

使用 faster-whisper 将视频/音频转录为带时间戳的文字。
"""
import os
from dataclasses import dataclass, field


@dataclass
class TranscriptSegment:
    """转录片段"""
    index: int
    start: float  # 秒
    end: float    # 秒
    text: str


@dataclass
class TranscriptResult:
    """转录结果"""
    segments: list  # list[TranscriptSegment]
    full_text: str
    language: str
    duration: float  # 总时长（秒）


def transcribe_video(video_path, model_size="base", language="zh"):
    """将视频/音频转录为带时间戳的文字。

    参数:
        video_path: 视频或音频文件路径
        model_size: Whisper 模型大小 (tiny/base/small/medium/large-v3)
        language: 语言代码，默认 "zh"（中文）

    返回:
        TranscriptResult
    """
    if not os.path.isfile(video_path):
        raise FileNotFoundError(f"文件不存在: {video_path}")

    from faster_whisper import WhisperModel

    # CPU 推荐用 int8，GPU 用 float16
    try:
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
        compute_type = "float16" if device == "cuda" else "int8"
    except ImportError:
        device = "cpu"
        compute_type = "int8"

    model = WhisperModel(model_size, device=device, compute_type=compute_type)
    segments_iter, info = model.transcribe(
        video_path,
        language=language,
        beam_size=5,
        vad_filter=True,
    )

    segments = []
    full_parts = []
    for i, seg in enumerate(segments_iter):
        ts = TranscriptSegment(
            index=i + 1,
            start=round(seg.start, 2),
            end=round(seg.end, 2),
            text=seg.text.strip(),
        )
        segments.append(ts)
        full_parts.append(seg.text.strip())

    return TranscriptResult(
        segments=segments,
        full_text="\n".join(full_parts),
        language=info.language,
        duration=round(info.duration, 2),
    )


def transcript_to_timeline(result):
    """将转录结果转换为 editing_plan 可用的 timeline 格式。

    返回:
        list[dict]: 每个段落含 index/start/end/dialogue
    """
    timeline = []
    for seg in result.segments:
        timeline.append({
            "index": seg.index,
            "start": int(seg.start),
            "end": int(seg.end),
            "type": "a_roll",
            "shot": "",
            "dialogue": seg.text,
            "subtitle_style": "body",
            "broll_hint": None,
        })

    # 第一个段落设为 hook
    if timeline:
        timeline[0]["subtitle_style"] = "hook"

    return timeline


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else None
    if not path:
        print("用法: python transcribe.py <视频文件路径>")
        sys.exit(1)

    print(f"正在转录: {path}")
    result = transcribe_video(path)
    print(f"语言: {result.language}, 时长: {result.duration}秒")
    print(f"共 {len(result.segments)} 个片段")
    print()
    for seg in result.segments:
        print(f"  [{seg.start:6.1f}s - {seg.end:6.1f}s] {seg.text}")
