"""test_ffmpeg_utils.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from ffmpeg_utils import check_ffmpeg, run_ffmpeg


def test_check_ffmpeg_returns_bool():
    """check_ffmpeg 应返回布尔值"""
    result = check_ffmpeg()
    assert isinstance(result, bool)
