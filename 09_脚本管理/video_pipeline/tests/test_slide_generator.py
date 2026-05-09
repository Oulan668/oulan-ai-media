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


# ---- slide_content 精美内容测试 ----

def test_rich_hook_slide():
    """hook + slide_content 应渲染大数字 + 标题"""
    seg = {
        "subtitle_style": "hook",
        "dialogue": "你知道冻干粉只要3块钱吗",
        "slide_content": {
            "title": "冻干粉报价只要3块？",
            "subtitle": "成本拆解揭秘",
            "highlight_number": "3",
            "highlight_unit": "块钱"
        }
    }
    content, style = _render_slide_html(seg)
    assert style == "hook"
    assert "3" in content
    assert "big-number" in content
    assert "冻干粉报价" in content
    assert "hook-title" in content


def test_rich_body_slide():
    """body + slide_content 应渲染成分卡片"""
    seg = {
        "subtitle_style": "body",
        "dialogue": "烟酰胺浓度很重要",
        "slide_content": {
            "title": "烟酰胺",
            "subtitle": "美白黄金成分",
            "points": [
                {"icon": "🧪", "label": "有效浓度", "value": "2%-5%"},
                {"icon": "✨", "label": "核心功效", "value": "抑制黑色素转运"},
                {"icon": "⚠️", "label": "注意", "value": "浓度>5%可能刺激"}
            ]
        }
    }
    content, style = _render_slide_html(seg)
    assert style == "body"
    assert "ingredient-card" in content
    assert "烟酰胺" in content
    assert "2%-5%" in content
    assert "🧪" in content
    assert "icon-circle" in content


def test_rich_data_slide():
    """data + slide_content 应渲染对比表"""
    seg = {
        "subtitle_style": "data",
        "dialogue": "我们做了3000个配方",
        "slide_content": {
            "title": "配方积累",
            "number": "3000",
            "unit": "个配方",
            "desc": "8年积累的核心数据",
            "comparison": [
                {"label": "欧兰", "value": "3000个"},
                {"label": "行业平均", "value": "200个"}
            ]
        }
    }
    content, style = _render_slide_html(seg)
    assert style == "data"
    assert "data-value" in content
    assert "3000" in content
    assert "comparison-table" in content
    assert "comparison-row highlight" in content
    assert "欧兰" in content
    assert "行业平均" in content


def test_rich_cta_slide():
    """cta + slide_content 应渲染自定义按钮文字"""
    seg = {
        "subtitle_style": "cta",
        "dialogue": "想了解的评论区扣1",
        "slide_content": {
            "title": "想拿最新报价单？",
            "subtitle": "",
            "button_text": "评论区扣「报价」",
            "scene_desc": "我把最新代工报价单私信发你"
        }
    }
    content, style = _render_slide_html(seg)
    assert style == "cta"
    assert "评论区扣「报价」" in content
    assert "cta-title" in content
    assert "scene-desc" in content


def test_fallback_without_slide_content():
    """无 slide_content 时应回退到旧逻辑"""
    seg = {"subtitle_style": "body", "dialogue": "要点一；要点二；要点三"}
    content, style = _render_slide_html(seg)
    assert style == "body"
    assert "<li>" in content
    assert "ingredient-card" not in content
