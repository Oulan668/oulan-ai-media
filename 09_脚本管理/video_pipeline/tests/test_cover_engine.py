"""test_cover_engine.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from cover_engine import generate_cover, CoverResult


def test_generate_cover_returns_cover_result():
    """无视频文件时应返回 CoverResult(path=None)"""
    result = generate_cover(
        video_path="/nonexistent/video.mp4",
        frame_sec=2,
        text="冻干粉成本\n不到3块？",
        platform="抖音",
    )
    assert isinstance(result, CoverResult)


def test_cover_result_fields():
    """CoverResult 应有 path/width/height/text 字段"""
    r = CoverResult(path="/tmp/cover.png", width=1080, height=1920, text="test")
    assert r.path == "/tmp/cover.png"
    assert r.width == 1080
    assert r.height == 1920


def test_generate_cover_platform_sizes():
    """不同平台应返回不同尺寸"""
    from cover_engine import COVER_SIZES
    assert COVER_SIZES["抖音"] == (1080, 1920)
    assert COVER_SIZES["B站"] == (1920, 1080)
    assert COVER_SIZES["小红书"] == (1080, 1440)
