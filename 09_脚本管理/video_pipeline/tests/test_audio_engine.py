"""test_audio_engine.py"""
import os
import sys
import pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from audio_engine import process_bgm, AudioResult
from ffmpeg_utils import check_ffmpeg

pytestmark = pytest.mark.skipif(not check_ffmpeg(), reason="ffmpeg not installed")


def test_process_bgm_returns_audio_result():
    """process_bgm 应返回 AudioResult"""
    result = process_bgm("/nonexistent/bgm.mp3", duration=60)
    assert isinstance(result, AudioResult)


def test_audio_result_fields():
    """AudioResult 应有 path/volume/fade_in/fade_out 字段"""
    r = AudioResult(path=None, volume=0.25, fade_in=2, fade_out=3)
    assert r.path is None
    assert r.volume == 0.25
    assert r.fade_in == 2
    assert r.fade_out == 3


def test_process_bgm_missing_file():
    """文件不存在时 path 应为 None"""
    result = process_bgm("/nonexistent/bgm.mp3", duration=60)
    assert result.path is None
