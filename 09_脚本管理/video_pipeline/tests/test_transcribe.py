"""test_transcribe.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
from transcribe import TranscriptSegment, TranscriptResult, transcript_to_timeline


def test_transcript_segment_fields():
    seg = TranscriptSegment(index=1, start=0.0, end=3.5, text="测试文字")
    assert seg.index == 1
    assert seg.start == 0.0
    assert seg.end == 3.5
    assert seg.text == "测试文字"


def test_transcript_result_fields():
    segs = [
        TranscriptSegment(1, 0.0, 3.0, "第一句"),
        TranscriptSegment(2, 3.0, 6.0, "第二句"),
    ]
    result = TranscriptResult(segments=segs, full_text="第一句\n第二句", language="zh", duration=6.0)
    assert len(result.segments) == 2
    assert result.language == "zh"


def test_transcript_to_timeline_basic():
    segs = [
        TranscriptSegment(1, 0.0, 3.5, "开场白"),
        TranscriptSegment(2, 3.5, 10.2, "正文内容"),
        TranscriptSegment(3, 10.2, 15.0, "结尾"),
    ]
    result = TranscriptResult(segments=segs, full_text="", language="zh", duration=15.0)
    timeline = transcript_to_timeline(result)

    assert len(timeline) == 3
    assert timeline[0]["index"] == 1
    assert timeline[0]["start"] == 0
    assert timeline[0]["end"] == 3
    assert timeline[0]["subtitle_style"] == "hook"
    assert timeline[1]["subtitle_style"] == "body"
    assert timeline[0]["dialogue"] == "开场白"
    assert timeline[0]["type"] == "a_roll"


def test_transcript_to_timeline_empty():
    result = TranscriptResult(segments=[], full_text="", language="zh", duration=0)
    timeline = transcript_to_timeline(result)
    assert timeline == []


def test_transcript_to_timeline_hook_first_only():
    """只有第一个段落是 hook"""
    segs = [
        TranscriptSegment(1, 0, 5, "a"),
        TranscriptSegment(2, 5, 10, "b"),
    ]
    result = TranscriptResult(segments=segs, full_text="", language="zh", duration=10)
    timeline = transcript_to_timeline(result)
    assert timeline[0]["subtitle_style"] == "hook"
    assert timeline[1]["subtitle_style"] == "body"


# 集成测试 — 需要 faster-whisper 模型
def test_transcribe_nonexistent_file():
    """不存在的文件应抛出 FileNotFoundError"""
    with pytest.raises(FileNotFoundError):
        from transcribe import transcribe_video
        transcribe_video("/nonexistent/video.mp4")


def test_transcribe_import():
    """faster-whisper 应可导入"""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        pytest.skip("faster-whisper 未安装")
