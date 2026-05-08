"""test_fx_engine.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from fx_engine import render_text_pop, render_keyword_highlight, FxResult


def test_fx_result_fields():
    """FxResult 应有 path/type/duration 字段"""
    r = FxResult(path="/tmp/test.mp4", type="text_pop", duration=3)
    assert r.path == "/tmp/test.mp4"
    assert r.type == "text_pop"
    assert r.duration == 3


def test_render_text_pop_returns_fx_result():
    """render_text_pop 应返回 FxResult"""
    result = render_text_pop("3块", duration=3, width=1080, height=1920)
    assert isinstance(result, FxResult)


def test_render_keyword_highlight_returns_fx_result():
    """render_keyword_highlight 应返回 FxResult"""
    result = render_keyword_highlight("冻干粉", duration=3, width=1080, height=1920)
    assert isinstance(result, FxResult)
