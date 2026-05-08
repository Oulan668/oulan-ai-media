"""test_pipeline.py — Pipeline 编排器测试"""
import os
import sys
import json
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from pipeline import run_from_plan, _legacy_to_plan
from script_parser import parse_project

CONFIG_PATH = r"l:\欧兰AI新媒体\09_脚本管理\video_pipeline\config.yaml"
TEST_PROJECT = r"l:\欧兰AI新媒体\03_创作区\视频\2026-05-04_oral_冻干粉成本拆解"

VALID_PLAN = {
    "meta": {
        "theme": "pipeline测试主题",
        "video_type": "oral",
        "duration_target": 60,
        "platforms": ["抖音"],
        "hook_strategy": "反差钩子"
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
            "end": 55,
            "type": "a_roll",
            "shot": "近景",
            "dialogue": "核心就看三个点。",
            "subtitle_style": "body",
            "broll_hint": None
        },
        {
            "index": 3,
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
        "title": "pipeline测试发布",
        "description": "测试描述",
        "tags": ["测试"]
    }
}


def test_run_from_plan_returns_dict():
    """run_from_plan 应返回包含 drafts/publish/warnings 的字典"""
    result = run_from_plan(VALID_PLAN, CONFIG_PATH)
    assert isinstance(result, dict)
    assert "drafts" in result
    assert "publish" in result
    assert "warnings" in result


def test_run_from_plan_generates_drafts():
    """run_from_plan 应生成至少一个平台的草稿"""
    result = run_from_plan(VALID_PLAN, CONFIG_PATH)
    assert len(result["drafts"]) > 0
    for platform, name in result["drafts"].items():
        assert name is not None
        assert isinstance(name, str)


def test_run_from_plan_returns_publish():
    """run_from_plan 应返回 publish 信息"""
    result = run_from_plan(VALID_PLAN, CONFIG_PATH)
    assert "title" in result["publish"]


def test_legacy_to_plan():
    """_legacy_to_plan 应将 script_parser 输出转为 editing_plan 格式"""
    parsed = parse_project(TEST_PROJECT)
    plan = _legacy_to_plan(parsed)
    assert "meta" in plan
    assert "timeline" in plan
    assert "audio" in plan
    assert "publish" in plan
    assert plan["meta"]["theme"] == parsed["title"]


def test_legacy_to_plan_preserves_timeline():
    """_legacy_to_plan 应保留 timeline 段落数量"""
    parsed = parse_project(TEST_PROJECT)
    plan = _legacy_to_plan(parsed)
    assert len(plan["timeline"]) == len(parsed["timeline"])


def test_run_from_plan_generates_report():
    """run_from_plan 返回的 report 应包含 markdown 内容"""
    result = run_from_plan(VALID_PLAN, CONFIG_PATH)
    assert "report" in result
    assert isinstance(result["report"], str)
    assert len(result["report"]) > 0
