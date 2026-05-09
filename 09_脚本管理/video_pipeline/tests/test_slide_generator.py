"""test_slide_generator.py"""
import os
import sys
import pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from slide_generator import _render_slide_html, _build_full_html, SlideImage

SAMPLE_PLAN = {
    "meta": {"theme": "测试", "video_type": "oral", "duration": 20, "platforms": ["抖音"]},
    "timeline": [
        {"index": 1, "start": 0, "end": 5, "type": "a_roll", "dialogue": "冻干粉只要3块钱", "subtitle_style": "hook"},
        {"index": 2, "start": 5, "end": 10, "type": "a_roll", "dialogue": "原料成本；工艺成本；品控成本", "subtitle_style": "body"},
        {"index": 3, "start": 10, "end": 15, "type": "a_roll", "dialogue": "成本差了30倍", "subtitle_style": "data"},
        {"index": 4, "start": 15, "end": 20, "type": "a_roll", "dialogue": "想了解的私信我", "subtitle_style": "cta"},
    ],
    "audio": {"bgm_style": "轻节奏"},
    "publish": {"title": "测试", "description": "", "tags": []}
}


def test_render_hook_slide():
    seg = SAMPLE_PLAN["timeline"][0]
    content, style = _render_slide_html(seg)
    assert style == "hook"
    assert "3" in content
    assert "冻干粉" in content


def test_render_body_slide():
    seg = SAMPLE_PLAN["timeline"][1]
    content, style = _render_slide_html(seg)
    assert style == "body"
    assert "<li>" in content


def test_render_data_slide():
    seg = SAMPLE_PLAN["timeline"][2]
    content, style = _render_slide_html(seg)
    assert style == "data"
    assert "30" in content


def test_render_cta_slide():
    seg = SAMPLE_PLAN["timeline"][3]
    content, style = _render_slide_html(seg)
    assert style == "cta"
    assert "私信" in content


def test_build_full_html():
    content, style = _render_slide_html(SAMPLE_PLAN["timeline"][0])
    html = _build_full_html(content, style)
    assert "<!DOCTYPE html>" in html
    assert "hook" in html
    assert "冻干粉" in html


def test_slide_image_fields():
    s = SlideImage(path="/tmp/test.png", index=1, style="hook", duration=5)
    assert s.path == "/tmp/test.png"
    assert s.index == 1
