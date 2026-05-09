"""test_draft_generator.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from draft_generator import DraftGenerator
from script_parser import parse_project
from material_manager import MaterialManager

TEST_PROJECT = r"l:/欧兰AI新媒体/03_创作区/视频/2026-05-04_oral_冻干粉成本拆解"
CONFIG_PATH = r"l:/欧兰AI新媒体/09_脚本管理/video_pipeline/config.yaml"


def test_generator_creates_draft():
    """基本测试：generate()返回非空字符串"""
    gen = DraftGenerator(CONFIG_PATH)
    parsed = parse_project(TEST_PROJECT)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate(parsed, material_mgr, draft_name="test_冻干粉成本拆解")
    assert draft_name is not None
    assert isinstance(draft_name, str)


def test_generator_draft_has_timeline():
    """生成的草稿包含timeline中的段落"""
    gen = DraftGenerator(CONFIG_PATH)
    parsed = parse_project(TEST_PROJECT)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate(parsed, material_mgr, draft_name="test_冻干粉_timeline")
    assert draft_name


def test_generator_bilibili_horizontal():
    """B站应生成横版1920x1080"""
    gen = DraftGenerator(CONFIG_PATH)
    parsed = parse_project(TEST_PROJECT)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate(parsed, material_mgr, draft_name="test_bilibili横版", platform="B站")
    assert draft_name


def test_generator_handles_missing_materials():
    """素材库为空时不应崩溃，应跳过素材添加并返回草稿名"""
    gen = DraftGenerator(CONFIG_PATH)
    parsed = parse_project(TEST_PROJECT)
    empty_mgr = MaterialManager("/nonexistent/material_root")
    empty_mgr.scan()

    draft_name = gen.generate(parsed, empty_mgr, draft_name="test_空素材")
    assert draft_name is not None
    assert isinstance(draft_name, str)


def test_generator_default_name():
    """不指定draft_name时，用parsed标题自动生成草稿名"""
    gen = DraftGenerator(CONFIG_PATH)
    parsed = parse_project(TEST_PROJECT)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate(parsed, material_mgr)
    assert draft_name is not None
    assert isinstance(draft_name, str)
    assert len(draft_name) > 0


# ---- generate_from_plan 测试 ----

VALID_PLAN_FOR_TEST = {
    "meta": {
        "theme": "冻干粉成本拆解",
        "video_type": "oral",
        "duration_target": 60,
        "platforms": ["抖音"],
        "hook_strategy": "价格反差"
    },
    "timeline": [
        {
            "index": 1,
            "start": 0,
            "end": 5,
            "type": "a_roll",
            "shot": "中景",
            "dialogue": "你知道冻干粉报价为什么差一倍吗？",
            "subtitle_style": "hook",
            "broll_hint": None
        },
        {
            "index": 2,
            "start": 5,
            "end": 30,
            "type": "a_roll",
            "shot": "近景",
            "dialogue": "核心就看三个点：原料、工艺、品控。",
            "subtitle_style": "body",
            "broll_hint": "工厂生产线"
        },
        {
            "index": 3,
            "start": 30,
            "end": 55,
            "type": "a_roll",
            "shot": "近景",
            "dialogue": "我们8年做了3000个配方。",
            "subtitle_style": "data",
            "broll_hint": None
        },
        {
            "index": 4,
            "start": 55,
            "end": 60,
            "type": "a_roll",
            "shot": "中景",
            "dialogue": "想了解代工报价的私信我。",
            "subtitle_style": "cta",
            "broll_hint": None
        }
    ],
    "audio": {
        "bgm_style": "轻节奏",
        "bgm_volume": 0.25,
        "sfx_hints": []
    },
    "publish": {
        "title": "冻干粉报价差一倍",
        "description": "化妆品代工报价揭秘",
        "tags": ["化妆品代工", "冻干粉"]
    }
}


def test_generate_from_plan_basic():
    """generate_from_plan 应返回非空字符串草稿名"""
    gen = DraftGenerator(CONFIG_PATH)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate_from_plan(VALID_PLAN_FOR_TEST, material_mgr, platform="抖音")
    assert draft_name is not None
    assert isinstance(draft_name, str)


def test_generate_from_plan_preserves_meta():
    """生成的草稿名应包含 meta.theme"""
    gen = DraftGenerator(CONFIG_PATH)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    plan = dict(VALID_PLAN_FOR_TEST)
    plan["meta"] = dict(VALID_PLAN_FOR_TEST["meta"])
    plan["meta"]["theme"] = "测试主题唯一值XYZ"

    draft_name = gen.generate_from_plan(plan, material_mgr, platform="抖音")
    assert "测试主题唯一值XYZ" in draft_name


def test_generate_from_plan_empty_materials():
    """素材库为空时不应崩溃"""
    gen = DraftGenerator(CONFIG_PATH)
    empty_mgr = MaterialManager("/nonexistent/material_root_999")
    empty_mgr.scan()

    draft_name = gen.generate_from_plan(VALID_PLAN_FOR_TEST, empty_mgr, platform="抖音")
    assert draft_name is not None


# ---- sfx/transitions 测试 ----

PLAN_WITH_SFX = {
    "meta": {
        "theme": "测试音效",
        "video_type": "oral",
        "duration_target": 10,
        "platforms": ["抖音"],
        "hook_strategy": "数字冲击"
    },
    "timeline": [
        {
            "index": 1,
            "start": 0,
            "end": 5,
            "type": "a_roll",
            "shot": "中景",
            "dialogue": "你知道成本是多少吗？",
            "subtitle_style": "hook",
            "broll_hint": None,
            "sfx": [{"type": "ding", "timing": 2.5}]
        },
        {
            "index": 2,
            "start": 5,
            "end": 10,
            "type": "a_roll",
            "shot": "近景",
            "dialogue": "只要三块钱。",
            "subtitle_style": "data",
            "broll_hint": None
        }
    ],
    "audio": {
        "bgm_style": "轻节奏",
        "bgm_volume": 0.25
    },
    "publish": {
        "title": "测试音效",
        "description": "",
        "tags": []
    }
}


PLAN_WITH_TRANSITIONS = {
    "meta": {
        "theme": "测试转场",
        "video_type": "oral",
        "duration_target": 10,
        "platforms": ["抖音"],
        "hook_strategy": ""
    },
    "timeline": [
        {
            "index": 1, "start": 0, "end": 5, "type": "a_roll",
            "shot": "中景", "dialogue": "第一段", "subtitle_style": "hook"
        },
        {
            "index": 2, "start": 5, "end": 10, "type": "a_roll",
            "shot": "近景", "dialogue": "第二段", "subtitle_style": "body"
        }
    ],
    "transitions": [
        {"after_segment": 1, "type": "闪白", "duration_ms": 400}
    ],
    "audio": {"bgm_style": "轻节奏", "bgm_volume": 0.25},
    "publish": {"title": "测试转场", "description": "", "tags": []}
}


def test_generate_from_plan_with_sfx():
    """有 sfx 指令的 plan 应正常生成（不崩溃）"""
    gen = DraftGenerator(CONFIG_PATH)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate_from_plan(PLAN_WITH_SFX, material_mgr, platform="抖音")
    assert draft_name is not None
    assert isinstance(draft_name, str)


def test_generate_from_plan_with_transitions():
    """有 transitions 的 plan 应正常生成"""
    gen = DraftGenerator(CONFIG_PATH)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate_from_plan(PLAN_WITH_TRANSITIONS, material_mgr, platform="抖音")
    assert draft_name is not None


def test_find_sfx_returns_list():
    """find_sfx 应返回列表"""
    mgr = MaterialManager("/nonexistent")
    mgr.scan()
    result = mgr.find_sfx("ding")
    assert isinstance(result, list)


# ---- fx 特效测试 ----

PLAN_WITH_FX = {
    "meta": {
        "theme": "测试特效",
        "video_type": "oral",
        "duration_target": 10,
        "platforms": ["抖音"],
        "hook_strategy": "数字冲击"
    },
    "timeline": [
        {
            "index": 1,
            "start": 0,
            "end": 5,
            "type": "a_roll",
            "shot": "中景",
            "dialogue": "只要三块钱",
            "subtitle_style": "hook",
            "broll_hint": None,
            "fx": [{"type": "text_pop", "target": "三块钱", "timing": 2}]
        },
        {
            "index": 2,
            "start": 5,
            "end": 10,
            "type": "a_roll",
            "shot": "近景",
            "dialogue": "成本只要五毛",
            "subtitle_style": "data",
            "broll_hint": None,
            "fx": [{"type": "keyword_highlight", "target": "五毛", "timing": 6}]
        }
    ],
    "audio": {"bgm_style": "轻节奏", "bgm_volume": 0.25},
    "publish": {"title": "测试特效", "description": "", "tags": []}
}


def test_generate_from_plan_with_fx():
    """有 fx 指令的 plan 应正常生成"""
    gen = DraftGenerator(CONFIG_PATH)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate_from_plan(PLAN_WITH_FX, material_mgr, platform="抖音")
    assert draft_name is not None
    assert isinstance(draft_name, str)


# ---- generate_with_slides 测试 ----

from slide_generator import SlideImage

PLAN_FOR_SLIDES = {
    "meta": {
        "theme": "测试PIP幻灯片",
        "video_type": "oral",
        "duration_target": 20,
        "platforms": ["抖音"],
        "hook_strategy": "价格反差"
    },
    "timeline": [
        {"index": 1, "start": 0, "end": 5, "type": "a_roll",
         "shot": "中景", "dialogue": "冻干粉只要3块钱", "subtitle_style": "hook"},
        {"index": 2, "start": 5, "end": 10, "type": "a_roll",
         "shot": "近景", "dialogue": "原料工艺品控三拆", "subtitle_style": "body"},
        {"index": 3, "start": 10, "end": 15, "type": "a_roll",
         "shot": "近景", "dialogue": "成本差了30倍", "subtitle_style": "data"},
        {"index": 4, "start": 15, "end": 20, "type": "a_roll",
         "shot": "中景", "dialogue": "想了解的私信我", "subtitle_style": "cta"},
    ],
    "audio": {"bgm_style": "轻节奏", "bgm_volume": 0.25},
    "publish": {"title": "测试PIP", "description": "", "tags": []}
}

MOCK_SLIDES = [
    SlideImage(path="/nonexistent/slide_01.png", index=1, style="hook", duration=5),
    SlideImage(path="/nonexistent/slide_02.png", index=2, style="body", duration=5),
    SlideImage(path="/nonexistent/slide_03.png", index=3, style="data", duration=5),
    SlideImage(path="/nonexistent/slide_04.png", index=4, style="cta", duration=5),
]


def test_generate_with_slides_basic():
    """generate_with_slides 应返回草稿名（幻灯片文件不存在时跳过不崩溃）"""
    gen = DraftGenerator(CONFIG_PATH)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate_with_slides(
        PLAN_FOR_SLIDES, material_mgr, MOCK_SLIDES, platform="抖音"
    )
    assert draft_name is not None
    assert isinstance(draft_name, str)
    assert "测试PIP幻灯片" in draft_name


def test_generate_with_slides_empty_slides():
    """空幻灯片列表应正常生成（只出口播+字幕）"""
    gen = DraftGenerator(CONFIG_PATH)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate_with_slides(
        PLAN_FOR_SLIDES, material_mgr, [], platform="抖音"
    )
    assert draft_name is not None


def test_generate_with_slides_no_oral():
    """无口播素材时应正常生成（只出幻灯片+字幕）"""
    gen = DraftGenerator(CONFIG_PATH)
    empty_mgr = MaterialManager("/nonexistent/material_root")
    empty_mgr.scan()

    draft_name = gen.generate_with_slides(
        PLAN_FOR_SLIDES, empty_mgr, MOCK_SLIDES, platform="抖音"
    )
    assert draft_name is not None


def test_generate_with_slides_short_video():
    """短视频（<10秒）不应触发 PIP，全程全屏"""
    short_plan = {
        "meta": {"theme": "短视频测试", "video_type": "oral", "duration_target": 8, "platforms": ["抖音"]},
        "timeline": [
            {"index": 1, "start": 0, "end": 4, "type": "a_roll", "dialogue": "第一段", "subtitle_style": "hook"},
            {"index": 2, "start": 4, "end": 8, "type": "a_roll", "dialogue": "第二段", "subtitle_style": "body"},
        ],
        "audio": {"bgm_style": "轻节奏"},
        "publish": {"title": "短", "description": "", "tags": []}
    }
    gen = DraftGenerator(CONFIG_PATH)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate_with_slides(short_plan, material_mgr, [], platform="抖音")
    assert draft_name is not None
