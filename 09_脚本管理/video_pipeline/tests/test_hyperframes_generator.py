"""test_hyperframes_generator.py — HyperFrames 项目生成测试"""
import os
import sys
import json
import pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from hyperframes_generator import generate_project

SAMPLE_PLAN = {
    "meta": {"theme": "测试HF", "video_type": "oral", "duration": 20, "platforms": ["抖音"]},
    "timeline": [
        {"index": 1, "start": 0, "end": 5, "type": "a_roll",
         "dialogue": "冻干粉只要3块钱", "subtitle_style": "hook",
         "slide_content": {
             "title": "冻干粉报价只要3块？",
             "subtitle": "成本拆解揭秘",
             "highlight_number": "3",
             "highlight_unit": "块钱"
         }},
        {"index": 2, "start": 5, "end": 10, "type": "a_roll",
         "dialogue": "烟酰胺浓度很重要", "subtitle_style": "body",
         "slide_content": {
             "title": "烟酰胺",
             "subtitle": "美白黄金成分",
             "points": [
                 {"icon": "🧪", "label": "有效浓度", "value": "2%-5%"},
                 {"icon": "✨", "label": "核心功效", "value": "抑制黑色素转运"},
             ]
         }},
        {"index": 3, "start": 10, "end": 15, "type": "a_roll",
         "dialogue": "我们做了3000个配方", "subtitle_style": "data",
         "slide_content": {
             "title": "配方积累",
             "number": "3000",
             "unit": "个配方",
             "desc": "8年积累的核心数据",
             "comparison": [
                 {"label": "欧兰", "value": "3000个"},
                 {"label": "行业平均", "value": "200个"}
             ]
         }},
        {"index": 4, "start": 15, "end": 20, "type": "a_roll",
         "dialogue": "想了解的私信我", "subtitle_style": "cta",
         "slide_content": {
             "title": "想拿最新报价单？",
             "button_text": "评论区扣「报价」",
             "scene_desc": "我把最新代工报价单私信发你"
         }},
    ],
    "audio": {"bgm_style": "轻节奏"},
    "publish": {"title": "测试", "description": "", "tags": []}
}


def test_generate_project_creates_files(tmp_path):
    """generate_project 应创建 index.html + compositions/"""
    project_dir = generate_project(SAMPLE_PLAN, output_dir=str(tmp_path / "hf_test"))
    assert os.path.isfile(os.path.join(project_dir, "index.html"))
    assert os.path.isdir(os.path.join(project_dir, "compositions"))
    # 每个 timeline 段落一个子组合
    for i in range(1, 5):
        scene_path = os.path.join(project_dir, "compositions", f"scene_{i:02d}.html")
        assert os.path.isfile(scene_path), f"缺少 {scene_path}"


def test_index_html_has_composition_attrs(tmp_path):
    """index.html 应包含 data-composition-id 和 data-duration"""
    project_dir = generate_project(SAMPLE_PLAN, output_dir=str(tmp_path / "hf_attrs"))
    with open(os.path.join(project_dir, "index.html"), "r", encoding="utf-8") as f:
        html = f.read()
    assert 'data-composition-id="main"' in html
    assert 'data-duration="20"' in html
    assert 'data-composition-src="compositions/scene_01.html"' in html


def test_scene_has_gsap_timeline(tmp_path):
    """子组合应包含 GSAP timeline 注册代码"""
    project_dir = generate_project(SAMPLE_PLAN, output_dir=str(tmp_path / "hf_gsap"))
    with open(os.path.join(project_dir, "compositions", "scene_01.html"), "r", encoding="utf-8") as f:
        html = f.read()
    assert "gsap.timeline" in html
    assert 'window.__timelines["scene-1"]' in html


def test_scene_has_content(tmp_path):
    """hook 场景应包含 highlight_number 内容"""
    project_dir = generate_project(SAMPLE_PLAN, output_dir=str(tmp_path / "hf_content"))
    with open(os.path.join(project_dir, "compositions", "scene_01.html"), "r", encoding="utf-8") as f:
        html = f.read()
    assert "3" in html
    assert "块钱" in html


def test_empty_timeline_raises(tmp_path):
    """空 timeline 应抛出 ValueError"""
    with pytest.raises(ValueError):
        generate_project({"meta": {}, "timeline": []}, output_dir=str(tmp_path / "hf_empty"))


def test_fallback_without_slide_content(tmp_path):
    """无 slide_content 时应回退到 dialogue 渲染"""
    plan = {
        "meta": {"theme": "回退测试"},
        "timeline": [
            {"index": 1, "start": 0, "end": 5, "type": "a_roll",
             "dialogue": "纯文本台词测试", "subtitle_style": "body"}
        ],
    }
    project_dir = generate_project(plan, output_dir=str(tmp_path / "hf_fallback"))
    with open(os.path.join(project_dir, "compositions", "scene_01.html"), "r", encoding="utf-8") as f:
        html = f.read()
    assert "纯文本台词测试" in html
